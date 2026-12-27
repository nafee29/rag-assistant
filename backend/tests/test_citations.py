import uuid

from app.answer import check_citations, find_problem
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


def cited(text: str) -> dict[int, Passage]:
    passage = passages(1)[0]
    passage.text = text
    return {1: passage}


def test_numbers_missing_from_the_source_are_flagged():
    problem = find_problem("You get 25 days [1].", cited("Staff get 20 days."), "How many days?")
    assert problem and "25" in problem


def test_numbers_from_the_source_or_question_are_fine():
    source = cited("Change the oil every 10,500 hours. Bring a note from day four.")
    text = "1. The LR-250 needs new oil every 10500 hours [1].\n2. Bring a note from day 4 [1]."
    assert find_problem(text, source, "When does the LR-250 need oil?") is None


def test_an_answer_without_a_source_is_flagged():
    assert find_problem("Yes, you can.", {}, "Can I?")
