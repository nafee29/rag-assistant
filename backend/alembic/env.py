from alembic import context
from app.db import get_engine
from app.models import Base


def include_object(obj, name, type_, reflected, compare_to):
    # The job queue manages its own tables.
    table = name if type_ == "table" else getattr(getattr(obj, "table", None), "name", "")
    return not (table or "").startswith("procrastinate_")


with get_engine().connect() as connection:
    context.configure(
        connection=connection, target_metadata=Base.metadata, include_object=include_object
    )
    with context.begin_transaction():
        context.run_migrations()
