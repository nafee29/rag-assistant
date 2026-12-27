"""Load the sample documents that demo visitors can ask about: python -m app.seed_demo

Safe to run again: files that are already loaded are skipped. The worker reads the new ones.
"""

import hashlib
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import storage
from app.config import get_settings
from app.db import new_session
from app.models import Document, DocumentVersion, Role, User, Visibility
from app.worker import enqueue

OWNER_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")
# Title and files, oldest version first. The HR-only file is left out on purpose.
DEMO = {
    "Password and Access Policy": ["password-policy-v1", "password-policy-v2"],
    "Remote Work Policy": ["remote-work-policy-v1", "remote-work-policy-v2"],
    "Leave Policy": ["leave-policy"],
    "Travel and Expense Policy": ["expense-policy"],
    "Security Incident Response Plan": ["incident-response-plan"],
    "IT Onboarding Guide": ["it-onboarding-guide"],
    "Visitor Policy": ["visitor-policy"],
    "LR-315 Operator Manual": ["manual-lr-315"],
}


def seed(db: Session, folder: Path) -> int:
    if db.get(User, OWNER_ID) is None:
        db.add(User(id=OWNER_ID, email="demo@example.invalid", role=Role.MEMBER))
        db.commit()
    added = 0
    for title, names in DEMO.items():
        document = db.scalar(
            select(Document).where(Document.owner_id == OWNER_ID, Document.title == title)
        )
        if document is None:
            document = Document(
                id=uuid.uuid4(), owner_id=OWNER_ID, title=title, visibility=Visibility.DEMO
            )
            db.add(document)
        known = {v.sha256 for v in document.versions}
        for number, name in enumerate(names, start=1):
            data = (folder / f"{name}.pdf").read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            if digest in known:
                continue
            version = DocumentVersion(
                id=uuid.uuid4(),
                document_id=document.id,
                number=number,
                filename=f"{name}.pdf",
                sha256=digest,
                size_bytes=len(data),
            )
            db.add(version)
            db.flush()
            storage.save(version.id, data)
            enqueue(db, version.id)
            added += 1
        db.commit()
    return added


if __name__ == "__main__":
    with new_session() as session:
        print(f"Queued {seed(session, get_settings().sample_docs_dir)} files.")
