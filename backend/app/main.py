import hashlib
import json
import logging
import uuid
from collections.abc import Iterator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import FastAPI, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import selectinload

from app import admin, index, limits, rerank, storage
from app.answer import Token, answer
from app.auth import CurrentUser, Db, SignedUpUser
from app.config import get_settings
from app.ingest.validate import RejectedFile, read_pdf, safe_filename, title_from
from app.llm import AllModelsFailed, ModelError
from app.models import (
    Conversation,
    Document,
    DocumentVersion,
    Role,
    Status,
    User,
    Visibility,
)
from app.search import Passage, editable_by, readable_by, viewable_by
from app.worker import enqueue, jobs

log = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    index.ensure_collection()
    if settings.reranker_model:
        rerank.load()  # Otherwise the first question would wait for it.
    async with jobs.open_async():
        yield


app = FastAPI(title="RAG Assistant", lifespan=lifespan)
app.include_router(admin.router)


class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    number: int
    filename: str
    status: Status
    error: str | None
    page_count: int | None
    is_active: bool
    effective_from: date | None
    created_at: datetime


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    visibility: str
    can_edit: bool
    share_requested: bool
    versions: list[VersionOut]


def document_out(document: Document, user: User) -> DocumentOut:
    can_edit = document.owner_id == user.id or (
        user.role == Role.ADMIN and document.visibility != Visibility.PRIVATE
    )
    return DocumentOut(
        id=document.id,
        title=document.title,
        visibility=document.visibility,
        can_edit=can_edit,
        share_requested=document.share_requested_at is not None,
        versions=[VersionOut.model_validate(v) for v in document.versions],
    )


class UploadOut(BaseModel):
    document: DocumentOut
    duplicate: bool


class ChatIn(BaseModel):
    question: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=settings.max_question_chars
        ),
    ]
    conversation_id: uuid.UUID | None = Field(default=None)


@app.get("/health")
def health(db: Db) -> dict[str, str]:
    db.execute(text("select 1"))
    index.client().get_collection(settings.qdrant_collection)
    return {"status": "ok"}


@app.get("/me")
def me(user: CurrentUser) -> dict[str, str]:
    return {"role": user.role}


@app.get("/documents")
def list_documents(db: Db, user: CurrentUser) -> list[DocumentOut]:
    documents = db.scalars(
        select(Document)
        .where(readable_by(user))
        .options(selectinload(Document.versions))
        .order_by(Document.created_at.desc())
    )
    return [document_out(d, user) for d in documents]


@app.post("/documents", status_code=202)
def upload_document(
    file: UploadFile,
    db: Db,
    user: SignedUpUser,
    response: Response,
    document_id: Annotated[uuid.UUID | None, Form()] = None,
    title: Annotated[
        str | None, Form(max_length=200), StringConstraints(strip_whitespace=True)
    ] = None,
    shared: Annotated[bool, Form()] = False,
) -> UploadOut:
    """Accept a PDF and queue it. Pass `document_id` to add a new version of a document."""
    if shared and user.role != Role.ADMIN:
        raise HTTPException(403, "Only admins can share documents with everyone.")
    try:
        data = read_pdf(file.file, settings.max_upload_mb * 1024 * 1024)
    except RejectedFile as error:
        raise HTTPException(422, str(error)) from error
    filename = safe_filename(file.filename)
    digest = hashlib.sha256(data).hexdigest()

    same_file = db.scalar(
        select(DocumentVersion)
        .join(DocumentVersion.document)
        .where(
            Document.owner_id == user.id,
            DocumentVersion.sha256 == digest,
            DocumentVersion.status != Status.FAILED,
        )
        .limit(1)
    )
    if same_file:
        response.status_code = 200
        return UploadOut(document=document_out(same_file.document, user), duplicate=True)
    limits.check_upload(db, user)

    if document_id:
        # The lock stops two uploads from taking the same version number.
        document = db.scalar(
            select(Document).where(Document.id == document_id, editable_by(user)).with_for_update()
        )
        if document is None:
            raise HTTPException(404, "Document not found")
        _check_shared_edit(document, user)
        # An admin must decide about the files they looked at, not about later ones.
        document.share_requested_at = None
    else:
        document = Document(
            owner_id=user.id,
            title=title or title_from(filename),
            visibility=Visibility.SHARED if shared else Visibility.PRIVATE,
        )
        db.add(document)
        db.flush()
    latest = db.scalar(
        select(func.max(DocumentVersion.number)).where(DocumentVersion.document_id == document.id)
    )
    version = DocumentVersion(
        id=uuid.uuid4(),
        document_id=document.id,
        number=(latest or 0) + 1,
        filename=filename,
        sha256=digest,
        size_bytes=len(data),
    )
    db.add(version)
    db.flush()
    storage.save(version.id, data)
    enqueue(db, version.id)
    db.commit()
    db.refresh(document, ["versions"])
    return UploadOut(document=document_out(document, user), duplicate=False)


