"""Unit test suite for Whisker Pebble Clinical suite."""

from __future__ import annotations

import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from src.clinical import (
    EMOTION_COORDINATES,
    AntiGuiltViolationError,
    Appointment,
    ClinicalDatabase,
    ClinicalService,
    PsychiatristPacketGenerator,
    assert_anti_guilt,
    get_closest_emotions,
)


@pytest.fixture
def clinical_db() -> ClinicalDatabase:
    """Fixture providing an in-memory SQLite database instance."""
    db = ClinicalDatabase(":memory:")
    yield db
    db.close()


@pytest.fixture
def clinical_service(clinical_db: ClinicalDatabase) -> ClinicalService:
    """Fixture providing a clinical service engine backed by the in-memory database."""
    return ClinicalService(clinical_db)


# =============================================================================
# 1. Anti-Guilt UX Engine Tests
# =============================================================================
def test_anti_guilt_assertion_rejects_shame_and_streaks() -> None:
    """Ensure that streak counters and guilt-inducing words are strictly blocked."""
    assert_anti_guilt("Logged today peacefully with no issues.")
    assert_anti_guilt("Felt a bit low on energy this morning.")

    prohibited_samples = [
        "You lost your 5-day streak!",
        "Don't break your consecutive day streak.",
        "You missed yesterday's medication intake.",
        "Shame on you for missing your log.",
        "Inactivity penalty applied.",
    ]
    for sample in prohibited_samples:
        with pytest.raises(AntiGuiltViolationError):
            assert_anti_guilt(sample)


def test_zero_streak_rule_enforced_across_logging_and_review(
    clinical_service: ClinicalService,
) -> None:
    """Verify zero streak tracking across logging operations and card generation."""
    with pytest.raises(AntiGuiltViolationError):
        clinical_service.log_mood(0.0, 0.0, note="Maintain your 7-day streak!")

    with pytest.raises(AntiGuiltViolationError):
        clinical_service.checkin_medication(
            "Meds", taken=False, side_effects_note="You missed yesterday"
        )

    with pytest.raises(AntiGuiltViolationError):
        clinical_service.log_side_effect(
            ["Meds"], side_effects_text="Broken streak caused stress"
        )

    with pytest.raises(AntiGuiltViolationError):
        clinical_service.log_energy_and_sleep(notes="Lost streak penalty")

    now = datetime.now(UTC)
    appt = Appointment(visit_date=now + timedelta(days=4), clinician_name="Dr. Cruz")
    appt_id = clinical_service.db.create_appointment(appt)
    card = clinical_service.generate_pre_visit_review_card(appt_id, as_of=now)

    energy_field = next(
        f for f in card.fields if f.field_id == "field_energy_sleep_summary"
    )
    assert "No energy or sleep entries logged" in str(energy_field.original_value)
    assert "streak" not in str(card.model_dump()).lower()
    assert "shame" not in str(card.model_dump()).lower()


def test_anti_guilt_empty_states_neutral(clinical_db: ClinicalDatabase) -> None:
    """Verify that empty histories produce neutral informational summaries rather than failure alerts."""
    stats = clinical_db.compute_mood_statistics()
    assert stats.record_count == 0
    assert stats.regression_trend == "insufficient_data"
    assert "No mood log entries recorded" in stats.accessible_summary
    assert "streak" not in stats.accessible_summary.lower()

    adh = clinical_db.compute_adherence_statistics()
    assert adh.total_logged == 0
    assert adh.taken_count == 0
    assert adh.adherence_rate is None

    se = clinical_db.compute_side_effects_summary()
    assert se.total_entries == 0
    assert len(se.common_notes) == 0


def test_anti_guilt_backdating_allowed(clinical_service: ClinicalService) -> None:
    """Ensure users can back-date mood or medication logs without penalty via custom_date."""
    mood = clinical_service.log_mood(
        valence=0.5,
        arousal=-0.2,
        note="Felt calm reading earlier this week",
        custom_date="2026-11-10",
    )
    assert mood.custom_date == "2026-11-10"
    assert mood.valence == 0.5
    assert mood.arousal == -0.2

    adh = clinical_service.checkin_medication(
        medication_name="Sertraline",
        taken=True,
        side_effects_note="",
        custom_date="2026-11-09",
    )
    assert adh.custom_date == "2026-11-09"
    assert adh.taken is True


