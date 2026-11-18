"""SQLModel tables for core, music, and clinical persistence.

Every table here registers on the shared ``SQLModel.metadata``. Schema changes go
through the Alembic tree in ``alembic/``. Never create these tables with ad-hoc DDL.

Column names and types mirror the tables that the modules previously created with
raw DDL, so existing raw SQL keeps working.
Timestamps stay ISO-8601 TEXT, as before.
"""

from __future__ import annotations

from typing import Any, ClassVar

from sqlalchemy import Column, String
from sqlmodel import Field, SQLModel

# --- core ---


class ChatSessionRow(SQLModel, table=True):
    __tablename__ = "chat_sessions"

    session_id: str = Field(primary_key=True)
    title: str
    created_at: str
    updated_at: str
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


# --- clinical ---


class MedicationRow(SQLModel, table=True):
    __tablename__ = "medications"
    __table_args__: ClassVar[dict[str, Any]] = {"extend_existing": True}

    medication_id: str = Field(primary_key=True)
    name: str
    dosage_amount: float
    dosage_unit: str
    freq_every: int
    freq_unit: str
    freq_times_per: int
    is_active: int = Field(default=1, sa_column_kwargs={"server_default": "1"})
    notes: str = Field(default="", sa_column_kwargs={"server_default": ""})
    created_at: str


class MoodLogRow(SQLModel, table=True):
    __tablename__ = "mood_logs"
    __table_args__: ClassVar[dict[str, Any]] = {"extend_existing": True}

    log_id: str = Field(primary_key=True)
    timestamp: str = Field(index=True)
    valence: float
    arousal: float
    emotion_label: str | None = None
    note: str = Field(default="", sa_column_kwargs={"server_default": ""})
    energy: float | None = None
    sleep_hours: float | None = None
    custom_date: str | None = None


class MedicationAdherenceRow(SQLModel, table=True):
    __tablename__ = "medication_adherence"
    __table_args__: ClassVar[dict[str, Any]] = {"extend_existing": True}

    log_id: str = Field(primary_key=True)
    medication_id: str | None = Field(
        default=None, foreign_key="medications.medication_id", ondelete="SET NULL"
    )
    medication_name: str
    taken: int
    side_effects_note: str = Field(default="", sa_column_kwargs={"server_default": ""})
    timestamp: str = Field(index=True)
    custom_date: str | None = None


class SideEffectLogRow(SQLModel, table=True):
    __tablename__ = "side_effect_logs"
    __table_args__: ClassVar[dict[str, Any]] = {"extend_existing": True}

    log_id: str = Field(primary_key=True)
    timestamp: str = Field(index=True)
    medications_json: str
    side_effects_text: str
    severity: str | None = None
    custom_date: str | None = None


class EnergySleepLogRow(SQLModel, table=True):
    __tablename__ = "energy_sleep_logs"
    __table_args__: ClassVar[dict[str, Any]] = {"extend_existing": True}

    log_id: str = Field(primary_key=True)
    timestamp: str = Field(index=True)
    energy_level: float = Field(default=0.5, sa_column_kwargs={"server_default": "0.5"})
    sleep_hours: float = Field(default=8.0, sa_column_kwargs={"server_default": "8.0"})
    notes: str = Field(default="", sa_column_kwargs={"server_default": ""})
    custom_date: str | None = None


class ClinicalAppointmentRow(SQLModel, table=True):
    __tablename__ = "clinical_appointments"
    __table_args__: ClassVar[dict[str, Any]] = {"extend_existing": True}

    appointment_id: str = Field(primary_key=True)
    visit_date: str = Field(index=True)
    clinician_name: str
    clinician_title: str = Field(
        default="Psychiatrist", sa_column_kwargs={"server_default": "Psychiatrist"}
    )
    clinic_location: str = Field(default="", sa_column_kwargs={"server_default": ""})
    reminder_min_days: int = Field(default=3, sa_column_kwargs={"server_default": "3"})
    reminder_max_days: int = Field(default=5, sa_column_kwargs={"server_default": "5"})
    notes: str = Field(default="", sa_column_kwargs={"server_default": ""})
    created_at: str


class ReviewCardRow(SQLModel, table=True):
    __tablename__ = "review_cards"
    __table_args__: ClassVar[dict[str, Any]] = {"extend_existing": True}

    card_id: str = Field(primary_key=True)
    appointment_id: str = Field(
        foreign_key="clinical_appointments.appointment_id",
        ondelete="CASCADE",
        index=True,
    )
    title: str
    status: str
    created_at: str
    updated_at: str
    general_annotations: str = Field(
        default="", sa_column_kwargs={"server_default": ""}
    )
    card_data_json: str


class ReviewCardEditLogRow(SQLModel, table=True):
    """Append-only R1 edit log. The app never updates or deletes these rows."""

    __tablename__ = "review_card_edit_logs"
    __table_args__: ClassVar[dict[str, Any]] = {"extend_existing": True}

    edit_id: str = Field(primary_key=True)
    card_id: str = Field(
        foreign_key="review_cards.card_id", ondelete="CASCADE", index=True
    )
    field_id: str = Field(index=True)
    previous_value_json: str
    new_value_json: str
    annotation: str = Field(default="", sa_column_kwargs={"server_default": ""})
    timestamp: str = Field(index=True)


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

