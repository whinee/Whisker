"""Add user_id scoping to clinical tables.

Revision ID: a9d3c18e47f2
Revises: f2a71d89b03e
Create Date: 2026-11-18
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a9d3c18e47f2"
down_revision: str | Sequence[str] | None = "f2a71d89b03e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CLINICAL_TABLES: tuple[str, ...] = (
    "medications",
    "mood_logs",
    "medication_adherence",
    "side_effect_logs",
    "energy_sleep_logs",
    "clinical_appointments",
    "review_cards",
    "review_card_edit_logs",
)


def _index_name(table: str) -> str:
    return f"ix_{table}_user_id"


def upgrade() -> None:
    # Skip tables that already carry the column: the runtime init_schema fallback may
    # have added it with ALTER TABLE before this revision ran.
    insp = sa.inspect(op.get_bind())
    for table in CLINICAL_TABLES:
        columns = {col["name"] for col in insp.get_columns(table)}
        indexes = {idx["name"] for idx in insp.get_indexes(table)}
        with op.batch_alter_table(table, schema=None) as batch_op:
            if "user_id" not in columns:
                batch_op.add_column(
                    sa.Column(
                        "user_id",
                        sa.String(),
                        server_default="default",
                        nullable=False,
                    )
                )
            if _index_name(table) not in indexes:
                batch_op.create_index(_index_name(table), ["user_id"], unique=False)


def downgrade() -> None:
    for table in reversed(CLINICAL_TABLES):
        with op.batch_alter_table(table, schema=None) as batch_op:
            batch_op.drop_index(_index_name(table))
            batch_op.drop_column("user_id")
