"""Rebuild the search index from Postgres: python -m app.reindex

For after restoring a backup. The embeddings are in Postgres, so this calls no AI model.
Searches find less until it is done.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import index
from app.config import get_settings
from app.db import new_session
from app.models import Chunk, DocumentVersion, Status


def reindex(db: Session) -> int:
    index.client().delete_collection(get_settings().qdrant_collection)
    index.ensure_collection()
    versions = db.scalars(
        select(DocumentVersion).where(DocumentVersion.status == Status.READY)
    ).all()
    for version in versions:
        chunks = db.scalars(select(Chunk).where(Chunk.version_id == version.id)).all()
        index.add(version.document, list(chunks))
        if version.is_active:
            index.set_active(version.id, True)
    return len(versions)


if __name__ == "__main__":
    with new_session() as session:
        print(f"Indexed {reindex(session)} versions.")
