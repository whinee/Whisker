"""Add supervisor_tasks table for Oficina supervisor task queue.

Revision ID: 4e9a7b1c2d3f
Revises: 3d8f6a2c9e15
Create Date: 2026-11-26
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "4e9a7b1c2d3f"
down_revision: str | Sequence[str] | None = "3d8f6a2c9e15"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "supervisor_tasks",
        sa.Column("task_id", sa.String(), primary_key=True, nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("description", sa.String(), server_default="", nullable=False),
        sa.Column("status", sa.String(), server_default="queued", nullable=False),
        sa.Column("assigned_team", sa.String(), server_default="planner", nullable=False),
        sa.Column("dependencies", sa.Text(), server_default="[]", nullable=False),
        sa.Column("verification_report", sa.Text(), nullable=True),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("updated_at", sa.String(), nullable=False),
        sa.Column("last_activity_at", sa.String(), nullable=False),
        sa.Column("metadata", sa.String(), server_default="{}", nullable=False),
    )
    op.create_index("ix_supervisor_tasks_status", "supervisor_tasks", ["status"])
    op.create_index("ix_supervisor_tasks_assigned_team", "supervisor_tasks", ["assigned_team"])


def downgrade() -> None:
    op.drop_index("ix_supervisor_tasks_assigned_team", table_name="supervisor_tasks")
    op.drop_index("ix_supervisor_tasks_status", table_name="supervisor_tasks")
    op.drop_table("supervisor_tasks")