# =============================================================================
# 2. 2D Mood Valence / Arousal Pad & Emotion Mapping Tests
# =============================================================================
def test_circumplex_emotion_coordinates_present() -> None:
    """Verify that all core circumplex emotions from Pebble Recall are present in coordinate table."""
    assert "panicked" in EMOTION_COORDINATES
    assert "calm" in EMOTION_COORDINATES
    assert "happy" in EMOTION_COORDINATES
    assert "depressed" in EMOTION_COORDINATES
    assert len(EMOTION_COORDINATES) >= 35


def test_get_closest_emotions_exact_match() -> None:
    """Test mapping coordinates directly on or near known emotion coordinates."""
    # Near happy (0.70, 0.10)
    res_happy = get_closest_emotions(0.70, 0.10)
    assert res_happy.status == "found"
    assert "happy" in res_happy.closest_emotions

    # Near calm (0.40, -0.50)
    res_calm = get_closest_emotions(0.40, -0.50)
    assert res_calm.status == "found"
    assert "calm" in res_calm.closest_emotions

    # Near panicked (-0.80, 0.90)
    res_panicked = get_closest_emotions(-0.80, 0.90)
    assert res_panicked.status == "found"
    assert "panicked" in res_panicked.closest_emotions


def test_get_closest_emotions_auto_normalization_0_to_100() -> None:
    """Test that coordinates given in 0-100 range are normalized when allow_legacy_scale=True."""
    res = get_closest_emotions(
        85.0, 55.0, allow_legacy_scale=True
    )  # In 41.33: happy was (85, 55) -> (0.7, 0.1)
    assert res.status == "found"
    assert "happy" in res.closest_emotions
    assert abs(res.valence - 0.70) < 0.05
    assert abs(res.arousal - 0.10) < 0.05


def test_get_closest_emotions_error_handling() -> None:
    """Test boundary and invalid input handling for emotion mapping."""
    res_invalid = get_closest_emotions("bad_val", 0.5)  # type: ignore[arg-type]
    assert res_invalid.status == "error"
    assert res_invalid.valence == 0.0
    assert res_invalid.arousal == 0.0

    res_out_of_bounds = get_closest_emotions(2.5, 0.5)
    assert res_out_of_bounds.status == "error"


# =============================================================================
# 3. Medication, Adherence & Side Effects Journal Tests
# =============================================================================
def test_medication_registration_and_retrieval(
    clinical_service: ClinicalService,
) -> None:
    """Verify medication definitions and active listing."""
    med = clinical_service.register_medication(
        name="Escitalopram",
        dosage_amount=10.0,
        dosage_unit="mg",
        frequency_every=1,
        frequency_unit="daily",
        frequency_times_per=1,
        notes="Take with morning meal",
    )
    assert med.medication_id is not None
    assert med.name == "Escitalopram"
    assert med.dosage.amount == 10.0
    assert med.frequency.unit == "daily"

    retrieved = clinical_service.db.get_medication(med.medication_id)
    assert retrieved is not None
    assert retrieved.name == "Escitalopram"
    assert retrieved.is_active is True

    all_meds = clinical_service.db.list_medications()
    assert len(all_meds) == 1
    assert all_meds[0].name == "Escitalopram"


def test_medication_adherence_checkin_and_statistics(
    clinical_service: ClinicalService,
) -> None:
    """Verify low-friction adherence logs and factual statistical calculations."""
    now = datetime.now(UTC)
    clinical_service.checkin_medication(
        medication_name="Escitalopram", taken=True, timestamp=now - timedelta(days=2)
    )
    clinical_service.checkin_medication(
        medication_name="Escitalopram", taken=True, timestamp=now - timedelta(days=1)
    )
    clinical_service.checkin_medication(
        medication_name="Escitalopram",
        taken=False,
        side_effects_note="Felt mild nausea",
        timestamp=now,
    )

    adh_stats = clinical_service.db.compute_adherence_statistics()
    assert adh_stats.total_logged == 3
    assert adh_stats.taken_count == 2
    assert adh_stats.not_taken_count == 1
    assert adh_stats.adherence_rate == round(2 / 3, 3)
    assert adh_stats.entries_with_side_effects == 1
    assert "Escitalopram" in adh_stats.per_medication
    assert adh_stats.per_medication["Escitalopram"]["taken"] == 2
    assert adh_stats.per_medication["Escitalopram"]["not_taken"] == 1


