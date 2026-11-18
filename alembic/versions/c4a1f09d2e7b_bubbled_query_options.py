"""Add options_json to bubbled_queries (REQ-EXEC-02 choice cards).

Revision ID: c4a1f09d2e7b
Revises: b7e2d4a91c3f
Create Date: 2026-11-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

revision: str = "c4a1f09d2e7b"
down_revision: str | Sequence[str] | None = "b7e2d4a91c3f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("bubbled_queries", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "options_json",
                sqlmodel.sql.sqltypes.AutoString(),
                server_default="[]",
                nullable=False,
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("bubbled_queries", schema=None) as batch_op:
        batch_op.drop_column("options_json")
