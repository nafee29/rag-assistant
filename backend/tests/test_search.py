"""How keyword search and reranking change the order of the results."""

import pytest

from app import llm, rerank
from app.config import get_settings
from app.search import search
from tests.test_access import add_version, texts  # noqa: F401


@pytest.fixture
def blind_vectors(monkeypatch):
    """Every question looks alike to the vector search, so only keywords can help."""
    monkeypatch.setattr(llm, "embed_query", lambda q: ([1.0] * 64, llm.Usage("gemini/test")))


def test_keyword_search_finds_an_exact_code(
    db,
    make_user,
    add_version,  # noqa: F811
    blind_vectors,
):
    ana = make_user("ana")
    add_version(ana, *[f"Error E-{n} means fault {n}" for n in range(3101, 3121)])
    assert texts(search(db, ana, "E-3117", limit=1)) == ["Error E-3117 means fault 3117"]


def test_reranker_decides_the_final_order(db, make_user, add_version, monkeypatch):  # noqa: F811
    ana = make_user("ana")
    add_version(ana, "lunch lunch lunch", "The canteen opens at noon")
    monkeypatch.setattr(get_settings(), "reranker_model", "fake")
    monkeypatch.setattr(rerank, "score", lambda q, found: [float("canteen" in p) for p in found])
    assert texts(search(db, ana, "lunch", limit=1)) == ["The canteen opens at noon"]
