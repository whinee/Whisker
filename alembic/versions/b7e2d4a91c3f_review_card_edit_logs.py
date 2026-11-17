"""Create review_card_edit_logs (R1 append-only edit log).

Revision ID: b7e2d4a91c3f
Revises: 2cfe3a3ec64d
Create Date: 2026-11-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

revision: str = "b7e2d4a91c3f"
down_revision: str | Sequence[str] | None = "2cfe3a3ec64d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "review_card_edit_logs",
        sa.Column("edit_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("card_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("field_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("previous_value_json", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("new_value_json", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("annotation", sqlmodel.sql.sqltypes.AutoString(), server_default="", nullable=False),
        sa.Column("timestamp", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.ForeignKeyConstraint(["card_id"], ["review_cards.card_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("edit_id"),
    )
    with op.batch_alter_table("review_card_edit_logs", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_review_card_edit_logs_card_id"), ["card_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_review_card_edit_logs_field_id"), ["field_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_review_card_edit_logs_timestamp"), ["timestamp"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("review_card_edit_logs", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_review_card_edit_logs_timestamp"))
        batch_op.drop_index(batch_op.f("ix_review_card_edit_logs_field_id"))
        batch_op.drop_index(batch_op.f("ix_review_card_edit_logs_card_id"))
    op.drop_table("review_card_edit_logs")
