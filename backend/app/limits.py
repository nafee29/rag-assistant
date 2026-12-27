"""Daily limits, so one person cannot use up the AI quota that everyone shares."""

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Conversation, Document, DocumentVersion, Message, Role, User


def check_question(db: Session, user: User) -> None:
    settings = get_settings()
    limit = (
        settings.guest_questions_per_day if user.role == Role.GUEST else settings.questions_per_day
    )
    if _questions_today(db, Conversation.user_id == user.id) >= limit:
        raise HTTPException(429, f"You have reached the limit of {limit} questions a day.")
    # A guest can get a new identity by clearing cookies, so all guests also share one limit.
    if user.role == Role.GUEST:
        everyone = _questions_today(db, User.role == Role.GUEST)
        if everyone >= settings.all_guests_questions_per_day:
            raise HTTPException(429, "The demo is full for today. Create an account to continue.")


def _questions_today(db: Session, who) -> int:
    since = datetime.now(UTC) - timedelta(days=1)
    return (
        db.scalar(
            select(func.count(Message.id))
            .join(Conversation, Conversation.id == Message.conversation_id)
            .join(User, User.id == Conversation.user_id)
            .where(who, Message.role == "user", Message.created_at > since)
        )
        or 0
    )


def check_upload(db: Session, user: User) -> None:
    limit = get_settings().files_per_user
    files = db.scalar(
        select(func.count(DocumentVersion.id))
        .join(DocumentVersion.document)
        .where(Document.owner_id == user.id)
    )
    if (files or 0) >= limit:
        raise HTTPException(429, f"You have reached the limit of {limit} files. Delete some first.")
    everything = db.scalar(select(func.sum(DocumentVersion.size_bytes))) or 0
    if everything >= get_settings().max_total_upload_mb * 1024 * 1024:
        raise HTTPException(507, "This server has no room for more files right now.")