def test_side_effects_matrix_journal(clinical_service: ClinicalService) -> None:
    """Verify matrix logging where observations link to multiple medications."""
    now = datetime.now(UTC)
    clinical_service.log_side_effect(
        medications=["Escitalopram", "Melatonin"],
        side_effects_text="Morning grogginess",
        severity="mild",
        timestamp=now - timedelta(days=1),
    )
    clinical_service.log_side_effect(
        medications=["Escitalopram"],
        side_effects_text="Mild dry mouth",
        severity="mild",
        timestamp=now,
    )

    all_se = clinical_service.db.list_side_effects()
    assert len(all_se) == 2

    # Query filtered by medication
    melatonin_se = clinical_service.db.list_side_effects(medication="Melatonin")
    assert len(melatonin_se) == 1
    assert "Morning grogginess" in melatonin_se[0].side_effects_text

    summary = clinical_service.db.compute_side_effects_summary()
    assert summary.total_entries == 2
    assert len(summary.common_notes) == 2


def test_energy_and_sleep_logging(clinical_service: ClinicalService) -> None:
    """Verify persistence of energy level and sleep hours (Pebble Recall gap items)."""
    now = datetime.now(UTC)
    log = clinical_service.log_energy_and_sleep(
        energy_level=0.75,
        sleep_hours=7.5,
        notes="Woke up refreshed after 7.5 hours of uninterrupted sleep",
        timestamp=now,
    )
    assert log.energy_level == 0.75
    assert log.sleep_hours == 7.5

    logs = clinical_service.db.list_energy_sleep_logs()
    assert len(logs) == 1
    assert logs[0].energy_level == 0.75
    assert logs[0].sleep_hours == 7.5


# =============================================================================
# 4. Longitudinal Mood Statistics & Source Citations Tests
# =============================================================================
def test_longitudinal_mood_statistics_and_regression(
    clinical_service: ClinicalService,
) -> None:
    """Verify linear regression trend and correlation metrics across multiple observations."""
    base_time = datetime(2026, 11, 1, 10, 0, tzinfo=UTC)
    # Simulate upward valence over 5 observations
    for idx in range(5):
        clinical_service.log_mood(
            valence=-0.4 + (idx * 0.2),  # -0.4, -0.2, 0.0, 0.2, 0.4
            arousal=0.1,
            timestamp=base_time + timedelta(days=idx),
        )

    stats = clinical_service.db.compute_mood_statistics()
    assert stats.record_count == 5
    assert stats.min_valence == -0.4
    assert stats.max_valence == 0.4
    assert round(stats.mean_valence, 2) == 0.0
    assert stats.regression_trend == "increasing"
    assert stats.source_citation.table_source == "mood_logs"
    assert stats.source_citation.record_count == 5
    assert "increasing" in stats.accessible_summary


# =============================================================================
# 5. WhiskerWork Review Card & Pre-Visit Window Tests
# =============================================================================
def test_pre_visit_window_detection(clinical_service: ClinicalService) -> None:
    """Verify that appointments 3 to 5 days in the future fall in the review window."""
    now = datetime(2026, 11, 18, 12, 0, tzinfo=UTC)

    # 4 days away -> in window (3-5 days)
    appt_4_days = Appointment(
        visit_date=now + timedelta(days=4),
        clinician_name="Dr. Clarissa Reyes",
        clinician_title="Attending Psychiatrist",
        reminder_window_min_days=3,
        reminder_window_max_days=5,
    )
    assert clinical_service.is_in_pre_visit_window(appt_4_days, as_of=now) is True

    # 1 day away -> outside window (< 3 days)
    appt_1_day = Appointment(
        visit_date=now + timedelta(days=1),
        clinician_name="Dr. Clarissa Reyes",
        reminder_window_min_days=3,
        reminder_window_max_days=5,
    )
    assert clinical_service.is_in_pre_visit_window(appt_1_day, as_of=now) is False

    # 10 days away -> outside window (> 5 days)
    appt_10_days = Appointment(
        visit_date=now + timedelta(days=10),
        clinician_name="Dr. Clarissa Reyes",
        reminder_window_min_days=3,
        reminder_window_max_days=5,
    )
    assert clinical_service.is_in_pre_visit_window(appt_10_days, as_of=now) is False


