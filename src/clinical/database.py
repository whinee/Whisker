"""SQLModel persistence and analytical aggregations for Pebble Clinical.

Tables are defined in ``tables.py`` with Authentik user_id scoping.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import statistics
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType
from typing import Any, Self

from sqlalchemy import Engine, inspect
from sqlmodel import Session, select

from .db import make_engine, migrate
from .models import (
    AdherenceStatistics,
    Appointment,
    ClinicalReviewCardIn,
    Dosage,
    EnergySleepLog,
    Frequency,
    Medication,
    MedicationAdherenceLog,
    MoodLog,
    MoodStatistics,
    ReviewCardEditEntry,
    SideEffectLog,
    SideEffectSummary,
    SourceCitation,
    WhiskerWorkReviewCard,
    assert_anti_guilt,
)
from .tables import (
    ClinicalAppointmentRow,
    EnergySleepLogRow,
    MedicationAdherenceRow,
    MedicationRow,
    MoodLogRow,
    ReviewCardEditLogRow,
    ReviewCardRow,
    SideEffectLogRow,
)


def _format_iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    else:
        dt = dt.astimezone(UTC)
    return dt.isoformat()


def _parse_iso(s: str) -> datetime:
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        else:
            dt = dt.astimezone(UTC)
        return dt
    except ValueError:
        return datetime.now(UTC)


def _resolve_user_id(user_id: str | None) -> str:
    """Normalize user_id for multi-tenant isolation.

    Defaults to 'default' when None to prevent fail-open cross-tenant queries.
    Wildcard '*' can be passed explicitly when an administrative query needs all tenants.
    """
    if user_id is None:
        return "default"
    stripped = user_id.strip()
    return stripped if stripped else "default"


def _range_clauses(
    column: Any, start_date: datetime | None, end_date: datetime | None
) -> list[Any]:
    clauses: list[Any] = []
    if start_date:
        clauses.append(column >= _format_iso(start_date))
    if end_date:
        clauses.append(column <= _format_iso(end_date))
    return clauses


def _get_encryption_key() -> bytes:
    key_env = (
        os.environ.get("WHISKER_CLINICAL_SECRET_KEY")
        or os.environ.get("WHISKER_API_KEY")
        or "whisker-sovereign-local-key"
    )
    return hashlib.sha256(key_env.encode("utf-8")).digest()


def encrypt_note(note: str, key: bytes | None = None) -> str:
    """Encrypt note text with local symmetric key using HMAC-CTR mode (CLIN-013)."""
    if not note:
        return ""
    if note.startswith("enc:v1:"):
        return note
    k = key or _get_encryption_key()
    nonce = os.urandom(12)
    plaintext = note.encode("utf-8")
    block_count = (len(plaintext) + 31) // 32
    keystream_chunks = []
    for i in range(block_count):
        keystream_chunks.append(
            hmac.new(k, nonce + i.to_bytes(4, "big"), hashlib.sha256).digest()
        )
    keystream = b"".join(keystream_chunks)[: len(plaintext)]
    ciphertext = bytes(a ^ b for a, b in zip(plaintext, keystream, strict=True))
    payload = nonce + ciphertext
    return f"enc:v1:{base64.b64encode(payload).decode('ascii')}"


def decrypt_note(token: str, key: bytes | None = None) -> str:
    """Decrypt note text with local symmetric key."""
    if not token or not token.startswith("enc:v1:"):
        return token
    k = key or _get_encryption_key()
    try:
        raw = base64.b64decode(token[7:])
        nonce = raw[:12]
        ciphertext = raw[12:]
        block_count = (len(ciphertext) + 31) // 32
        keystream_chunks = []
        for i in range(block_count):
            keystream_chunks.append(
                hmac.new(k, nonce + i.to_bytes(4, "big"), hashlib.sha256).digest()
            )
        keystream = b"".join(keystream_chunks)[: len(ciphertext)]
        plaintext = bytes(a ^ b for a, b in zip(ciphertext, keystream, strict=True))
        return plaintext.decode("utf-8", errors="replace")
    except Exception:
        return token


class ClinicalDatabase:
    """SQLModel database manager for Pebble Clinical with Authentik user scoping."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        self.engine: Engine = make_engine(db_path)
        self.init_schema()

    def close(self) -> None:
        self.engine.dispose()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.close()

    def init_schema(self) -> None:
        """Upgrade the clinical schema to Alembic head and ensure user_id columns exist."""
        migrate(self.engine)
        inspector = inspect(self.engine)
        with self.engine.begin() as conn:
            for tbl in (
                "medications",
                "mood_logs",
                "medication_adherence",
                "side_effect_logs",
                "energy_sleep_logs",
                "clinical_appointments",
                "review_cards",
                "review_card_edit_logs",
            ):
                existing = {col["name"] for col in inspector.get_columns(tbl)}
                if "user_id" not in existing:
                    conn.exec_driver_sql(
                        f"ALTER TABLE {tbl} ADD COLUMN user_id VARCHAR DEFAULT 'default'"
                    )

    def _session(self) -> Session:
        return Session(self.engine, expire_on_commit=False)

    def get_session(self) -> Session:
        """Public alias for context-managed session access."""
        return self._session()

    # -------------------------------------------------------------------------
    # Medication CRUD
    # -------------------------------------------------------------------------
    def create_medication(self, med: Medication, user_id: str | None = None) -> str:
        uid = _resolve_user_id(user_id or med.user_id)
        with self._session() as session:
            session.add(
                MedicationRow(
                    medication_id=med.medication_id,
                    user_id=uid,
                    name=med.name,
                    dosage_amount=med.dosage.amount,
                    dosage_unit=med.dosage.unit,
                    freq_every=med.frequency.every,
                    freq_unit=med.frequency.unit,
                    freq_times_per=med.frequency.times_per,
                    is_active=int(med.is_active),
                    notes=med.notes,
                    created_at=_format_iso(med.created_at),
                )
            )
            session.commit()
        return med.medication_id

    @staticmethod
    def _medication_from_row(r: MedicationRow) -> Medication:
        return Medication(
            medication_id=r.medication_id,
            user_id=getattr(r, "user_id", "default"),
            name=r.name,
            dosage=Dosage(amount=r.dosage_amount, unit=r.dosage_unit),
            frequency=Frequency(
                every=r.freq_every, unit=r.freq_unit, times_per=r.freq_times_per
            ),
            is_active=bool(r.is_active),
            notes=r.notes,
            created_at=_parse_iso(r.created_at),
        )

    def get_medication(
        self, med_id: str, user_id: str | None = None
    ) -> Medication | None:
        statement = select(MedicationRow).where(MedicationRow.medication_id == med_id)
        uid = _resolve_user_id(user_id)
        if uid != "*":
            statement = statement.where(MedicationRow.user_id == uid)
        with self._session() as session:
            row = session.exec(statement).first()
            return self._medication_from_row(row) if row else None

    def list_medications(
        self, active_only: bool = True, user_id: str | None = None
    ) -> list[Medication]:
        statement = select(MedicationRow)
        if active_only:
            statement = statement.where(MedicationRow.is_active == True)
        uid = _resolve_user_id(user_id)
        if uid != "*":
            statement = statement.where(MedicationRow.user_id == uid)
        statement = statement.order_by(MedicationRow.name)
        with self._session() as session:
            return [self._medication_from_row(r) for r in session.exec(statement).all()]

    # -------------------------------------------------------------------------
    # Mood Logging CRUD
    # -------------------------------------------------------------------------
    def log_mood(self, log: MoodLog, user_id: str | None = None) -> str:
        uid = _resolve_user_id(user_id or log.user_id)
        with self._session() as session:
            session.add(
                MoodLogRow(
                    log_id=log.log_id,
                    user_id=uid,
                    timestamp=_format_iso(log.timestamp),
                    valence=log.valence,
                    arousal=log.arousal,
                    emotion_label=log.emotion_label,
                    note=encrypt_note(log.note),
                    energy=log.energy,
                    sleep_hours=log.sleep_hours,
                    custom_date=log.custom_date,
                )
            )
            session.commit()
        return log.log_id

    def list_mood_logs(
        self,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        user_id: str | None = None,
    ) -> list[MoodLog]:
        statement = select(MoodLogRow)
        for clause in _range_clauses(MoodLogRow.timestamp, start_date, end_date):
            statement = statement.where(clause)
        uid = _resolve_user_id(user_id)
        if uid != "*":
            statement = statement.where(MoodLogRow.user_id == uid)
        statement = statement.order_by(MoodLogRow.timestamp)
        with self._session() as session:
            rows = session.exec(statement).all()
        return [
            MoodLog(
                log_id=r.log_id,
                user_id=getattr(r, "user_id", "default"),
                timestamp=_parse_iso(r.timestamp),
                valence=r.valence,
                arousal=r.arousal,
                emotion_label=r.emotion_label,
                note=decrypt_note(r.note),
                energy=r.energy,
                sleep_hours=r.sleep_hours,
                custom_date=r.custom_date,
            )
            for r in rows
        ]

    # -------------------------------------------------------------------------
    # Medication Adherence Logging CRUD
    # -------------------------------------------------------------------------
    def log_adherence(
        self, log: MedicationAdherenceLog, user_id: str | None = None
    ) -> str:
        uid = _resolve_user_id(user_id or log.user_id)
        with self._session() as session:
            session.add(
                MedicationAdherenceRow(
                    log_id=log.log_id,
                    user_id=uid,
                    medication_id=log.medication_id,
                    medication_name=log.medication_name,
                    taken=int(log.taken),
                    side_effects_note=log.side_effects_note,
                    timestamp=_format_iso(log.timestamp),
                    custom_date=log.custom_date,
                )
            )
            session.commit()
        return log.log_id

    def list_adherence_logs(
        self,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        medication_id: str | None = None,
        user_id: str | None = None,
    ) -> list[MedicationAdherenceLog]:
        statement = select(MedicationAdherenceRow)
        for clause in _range_clauses(
            MedicationAdherenceRow.timestamp, start_date, end_date
        ):
            statement = statement.where(clause)
        if medication_id:
            statement = statement.where(
                MedicationAdherenceRow.medication_id == medication_id
            )
        uid = _resolve_user_id(user_id)
        if uid != "*":
            statement = statement.where(MedicationAdherenceRow.user_id == uid)
        statement = statement.order_by(MedicationAdherenceRow.timestamp)
        with self._session() as session:
            rows = session.exec(statement).all()
        return [
            MedicationAdherenceLog(
                log_id=r.log_id,
                user_id=getattr(r, "user_id", "default"),
                medication_id=r.medication_id,
                medication_name=r.medication_name,
                taken=bool(r.taken),
                side_effects_note=r.side_effects_note,
                timestamp=_parse_iso(r.timestamp),
                custom_date=r.custom_date,
            )
            for r in rows
        ]

    # -------------------------------------------------------------------------
    # Side Effects Logging CRUD
    # -------------------------------------------------------------------------
    def log_side_effect(self, log: SideEffectLog, user_id: str | None = None) -> str:
        uid = _resolve_user_id(user_id or log.user_id)
        with self._session() as session:
            session.add(
                SideEffectLogRow(
                    log_id=log.log_id,
                    user_id=uid,
                    timestamp=_format_iso(log.timestamp),
                    medications_json=json.dumps(log.medications),
                    side_effects_text=log.side_effects_text,
                    severity=log.severity,
                    custom_date=log.custom_date,
                )
            )
            session.commit()
        return log.log_id

    def list_side_effects(
        self,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        medication: str | None = None,
        user_id: str | None = None,
    ) -> list[SideEffectLog]:
        statement = select(SideEffectLogRow)
        for clause in _range_clauses(SideEffectLogRow.timestamp, start_date, end_date):
            statement = statement.where(clause)
        uid = _resolve_user_id(user_id)
        if uid != "*":
            statement = statement.where(SideEffectLogRow.user_id == uid)
        statement = statement.order_by(SideEffectLogRow.timestamp)
        with self._session() as session:
            rows = session.exec(statement).all()
        results: list[SideEffectLog] = []
        for r in rows:
            meds: list[str] = json.loads(r.medications_json)
            if medication and medication not in meds:
                continue
            results.append(
                SideEffectLog(
                    log_id=r.log_id,
                    user_id=getattr(r, "user_id", "default"),
                    timestamp=_parse_iso(r.timestamp),
                    medications=meds,
                    side_effects_text=r.side_effects_text,
                    severity=r.severity,
                    custom_date=r.custom_date,
                )
            )
        return results

    # -------------------------------------------------------------------------
    # Energy and Sleep Logging CRUD
    # -------------------------------------------------------------------------
    def log_energy_sleep(self, log: EnergySleepLog, user_id: str | None = None) -> str:
        uid = _resolve_user_id(user_id or log.user_id)
        with self._session() as session:
            session.add(
                EnergySleepLogRow(
                    log_id=log.log_id,
                    user_id=uid,
                    timestamp=_format_iso(log.timestamp),
                    energy_level=log.energy_level,
                    sleep_hours=log.sleep_hours,
                    notes=log.notes,
                    custom_date=log.custom_date,
                )
            )
            session.commit()
        return log.log_id

    def list_energy_sleep_logs(
        self,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        user_id: str | None = None,
    ) -> list[EnergySleepLog]:
        statement = select(EnergySleepLogRow)
        for clause in _range_clauses(EnergySleepLogRow.timestamp, start_date, end_date):
            statement = statement.where(clause)
        uid = _resolve_user_id(user_id)
        if uid != "*":
            statement = statement.where(EnergySleepLogRow.user_id == uid)
        statement = statement.order_by(EnergySleepLogRow.timestamp)
        with self._session() as session:
            rows = session.exec(statement).all()
        return [
            EnergySleepLog(
                log_id=r.log_id,
                user_id=getattr(r, "user_id", "default"),
                timestamp=_parse_iso(r.timestamp),
                energy_level=r.energy_level,
                sleep_hours=r.sleep_hours,
                notes=r.notes,
                custom_date=r.custom_date,
            )
            for r in rows
        ]

    # -------------------------------------------------------------------------
    # Appointments CRUD
    # -------------------------------------------------------------------------
    def create_appointment(
        self,
        appt_or_id: Appointment | str,
        user_id: str | None = None,
        **kwargs: Any,
    ) -> str:
        if isinstance(appt_or_id, str):
            uid_resolved = _resolve_user_id(user_id or kwargs.get("user_id", "default"))
            min_days = kwargs.get(
                "reminder_min_days", kwargs.get("reminder_window_min_days", 3)
            )
            max_days = kwargs.get(
                "reminder_max_days", kwargs.get("reminder_window_max_days", 5)
            )
            appt = Appointment(
                appointment_id=appt_or_id,
                user_id=uid_resolved,
                visit_date=kwargs.get("visit_date") or datetime.now(UTC),
                clinician_name=kwargs.get("clinician_name", "Dr. Smith"),
                clinician_title=kwargs.get("clinician_title", "Psychiatrist"),
                clinic_location=kwargs.get("clinic_location", ""),
                reminder_window_min_days=int(min_days),
                reminder_window_max_days=int(max_days),
                notes=kwargs.get("notes", ""),
                created_at=kwargs.get("created_at") or datetime.now(UTC),
            )
        else:
            appt = appt_or_id

        uid = _resolve_user_id(user_id or appt.user_id)
        with self._session() as session:
            session.add(
                ClinicalAppointmentRow(
                    appointment_id=appt.appointment_id,
                    user_id=uid,
                    visit_date=_format_iso(appt.visit_date),
                    clinician_name=appt.clinician_name,
                    clinician_title=appt.clinician_title,
                    clinic_location=appt.clinic_location,
                    reminder_min_days=appt.reminder_window_min_days,
                    reminder_max_days=appt.reminder_window_max_days,
                    notes=encrypt_note(appt.notes),
                    created_at=_format_iso(appt.created_at),
                )
            )
            session.commit()
        return appt.appointment_id

    @staticmethod
    def _appointment_from_row(r: ClinicalAppointmentRow) -> Appointment:
        return Appointment(
            appointment_id=r.appointment_id,
            user_id=getattr(r, "user_id", "default"),
            visit_date=_parse_iso(r.visit_date),
            clinician_name=r.clinician_name,
            clinician_title=r.clinician_title,
            clinic_location=r.clinic_location,
            reminder_window_min_days=r.reminder_min_days,
            reminder_window_max_days=r.reminder_max_days,
            notes=decrypt_note(r.notes),
            created_at=_parse_iso(r.created_at),
        )

    def get_appointment(
        self, appt_id: str, user_id: str | None = None
    ) -> Appointment | None:
        statement = select(ClinicalAppointmentRow).where(
            ClinicalAppointmentRow.appointment_id == appt_id
        )
        uid = _resolve_user_id(user_id)
        if uid != "*":
            statement = statement.where(ClinicalAppointmentRow.user_id == uid)
        with self._session() as session:
            row = session.exec(statement).first()
            return self._appointment_from_row(row) if row else None

    def list_appointments(
        self,
        user_id: str | None = None,
        upcoming_only: bool = False,
        as_of: datetime | None = None,
    ) -> list[Appointment]:
        statement = select(ClinicalAppointmentRow)
        uid = _resolve_user_id(user_id)
        if uid != "*":
            statement = statement.where(ClinicalAppointmentRow.user_id == uid)
        if upcoming_only:
            cutoff = _format_iso(as_of or datetime.now(UTC))
            statement = statement.where(ClinicalAppointmentRow.visit_date >= cutoff)
        statement = statement.order_by(ClinicalAppointmentRow.visit_date)
        with self._session() as session:
            return [
                self._appointment_from_row(r) for r in session.exec(statement).all()
            ]

    def update_appointment(
        self,
        appt_id: str,
        updates: dict[str, Any],
        user_id: str | None = None,
    ) -> Appointment | None:
        statement = select(ClinicalAppointmentRow).where(
            ClinicalAppointmentRow.appointment_id == appt_id
        )
        uid = _resolve_user_id(user_id)
        if uid != "*":
            statement = statement.where(ClinicalAppointmentRow.user_id == uid)
        with self._session() as session:
            row = session.exec(statement).first()
            if not row:
                return None

            # VULN-CLIN-002, VULN-CLIN-003: Prevent ownership hijacking and primary key mutation
            for immutable in ("user_id", "appointment_id", "created_at"):
                if immutable in updates and updates[immutable] != getattr(
                    row, immutable, None
                ):
                    raise ValueError(
                        f"Cannot mutate immutable appointment field '{immutable}'"
                    )

            # VULN-CLIN-004: Map reminder window fields to row columns
            mapped_updates = dict(updates)
            if "reminder_window_min_days" in mapped_updates:
                mapped_updates["reminder_min_days"] = mapped_updates.pop(
                    "reminder_window_min_days"
                )
            if "reminder_window_max_days" in mapped_updates:
                mapped_updates["reminder_max_days"] = mapped_updates.pop(
                    "reminder_window_max_days"
                )

            # VULN-CLIN-008: Validate anti-guilt invariants BEFORE database commit
            if "notes" in mapped_updates and mapped_updates["notes"] is not None:
                assert_anti_guilt(str(mapped_updates["notes"]))

            for field, val in mapped_updates.items():
                if val is not None and hasattr(row, field):
                    if field in ("visit_date", "created_at") and isinstance(
                        val, datetime
                    ):
                        setattr(row, field, _format_iso(val))
                    elif field == "notes":
                        setattr(row, field, encrypt_note(str(val)))
                    else:
                        setattr(row, field, val)
            session.add(row)
            session.commit()
            session.refresh(row)
            return self._appointment_from_row(row)

    def delete_appointment(self, appt_id: str, user_id: str | None = None) -> bool:
        statement = select(ClinicalAppointmentRow).where(
            ClinicalAppointmentRow.appointment_id == appt_id
        )
        uid = _resolve_user_id(user_id)
        if uid != "*":
            statement = statement.where(ClinicalAppointmentRow.user_id == uid)
        with self._session() as session:
            row = session.exec(statement).first()
            if not row:
                return False
            session.delete(row)
            session.commit()
            return True

    # -------------------------------------------------------------------------
    # Review Cards Persistence and Edit Log (R1)
    # -------------------------------------------------------------------------
    def save_review_card(
        self,
        card: WhiskerWorkReviewCard | ClinicalReviewCardIn | Any,
        user_id: str | None = None,
    ) -> Any:
        uid = _resolve_user_id(user_id or getattr(card, "user_id", "default"))
        if hasattr(card, "user_id"):
            card.user_id = uid
        with self._session() as session:
            # VULN-CLIN-001: Enforce appointment ownership matching requesting user
            if getattr(card, "appointment_id", None):
                appt_stmt = select(ClinicalAppointmentRow).where(
                    ClinicalAppointmentRow.appointment_id == card.appointment_id
                )
                appt = session.exec(appt_stmt).first()
                if (
                    appt is not None
                    and getattr(appt, "user_id", None) != uid
                    and uid != "*"
                ):
                    raise PermissionError(
                        f"Cross-tenant access denied: appointment {card.appointment_id!r} is owned by user {appt.user_id!r}, not {uid!r}"
                    )

            existing = session.exec(
                select(ReviewCardRow).where(ReviewCardRow.card_id == card.card_id)
            ).first()
            if existing is not None and getattr(existing, "user_id", "default") != uid:
                raise PermissionError(
                    f"Cross-tenant access denied: review card {card.card_id!r} owned by another user"
                )
            created_at_val = getattr(card, "created_at", None) or datetime.now(UTC)
            updated_at_val = getattr(card, "updated_at", None) or datetime.now(UTC)
            card_json = (
                card.model_dump_json()
                if hasattr(card, "model_dump_json")
                else json.dumps(getattr(card, "__dict__", {}))
            )
            title_val = getattr(card, "title", "Review Card")
            status_val = getattr(card, "status", "pending")
            ann_val = getattr(card, "general_annotations", [])

            if existing is not None:
                existing.title = title_val
                existing.status = status_val
                existing.updated_at = _format_iso(updated_at_val)
                existing.general_annotations = ann_val
                existing.card_data_json = card_json
                session.add(existing)
            else:
                row = ReviewCardRow(
                    card_id=card.card_id,
                    user_id=uid,
                    appointment_id=card.appointment_id,
                    title=title_val,
                    status=status_val,
                    created_at=_format_iso(created_at_val),
                    updated_at=_format_iso(updated_at_val),
                    general_annotations=ann_val,
                    card_data_json=card_json,
                )
                session.add(row)
            session.commit()
        return card

    def get_review_card(
        self, card_id: str, user_id: str | None = None
    ) -> WhiskerWorkReviewCard | None:
        statement = select(ReviewCardRow).where(ReviewCardRow.card_id == card_id)
        uid = _resolve_user_id(user_id)
        if uid != "*":
            statement = statement.where(ReviewCardRow.user_id == uid)
        with self._session() as session:
            row = session.exec(statement).first()
            return (
                WhiskerWorkReviewCard.model_validate_json(row.card_data_json)
                if row
                else None
            )

    def get_review_card_for_appointment(
        self, appointment_id: str, user_id: str | None = None
    ) -> WhiskerWorkReviewCard | None:
        statement = select(ReviewCardRow).where(
            ReviewCardRow.appointment_id == appointment_id
        )
        uid = _resolve_user_id(user_id)
        if uid != "*":
            statement = statement.where(ReviewCardRow.user_id == uid)
        statement = statement.order_by(ReviewCardRow.updated_at.desc()).limit(1)  # type: ignore[attr-defined]
        with self._session() as session:
            row = session.exec(statement).first()
            return (
                WhiskerWorkReviewCard.model_validate_json(row.card_data_json)
                if row
                else None
            )

    def log_review_card_edit(
        self, entry: ReviewCardEditEntry, user_id: str | None = None
    ) -> str:
        """Append one edit to the edit log. Rows are never updated or deleted."""
        uid = _resolve_user_id(user_id or entry.user_id)
        card = self.get_review_card(entry.card_id, user_id=uid)
        if card is None:
            raise PermissionError(
                f"Cross-tenant access denied: review card {entry.card_id!r} not found for user {uid!r}"
            )
        entry.user_id = uid
        with self._session() as session:
            session.add(
                ReviewCardEditLogRow(
                    edit_id=entry.edit_id,
                    user_id=uid,
                    card_id=entry.card_id,
                    field_id=entry.field_id,
                    previous_value_json=json.dumps(entry.previous_value, default=str),
                    new_value_json=json.dumps(entry.new_value, default=str),
                    annotation=entry.annotation,
                    timestamp=_format_iso(entry.timestamp),
                )
            )
            session.commit()
        return entry.edit_id

    def list_review_card_edits(
        self, card_id: str, user_id: str | None = None
    ) -> list[ReviewCardEditEntry]:
        statement = select(ReviewCardEditLogRow).where(
            ReviewCardEditLogRow.card_id == card_id
        )
        uid = _resolve_user_id(user_id)
        if uid != "*":
            statement = statement.where(ReviewCardEditLogRow.user_id == uid)
        statement = statement.order_by(ReviewCardEditLogRow.timestamp)
        with self._session() as session:
            rows = session.exec(statement).all()
        return [
            ReviewCardEditEntry(
                edit_id=r.edit_id,
                user_id=getattr(r, "user_id", "default"),
                card_id=r.card_id,
                field_id=r.field_id,
                previous_value=json.loads(r.previous_value_json),
                new_value=json.loads(r.new_value_json),
                annotation=r.annotation,
                timestamp=_parse_iso(r.timestamp),
            )
            for r in rows
        ]

    # -------------------------------------------------------------------------
    # Analytical Aggregations & Source Citations
    # -------------------------------------------------------------------------
    def compute_mood_statistics(
        self,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        user_id: str | None = None,
    ) -> MoodStatistics:
        logs = self.list_mood_logs(
            start_date=start_date, end_date=end_date, user_id=user_id
        )
        start_str = (
            start_date.strftime("%Y-%m-%d")
            if start_date
            else (logs[0].timestamp.strftime("%Y-%m-%d") if logs else "N/A")
        )
        end_str = (
            end_date.strftime("%Y-%m-%d")
            if end_date
            else (logs[-1].timestamp.strftime("%Y-%m-%d") if logs else "N/A")
        )

        citation = SourceCitation(
            section_name="Mood Valence and Arousal 2D Analysis",
            table_source="mood_logs",
            date_range_start=start_str,
            date_range_end=end_str,
            record_count=len(logs),
            query_description=f"SELECT timestamp, valence, arousal, emotion_label FROM mood_logs WHERE timestamp BETWEEN '{start_str}' AND '{end_str}'",
        )

        if not logs:
            return MoodStatistics(
                record_count=0,
                regression_trend="insufficient_data",
                source_citation=citation,
                accessible_summary="No mood log entries recorded in this time interval.",
            )

        valences = [log.valence for log in logs]
        arousals = [log.arousal for log in logs]
        timestamps = [log.timestamp.timestamp() for log in logs]

        mean_v = statistics.mean(valences)
        min_v = min(valences)
        max_v = max(valences)
        stdev_v = statistics.stdev(valences) if len(valences) > 1 else 0.0

        mean_a = statistics.mean(arousals)
        min_a = min(arousals)
        max_a = max(arousals)
        stdev_a = statistics.stdev(arousals) if len(arousals) > 1 else 0.0

        regression_slope = 0.0
        regression_intercept = 0.0
        regression_trend = "insufficient_data"
        r_squared = 0.0
        corr_va = None
        corr_vt = None
        corr_at = None

        if len(logs) >= 2:
            try:
                lr = statistics.linear_regression(timestamps, valences)
                regression_slope = lr.slope
                regression_intercept = lr.intercept
                if abs(regression_slope) < 1e-9:
                    regression_trend = "stable"
                elif regression_slope > 0:
                    regression_trend = "increasing"
                else:
                    regression_trend = "decreasing"
            except statistics.StatisticsError:
                regression_trend = "stable"

            if stdev_v > 0 and stdev_a > 0:
                try:
                    corr_va = statistics.correlation(valences, arousals)
                except statistics.StatisticsError:
                    corr_va = None

            if stdev_v > 0 and len(set(timestamps)) > 1:
                try:
                    corr_vt = statistics.correlation(timestamps, valences)
                    r_squared = (corr_vt**2) if corr_vt is not None else 0.0
                except statistics.StatisticsError:
                    corr_vt = None

            if stdev_a > 0 and len(set(timestamps)) > 1:
                try:
                    corr_at = statistics.correlation(timestamps, arousals)
                except statistics.StatisticsError:
                    corr_at = None

        valence_desc = (
            "Pleasant"
            if mean_v > 0.1
            else ("Unpleasant" if mean_v < -0.1 else "Neutral")
        )
        arousal_desc = (
            "Activated"
            if mean_a > 0.1
            else ("Deactivated/Calm" if mean_a < -0.1 else "Moderate")
        )
        accessible_summary = (
            f"Observed {len(logs)} mood records. Mean Valence: {mean_v:.2f} ({valence_desc}), "
            f"Mean Arousal: {mean_a:.2f} ({arousal_desc}). Longitudinal valence trend: {regression_trend}."
        )

        return MoodStatistics(
            record_count=len(logs),
            mean_valence=round(mean_v, 3),
            stdev_valence=round(stdev_v, 3),
            min_valence=round(min_v, 3),
            max_valence=round(max_v, 3),
            mean_arousal=round(mean_a, 3),
            stdev_arousal=round(stdev_a, 3),
            min_arousal=round(min_a, 3),
            max_arousal=round(max_a, 3),
            regression_slope=regression_slope,
            regression_intercept=regression_intercept,
            regression_trend=regression_trend,
            r_squared=round(r_squared, 4),
            correlation_valence_arousal=(
                round(corr_va, 3) if corr_va is not None else None
            ),
            correlation_valence_time=round(corr_vt, 3) if corr_vt is not None else None,
            correlation_arousal_time=round(corr_at, 3) if corr_at is not None else None,
            source_citation=citation,
            accessible_summary=accessible_summary,
        )

    def compute_adherence_statistics(
        self,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        user_id: str | None = None,
    ) -> AdherenceStatistics:
        logs = self.list_adherence_logs(
            start_date=start_date, end_date=end_date, user_id=user_id
        )
        start_str = (
            start_date.strftime("%Y-%m-%d")
            if start_date
            else (logs[0].timestamp.strftime("%Y-%m-%d") if logs else "N/A")
        )
        end_str = (
            end_date.strftime("%Y-%m-%d")
            if end_date
            else (logs[-1].timestamp.strftime("%Y-%m-%d") if logs else "N/A")
        )

        citation = SourceCitation(
            section_name="Medication Intake & Adherence Record",
            table_source="medication_adherence",
            date_range_start=start_str,
            date_range_end=end_str,
            record_count=len(logs),
            query_description=f"SELECT medication_name, taken, side_effects_note, timestamp FROM medication_adherence WHERE timestamp BETWEEN '{start_str}' AND '{end_str}'",
        )

        if not logs:
            return AdherenceStatistics(source_citation=citation)

        total = len(logs)
        taken = sum(1 for log in logs if log.taken)
        not_taken = total - taken
        rate = round(taken / total, 3) if total > 0 else None
        side_effects_count = sum(1 for log in logs if log.side_effects_note.strip())

        per_med: dict[str, dict[str, Any]] = {}
        for log in logs:
            med_entry = per_med.setdefault(
                log.medication_name, {"total": 0, "taken": 0, "not_taken": 0}
            )
            med_entry["total"] += 1
            if log.taken:
                med_entry["taken"] += 1
            else:
                med_entry["not_taken"] += 1

        return AdherenceStatistics(
            total_logged=total,
            taken_count=taken,
            not_taken_count=not_taken,
            adherence_rate=rate,
            per_medication=per_med,
            entries_with_side_effects=side_effects_count,
            source_citation=citation,
        )

    def compute_side_effects_summary(
        self,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        user_id: str | None = None,
    ) -> SideEffectSummary:
        logs = self.list_side_effects(
            start_date=start_date, end_date=end_date, user_id=user_id
        )
        start_str = (
            start_date.strftime("%Y-%m-%d")
            if start_date
            else (logs[0].timestamp.strftime("%Y-%m-%d") if logs else "N/A")
        )
        end_str = (
            end_date.strftime("%Y-%m-%d")
            if end_date
            else (logs[-1].timestamp.strftime("%Y-%m-%d") if logs else "N/A")
        )

        citation = SourceCitation(
            section_name="Side Effects and Somatic Journal",
            table_source="side_effect_logs",
            date_range_start=start_str,
            date_range_end=end_str,
            record_count=len(logs),
            query_description=f"SELECT timestamp, medications_json, side_effects_text, severity FROM side_effect_logs WHERE timestamp BETWEEN '{start_str}' AND '{end_str}'",
        )

        by_med: dict[str, list[str]] = {}
        all_notes: list[str] = []
        for log in logs:
            note = log.side_effects_text.strip()
            if note:
                all_notes.append(note)
            for med in log.medications:
                by_med.setdefault(med, []).append(note)

        freq: dict[str, int] = {}
        for note in all_notes:
            freq[note] = freq.get(note, 0) + 1
        common = sorted(freq.items(), key=lambda x: x[1], reverse=True)

        return SideEffectSummary(
            total_entries=len(logs),
            entries_by_medication=by_med,
            common_notes=common[:10],
            source_citation=citation,
        )
