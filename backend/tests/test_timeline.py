"""Questions about the past find the version that applied then. All others find today's."""

from datetime import UTC, date, datetime

import pytest

from app.models import DocumentVersion
from app.search import search
from app.timeline import asks_about_history, effective_date, period_in, validity, versions_for
from tests.test_access import PRIVATE_TEXT, add_version, texts  # noqa: F401
from tests.test_auth import api, as_user  # noqa: F401

TODAY = date(2026, 12, 27)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Version 2. Effective from 2025-09-01. Owner: IT", date(2025, 9, 1)),
        ("EFFECTIVE DATE: 1 September 2025", date(2025, 9, 1)),
        ("Valid from Sept. 3rd, 2025", None),
        ("This policy is effective as of March 5, 2024.", date(2024, 3, 5)),
        ("It applies to all staff. Printed 2025-09-01.", None),
        ("Effective from 2025-02-31", None),
    ],
)
def test_effective_date(text, expected):
    assert effective_date(text) == expected


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("What was the rule in 2024?", (date(2024, 1, 1), date(2024, 12, 31))),
        ("What applied in February 2024?", (date(2024, 2, 1), date(2024, 2, 29))),
        ("What applied on 3 May 2024?", (date(2024, 5, 3), date(2024, 5, 3))),
        ("What was it last year?", (date(2025, 1, 1), date(2025, 12, 31))),
        ("What was it two years ago?", (date(2024, 1, 1), date(2024, 12, 31))),
        ("What is the job code for SB-2024-04?", None),
        ("How long must a password be?", None),
    ],
)
def test_period_in(question, expected):
    assert period_in(question, TODAY) == expected


def test_history_questions():
    assert asks_about_history("What has changed in the leave policy?")
    assert asks_about_history("What did the previous password policy say?")
    assert not asks_about_history("How often do I have to change my password?")


def version(number: int, start: date | None, active: bool = False) -> DocumentVersion:
    return DocumentVersion(
        id=number,
        number=number,
        status="ready",
        effective_from=start,
        is_active=active,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def test_each_version_ends_where_the_next_begins():
    first, second = version(1, date(2023, 2, 1)), version(2, date(2025, 9, 1), active=True)
    periods = validity([second, first])
    assert periods[first].end == date(2025, 8, 31)
    assert periods[second].end is None

    def chosen(question: str) -> set:
        return versions_for([first, second], question, TODAY)

    assert chosen("How long in 2024?") == {1}
    assert chosen("How long in 2025?") == {1, 2}
    assert chosen("How long?") == {2}
    assert chosen("What has changed?") == {1, 2}
    # Before the document existed, so the year probably means something else.
    assert chosen("Who won in 1999?") == {2}


def test_search_uses_the_version_from_that_time(db, make_user, add_version):  # noqa: F811
    ana = make_user("ana")
    old = "Effective from 2023-01-01. Minimum length is 8"
    new = "Effective from 2025-01-01. Minimum length is 15"
    document, _ = add_version(ana, old)
    add_version(ana, new, document=document, number=2)
    db.expire_all()
    assert texts(search(db, ana, "minimum length")) == [new]
    [past] = search(db, ana, "minimum length in 2024")
    assert past.text == old
    assert not past.is_current
    assert past.validity == "replaced, applied from 2023-01-01 until 2024-12-31"


def test_history_does_not_open_other_peoples_documents(db, make_user, add_version):  # noqa: F811
    ana, ben = make_user("ana"), make_user("ben")
    document, _ = add_version(ana, PRIVATE_TEXT)
    add_version(ana, "New text", document=document, number=2)
    assert search(db, ben, "What was the secret bonus in 2026?") == []
    assert search(db, ben, "How has the secret bonus changed?") == []


def test_only_the_owner_corrects_a_date(api, db, make_user, add_version):  # noqa: F811
    ana, ben = make_user("ana"), make_user("ben")
    _, added = add_version(ana, "No date here")
    url, body = f"/versions/{added.id}", {"effective_from": "2024-05-01"}
    assert api.patch(url, headers=as_user(ben), json=body).status_code == 404
    reply = api.patch(url, headers=as_user(ana), json=body)
    assert reply.json()["effective_from"] == "2024-05-01"
