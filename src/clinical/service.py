"""Clinical service engine coordinating anti-guilt UX, pre-visit review cards, and privacy redaction."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from ..privacy import BidirectionalRedactor
from .database import ClinicalDatabase
from .models import (
    Appointment,
    EnergySleepLog,
    Medication,
    MedicationAdherenceLog,
    MoodLog,
    ReviewCardEditEntry,
    ReviewCardField,
    SideEffectLog,
    SourceCitation,
    WhiskerWorkReviewCard,
    assert_anti_guilt,
    get_closest_emotions,
)


class ClinicalService:
    """Core service managing Pebble Clinical domain interactions and WhiskerWork card workflows."""

    def __init__(self, db: ClinicalDatabase | None = None) -> None:
        self.db = db if db is not None else ClinicalDatabase()

    # -------------------------------------------------------------------------
    # Anti-Guilt Logging Operations
    # -------------------------------------------------------------------------
    def log_mood(
        self,
        valence: float,
        arousal: float,
        note: str = "",
        energy: float | None = None,
        sleep_hours: float | None = None,
        custom_date: str | None = None,
        timestamp: datetime | None = None,
        user_id: str | None = None,
    ) -> MoodLog:
        """Log a 2D mood coordinate point with automatic circumplex emotion matching and anti-guilt checks."""
        assert_anti_guilt(note)
        mapping = get_closest_emotions(valence, arousal)
        matched_label = (
            mapping.closest_emotions[0] if mapping.closest_emotions else None
        )

        log = MoodLog(
            user_id=user_id or "default",
            timestamp=timestamp or datetime.now(UTC),
            valence=mapping.valence,
            arousal=mapping.arousal,
            emotion_label=matched_label,
            note=note,
            energy=energy,
            sleep_hours=sleep_hours,
            custom_date=custom_date,
        )
        self.db.log_mood(log, user_id=user_id)
        return log

    def register_medication(
        self,
        name: str,
        dosage_amount: float,
        dosage_unit: str,
        frequency_every: int = 1,
        frequency_unit: str = "daily",
        frequency_times_per: int = 1,
        notes: str = "",
        user_id: str | None = None,
    ) -> Medication:
        """Register a medication with defined dosage and scheduling metadata."""
        from .models import Dosage, Frequency

        med = Medication(
            user_id=user_id or "default",
            name=name,
            dosage=Dosage(amount=dosage_amount, unit=dosage_unit),
            frequency=Frequency(
                every=frequency_every,
                unit=frequency_unit,
                times_per=frequency_times_per,
            ),
            notes=notes,
        )
        self.db.create_medication(med, user_id=user_id)
        return med

    def checkin_medication(
        self,
        medication_name: str,
        taken: bool,
        side_effects_note: str = "",
        medication_id: str | None = None,
        custom_date: str | None = None,
        timestamp: datetime | None = None,
        user_id: str | None = None,
    ) -> MedicationAdherenceLog:
        """Record low-friction yes/no adherence check-in without streak punishment."""
        assert_anti_guilt(side_effects_note)
        log = MedicationAdherenceLog(
            user_id=user_id or "default",
            medication_id=medication_id,
            medication_name=medication_name,
            taken=taken,
            side_effects_note=side_effects_note,
            timestamp=timestamp or datetime.now(UTC),
            custom_date=custom_date,
        )
        self.db.log_adherence(log, user_id=user_id)
        return log

    def log_side_effect(
        self,
        medications: list[str],
        side_effects_text: str,
        severity: str | None = None,
        custom_date: str | None = None,
        timestamp: datetime | None = None,
        user_id: str | None = None,
    ) -> SideEffectLog:
        """Record somatic or psychological side effects associated with one or more medications."""
        assert_anti_guilt(side_effects_text)
        log = SideEffectLog(
            user_id=user_id or "default",
            timestamp=timestamp or datetime.now(UTC),
            medications=medications,
            side_effects_text=side_effects_text,
            severity=severity,
            custom_date=custom_date,
        )
        self.db.log_side_effect(log, user_id=user_id)
        return log

    def log_energy_and_sleep(
        self,
        energy_level: float = 0.5,
        sleep_hours: float = 8.0,
        notes: str = "",
        custom_date: str | None = None,
        timestamp: datetime | None = None,
        user_id: str | None = None,
    ) -> EnergySleepLog:
        """Persist energy bar value and sleep duration fulfilling Pebble Recall gap requirements."""
        assert_anti_guilt(notes)
        log = EnergySleepLog(
            user_id=user_id or "default",
            timestamp=timestamp or datetime.now(UTC),
            energy_level=energy_level,
            sleep_hours=sleep_hours,
            notes=notes,
            custom_date=custom_date,
        )
        self.db.log_energy_sleep(log, user_id=user_id)
        return log

    def compute_sleep_mood_correlation(
        self,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        user_id: str | None = None,
    ) -> dict[str, Any]:
        """Compute correlation between sleep hours and next-day mood variance (CLIN-012)."""
        sleep_logs = self.db.list_energy_sleep_logs(
            start_date=start_date, end_date=end_date, user_id=user_id
        )
        mood_logs = self.db.list_mood_logs(
            start_date=start_date, end_date=end_date, user_id=user_id
        )

        # Map sleep by date
        sleep_by_date: dict[str, float] = {}
        for s in sleep_logs:
            d_str = s.timestamp.date().isoformat()
            sleep_by_date[d_str] = s.sleep_hours

        # Group mood by date
        mood_by_date: dict[str, list[MoodLog]] = {}
        for m in mood_logs:
            d_str = m.timestamp.date().isoformat()
            mood_by_date.setdefault(d_str, []).append(m)

        pairs: list[tuple[float, float, float]] = []
        for s_date_str, hours in sleep_by_date.items():
            s_date = datetime.fromisoformat(s_date_str).date()
            next_date = (s_date + timedelta(days=1)).isoformat()
            if next_date in mood_by_date:
                m_list = mood_by_date[next_date]
                avg_valence = sum(m.valence for m in m_list) / len(m_list)
                avg_arousal = sum(m.arousal for m in m_list) / len(m_list)
                pairs.append((hours, avg_valence, avg_arousal))

        if len(pairs) < 2:
            return {
                "sample_count": len(pairs),
                "correlation_sleep_valence": 0.0,
                "correlation_sleep_arousal": 0.0,
                "status": "insufficient_data",
            }

        n = len(pairs)
        x_vals = [p[0] for p in pairs]
        y_val_v = [p[1] for p in pairs]
        y_val_a = [p[2] for p in pairs]

        def _pearson(x: list[float], y: list[float]) -> float:
            mean_x = sum(x) / n
            mean_y = sum(y) / n
            cov = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, y))
            var_x = sum((xi - mean_x) ** 2 for xi in x)
            var_y = sum((yi - mean_y) ** 2 for yi in y)
            denom = (var_x * var_y) ** 0.5
            return cov / denom if denom > 1e-9 else 0.0

        r_v = _pearson(x_vals, y_val_v)
        r_a = _pearson(x_vals, y_val_a)

        return {
            "sample_count": n,
            "correlation_sleep_valence": round(r_v, 4),
            "correlation_sleep_arousal": round(r_a, 4),
            "mean_sleep_hours": round(sum(x_vals) / n, 2),
            "status": "computed",
        }

    # -------------------------------------------------------------------------
    # 3-5 Day Pre-Visit Review Window & WhiskerWork Review Card
    # -------------------------------------------------------------------------
    def is_in_pre_visit_window(
        self,
        appointment: Appointment,
        as_of: datetime | None = None,
    ) -> bool:
        """Evaluate whether current time falls within the 3-5 day pre-visit review window."""
        now = as_of or datetime.now(UTC)
        if appointment.visit_date.tzinfo is None:
            appt_date = appointment.visit_date.replace(tzinfo=UTC)
        else:
            appt_date = appointment.visit_date

        delta = appt_date - now
        delta_days = delta.total_seconds() / 86400.0
        return (
            appointment.reminder_window_min_days
            <= delta_days
            <= appointment.reminder_window_max_days
        )

    def generate_pre_visit_review_card(
        self,
        appointment_id: str,
        lookback_days: int = 30,
        as_of: datetime | None = None,
        user_id: str | None = None,
    ) -> WhiskerWorkReviewCard:
        """Compile source-cited clinical summary into an editable WhiskerWork review card."""
        appt = self.db.get_appointment(appointment_id, user_id=user_id)
        if not appt:
            raise ValueError(f"Appointment '{appointment_id}' not found in database")

        now = as_of or datetime.now(UTC)
        start_date = now - timedelta(days=lookback_days)
        end_date = now

        mood_stats = self.db.compute_mood_statistics(
            start_date=start_date, end_date=end_date, user_id=user_id
        )
        adh_stats = self.db.compute_adherence_statistics(
            start_date=start_date, end_date=end_date, user_id=user_id
        )
        se_summary = self.db.compute_side_effects_summary(
            start_date=start_date, end_date=end_date, user_id=user_id
        )
        energy_logs = self.db.list_energy_sleep_logs(
            start_date=start_date, end_date=end_date, user_id=user_id
        )

        avg_energy = (
            round(sum(e.energy_level for e in energy_logs) / len(energy_logs), 2)
            if energy_logs
            else None
        )
        avg_sleep = (
            round(sum(e.sleep_hours for e in energy_logs) / len(energy_logs), 1)
            if energy_logs
            else None
        )
        energy_citation = SourceCitation(
            section_name="Energy & Sleep Telemetry",
            table_source="energy_sleep_logs",
            date_range_start=start_date.strftime("%Y-%m-%d"),
            date_range_end=end_date.strftime("%Y-%m-%d"),
            record_count=len(energy_logs),
            query_description="SELECT energy_level, sleep_hours FROM energy_sleep_logs WHERE timestamp BETWEEN ...",
        )

        energy_sleep_val = (
            f"Energy: {avg_energy * 100:.0f}%, Sleep: {avg_sleep:.1f} hrs/night"
            if (avg_energy is not None and avg_sleep is not None)
            else "No energy or sleep entries logged in this window (spec open item)"
        )
        energy_sleep_wcag = (
            f"Mean sleep {avg_sleep} hours per night, mean subjective energy {avg_energy * 100:.0f} percent"
            if (avg_energy is not None and avg_sleep is not None)
            else "Zero energy or sleep records logged in the evaluation window"
        )
        fields: list[ReviewCardField] = [
            ReviewCardField(
                field_id="field_mood_valence_mean",
                section="Mood Analysis",
                label="Mean Mood Valence",
                original_value=mood_stats.mean_valence,
                edited_value=mood_stats.mean_valence,
                source_citation=mood_stats.source_citation,
                wcag_accessible_label=f"Mean Valence: {mood_stats.mean_valence} on a -1.0 to +1.0 circumplex scale",
            ),
            ReviewCardField(
                field_id="field_mood_arousal_mean",
                section="Mood Analysis",
                label="Mean Mood Arousal",
                original_value=mood_stats.mean_arousal,
                edited_value=mood_stats.mean_arousal,
                source_citation=mood_stats.source_citation,
                wcag_accessible_label=f"Mean Arousal: {mood_stats.mean_arousal} on a -1.0 to +1.0 circumplex scale",
            ),
            ReviewCardField(
                field_id="field_mood_trend",
                section="Mood Analysis",
                label="Longitudinal Mood Trend",
                original_value=mood_stats.regression_trend,
                edited_value=mood_stats.regression_trend,
                source_citation=mood_stats.source_citation,
                wcag_accessible_label=f"Linear regression valence trend over time: {mood_stats.regression_trend}",
            ),
            ReviewCardField(
                field_id="field_adherence_summary",
                section="Medication Regimen",
                label="Reported Medication Intakes",
                original_value=f"{adh_stats.taken_count} taken of {adh_stats.total_logged} logged check-ins",
                edited_value=f"{adh_stats.taken_count} taken of {adh_stats.total_logged} logged check-ins",
                source_citation=adh_stats.source_citation,
                wcag_accessible_label=f"Adherence check-in tally: {adh_stats.taken_count} of {adh_stats.total_logged} reported taken",
            ),
            ReviewCardField(
                field_id="field_side_effects_observations",
                section="Side Effects",
                label="Reported Side Effect Observations",
                original_value=", ".join(
                    f"{note} ({cnt}x)" for note, cnt in se_summary.common_notes
                )
                or "No adverse side effects logged",
                edited_value=", ".join(
                    f"{note} ({cnt}x)" for note, cnt in se_summary.common_notes
                )
                or "No adverse side effects logged",
                source_citation=se_summary.source_citation,
                wcag_accessible_label=f"Side effects summary: {se_summary.total_entries} entries recorded across the evaluation window",
            ),
            ReviewCardField(
                field_id="field_energy_sleep_summary",
                section="Energy and Sleep",
                label="Average Energy and Sleep",
                original_value=energy_sleep_val,
                edited_value=energy_sleep_val,
                source_citation=energy_citation,
                wcag_accessible_label=energy_sleep_wcag,
            ),
        ]

        citations = [
            mood_stats.source_citation,
            adh_stats.source_citation,
            se_summary.source_citation,
            energy_citation,
        ]

        card = WhiskerWorkReviewCard(
            user_id=user_id or "default",
            appointment_id=appointment_id,
            title=f"Pre-Visit Review Card: {appt.clinician_name} ({appt.visit_date.strftime('%Y-%m-%d')})",
            status="review_ready",
            fields=fields,
            general_annotations="",
            source_citations=citations,
        )
        self.db.save_review_card(card, user_id=user_id)
        return card

    def edit_review_card_field(
        self,
        card_id: str,
        field_id: str,
        new_value: Any,
        annotation: str = "",
        user_id: str | None = None,
    ) -> WhiskerWorkReviewCard:
        """Edit an observation in WhiskerWork, preserving original source value for clinical audit integrity."""
        card = self.db.get_review_card(card_id, user_id=user_id)
        if not card:
            raise ValueError(f"Review card '{card_id}' not found")

        assert_anti_guilt(annotation)
        assert_anti_guilt(str(new_value))

        target = next((f for f in card.fields if f.field_id == field_id), None)
        if target is None:
            raise ValueError(f"Field '{field_id}' not found in review card '{card_id}'")

        now = datetime.now(UTC)
        entry = ReviewCardEditEntry(
            user_id=user_id or "default",
            card_id=card_id,
            field_id=field_id,
            previous_value=target.edited_value,
            new_value=new_value,
            annotation=annotation,
            timestamp=now,
        )
        target.edited_value = new_value
        target.is_edited = True
        if annotation:
            target.annotation = annotation

        card.edit_history.append(entry)
        card.updated_at = now
        self.db.log_review_card_edit(entry, user_id=user_id)
        self.db.save_review_card(card, user_id=user_id)
        return card

    def redact_review_card_field(
        self,
        card_id: str,
        field_id: str,
        redact: bool = True,
        user_id: str | None = None,
    ) -> WhiskerWorkReviewCard:
        """Mark a field as redacted so it is excluded from exported psychiatrist packets."""
        card = self.db.get_review_card(card_id, user_id=user_id)
        if not card:
            raise ValueError(f"Review card '{card_id}' not found")

        for f in card.fields:
            if f.field_id == field_id:
                f.is_redacted = redact
                break

        card.updated_at = datetime.now(UTC)
        self.db.save_review_card(card, user_id=user_id)
        return card

    def annotate_review_card(
        self,
        card_id: str,
        annotations: str,
        user_id: str | None = None,
    ) -> WhiskerWorkReviewCard:
        """Add general personal notes or annotations to the pre-visit review card."""
        assert_anti_guilt(annotations)
        card = self.db.get_review_card(card_id, user_id=user_id)
        if not card:
            raise ValueError(f"Review card '{card_id}' not found")

        card.general_annotations = annotations
        card.updated_at = datetime.now(UTC)
        self.db.save_review_card(card, user_id=user_id)
        return card

    # -------------------------------------------------------------------------
    # Pre-Flight LLM Redaction & Privacy Restoration
    # -------------------------------------------------------------------------
    def redact_for_llm_summary(
        self,
        text: str,
        custom_entities: dict[str, Any] | list[Any] | None = None,
    ) -> tuple[str, dict[str, str]]:
        redactor = BidirectionalRedactor(custom_entities=custom_entities)
        return redactor.redact(text)

    def restore_from_llm_summary(
        self,
        redacted_text: str,
        context: dict[str, str],
    ) -> str:
        redactor = BidirectionalRedactor()
        return redactor.restore(redacted_text, context=context)
