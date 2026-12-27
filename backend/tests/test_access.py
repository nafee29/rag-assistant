"""What one person uploads must never reach another. These tests must always pass."""

import uuid

import pytest
from fastapi.testclient import TestClient
from qdrant_client.models import Filter

from app import index
from app.auth import current_user
from app.ingest import pipeline
from app.ingest.chunk import ParsedChunk
from app.main import app
from app.models import Document, DocumentVersion
from app.search import search

PRIVATE_TEXT = "The secret bonus is 50 percent"


@pytest.fixture
def add_version(db, monkeypatch, fake_embeddings):
    """Ingest text as if it came from a parsed PDF."""
    monkeypatch.setattr(pipeline, "count_pages", lambda path: 1)
    monkeypatch.setattr(pipeline, "parse", lambda path: None)

    def add(owner, *texts, document=None, number=1, visibility="private"):
        box = {"page": 1, "x0": 0, "y0": 0, "x1": 1, "y1": 1}
        parsed = [ParsedChunk(t, "", 1, [box], 5) for t in texts]
        monkeypatch.setattr(pipeline, "chunk", lambda doc: parsed)
        if document is None:
            document = Document(
                id=uuid.uuid4(), owner_id=owner.id, title="Doc", visibility=visibility
            )
            db.add(document)
        version = DocumentVersion(
            id=uuid.uuid4(),
            document_id=document.id,
            number=number,
            filename="doc.pdf",
            sha256=uuid.uuid4().hex,
            size_bytes=1,
        )
        db.add(version)
        db.commit()
        pipeline.ingest(db, version.id)
        return document, version

    return add


def texts(passages) -> list[str]:
    return [p.text for p in passages]


def test_owner_finds_their_document(db, make_user, add_version):
    ana = make_user("ana")
    add_version(ana, PRIVATE_TEXT)
    assert texts(search(db, ana, "secret bonus")) == [PRIVATE_TEXT]


def test_private_documents_stay_private(db, make_user, add_version):
    ana, ben = make_user("ana"), make_user("ben")
    add_version(ana, PRIVATE_TEXT)
    assert search(db, ben, "secret bonus") == []


def test_postgres_blocks_a_leak_from_the_search_index(db, make_user, add_version, monkeypatch):
    ana, ben = make_user("ana"), make_user("ben")
    add_version(ana, PRIVATE_TEXT)
    monkeypatch.setattr("app.search._access_filter", lambda *args: Filter())
    assert search(db, ben, "secret bonus") == []


def test_public_documents_are_shared(db, make_user, add_version):
    ana, ben = make_user("ana"), make_user("ben")
    add_version(ana, "Office opens at nine", visibility="shared")
    assert texts(search(db, ben, "office opens")) == ["Office opens at nine"]


def test_new_version_replaces_the_old_one(db, make_user, add_version):
    ana = make_user("ana")
    document, old = add_version(ana, "Minimum length is 8")
    add_version(ana, "Minimum length is 15", document=document, number=2)
    assert texts(search(db, ana, "minimum length")) == ["Minimum length is 15"]
    db.refresh(old)
    assert not old.is_active


def test_late_older_version_does_not_replace_a_newer_one(db, make_user, add_version):
    ana = make_user("ana")
    document, _ = add_version(ana, "Minimum length is 15", number=2)
    add_version(ana, "Minimum length is 8", document=document, number=1)
    assert texts(search(db, ana, "minimum length")) == ["Minimum length is 15"]


def test_unchanged_chunks_are_not_embedded_again(db, make_user, add_version, fake_embeddings):
    ana = make_user("ana")
    document, _ = add_version(ana, "Same text", "Old text")
    add_version(ana, "Same text", "New text", document=document, number=2)
    assert fake_embeddings == [2, 1]


def test_ingesting_twice_does_not_duplicate(db, make_user, add_version):
    ana = make_user("ana")
    _, version = add_version(ana, "Only once")
    pipeline.ingest(db, version.id)
    assert texts(search(db, ana, "only once")) == ["Only once"]


def test_api_hides_other_peoples_documents(db, make_user, add_version):
    ana, ben = make_user("ana"), make_user("ben")
    document, version = add_version(ana, PRIVATE_TEXT)
    app.dependency_overrides[current_user] = lambda: ben
    try:
        with TestClient(app) as api:
            assert api.get("/documents").json() == []
            assert api.get(f"/versions/{version.id}/file").status_code == 404
            assert api.delete(f"/documents/{document.id}").status_code == 404
            upload = {"file": ("v2.pdf", b"%PDF-1.7 fake")}
            reply = api.post("/documents", files=upload, data={"document_id": str(document.id)})
            assert reply.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_upload_queues_once_and_delete_removes_everything(db, make_user, fake_embeddings):
    ana = make_user("ana")
    app.dependency_overrides[current_user] = lambda: ana
    upload = {"file": ("Leave_policy.pdf", b"%PDF-1.7 fake")}
    try:
        with TestClient(app) as api:
            first = api.post("/documents", files=upload)
            again = api.post("/documents", files=upload)
            assert (first.status_code, again.status_code) == (202, 200)
            assert first.json()["document"]["title"] == "Leave policy"
            assert again.json()["duplicate"]
            document_id = first.json()["document"]["id"]
            assert api.delete(f"/documents/{document_id}").status_code == 204
            assert api.get("/documents").json() == []
    finally:
        app.dependency_overrides.clear()


def test_deleted_document_leaves_the_index(db, make_user, add_version):
    ana = make_user("ana")
    _, version = add_version(ana, PRIVATE_TEXT)
    index.delete_version(version.id)
    assert search(db, ana, "secret bonus") == []
