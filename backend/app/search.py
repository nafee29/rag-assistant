"""Find the passages that answer a question, among those this user may read."""

import uuid
from dataclasses import dataclass

from qdrant_client import models as q
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app import index, llm
from app.config import get_settings
from app.models import Chunk, Document, DocumentVersion, User
from app.usage import record_usage


@dataclass
class Passage:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    version_id: uuid.UUID
    title: str
    version: int
    heading_path: str
    page: int
    boxes: list[dict]
    text: str
    score: float


def _access_filter(user: User) -> q.Filter:
    """Built only from the signed-in user, never from anything the user or a model wrote."""
    return q.Filter(
        must=[
            q.FieldCondition(key="is_active", match=q.MatchValue(value=True)),
            q.Filter(
                should=[
                    q.FieldCondition(key="owner_id", match=q.MatchValue(value=str(user.id))),
                    q.FieldCondition(key="visibility", match=q.MatchValue(value="public")),
                ]
            ),
        ]
    )


def readable_by(user: User):
    return or_(Document.owner_id == user.id, Document.visibility == "public")


def search(db: Session, user: User, question: str, limit: int | None = None) -> list[Passage]:
    vector, usage = llm.embed_query(question)
    record_usage(db, user.id, "embed_query", usage)
    hits = (
        index.client()
        .query_points(
            get_settings().qdrant_collection,
            query=vector,
            using="dense",
            query_filter=_access_filter(user),
            limit=limit or get_settings().context_chunks,
            with_payload=False,
        )
        .points
    )
    return _load(db, user, {uuid.UUID(str(h.id)): h.score for h in hits})


def _load(db: Session, user: User, scores: dict[uuid.UUID, float]) -> list[Passage]:
    """Take the text from Postgres and check access again.

    If the search filter were ever wrong, this second check still leaks nothing.
    """
    rows = db.execute(
        select(Chunk, DocumentVersion, Document)
        .join(Chunk.version)
        .join(DocumentVersion.document)
        .where(Chunk.id.in_(scores), DocumentVersion.is_active, readable_by(user))
    )
    passages = [
        Passage(
            chunk_id=c.id,
            document_id=d.id,
            version_id=v.id,
            title=d.title,
            version=v.number,
            heading_path=c.heading_path,
            page=c.page,
            boxes=c.boxes,
            text=c.text,
            score=scores[c.id],
        )
        for c, v, d in rows
    ]
    return sorted(passages, key=lambda p: p.score, reverse=True)
