"""SQLite persistence engine and analytical aggregations for Pebble Clinical."""

from __future__ import annotations

import json
import sqlite3
import statistics
import threading
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType
from typing import Any, Self

from .models import (
    AdherenceStatistics,
    Appointment,
    Dosage,
    EnergySleepLog,
    Frequency,
    Medication,
    MedicationAdherenceLog,
    MoodLog,
    MoodStatistics,
    SideEffectLog,
    SideEffectSummary,
    SourceCitation,
    WhiskerWorkReviewCard,
)

CLINICAL_SCHEMA_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS medications (
        medication_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        dosage_amount REAL NOT NULL,
        dosage_unit TEXT NOT NULL,
        freq_every INTEGER NOT NULL,
        freq_unit TEXT NOT NULL,
        freq_times_per INTEGER NOT NULL,
        is_active INTEGER NOT NULL DEFAULT 1,
        notes TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS mood_logs (
        log_id TEXT PRIMARY KEY,
        timestamp TEXT NOT NULL,
        valence REAL NOT NULL,
        arousal REAL NOT NULL,
        emotion_label TEXT,
        note TEXT NOT NULL DEFAULT '',
        energy REAL,
        sleep_hours REAL,
        custom_date TEXT
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_mood_logs_timestamp ON mood_logs(timestamp);",
    """
    CREATE TABLE IF NOT EXISTS medication_adherence (
        log_id TEXT PRIMARY KEY,
        medication_id TEXT,
        medication_name TEXT NOT NULL,
        taken INTEGER NOT NULL,
        side_effects_note TEXT NOT NULL DEFAULT '',
        timestamp TEXT NOT NULL,
        custom_date TEXT,
        FOREIGN KEY (medication_id) REFERENCES medications(medication_id) ON DELETE SET NULL
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_med_adherence_timestamp ON medication_adherence(timestamp);",
    """
    CREATE TABLE IF NOT EXISTS side_effect_logs (
        log_id TEXT PRIMARY KEY,
        timestamp TEXT NOT NULL,
        medications_json TEXT NOT NULL,
        side_effects_text TEXT NOT NULL,
        severity TEXT,
        custom_date TEXT
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_side_effects_timestamp ON side_effect_logs(timestamp);",
    """
    CREATE TABLE IF NOT EXISTS energy_sleep_logs (
        log_id TEXT PRIMARY KEY,
        timestamp TEXT NOT NULL,
        energy_level REAL NOT NULL DEFAULT 0.5,
        sleep_hours REAL NOT NULL DEFAULT 8.0,
        notes TEXT NOT NULL DEFAULT '',
        custom_date TEXT
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_energy_sleep_timestamp ON energy_sleep_logs(timestamp);",
    """
    CREATE TABLE IF NOT EXISTS clinical_appointments (
        appointment_id TEXT PRIMARY KEY,
        visit_date TEXT NOT NULL,
        clinician_name TEXT NOT NULL,
        clinician_title TEXT NOT NULL DEFAULT 'Psychiatrist',
        clinic_location TEXT NOT NULL DEFAULT '',
        reminder_min_days INTEGER NOT NULL DEFAULT 3,
        reminder_max_days INTEGER NOT NULL DEFAULT 5,
        notes TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_appointments_visit_date ON clinical_appointments(visit_date);",
    """
    CREATE TABLE IF NOT EXISTS review_cards (
        card_id TEXT PRIMARY KEY,
        appointment_id TEXT NOT NULL,
        title TEXT NOT NULL,
        status TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        general_annotations TEXT NOT NULL DEFAULT '',
        card_data_json TEXT NOT NULL,
        FOREIGN KEY (appointment_id) REFERENCES clinical_appointments(appointment_id) ON DELETE CASCADE
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_review_cards_appt ON review_cards(appointment_id);",
)


def _format_iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.isoformat()


def _parse_iso(s: str) -> datetime:
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt
    except ValueError:
        return datetime.now(UTC)


class ClinicalDatabase:
    """Thread-safe SQLite database manager for pebble_clinical."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        self._local = threading.local()
        self._lock = threading.Lock()
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    def _get_connection(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            if self.db_path != ":memory:":
                conn.execute("PRAGMA journal_mode = WAL;")
            self._local.conn = conn
        return conn

    def close(self) -> None:
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            conn.close()
            self._local.conn = None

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
        """Apply all schema statements."""
        with self._lock:
            conn = self._get_connection()
            with conn:
                for stmt in CLINICAL_SCHEMA_STATEMENTS:
                    conn.execute(stmt)

    # -------------------------------------------------------------------------
    # Medication CRUD
    # -------------------------------------------------------------------------
    def create_medication(self, med: Medication) -> str:
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO medications (
                    medication_id, name, dosage_amount, dosage_unit,
                    freq_every, freq_unit, freq_times_per, is_active, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    med.medication_id,
                    med.name,
                    med.dosage.amount,
                    med.dosage.unit,
                    med.frequency.every,
                    med.frequency.unit,
                    med.frequency.times_per,
                    1 if med.is_active else 0,
                    med.notes,
                    _format_iso(med.created_at),
                ),
            )
        return med.medication_id

    def get_medication(self, med_id: str) -> Medication | None:
        conn = self._get_connection()
        row = conn.execute("SELECT * FROM medications WHERE medication_id = ?;", (med_id,)).fetchone()
        if not row:
            return None
        return Medication(
            medication_id=row["medication_id"],
            name=row["name"],
            dosage=Dosage(amount=row["dosage_amount"], unit=row["dosage_unit"]),
            frequency=Frequency(every=row["freq_every"], unit=row["freq_unit"], times_per=row["freq_times_per"]),
            is_active=bool(row["is_active"]),
            notes=row["notes"],
            created_at=_parse_iso(row["created_at"]),
        )

    def list_medications(self, active_only: bool = True) -> list[Medication]:
        conn = self._get_connection()
        query = "SELECT * FROM medications" + (" WHERE is_active = 1" if active_only else "") + " ORDER BY name ASC;"
        rows = conn.execute(query).fetchall()
        return [
            Medication(
                medication_id=r["medication_id"],
                name=r["name"],
                dosage=Dosage(amount=r["dosage_amount"], unit=r["dosage_unit"]),
                frequency=Frequency(every=r["freq_every"], unit=r["freq_unit"], times_per=r["freq_times_per"]),
                is_active=bool(r["is_active"]),
                notes=r["notes"],
                created_at=_parse_iso(r["created_at"]),
            )
            for r in rows
        ]

    # -------------------------------------------------------------------------
    # Mood Logging CRUD
    # -------------------------------------------------------------------------
    def log_mood(self, log: MoodLog) -> str:
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO mood_logs (
                    log_id, timestamp, valence, arousal, emotion_label, note, energy, sleep_hours, custom_date
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    log.log_id,
                    _format_iso(log.timestamp),
                    log.valence,
                    log.arousal,
                    log.emotion_label,
                    log.note,
                    log.energy,
                    log.sleep_hours,
                    log.custom_date,
                ),
            )
        return log.log_id

    def list_mood_logs(
        self,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[MoodLog]:
        conn = self._get_connection()
        clauses: list[str] = []
        params: list[Any] = []
        if start_date:
            clauses.append("timestamp >= ?")
            params.append(_format_iso(start_date))
        if end_date:
            clauses.append("timestamp <= ?")
            params.append(_format_iso(end_date))

        query = "SELECT * FROM mood_logs"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY timestamp ASC;"

        rows = conn.execute(query, params).fetchall()
        return [
            MoodLog(
                log_id=r["log_id"],
                timestamp=_parse_iso(r["timestamp"]),
                valence=r["valence"],
                arousal=r["arousal"],
                emotion_label=r["emotion_label"],
                note=r["note"],
                energy=r["energy"],
                sleep_hours=r["sleep_hours"],
                custom_date=r["custom_date"],
            )
            for r in rows
        ]

    # -------------------------------------------------------------------------
    # Medication Adherence Logging CRUD
    # -------------------------------------------------------------------------
    def log_adherence(self, log: MedicationAdherenceLog) -> str:
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO medication_adherence (
                    log_id, medication_id, medication_name, taken, side_effects_note, timestamp, custom_date
                ) VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    log.log_id,
                    log.medication_id,
                    log.medication_name,
                    1 if log.taken else 0,
                    log.side_effects_note,
                    _format_iso(log.timestamp),
                    log.custom_date,
                ),
            )
        return log.log_id

    def list_adherence_logs(
        self,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        medication_id: str | None = None,
    ) -> list[MedicationAdherenceLog]:
        conn = self._get_connection()
        clauses: list[str] = []
        params: list[Any] = []
        if start_date:
            clauses.append("timestamp >= ?")
            params.append(_format_iso(start_date))
        if end_date:
            clauses.append("timestamp <= ?")
            params.append(_format_iso(end_date))
        if medication_id:
            clauses.append("medication_id = ?")
            params.append(medication_id)

        query = "SELECT * FROM medication_adherence"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY timestamp ASC;"

        rows = conn.execute(query, params).fetchall()
        return [
            MedicationAdherenceLog(
                log_id=r["log_id"],
                medication_id=r["medication_id"],
                medication_name=r["medication_name"],
                taken=bool(r["taken"]),
                side_effects_note=r["side_effects_note"],
                timestamp=_parse_iso(r["timestamp"]),
                custom_date=r["custom_date"],
            )
            for r in rows
        ]

    # -------------------------------------------------------------------------
    # Side Effects Logging CRUD
    # -------------------------------------------------------------------------
    def log_side_effect(self, log: SideEffectLog) -> str:
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO side_effect_logs (
                    log_id, timestamp, medications_json, side_effects_text, severity, custom_date
                ) VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    log.log_id,
                    _format_iso(log.timestamp),
                    json.dumps(log.medications),
                    log.side_effects_text,
                    log.severity,
                    log.custom_date,
                ),
            )
        return log.log_id

    def list_side_effects(
        self,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        medication: str | None = None,
    ) -> list[SideEffectLog]:
        conn = self._get_connection()
        clauses: list[str] = []
        params: list[Any] = []
        if start_date:
            clauses.append("timestamp >= ?")
            params.append(_format_iso(start_date))
        if end_date:
            clauses.append("timestamp <= ?")
            params.append(_format_iso(end_date))

        query = "SELECT * FROM side_effect_logs"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY timestamp ASC;"

        rows = conn.execute(query, params).fetchall()
        results: list[SideEffectLog] = []
        for r in rows:
            meds: list[str] = json.loads(r["medications_json"])
            if medication and medication not in meds:
                continue
            results.append(
                SideEffectLog(
                    log_id=r["log_id"],
                    timestamp=_parse_iso(r["timestamp"]),
                    medications=meds,
                    side_effects_text=r["side_effects_text"],
                    severity=r["severity"],
                    custom_date=r["custom_date"],
                )
            )
        return results

    # -------------------------------------------------------------------------
    # Energy and Sleep Logging CRUD
    # -------------------------------------------------------------------------
    def log_energy_sleep(self, log: EnergySleepLog) -> str:
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO energy_sleep_logs (
                    log_id, timestamp, energy_level, sleep_hours, notes, custom_date
                ) VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    log.log_id,
                    _format_iso(log.timestamp),
                    log.energy_level,
                    log.sleep_hours,
                    log.notes,
                    log.custom_date,
                ),
            )
        return log.log_id

    def list_energy_sleep_logs(
        self,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[EnergySleepLog]:
        conn = self._get_connection()
        clauses: list[str] = []
        params: list[Any] = []
        if start_date:
            clauses.append("timestamp >= ?")
            params.append(_format_iso(start_date))
        if end_date:
            clauses.append("timestamp <= ?")
            params.append(_format_iso(end_date))

        query = "SELECT * FROM energy_sleep_logs"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY timestamp ASC;"

        rows = conn.execute(query, params).fetchall()
        return [
            EnergySleepLog(
                log_id=r["log_id"],
                timestamp=_parse_iso(r["timestamp"]),
                energy_level=r["energy_level"],
                sleep_hours=r["sleep_hours"],
                notes=r["notes"],
                custom_date=r["custom_date"],
            )
            for r in rows
        ]

    # -------------------------------------------------------------------------
    # Appointments CRUD
    # -------------------------------------------------------------------------
    def create_appointment(self, appt: Appointment) -> str:
        conn = self._get_connection()
        with conn:
            conn.execute(
                """
                INSERT INTO clinical_appointments (
                    appointment_id, visit_date, clinician_name, clinician_title,
                    clinic_location, reminder_min_days, reminder_max_days, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    appt.appointment_id,
                    _format_iso(appt.visit_date),
                    appt.clinician_name,
                    appt.clinician_title,
                    appt.clinic_location,
                    appt.reminder_window_min_days,
                    appt.reminder_window_max_days,
                    appt.notes,
                    _format_iso(appt.created_at),
                ),
            )
        return appt.appointment_id

    def get_appointment(self, appt_id: str) -> Appointment | None:
        conn = self._get_connection()
        row = conn.execute("SELECT * FROM clinical_appointments WHERE appointment_id = ?;", (appt_id,)).fetchone()
        if not row:
            return None
        return Appointment(
            appointment_id=row["appointment_id"],
            visit_date=_parse_iso(row["visit_date"]),
            clinician_name=row["clinician_name"],
            clinician_title=row["clinician_title"],
            clinic_location=row["clinic_location"],
            reminder_window_min_days=row["reminder_min_days"],
            reminder_window_max_days=row["reminder_max_days"],
            notes=row["notes"],
            created_at=_parse_iso(row["created_at"]),
        )

    def list_appointments(self) -> list[Appointment]:
        conn = self._get_connection()
        rows = conn.execute("SELECT * FROM clinical_appointments ORDER BY visit_date ASC;").fetchall()
        return [
            Appointment(
                appointment_id=r["appointment_id"],
                visit_date=_parse_iso(r["visit_date"]),
                clinician_name=r["clinician_name"],
                clinician_title=r["clinician_title"],
                clinic_location=r["clinic_location"],
                reminder_window_min_days=r["reminder_min_days"],
                reminder_window_max_days=r["reminder_max_days"],
                notes=r["notes"],
                created_at=_parse_iso(r["created_at"]),
            )
            for r in rows
        ]

    # -------------------------------------------------------------------------
    # Review Cards Persistence
    # -------------------------------------------------------------------------
    def save_review_card(self, card: WhiskerWorkReviewCard) -> str:
        conn = self._get_connection()
        data_json = card.model_dump_json()
        with conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO review_cards (
                    card_id, appointment_id, title, status, created_at, updated_at, general_annotations, card_data_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    card.card_id,
                    card.appointment_id,
                    card.title,
                    card.status,
                    _format_iso(card.created_at),
                    _format_iso(card.updated_at),
                    card.general_annotations,
                    data_json,
                ),
            )
        return card.card_id

    def get_review_card(self, card_id: str) -> WhiskerWorkReviewCard | None:
        conn = self._get_connection()
        row = conn.execute("SELECT card_data_json FROM review_cards WHERE card_id = ?;", (card_id,)).fetchone()
        if not row:
            return None
        return WhiskerWorkReviewCard.model_validate_json(row["card_data_json"])

    def get_review_card_for_appointment(self, appointment_id: str) -> WhiskerWorkReviewCard | None:
        conn = self._get_connection()
        row = conn.execute(
            "SELECT card_data_json FROM review_cards WHERE appointment_id = ? ORDER BY updated_at DESC LIMIT 1;",
            (appointment_id,),
        ).fetchone()
        if not row:
            return None
        return WhiskerWorkReviewCard.model_validate_json(row["card_data_json"])

    # -------------------------------------------------------------------------
    # Analytical Aggregations & Source Citations
    # -------------------------------------------------------------------------
    def compute_mood_statistics(
        self,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> MoodStatistics:
        logs = self.list_mood_logs(start_date=start_date, end_date=end_date)
        start_str = start_date.strftime("%Y-%m-%d") if start_date else (logs[0].timestamp.strftime("%Y-%m-%d") if logs else "N/A")
        end_str = end_date.strftime("%Y-%m-%d") if end_date else (logs[-1].timestamp.strftime("%Y-%m-%d") if logs else "N/A")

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
                    r_squared = (corr_vt ** 2) if corr_vt is not None else 0.0
                except statistics.StatisticsError:
                    corr_vt = None

            if stdev_a > 0 and len(set(timestamps)) > 1:
                try:
                    corr_at = statistics.correlation(timestamps, arousals)
                except statistics.StatisticsError:
                    corr_at = None

        valence_desc = "Pleasant" if mean_v > 0.1 else ("Unpleasant" if mean_v < -0.1 else "Neutral")
        arousal_desc = "Activated" if mean_a > 0.1 else ("Deactivated/Calm" if mean_a < -0.1 else "Moderate")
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
            correlation_valence_arousal=round(corr_va, 3) if corr_va is not None else None,
            correlation_valence_time=round(corr_vt, 3) if corr_vt is not None else None,
            correlation_arousal_time=round(corr_at, 3) if corr_at is not None else None,
            source_citation=citation,
            accessible_summary=accessible_summary,
        )

    def compute_adherence_statistics(
        self,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> AdherenceStatistics:
        logs = self.list_adherence_logs(start_date=start_date, end_date=end_date)
        start_str = start_date.strftime("%Y-%m-%d") if start_date else (logs[0].timestamp.strftime("%Y-%m-%d") if logs else "N/A")
        end_str = end_date.strftime("%Y-%m-%d") if end_date else (logs[-1].timestamp.strftime("%Y-%m-%d") if logs else "N/A")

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
            med_entry = per_med.setdefault(log.medication_name, {"total": 0, "taken": 0, "not_taken": 0})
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
    ) -> SideEffectSummary:
        logs = self.list_side_effects(start_date=start_date, end_date=end_date)
        start_str = start_date.strftime("%Y-%m-%d") if start_date else (logs[0].timestamp.strftime("%Y-%m-%d") if logs else "N/A")
        end_str = end_date.strftime("%Y-%m-%d") if end_date else (logs[-1].timestamp.strftime("%Y-%m-%d") if logs else "N/A")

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

        # Aggregate common occurrences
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
