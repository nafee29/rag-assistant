import uuid

from app.answer import check_citations
from app.search import Passage


def passages(count: int) -> list[Passage]:
    ids = [uuid.uuid4() for _ in range(count)]
    return [Passage(i, i, i, "Doc", 1, "", 1, [], f"text {i}", 1.0) for i in ids]


def test_valid_citations_are_kept_and_returned():
    supplied = passages(3)
    text, cited = check_citations("One [1]. Two [3].", supplied)
    assert text == "One [1]. Two [3]."
    assert cited == {1: supplied[0], 3: supplied[2]}


def test_invented_citations_are_removed():
    text, cited = check_citations("Real [1]. Invented [9].", passages(2))
    assert text == "Real [1]. Invented."
    assert list(cited) == [1]


def test_grouped_citations_are_split():
    text, cited = check_citations("Both [1, 2, 7].", passages(2))
    assert text == "Both [1][2]."
    assert list(cited) == [1, 2]
