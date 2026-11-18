"""Add category and is_pinned to kanban_cards (REQ-MEM-03 Ideas Bin pin).

Revision ID: 3d8f6a2c9e15
Revises: a9d3c18e47f2
Create Date: 2026-11-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

revision: str = "3d8f6a2c9e15"
down_revision: str | Sequence[str] | None = "a9d3c18e47f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("kanban_cards", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("category", sqlmodel.sql.sqltypes.AutoString(), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "is_pinned",
                sa.Boolean(),
                server_default=sa.false(),
                nullable=False,
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("kanban_cards", schema=None) as batch_op:
        batch_op.drop_column("is_pinned")
        batch_op.drop_column("category")
