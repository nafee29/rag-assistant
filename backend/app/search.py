"""Find the passages that answer a question, among those this user may read."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from qdrant_client import models as q
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app import index, llm, rerank, timeline
from app.config import get_settings
from app.models import Chunk, Document, DocumentVersion, Role, User, Visibility
from app.trace import Trace, model_details
from app.usage import record_usage


@dataclass
class Passage:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    version_id: uuid.UUID
    title: str
    version: int
    heading_path: str
    page: int
    boxes: list[dict]
    text: str
    score: float
    is_current: bool = True
    validity: str = "current"


def _access_filter(user: User, versions: set[uuid.UUID] | None = None) -> q.Filter:
    """Who may read what comes only from the signed-in user.

    The question can widen the search to older versions, but never to other people's documents.
    """

    def has(key: str, value: str | bool) -> q.FieldCondition:
        return q.FieldCondition(key=key, match=q.MatchValue(value=value))

    readable: list[q.Condition]
    if user.role == Role.GUEST:
        readable = [has("visibility", Visibility.DEMO)]
    else:
        readable = [has("owner_id", str(user.id)), has("visibility", Visibility.SHARED)]
    which: q.Condition = has("is_active", True)
    if versions is not None:
        ids = [str(v) for v in versions]
        which = q.FieldCondition(key="version_id", match=q.MatchAny(any=ids))
    return q.Filter(must=[which, q.Filter(should=readable)])


def _older_versions(db: Session, user: User, question: str) -> set[uuid.UUID] | None:
    """The versions to search when a question is about the past. None means the current ones."""
    today = datetime.now(UTC).date()
    if not timeline.asks_about_history(question) and not timeline.period_in(question, today):
        return None
    documents = db.scalars(
        select(Document).where(readable_by(user)).options(selectinload(Document.versions))
    )
    return {v for d in documents for v in timeline.versions_for(d.versions, question, today)}


def readable_by(user: User):
    if user.role == Role.GUEST:
        return Document.visibility == Visibility.DEMO
    return or_(Document.owner_id == user.id, Document.visibility == Visibility.SHARED)


def editable_by(user: User):
    """Admins look after every shared and demo document. Private ones stay their owner's."""
    if user.role == Role.ADMIN:
        return or_(Document.owner_id == user.id, Document.visibility != Visibility.PRIVATE)
    return Document.owner_id == user.id


def viewable_by(user: User):
    """What may be opened. An admin must see a file before deciding to share it, but it stays out
    of the admin's list and search until then."""
    if user.role == Role.ADMIN:
        return or_(readable_by(user), Document.share_requested_at.is_not(None))
    return readable_by(user)


def search(
    db: Session, user: User, question: str, limit: int | None = None, trace: Trace | None = None
) -> list[Passage]:
    settings = get_settings()
    limit = limit or settings.context_chunks
    trace = trace or Trace()
    with trace.step("understand") as step:
        vector, usage = llm.embed_query(question)
        step.update(model_details(usage))
    record_usage(db, user.id, "embed_query", usage)
    candidates = settings.search_candidates if settings.reranker_model else limit
    with trace.step("search") as step:
        versions = _older_versions(db, user, question)
        found = _load(db, user, _candidates(user, question, vector, candidates, versions), versions)
        step["passages"] = len(found)
    if settings.reranker_model:
        with trace.step("rerank"):
            texts = [f"{p.title}\n{p.heading_path}\n{p.text}" for p in found]
            scores = rerank.score(question, texts)
        for passage, score in zip(found, scores, strict=True):
            passage.score = score
        found.sort(key=lambda p: p.score, reverse=True)
    return found[:limit]


def _candidates(
    user: User,
    question: str,
    vector: list[float],
    limit: int,
    versions: set[uuid.UUID] | None,
) -> dict[uuid.UUID, float]:
    settings = get_settings()
    access = _access_filter(user, versions)
    by_meaning = q.Prefetch(
        query=vector, using="dense", filter=access, limit=settings.search_candidates
    )
    # BM25: rewards passages that share the question's exact words, above all rare ones such
    # as "E-3107". Rarity is counted only over documents this user may read.
    by_keyword = q.Prefetch(
        query=q.TextQuery(text=question),
        using="text",
        filter=access,
        params=q.SearchParams(idf=q.IdfCorpusParams(corpus=access)),
        limit=settings.search_candidates,
    )
    hits = (
        index.client()
        .query_points(
            settings.qdrant_collection,
            prefetch=[by_meaning, by_keyword] if settings.keyword_search else [by_meaning],
            # Reciprocal rank fusion joins the lists by position, because the two kinds of
            # score cannot be compared.
            query=q.FusionQuery(fusion=q.Fusion.RRF),
            limit=limit,
            with_payload=False,
        )
        .points
    )
    return {uuid.UUID(str(h.id)): h.score for h in hits}


def _load(
    db: Session, user: User, scores: dict[uuid.UUID, float], versions: set[uuid.UUID] | None
) -> list[Passage]:
    """Take the text from Postgres and check access again.

    If the search filter were ever wrong, this second check still leaks nothing.
    """
    which = DocumentVersion.is_active if versions is None else DocumentVersion.id.in_(versions)
    rows = db.execute(
        select(Chunk, DocumentVersion, Document)
        .join(Chunk.version)
        .join(DocumentVersion.document)
        .where(Chunk.id.in_(scores), which, readable_by(user))
        .options(selectinload(Document.versions))
    ).all()
    valid = {
        v.id: str(period)
        for document in {d for _, _, d in rows}
        for v, period in timeline.validity(document.versions).items()
    }
    passages = [
        Passage(
            chunk_id=c.id,
            document_id=d.id,
            version_id=v.id,
            title=d.title,
            version=v.number,
            heading_path=c.heading_path,
            page=c.page,
            boxes=c.boxes,
            text=c.text,
            score=scores[c.id],
            is_current=v.is_active,
            validity=valid.get(v.id, ""),
        )
        for c, v, d in rows
    ]
    return sorted(passages, key=lambda p: p.score, reverse=True)
