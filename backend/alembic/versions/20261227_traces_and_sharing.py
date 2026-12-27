"""answer traces, and requests to share a document"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "3f7a50c2d1be"
down_revision = "8c1d9e2f4a70"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("trace", JSONB()))
    op.add_column("documents", sa.Column("share_requested_at", sa.DateTime(timezone=True)))
    op.create_index("ix_messages_created_at", "messages", ["created_at"])
    op.create_index("ix_usage_events_created_at", "usage_events", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_usage_events_created_at", "usage_events")
    op.drop_index("ix_messages_created_at", "messages")
    op.drop_column("documents", "share_requested_at")
    op.drop_column("messages", "trace")
