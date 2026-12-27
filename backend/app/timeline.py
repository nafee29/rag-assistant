"""Which version of each document applied when, and which time a question is about.

This is plain code, not a model, so the same question always searches the same versions.
"""

import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta

from app.models import DocumentVersion, Status

_MONTHS = {name.lower(): i for i, name in enumerate(calendar.month_name) if name}
_MONTHS |= {name.lower(): i for i, name in enumerate(calendar.month_abbr) if name}
_MONTH = "(?P<{}>" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + r")\.?"
_YEAR = r"(?P<{}>(?:19|20)\d\d)"
# Not inside a code: "SB-2024-04" is a name, not a year.
_START, _END = r"(?<![\w-])", r"(?![\w-])"
_DAY = "(?P<{}>[0-3]?\\d)(?:st|nd|rd|th)?"
_DATE = re.compile(
    _START
    + "(?:"
    + "|".join(
        [
            _YEAR.format("y1") + r"-(?P<m1>\d\d)-(?P<d1>\d\d)",
            _DAY.format("d2")
            + r"\s+(?:of\s+)?"
            + _MONTH.format("m2")
            + r",?\s+"
            + _YEAR.format("y2"),
            _MONTH.format("m3") + r"\s+" + _DAY.format("d3") + r",?\s+" + _YEAR.format("y3"),
            _MONTH.format("m4") + r"\s+" + _YEAR.format("y4"),
            _YEAR.format("y5"),
        ]
    )
    + ")"
    + _END,
    re.I,
)
_EFFECTIVE = re.compile(
    r"\b(?:effective|valid|in force|applies|applicable)\b"
    r"(?:\s+(?:date|from|as of|since|on))*\s*:?\s*",
    re.I,
)
_YEARS_AGO = re.compile(r"\b(\d\d?|one|two|three|four|five) years? ago\b", re.I)
_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
_HISTORY = re.compile(
    # "Changed", not "change": "How do I change my password?" is about today.
    r"\b(?:changed|used to|previously|formerly|versions? \d+)\b"
    r"|\bchanges? (?:between|since)\b"
    r"|\b(?:previous|old|older|earlier|former) (?:\w+ ){0,2}(?:versions?|policy|rules?)\b",
    re.I,
)

Period = tuple[date, date]


def _period(match: re.Match[str]) -> Period | None:
    found = {k[0]: v for k, v in match.groupdict().items() if v}
    year = int(found["y"])
    if "m" not in found:
        return date(year, 1, 1), date(year, 12, 31)
    text = found["m"].lower()
    month = int(text) if text.isdigit() else _MONTHS[text]
    try:
        if "d" in found:
            day = date(year, month, int(found["d"]))
            return day, day
        return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])
    except ValueError:
        return None  # Such as 31 February.


def effective_date(text: str) -> date | None:
    """Find a line like "Effective from 1 September 2025" near the start of a document."""
    for label in _EFFECTIVE.finditer(text[:2000]):
        match = _DATE.match(text, label.end())
        if match and (period := _period(match)):
            return period[0]
    return None


def period_in(question: str, today: date) -> Period | None:
    """The time a question asks about, from the first to the last date it names."""
    periods = [p for m in _DATE.finditer(question) if (p := _period(m))]
    if re.search(r"\blast year\b", question, re.I):
        periods.append((date(today.year - 1, 1, 1), date(today.year - 1, 12, 31)))
    if match := _YEARS_AGO.search(question):
        amount = match[1].lower()
        year = today.year - (_WORDS.get(amount) or int(amount))
        periods.append((date(year, 1, 1), date(year, 12, 31)))
    if not periods:
        return None
    return min(p[0] for p in periods), max(p[1] for p in periods)


def asks_about_history(question: str) -> bool:
    return bool(_HISTORY.search(question))


@dataclass
class Validity:
    start: date | None  # None: unknown, so it counts as "always until the next version".
    end: date | None  # None: still in force.

    def overlaps(self, period: Period) -> bool:
        first, last = period
        return (self.start is None or self.start <= last) and (
            self.end is None or self.end >= first
        )

    def __str__(self) -> str:
        if self.end:
            since = f"from {self.start} " if self.start else ""
            return f"replaced, applied {since}until {self.end}"
        return f"current, applies from {self.start}" if self.start else "current"


def validity(versions: list[DocumentVersion]) -> dict[DocumentVersion, Validity]:
    """Each version applies until the day before the next one starts."""
    ready = sorted((v for v in versions if v.status == Status.READY), key=lambda v: v.number)
    result = {}
    for version, following in zip(ready, [*ready[1:], None], strict=True):
        end = None
        if following:
            # Without a stated date, the day it was uploaded is the best guess.
            begins = following.effective_from or following.created_at.date()
            end = begins - timedelta(days=1)
        result[version] = Validity(version.effective_from, end)
    return result


def versions_for(versions: list[DocumentVersion], question: str, today: date) -> set:
    """The versions of one document to search for this question."""
    periods = validity(versions)
    if asks_about_history(question):
        return {v.id for v in periods}
    active = {v.id for v in periods if v.is_active}
    period = period_in(question, today)
    if period is None:
        return active
    # A document that did not exist yet is still searched: the year may mean something else.
    return {v.id for v, valid in periods.items() if valid.overlaps(period)} or active
