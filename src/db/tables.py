"""SQLModel tables for core, music, and clinical persistence.

Every table here registers on the shared ``SQLModel.metadata``. Schema changes go
through the Alembic tree in ``alembic/``. Never create these tables with ad-hoc DDL.

Column names and types mirror the tables that the modules previously created with
raw DDL, so existing raw SQL keeps working.
Timestamps stay ISO-8601 TEXT, as before.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, ClassVar

from sqlalchemy import Column, DateTime, Index, String, Text
from sqlmodel import Field, SQLModel

# --- core ---


class ChatSessionRow(SQLModel, table=True):
    __tablename__ = "chat_sessions"

    session_id: str = Field(primary_key=True)
    title: str
    created_at: str
    updated_at: str = Field(index=True)
    model: str
    metadata_json: str = Field(sa_column=Column("metadata", String, nullable=False))


class ChatMessageRow(SQLModel, table=True):
    __tablename__ = "chat_messages"

    message_id: str = Field(primary_key=True)
    session_id: str = Field(
        foreign_key="chat_sessions.session_id", ondelete="CASCADE", index=True
    )
    role: str
    content: str
    created_at: str
    tokens: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    redacted: int = Field(default=0, sa_column_kwargs={"server_default": "0"})


class KanbanCardRow(SQLModel, table=True):
    __tablename__ = "kanban_cards"

    card_id: str = Field(primary_key=True)
    title: str
    description: str
    status: str = Field(index=True)
    priority: str
    assigned_tier: str
    category: str | None = None
    is_pinned: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    created_at: str
    updated_at: str
    dependencies: str


class TaskNodeRow(SQLModel, table=True):
    __tablename__ = "task_nodes"

    node_id: str = Field(primary_key=True)
    card_id: str = Field(
        foreign_key="kanban_cards.card_id", ondelete="CASCADE", index=True
    )
    name: str
    status: str
    agent_assigned: str | None = None


class BubbledQueryRow(SQLModel, table=True):
    __tablename__ = "bubbled_queries"

    query_id: str = Field(primary_key=True)
    root_problem: str
    status: str = Field(index=True)
    created_at: str
    resolved_at: str | None = None
    appeal_thoughts: str
    resolution: str | None = None
    options_json: str = "[]"


class MemoryProposalRow(SQLModel, table=True):
    __tablename__ = "memory_proposals"

    proposal_id: str = Field(primary_key=True)
    source_chunk: str
    proposed_fact: str
    status: str = Field(index=True)
    created_at: str
    reviewed_at: str | None = None


class ClientReviewCardRow(SQLModel, table=True):
    __tablename__ = "client_review_cards"

    review_id: str = Field(primary_key=True)
    title: str = Field(default="", sa_column_kwargs={"server_default": ""})
    repo_name: str
    first_snapshot_at: str
    last_snapshot_at: str
    snapshot_count: int
    contract_notes: str
    status: str = Field(index=True)
    created_at: str
    resolved_at: str | None = None
    last_action: str | None = None


class ClientReviewAuditRow(SQLModel, table=True):
    __tablename__ = "client_review_audit"

    audit_id: str = Field(primary_key=True)
    repo_name: str = Field(index=True)
    action: str
    timestamp: str
    operator: str
    notes: str


class SupervisorTaskRow(SQLModel, table=True):
    __tablename__ = "supervisor_tasks"

    task_id: str = Field(primary_key=True)
    title: str
    description: str = Field(default="", sa_column_kwargs={"server_default": ""})
    status: str = Field(
        default="queued", index=True, sa_column_kwargs={"server_default": "queued"}
    )
    assigned_team: str = Field(
        default="planner", index=True, sa_column_kwargs={"server_default": "planner"}
    )
    dependencies: str = Field(
        default="[]", sa_column=Column(Text, nullable=False, server_default="[]")
    )
    verification_report: str | None = Field(
        default=None, sa_column=Column(Text, nullable=True)
    )
    created_at: str
    updated_at: str
    last_activity_at: str
    metadata_json: str = Field(
        sa_column=Column("metadata", String, nullable=False, server_default="{}")
    )


# --- music ---


class TrackRow(SQLModel, table=True):
    __tablename__ = "tracks"

    track_id: str = Field(primary_key=True)
    source: str
    title: str = Field(default="", sa_column_kwargs={"server_default": ""})
    artist: str = Field(default="", sa_column_kwargs={"server_default": ""})
    duration_s: float = Field(default=0.0, sa_column_kwargs={"server_default": "0"})
    play_count: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    liked: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    blacklisted: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    file_path: str | None = None


class ListenRow(SQLModel, table=True):
    __tablename__ = "listens"

    id: int | None = Field(default=None, primary_key=True)
    track_id: str = Field(foreign_key="tracks.track_id", index=True)
    listened_s: float
    duration_s: float
    skipped: int
    thumbs_down: int
    counted: int
    created_at: str


class SyncQueueRow(SQLModel, table=True):
    __tablename__ = "sync_queue"

    track_id: str = Field(primary_key=True, foreign_key="tracks.track_id")
    file_path: str
    queued_at: str


class DislikedTrackRow(SQLModel, table=True):
    __tablename__ = "disliked_tracks"

    track_id: str = Field(primary_key=True, foreign_key="tracks.track_id")
    created_at: str


# --- legacy ---


class VaultItemRow(SQLModel, table=True):
    """Pre-cooling-off impulse vault. Rows moved to cooling_off_items in f2a71d89b03e. Table kept, never written."""

    __tablename__ = "vault_items"
    __table_args__: ClassVar[dict[str, Any]] = {"extend_existing": True}

    item_id: str = Field(primary_key=True)
    title: str
    price: float
    currency: str
    url: str
    researched: bool
    notes: str
    created_at: datetime = Field(sa_type=DateTime())
    cooldown_until: datetime = Field(sa_type=DateTime())
    status: str = Field(index=True)
    unlocked_at: datetime | None = Field(default=None, sa_type=DateTime())


# --- whiskerledger ---


class FileStateRow(SQLModel, table=True):
    __tablename__ = "file_state"

    corpus: str = Field(primary_key=True)
    source_path: str = Field(primary_key=True)
    sha256: str
    chunk_count: int
    indexed_at: str


class ChunkRow(SQLModel, table=True):
    __tablename__ = "chunks"
    __table_args__: ClassVar[tuple[Any, ...]] = (
        Index("idx_chunks_source", "corpus", "source_path"),
    )

    point_id: str = Field(primary_key=True)
    corpus: str = Field(index=True)
    source_path: str = Field(index=True)
    title: str
    heading: str
    text: str
    tags_json: str
    updated_at: str


class LexicalAuditLogRow(SQLModel, table=True):
    __tablename__ = "audit_log"

    id: int | None = Field(default=None, primary_key=True)
    occurred_at: str
    action: str
    corpus: str
    source_path: str
    point_ids_json: str
    reason: str
    actor: str
