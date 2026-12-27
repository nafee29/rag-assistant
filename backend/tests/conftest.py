"""Integration tests use a real Postgres and Qdrant, in a separate database and collection."""

import hashlib
import os
import uuid

import psycopg
import pytest

ADMIN_URL = os.environ.get("TEST_ADMIN_URL", "postgresql://postgres:postgres@localhost:5432/")

os.environ.update(
    DATABASE_URL=ADMIN_URL.replace("postgresql://", "postgresql+psycopg://") + "rag_test",
    QDRANT_COLLECTION="test_chunks",
    GEMINI_API_KEY="test",
    GROQ_API_KEY="test",
    EMBEDDING_DIMENSIONS="64",
    RERANKER_MODEL="",
)

from app import index, llm  # noqa: E402
from app.db import get_engine, new_session  # noqa: E402
from app.models import Base, User  # noqa: E402


@pytest.fixture(scope="session")
def _services(tmp_path_factory):
    from alembic.config import Config

    from alembic import command
    from app.config import get_settings

    with psycopg.connect(ADMIN_URL + "postgres", autocommit=True) as admin:
        admin.execute("drop database if exists rag_test with (force)")
        admin.execute("create database rag_test")
    index.client().delete_collection("test_chunks")
    index.ensure_collection()
    get_settings().storage_dir = tmp_path_factory.mktemp("storage")
    command.upgrade(Config("alembic.ini"), "head")
    yield
    get_engine().dispose()


@pytest.fixture
def db(_services):
    with new_session() as session:
        yield session
        session.rollback()
        for table in reversed(Base.metadata.sorted_tables):
            session.execute(table.delete())
        session.commit()


@pytest.fixture
def make_user(db):
    def make(name: str, role: str = "member") -> User:
        user = User(id=uuid.uuid4(), email=f"{name}@example.com", role=role)
        db.add(user)
        db.commit()
        return user

    return make


def fake_vector(text: str) -> list[float]:
    """Words become dimensions, so texts that share words are near each other."""
    vector = [0.01] * 64
    for word in text.lower().replace("?", "").replace(".", "").split():
        vector[hashlib.sha256(word.encode()).digest()[0] % 64] += 1
    return vector


@pytest.fixture
def fake_embeddings(monkeypatch):
    calls: list[int] = []

    def documents(items):
        calls.append(len(items))
        return [fake_vector(text) for _, text in items], llm.Usage("gemini/test")

    monkeypatch.setattr(llm, "embed_documents", documents)
    monkeypatch.setattr(llm, "embed_query", lambda q: (fake_vector(q), llm.Usage("gemini/test")))
    return calls