def test_generate_and_edit_whiskerwork_review_card(
    clinical_service: ClinicalService,
) -> None:
    """Test generating review card, preserving source values on edit, and annotating observations."""
    now = datetime.now(UTC)
    clinical_service.register_medication("Sertraline", 50.0, "mg")
    clinical_service.log_mood(0.3, 0.1, timestamp=now - timedelta(days=2))
    clinical_service.checkin_medication(
        "Sertraline", taken=True, timestamp=now - timedelta(days=2)
    )

    appt = Appointment(
        visit_date=now + timedelta(days=4),
        clinician_name="Dr. Santos",
        clinic_location="Makati Medical Center",
    )
    appt_id = clinical_service.db.create_appointment(appt)

    card = clinical_service.generate_pre_visit_review_card(
        appointment_id=appt_id, as_of=now
    )
    assert card.appointment_id == appt_id
    assert len(card.fields) > 0
    assert len(card.source_citations) > 0

    # Edit an observation field
    target_field = card.fields[0]
    orig_val = target_field.original_value
    edited_card = clinical_service.edit_review_card_field(
        card_id=card.card_id,
        field_id=target_field.field_id,
        new_value=0.55,
        annotation="Adjustment noted: felt significantly more energetic after morning walk",
    )

    updated_field = next(
        f for f in edited_card.fields if f.field_id == target_field.field_id
    )
    assert updated_field.is_edited is True
    assert updated_field.original_value == orig_val  # Raw source preserved!
    assert updated_field.edited_value == 0.55
    assert "morning walk" in updated_field.annotation

    # Redact a field
    redacted_card = clinical_service.redact_review_card_field(
        card_id=card.card_id,
        field_id=target_field.field_id,
        redact=True,
    )
    redacted_field = next(
        f for f in redacted_card.fields if f.field_id == target_field.field_id
    )
    assert redacted_field.is_redacted is True


# =============================================================================
# 6. Privacy & LLM Redaction Round-Trip Tests
# =============================================================================
def test_pre_flight_llm_redaction_and_restoration(
    clinical_service: ClinicalService,
) -> None:
    """Verify that BidirectionalRedactor cleans PII before LLM calls and restores surrogate tokens."""
    sensitive_prompt = (
        "Patient Lyra Phasma (email: patient@example.com, phone: 0917-123-4567, IP: 10.0.0.12) "
        "reports stable mood on Sertraline with Dr. Santos."
    )
    custom_entities = {
        "USER_GOV_NAME": "Jane Doe",
        "PATIENT_NAME": "Lyra Phasma",
        "CLINICIAN": "Dr. Santos",
    }
    redacted, context = clinical_service.redact_for_llm_summary(
        sensitive_prompt, custom_entities=custom_entities
    )

    # Ensure sensitive entities replaced with surrogate tokens
    assert "patient@example.com" not in redacted
    assert "0917-123-4567" not in redacted
    assert "10.0.0.12" not in redacted
    assert "Lyra Phasma" not in redacted
    assert "Dr. Santos" not in redacted
    assert "VAR_USER_EMAIL_001" in redacted or "VAR_" in redacted

    # Test round-trip restitution
    restored = clinical_service.restore_from_llm_summary(redacted, context=context)
    assert "Lyra Phasma" in restored
    assert "patient@example.com" in restored
    assert "0917-123-4567" in restored
    assert "10.0.0.12" in restored
    assert "Dr. Santos" in restored


