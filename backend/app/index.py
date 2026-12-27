"""The Qdrant search index. Postgres is the source of truth; this can always be rebuilt."""

import uuid
from functools import lru_cache

from qdrant_client import QdrantClient, models

from app.config import get_settings
from app.models import Chunk, Document


@lru_cache
def client() -> QdrantClient:
    s = get_settings()
    key = s.qdrant_api_key.get_secret_value() if s.qdrant_api_key else None
    return QdrantClient(url=s.qdrant_url, api_key=key, timeout=15)


def ensure_collection() -> None:
    """Create the collection and its field indexes. Qdrant wants these before any data."""
    s = get_settings()
    if client().collection_exists(s.qdrant_collection):
        return
    client().create_collection(
        s.qdrant_collection,
        vectors_config={
            "dense": models.VectorParams(
                size=s.embedding_dimensions, distance=models.Distance.COSINE
            )
        },
    )
    fields: dict[str, models.PayloadSchemaType | models.TextIndexParams] = {
        "owner_id": models.PayloadSchemaType.KEYWORD,
        "visibility": models.PayloadSchemaType.KEYWORD,
        "document_id": models.PayloadSchemaType.KEYWORD,
        "version_id": models.PayloadSchemaType.KEYWORD,
        "is_active": models.PayloadSchemaType.BOOL,
        "text": models.TextIndexParams(
            type=models.TextIndexType.TEXT, lowercase=True, scoring=True
        ),
    }
    for name, schema in fields.items():
        client().create_payload_index(s.qdrant_collection, name, schema, wait=True)


def add(document: Document, chunks: list[Chunk]) -> None:
    """Add chunks as inactive, so a half-loaded version is never searched."""
    points = [
        models.PointStruct(
            id=str(c.id),
            vector={"dense": list(c.embedding)},
            payload={
                "owner_id": str(document.owner_id),
                "visibility": document.visibility,
                "document_id": str(document.id),
                "version_id": str(c.version_id),
                "is_active": False,
                "text": f"{document.title}\n{c.heading_path}\n{c.text}",
            },
        )
        for c in chunks
    ]
    client().upload_points(get_settings().qdrant_collection, points, batch_size=64, wait=True)


def _version_filter(version_id: uuid.UUID) -> models.Filter:
    return models.Filter(
        must=[
            models.FieldCondition(key="version_id", match=models.MatchValue(value=str(version_id)))
        ]
    )


def set_visibility(document_id: uuid.UUID, visibility: str) -> None:
    document = models.FieldCondition(
        key="document_id", match=models.MatchValue(value=str(document_id))
    )
    client().set_payload(
        get_settings().qdrant_collection,
        payload={"visibility": visibility},
        points=models.Filter(must=[document]),
        wait=True,
    )


def set_active(version_id: uuid.UUID, active: bool) -> None:
    client().set_payload(
        get_settings().qdrant_collection,
        payload={"is_active": active},
        points=_version_filter(version_id),
        wait=True,
    )


def delete_version(version_id: uuid.UUID) -> None:
    client().delete(
        get_settings().qdrant_collection,
        points_selector=models.FilterSelector(filter=_version_filter(version_id)),
        wait=True,
    )
