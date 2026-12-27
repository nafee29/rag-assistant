"""How keyword search and reranking change the order of the results."""

from app import llm, rerank
from app.config import get_settings
from app.search import search
from tests.test_access import add_version, texts  # noqa: F401


def test_keyword_search_finds_what_vector_search_misses(
    db,
    make_user,
    add_version,  # noqa: F811
    monkeypatch,
):
    # This question's vector points the same way in every dimension, so the repeated word
    # puts the target last by meaning.
    monkeypatch.setattr(llm, "embed_query", lambda q: ([1.0] * 64, llm.Usage("gemini/test")))
    ana = make_user("ana")
    target = "fault " * 20 + "3117"
    add_version(ana, target, *[f"Error {n} means something else" for n in range(3201, 3221)])

    monkeypatch.setattr(get_settings(), "keyword_search", False)
    assert target not in texts(search(db, ana, "3117", limit=2))
    monkeypatch.setattr(get_settings(), "keyword_search", True)
    # First by keyword ties with first by meaning, so it may be either of the top two.
    assert target in texts(search(db, ana, "3117", limit=2))


def test_reranker_decides_the_final_order(db, make_user, add_version, monkeypatch):  # noqa: F811
    ana = make_user("ana")
    add_version(ana, "lunch lunch lunch", "The canteen opens at noon")
    monkeypatch.setattr(get_settings(), "reranker_model", "fake")
    monkeypatch.setattr(rerank, "score", lambda q, found: [float("canteen" in p) for p in found])
    assert texts(search(db, ana, "lunch", limit=1)) == ["The canteen opens at noon"]