@app.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: uuid.UUID, db: Db, user: SignedUpUser) -> None:
    document = db.scalar(select(Document).where(Document.id == document_id, editable_by(user)))
    if document is None:
        raise HTTPException(404, "Document not found")
    version_ids = [v.id for v in document.versions]
    # Postgres first: once the rows are gone, nothing can be read even if cleanup fails.
    db.delete(document)
    db.commit()
    for version_id in version_ids:
        index.delete_version(version_id)
        storage.delete(version_id)


def _check_shared_edit(document: Document, user: User) -> None:
    """What everyone reads was approved by an admin, so only an admin can change it."""
    if document.visibility == Visibility.SHARED and user.role != Role.ADMIN:
        raise HTTPException(
            403, "This document is shared with everyone. Stop sharing it first, then change it."
        )


class SharingIn(BaseModel):
    shared: bool


@app.put("/documents/{document_id}/sharing")
def set_sharing(document_id: uuid.UUID, body: SharingIn, db: Db, user: SignedUpUser) -> DocumentOut:
    """Share with everyone, or stop. When a member asks to share, an admin decides."""
    may_change = editable_by(user)
    if user.role == Role.ADMIN:
        may_change = or_(may_change, Document.share_requested_at.is_not(None))
    # The lock keeps a new upload from slipping in while an admin approves.
    document = db.scalar(
        select(Document).where(Document.id == document_id, may_change).with_for_update()
    )
    if document is None or document.visibility == Visibility.DEMO:
        raise HTTPException(404, "Document not found. The request may have been withdrawn.")
    if body.shared and document.visibility != Visibility.SHARED and user.role != Role.ADMIN:
        document.share_requested_at = document.share_requested_at or datetime.now(UTC)
        db.commit()
        return document_out(document, user)
    document.visibility = Visibility.SHARED if body.shared else Visibility.PRIVATE
    document.share_requested_at = None
    # Postgres first: it has the last word on who may read what.
    db.commit()
    index.set_visibility(document.id, document.visibility)
    return document_out(document, user)


class VersionIn(BaseModel):
    effective_from: date | None


@app.patch("/versions/{version_id}")
def update_version(
    version_id: uuid.UUID, body: VersionIn, db: Db, user: SignedUpUser
) -> VersionOut:
    """Correct the date a version applies from. It is first read from the PDF, if it says so."""
    version = db.scalar(
        select(DocumentVersion)
        .join(DocumentVersion.document)
        .where(DocumentVersion.id == version_id, editable_by(user))
    )
    if version is None:
        raise HTTPException(404, "Version not found")
    _check_shared_edit(version.document, user)
    version.effective_from = body.effective_from
    db.commit()
    return VersionOut.model_validate(version)


@app.get("/versions/{version_id}/file")
def get_file(version_id: uuid.UUID, db: Db, user: CurrentUser) -> FileResponse:
    version = db.scalar(
        select(DocumentVersion)
        .join(DocumentVersion.document)
        .where(DocumentVersion.id == version_id, viewable_by(user))
    )
    if version is None:
        raise HTTPException(404, "File not found")
    return FileResponse(
        storage.path_for(version.id),
        media_type="application/pdf",
        filename=version.filename,
        content_disposition_type="inline",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@app.post("/chat")
def chat(body: ChatIn, db: Db, user: CurrentUser) -> StreamingResponse:
    """Answer as server-sent events: `start`, then `token`s, then `done` or `error`."""
    limits.check_question(db, user)
    if body.conversation_id:
        conversation = db.scalar(
            select(Conversation).where(
                Conversation.id == body.conversation_id, Conversation.user_id == user.id
            )
        )
        if conversation is None:
            raise HTTPException(404, "Conversation not found")
    else:
        conversation = Conversation(id=uuid.uuid4(), user_id=user.id, title=body.question[:200])
        db.add(conversation)
        db.commit()

    def events() -> Iterator[str]:
        yield _event("start", conversation_id=str(conversation.id))
        try:
            for item in answer(db, user, conversation, body.question):
                if isinstance(item, Token):
                    yield _event("token", text=item.text)
                else:
                    yield _event(
                        "done",
                        message_id=str(item.message_id),
                        text=item.text,
                        model=item.model,
                        refused=item.refused,
                        warning=item.warning,
                        trace=item.trace,
                        citations=[_citation(n, p) for n, p in item.citations.items()],
                    )
        except (AllModelsFailed, ModelError):
            log.exception("No model could answer")
            yield _event("error", message="The AI models are busy. Please try again in a minute.")
        except Exception:
            log.exception("Chat failed")
            yield _event("error", message="Something went wrong. Please try again.")

    return StreamingResponse(
        events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )


def _event(name: str, **data) -> str:
    return f"event: {name}\ndata: {json.dumps(data)}\n\n"


def _citation(number: int, p: Passage) -> dict:
    return {
        "number": number,
        "document_id": str(p.document_id),
        "version_id": str(p.version_id),
        "title": p.title,
        "version": p.version,
        "is_current": p.is_current,
        "heading_path": p.heading_path,
        "page": p.page,
        "boxes": p.boxes,
        "text": p.text,
    }
