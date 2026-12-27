"""For admins: what the app costs, how fast it is, and which documents wait for a decision."""

from datetime import UTC, date, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import AdminUser, Db

router = APIRouter(prefix="/admin")


class Totals(BaseModel):
    questions: int
    not_found: int
    failed: int
    warned: int
    cost_usd: float
    unpriced_calls: int
    first_word_ms: float | None
    total_ms: float | None


class Day(BaseModel):
    day: date
    questions: int
    cost_usd: float


class ModelUse(BaseModel):
    model: str
    purpose: str
    calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: float | None


class Step(BaseModel):
    name: str
    median_ms: float
    slow_ms: float


class Recent(BaseModel):
    asked_at: datetime
    trace: dict


class UsageOut(BaseModel):
    totals: Totals
    days: list[Day]
    models: list[ModelUse]
    steps: list[Step]
    recent: list[Recent]


class ShareRequest(BaseModel):
    document_id: UUID
    title: str
    owner_email: str
    requested_at: datetime
    versions: list[dict]


# Questions asked before traces existed are counted, but have no times.
TOTALS = """
select count(*) questions,
       count(*) filter (where trace->>'outcome' = 'not_found') not_found,
       count(*) filter (where trace->>'outcome' = 'failed') failed,
       count(*) filter (where (trace->>'warned')::bool) warned,
       percentile_cont(0.5) within group (order by (trace->>'first_word_ms')::int) first_word_ms,
       percentile_cont(0.5) within group (order by (trace->>'total_ms')::int) total_ms
from messages where role = 'user' and created_at >= :since"""

COSTS = """
select coalesce(sum(cost_usd), 0) cost_usd, count(*) filter (where cost_usd is null) unpriced_calls
from usage_events where created_at >= :since"""

# Every day gets a row, also the ones when nobody asked anything.
DAYS = """
select d::date as day,
       (select count(*) from messages where role = 'user'
         and created_at >= d and created_at < d + interval '1 day') questions,
       (select coalesce(sum(cost_usd), 0) from usage_events
         where created_at >= d and created_at < d + interval '1 day') cost_usd
from generate_series(cast(:since as timestamptz), now(), interval '1 day') d order by d"""

MODELS = """
select model, purpose, count(*) calls, sum(input_tokens) input_tokens,
       sum(output_tokens) output_tokens, sum(cost_usd) cost_usd
from usage_events where created_at >= :since
group by model, purpose order by sum(cost_usd) desc nulls last, calls desc"""

STEPS = """
select step->>'name' as name,
       percentile_cont(0.5) within group (order by (step->>'ms')::int) median_ms,
       percentile_cont(0.95) within group (order by (step->>'ms')::int) slow_ms
from messages, jsonb_array_elements(trace->'steps') step
where role = 'user' and created_at >= :since
group by 1"""

RECENT = """
select created_at asked_at, trace from messages
where role = 'user' and trace is not null and created_at >= :since
order by created_at desc limit 20"""

REQUESTS = """
select d.id document_id, d.title, u.email owner_email, d.share_requested_at requested_at,
       json_agg(json_build_object('id', v.id, 'number', v.number, 'filename', v.filename)
                order by v.number) versions
from documents d join users u on u.id = d.owner_id join document_versions v on v.document_id = d.id
where d.share_requested_at is not null
group by d.id, u.email order by d.share_requested_at"""


@router.get("/usage")
def usage(db: Db, _: AdminUser, days: Annotated[int, Query(ge=1, le=90)] = 7) -> UsageOut:
    """Costs are at paid prices, also when the free tier meant that nothing was charged."""
    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    since = today - timedelta(days=days - 1)

    def rows(query: str) -> list[dict]:
        return _rows(db, query, since=since)

    return UsageOut.model_validate(
        {
            "totals": rows(TOTALS)[0] | rows(COSTS)[0],
            "days": rows(DAYS),
            "models": rows(MODELS),
            "steps": rows(STEPS),
            "recent": rows(RECENT),
        }
    )


@router.get("/share-requests")
def share_requests(db: Db, _: AdminUser) -> list[ShareRequest]:
    return [ShareRequest.model_validate(row) for row in _rows(db, REQUESTS)]


def _rows(db: Session, query: str, **values) -> list[dict]:
    return [dict(row) for row in db.execute(text(query), values).mappings()]
