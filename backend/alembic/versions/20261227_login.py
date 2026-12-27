"""roles, shared and demo documents"""

from alembic import op

revision = "8c1d9e2f4a70"
down_revision = "5ab26c04ff6c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("documents_visibility_check", "documents", type_="check")
    op.execute("update documents set visibility = 'shared' where visibility = 'public'")
    op.create_check_constraint(
        "documents_visibility_check", "documents", "visibility in ('private', 'shared', 'demo')"
    )
    op.create_check_constraint("users_role_check", "users", "role in ('guest', 'member', 'admin')")
    # A person is identified by their ID. Two accounts may have had the same address over time.
    op.drop_constraint("users_email_key", "users", type_="unique")
    op.create_index("ix_users_email", "users", ["email"])


def downgrade() -> None:
    op.drop_index("ix_users_email", "users")
    op.create_unique_constraint("users_email_key", "users", ["email"])
    op.drop_constraint("users_role_check", "users", type_="check")
    op.drop_constraint("documents_visibility_check", "documents", type_="check")
    op.execute("update documents set visibility = 'private' where visibility = 'demo'")
    op.execute("update documents set visibility = 'public' where visibility = 'shared'")
    op.create_check_constraint(
        "documents_visibility_check", "documents", "visibility in ('private', 'public')"
    )
