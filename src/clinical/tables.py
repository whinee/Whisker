"""SQLModel row definitions for Pebble Clinical with Authentik user_id binding.

Created in this separate module per project file ownership rules.
"""

from __future__ import annotations

from sqlmodel import Field, SQLModel


class MedicationRow(SQLModel, table=True):
    __tablename__ = "medications"
    __table_args__ = {"extend_existing": True}

    medication_id: str = Field(primary_key=True)
    user_id: str = Field(default="default", index=True)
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
    __table_args__ = {"extend_existing": True}

    log_id: str = Field(primary_key=True)
    user_id: str = Field(default="default", index=True)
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
    __table_args__ = {"extend_existing": True}

    log_id: str = Field(primary_key=True)
    user_id: str = Field(default="default", index=True)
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
    __table_args__ = {"extend_existing": True}

    log_id: str = Field(primary_key=True)
    user_id: str = Field(default="default", index=True)
    timestamp: str = Field(index=True)
    medications_json: str
    side_effects_text: str
    severity: str | None = None
    custom_date: str | None = None


class EnergySleepLogRow(SQLModel, table=True):
    __tablename__ = "energy_sleep_logs"
    __table_args__ = {"extend_existing": True}

    log_id: str = Field(primary_key=True)
    user_id: str = Field(default="default", index=True)
    timestamp: str = Field(index=True)
    energy_level: float = Field(default=0.5, sa_column_kwargs={"server_default": "0.5"})
    sleep_hours: float = Field(default=8.0, sa_column_kwargs={"server_default": "8.0"})
    notes: str = Field(default="", sa_column_kwargs={"server_default": ""})
    custom_date: str | None = None


class ClinicalAppointmentRow(SQLModel, table=True):
    __tablename__ = "clinical_appointments"
    __table_args__ = {"extend_existing": True}

    appointment_id: str = Field(primary_key=True)
    user_id: str = Field(default="default", index=True)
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
    __table_args__ = {"extend_existing": True}

    card_id: str = Field(primary_key=True)
    user_id: str = Field(default="default", index=True)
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
    __tablename__ = "review_card_edit_logs"
    __table_args__ = {"extend_existing": True}

    edit_id: str = Field(primary_key=True)
    user_id: str = Field(default="default", index=True)
    card_id: str = Field(
        foreign_key="review_cards.card_id", ondelete="CASCADE", index=True
    )
    field_id: str = Field(index=True)
    previous_value_json: str
    new_value_json: str
    annotation: str = Field(default="", sa_column_kwargs={"server_default": ""})
    timestamp: str = Field(index=True)
