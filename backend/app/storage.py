"""Original files, stored under random IDs. Swappable for an S3 bucket at deployment."""

import uuid
from pathlib import Path

from app.config import get_settings


def path_for(version_id: uuid.UUID) -> Path:
    return get_settings().storage_dir / f"{version_id}.pdf"


def save(version_id: uuid.UUID, data: bytes) -> None:
    path = path_for(version_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def delete(version_id: uuid.UUID) -> None:
    path_for(version_id).unlink(missing_ok=True)
