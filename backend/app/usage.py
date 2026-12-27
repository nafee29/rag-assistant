import uuid

from sqlalchemy.orm import Session

from app.llm import Usage
from app.models import UsageEvent


def record_usage(db: Session, user_id: uuid.UUID, purpose: str, usage: Usage) -> None:
    """Adds the row; the caller commits it with its own work."""
    db.add(
        UsageEvent(
            user_id=user_id,
            purpose=purpose,
            model=usage.model,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cost_usd=usage.cost_usd,
            latency_ms=usage.latency_ms,
        )
    )
