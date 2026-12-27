"""One uploaded version, from stored PDF to searchable chunks.

Every step can run twice safely: chunk IDs are derived from the version and position,
so a retry overwrites its earlier work instead of duplicating it.
"""

import logging
import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import index, llm, storage, timeline
from app.ingest.chunk import ParsedChunk, chunk
from app.ingest.parse import count_pages, parse
from app.ingest.validate import RejectedFile
from app.models import Chunk, Document, DocumentVersion, Status
from app.usage import record_usage

log = logging.getLogger(__name__)


def ingest(db: Session, version_id: uuid.UUID) -> None:
    version = db.get(DocumentVersion, version_id)
    if version is None:
        return  # Deleted while waiting in the queue.
    document = version.document

    _set_status(db, version, Status.PARSING)
    path = storage.path_for(version.id)
    version.page_count = count_pages(path)
    parsed = chunk(parse(path))
    if not parsed:
        raise RejectedFile("No readable text was found in this PDF.")

    if version.effective_from is None:
        version.effective_from = timeline.effective_date("\n".join(p.text for p in parsed[:3]))
    _set_status(db, version, Status.EMBEDDING)
    chunks = _embed(db, document, version, parsed)
    index.delete_version(version.id)
    index.add(document, chunks)
    _activate(db, version)
    log.info("Version %s is ready with %d chunks", version.id, len(chunks))


def _set_status(db: Session, version: DocumentVersion, status: Status) -> None:
    version.status = status
    version.error = None
    db.commit()


def _embed(
    db: Session, document: Document, version: DocumentVersion, parsed: list[ParsedChunk]
) -> list[Chunk]:
    hashes = [p.content_hash(document.title) for p in parsed]
    # Reuse embeddings only from this owner's documents.
    known: dict[str, list[float]] = {
        h: list(e)
        for h, e in db.execute(
            select(Chunk.content_hash, Chunk.embedding)
            .join(Chunk.version)
            .join(DocumentVersion.document)
            .where(Document.owner_id == document.owner_id, Chunk.content_hash.in_(hashes))
        )
    }
    new = {h: p for h, p in zip(hashes, parsed, strict=True) if h not in known}
    if new:
        vectors, usage = llm.embed_documents([(document.title, p.embed_text) for p in new.values()])
        known.update(zip(new, vectors, strict=True))
        record_usage(db, document.owner_id, "embed", usage)
    log.info("Embedded %d chunks, reused %d", len(new), len(parsed) - len(new))

    db.execute(delete(Chunk).where(Chunk.version_id == version.id))
    chunks = [
        Chunk(
            id=uuid.uuid5(version.id, str(position)),
            version_id=version.id,
            position=position,
            text=p.text,
            heading_path=p.heading_path,
            page=p.page,
            boxes=p.boxes,
            token_count=p.token_count,
            content_hash=h,
            embedding=known[h],
        )
        for position, (h, p) in enumerate(zip(hashes, parsed, strict=True))
    ]
    db.add_all(chunks)
    db.commit()
    return chunks


def _activate(db: Session, version: DocumentVersion) -> None:
    """Switch searches to this version. Postgres decides which version is current."""
    # Lock the document so two versions finishing together cannot both become active.
    document = db.scalars(
        select(Document)
        .where(Document.id == version.document_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()
    # It may have been shared, or made private again, while the file was being read.
    index.set_visibility(document.id, document.visibility)
    others = db.scalars(
        select(DocumentVersion).where(
            DocumentVersion.document_id == version.document_id, DocumentVersion.id != version.id
        )
    ).all()
    version.status = Status.READY
    # A slow older upload must not replace a newer version that finished first.
    newest = not any(o.is_active and o.number > version.number for o in others)
    replaced = [o for o in others if o.is_active] if newest else []
    if newest:
        index.set_active(version.id, True)
        version.is_active = True
        for other in replaced:
            other.is_active = False
    db.commit()
    for other in replaced:
        index.set_active(other.id, False)
