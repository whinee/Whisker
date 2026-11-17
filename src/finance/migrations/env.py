"""Alembic environment for finance tables. Runs against a connection passed in by ``db.migrate``."""

from alembic import context
from sqlmodel import SQLModel

try:
    import whisker.finance.models  # noqa: F401
except ImportError:
    import src.finance.models  # noqa: F401

connection = context.config.attributes.get("connection")
if connection is None:
    raise RuntimeError("finance migrations need a connection; call src.finance.db.migrate")

context.configure(
    connection=connection,
    target_metadata=SQLModel.metadata,
    render_as_batch=True,
)
with context.begin_transaction():
    context.run_migrations()
