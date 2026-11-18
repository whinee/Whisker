"""Create cooling_off_items, cooling_off_audit_log, and whiskerledger tables.

Revision ID: f2a71d89b03e
Revises: e63e09716b80
Create Date: 2026-11-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel

from alembic import op

revision: str = "f2a71d89b03e"
down_revision: str | Sequence[str] | None = "e63e09716b80"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. cooling_off_items
    op.create_table(
        "cooling_off_items",
        sa.Column("item_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("title", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("price", sa.Float(), nullable=False),
        sa.Column("currency", sqlmodel.sql.sqltypes.AutoString(), server_default="PHP", nullable=False),
        sa.Column("url", sqlmodel.sql.sqltypes.AutoString(), server_default="", nullable=False),
        sa.Column("researched", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("notes", sqlmodel.sql.sqltypes.AutoString(), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cooldown_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(), server_default="cooling_off", nullable=False),
        sa.Column("unlocked_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("item_id"),
    )
    with op.batch_alter_table("cooling_off_items", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_cooling_off_items_status"), ["status"], unique=False)

    # 2. cooling_off_audit_log
    op.create_table(
        "cooling_off_audit_log",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("item_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("action", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("operator", sqlmodel.sql.sqltypes.AutoString(), server_default="system", nullable=False),
        sa.Column("notes", sqlmodel.sql.sqltypes.AutoString(), server_default="", nullable=False),
        sa.ForeignKeyConstraint(["item_id"], ["cooling_off_items.item_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("cooling_off_audit_log", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_cooling_off_audit_log_item_id"), ["item_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_cooling_off_audit_log_action"), ["action"], unique=False)

    # Migrate legacy vault_items rows if the table exists
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if "vault_items" in insp.get_table_names():
        bind.execute(
            sa.text(
                """
                INSERT INTO cooling_off_items (
                    item_id, title, price, currency, url, researched, notes,
                    created_at, cooldown_until, status, unlocked_at
                )
                SELECT item_id, title, price, currency, url, researched, notes,
                       created_at, cooldown_until, status, unlocked_at
                FROM vault_items
                """
            )
        )

    # 3. whiskerledger tables: file_state, chunks, audit_log
    if "file_state" not in insp.get_table_names():
        op.create_table(
            "file_state",
            sa.Column("corpus", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("source_path", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("sha256", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("chunk_count", sa.Integer(), nullable=False),
            sa.Column("indexed_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.PrimaryKeyConstraint("corpus", "source_path"),
        )

    if "chunks" not in insp.get_table_names():
        op.create_table(
            "chunks",
            sa.Column("point_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("corpus", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("source_path", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("title", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("heading", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("text", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("tags_json", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("updated_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.PrimaryKeyConstraint("point_id"),
        )
        with op.batch_alter_table("chunks", schema=None) as batch_op:
            batch_op.create_index(batch_op.f("ix_chunks_corpus"), ["corpus"], unique=False)
            batch_op.create_index(batch_op.f("ix_chunks_source_path"), ["source_path"], unique=False)
            batch_op.create_index("idx_chunks_source", ["corpus", "source_path"], unique=False)

    if "audit_log" not in insp.get_table_names():
        op.create_table(
            "audit_log",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("occurred_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("action", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("corpus", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("source_path", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("point_ids_json", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("reason", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.Column("actor", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )

    if bind.dialect.name == "sqlite":
        bind.execute(
            sa.text(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
                    point_id UNINDEXED,
                    corpus UNINDEXED,
                    source_path UNINDEXED,
                    title,
                    heading,
                    text,
                    tokenize='unicode61'
                )
                """
            )
        )
        bind.execute(
            sa.text(
                """
                CREATE TRIGGER IF NOT EXISTS audit_log_no_update
                BEFORE UPDATE ON audit_log
                BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END
                """
            )
        )
        bind.execute(
            sa.text(
                """
                CREATE TRIGGER IF NOT EXISTS audit_log_no_delete
                BEFORE DELETE ON audit_log
                BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END
                """
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        bind.execute(sa.text("DROP TRIGGER IF EXISTS audit_log_no_delete"))
        bind.execute(sa.text("DROP TRIGGER IF EXISTS audit_log_no_update"))
        bind.execute(sa.text("DROP TABLE IF EXISTS chunks_fts"))

    with op.batch_alter_table("chunks", schema=None) as batch_op:
        batch_op.drop_index("idx_chunks_source")
        batch_op.drop_index(batch_op.f("ix_chunks_source_path"))
        batch_op.drop_index(batch_op.f("ix_chunks_corpus"))

    op.drop_table("audit_log")
    op.drop_table("chunks")
    op.drop_table("file_state")

    with op.batch_alter_table("cooling_off_audit_log", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_cooling_off_audit_log_action"))
        batch_op.drop_index(batch_op.f("ix_cooling_off_audit_log_item_id"))
    op.drop_table("cooling_off_audit_log")

    with op.batch_alter_table("cooling_off_items", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_cooling_off_items_status"))
    op.drop_table("cooling_off_items")