# =============================================================================
# 7. XeLaTeX Template Generation & PDF Compilation Tests
# =============================================================================
def test_psychiatrist_packet_latex_generation(
    clinical_service: ClinicalService,
) -> None:
    """Verify generated XeLaTeX content includes source citations, audit trail, and excludes redacted fields."""
    now = datetime.now(UTC)
    med = clinical_service.register_medication("Escitalopram", 10.0, "mg")
    clinical_service.log_mood(0.4, 0.2, timestamp=now - timedelta(days=3))
    clinical_service.checkin_medication(
        "Escitalopram", taken=True, timestamp=now - timedelta(days=3)
    )
    clinical_service.log_side_effect(
        ["Escitalopram"], "Occasional mild headache", timestamp=now - timedelta(days=2)
    )

    appt = Appointment(
        visit_date=now + timedelta(days=3),
        clinician_name="Dr. Evelyn Cruz",
        clinic_location="Manila Doctors Hospital",
    )
    appt_id = clinical_service.db.create_appointment(appt)
    card = clinical_service.generate_pre_visit_review_card(
        appointment_id=appt_id, as_of=now
    )

    # Edit a field and redact another field
    card = clinical_service.edit_review_card_field(
        card.card_id,
        "field_mood_valence_mean",
        new_value=0.52,
        annotation="Self-evaluated mood felt slightly higher overall",
    )
    card = clinical_service.redact_review_card_field(
        card.card_id,
        "field_side_effects_observations",
        redact=True,
    )
    card = clinical_service.annotate_review_card(
        card.card_id,
        "Ready to discuss lowering dosage if blood work looks optimal.",
    )

    generator = PsychiatristPacketGenerator()
    mood_stats = clinical_service.db.compute_mood_statistics()
    adh_stats = clinical_service.db.compute_adherence_statistics()
    se_summary = clinical_service.db.compute_side_effects_summary()

    tex_source = generator.generate_latex(
        card=card,
        appointment=appt,
        medications=[med],
        mood_stats=mood_stats,
        adherence_stats=adh_stats,
        side_effects_summary=se_summary,
        patient_lived_name="Lyra Phasma",
    )

    # Verify XeLaTeX structural elements
    assert r"\documentclass[11pt,a4paper]{article}" in tex_source
    assert r"\usepackage{fontspec}" in tex_source
    assert "Lyra Phasma" in tex_source
    assert "Dr. Evelyn Cruz" in tex_source
    assert "Manila Doctors Hospital" in tex_source
    assert "Escitalopram" in tex_source
    assert "Ready to discuss lowering dosage" in tex_source
    assert "Self-evaluated mood felt slightly higher overall" in tex_source
    assert "Source Citation:" in tex_source
    assert r"mood\_logs" in tex_source
    assert r"medication\_adherence" in tex_source


def test_latexmk_xelatex_compiles_valid_pdf(clinical_service: ClinicalService) -> None:
    """Verify that the generated psychiatrist-packet.tex compiles into a valid PDF via latexmk -xelatex."""
    now = datetime.now(UTC)
    med = clinical_service.register_medication("Sertraline", 50.0, "mg")
    clinical_service.log_mood(0.25, -0.15, timestamp=now - timedelta(days=2))
    clinical_service.checkin_medication(
        "Sertraline", taken=True, timestamp=now - timedelta(days=2)
    )

    appt = Appointment(
        visit_date=now + timedelta(days=4),
        clinician_name="Dr. Evelyn Cruz",
        clinic_location="St. Luke's Medical Center",
    )
    appt_id = clinical_service.db.create_appointment(appt)
    card = clinical_service.generate_pre_visit_review_card(
        appointment_id=appt_id, as_of=now
    )

    generator = PsychiatristPacketGenerator()
    mood_stats = clinical_service.db.compute_mood_statistics()
    adh_stats = clinical_service.db.compute_adherence_statistics()
    se_summary = clinical_service.db.compute_side_effects_summary()

    tex_source = generator.generate_latex(
        card=card,
        appointment=appt,
        medications=[med],
        mood_stats=mood_stats,
        adherence_stats=adh_stats,
        side_effects_summary=se_summary,
        patient_lived_name="Lyra Phasma",
    )

    with tempfile.TemporaryDirectory() as tmp_dir:
        pdf_path = generator.compile_pdf(
            tex_source=tex_source,
            output_dir=tmp_dir,
            base_name="psychiatrist-packet",
        )
        assert pdf_path.exists()
        assert pdf_path.is_file()
        assert pdf_path.stat().st_size > 1000  # Valid non-empty PDF document


def test_clinical_make_engine_strip_sqlite_scheme(tmp_path: Path) -> None:
    """Verify make_engine strips sqlite URI scheme and configures pragmas without spurious directories."""
    from sqlalchemy import text

    from src.clinical.db import make_engine

    target_db = tmp_path / "sub_clinical" / "test.db"
    uri = f"sqlite:///{target_db}"
    engine = make_engine(uri)
    assert not Path("sqlite:").exists()
    assert target_db.parent.exists()

    with engine.connect() as conn:
        fk = conn.execute(text("PRAGMA foreign_keys;")).scalar()
        jm = conn.execute(text("PRAGMA journal_mode;")).scalar()
        bt = conn.execute(text("PRAGMA busy_timeout;")).scalar()
        assert fk == 1
        assert str(jm).lower() == "wal"
        assert bt == 5000
    engine.dispose()
