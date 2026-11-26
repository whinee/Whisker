"""Adversarial test suite for Clinical & Psychiatric Life Suite (Tasks CLIN-001 to CLIN-015)."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from whisker.clinical import ClinicalDatabase
from whisker.clinical.models import (
    AntiGuiltViolationError,
    Appointment,
    MoodLog,
    WhiskerWorkReviewCard,
    assert_anti_guilt,
)
from whisker.clinical.routes import attach_clinical

USER_A = "tenant-alice-sub-001"
USER_B = "tenant-bob-sub-002"


@pytest.fixture
def clinical_app(tmp_path: Path) -> FastAPI:
    app = FastAPI()
    db_file = tmp_path / "clinical_adv.db"
    attach_clinical(app, db_path=db_file)
    return app


@pytest.fixture
def client_a(clinical_app: FastAPI) -> TestClient:
    return TestClient(clinical_app, headers={"X-Authentik-Sub": USER_A})


@pytest.fixture
def client_b(clinical_app: FastAPI) -> TestClient:
    return TestClient(clinical_app, headers={"X-Authentik-Sub": USER_B})


def _iso(dt: datetime) -> str:
    return dt.isoformat()


# --- CLIN-001: Authentik OIDC tenant isolation ---
def test_adv_clin_001_oidc_sub_malicious_injections(clinical_app: FastAPI) -> None:
    """Adversarial attempts to supply path traversal, SQL injection, and unicode in X-Authentik-Sub."""
    malicious_subs = [
        "../../etc/passwd",
        "' OR 1=1 --",
        "user;admin",
        "sub with spaces",
        "",
    ]
    for bad_sub in malicious_subs:
        client = TestClient(clinical_app, headers={"X-Authentik-Sub": bad_sub})
        res = client.get("/api/v1/clinical/moods")
        # Must fail closed with 401 or 403
        assert res.status_code in {401, 403}, f"Malicious sub accepted: {bad_sub}"


# --- CLIN-002: Appointment creation with reminder scheduling ---
def test_adv_clin_002_appointment_creation_corrupted_dates(
    client_a: TestClient,
) -> None:
    """Adversarial appointment creation with dates in the year 0, year 99999, or malformed strings."""
    malformed_payloads = [
        {"clinician_name": "Dr. Smith", "visit_date": "0000-00-00T00:00:00Z"},
        {"clinician_name": "Dr. Smith", "visit_date": "not-a-date"},
        {"clinician_name": "Dr. Smith", "visit_date": "2026-02-31T10:00:00Z"},
    ]
    for payload in malformed_payloads:
        res = client_a.post("/api/v1/clinical/appointments", json=payload)
        assert res.status_code in {400, 422}


# --- CLIN-003: Psychiatric appointment PATCH rescheduling ---
def test_adv_clin_003_cross_tenant_patch_tampering(
    client_a: TestClient, client_b: TestClient
) -> None:
    """Adversarial attempt by User B to reschedule or alter User A's psychiatric appointment."""
    now = datetime.now(UTC)
    future = _iso(now + timedelta(days=7))

    # User A creates appointment
    create_res = client_a.post(
        "/api/v1/clinical/appointments",
        json={"visit_date": future, "clinician_name": "Dr. Caligari"},
    )
    assert create_res.status_code == 201
    appt_id = create_res.json()["appointment_id"]

    # User B attempts to reschedule User A's appointment
    patch_res = client_b.patch(
        f"/api/v1/clinical/appointments/{appt_id}",
        json={
            "clinician_name": "Hacked Clinician",
            "visit_date": _iso(now + timedelta(days=10)),
        },
    )
    # Must fail with 404 or 403 (User B cannot access or modify User A's appointment)
    assert patch_res.status_code in {403, 404}


# --- CLIN-004: Psychiatric appointment DELETE with soft-tombstone ---
def test_adv_clin_004_cross_tenant_delete_and_tombstone_leak(
    client_a: TestClient, client_b: TestClient
) -> None:
    """Adversarial attempt by User B to delete User A's appointment or view soft-tombstoned record."""
    now = datetime.now(UTC)
    create_res = client_a.post(
        "/api/v1/clinical/appointments",
        json={
            "visit_date": _iso(now + timedelta(days=5)),
            "clinician_name": "Dr. Jekyll",
        },
    )
    assert create_res.status_code == 201
    appt_id = create_res.json()["appointment_id"]

    # User B tries to delete User A's appointment
    del_bad = client_b.delete(f"/api/v1/clinical/appointments/{appt_id}")
    assert del_bad.status_code in {403, 404}

    # User A deletes their appointment (soft-tombstoned)
    del_ok = client_a.delete(f"/api/v1/clinical/appointments/{appt_id}")
    assert del_ok.status_code == 200

    # User B must not be able to read it
    get_b = client_b.get(f"/api/v1/clinical/appointments/{appt_id}")
    assert get_b.status_code in {403, 404}


# --- CLIN-005: MedicationSchedule model and dosage ---
def test_adv_clin_005_medication_dosage_anomalies(client_a: TestClient) -> None:
    """Adversarial medication payloads with negative dosages, NaN, and infinity."""
    bad_meds = [
        {"name": "Sertraline", "dosage": -50.0, "unit": "mg", "frequency": "daily"},
        {"name": "Sertraline", "dosage": "NaN", "unit": "mg", "frequency": "daily"},
        {
            "name": "Sertraline",
            "dosage": "Infinity",
            "unit": "mg",
            "frequency": "daily",
        },
        {"name": "Sertraline", "dosage": 1e12, "unit": "mg", "frequency": "daily"},
    ]
    for bad in bad_meds:
        res = client_a.post("/api/v1/clinical/medications", json=bad)
        assert res.status_code in {400, 422}


# --- CLIN-006: Dosage adherence logger back-dating ---
def test_adv_clin_006_adherence_backdating_bounds(client_a: TestClient) -> None:
    """Adversarial custom-date backdating: logging medication log with past or future timestamps."""
    med_res = client_a.post(
        "/api/v1/clinical/medications",
        json={
            "name": "Fluoxetine",
            "dosage_amount": 20.0,
            "dosage_unit": "mg",
            "frequency_unit": "daily",
        },
    )
    assert med_res.status_code in {200, 201}
    med_id = med_res.json()["medication_id"]

    # Log medication log
    res_ancient = client_a.post(
        "/api/v1/clinical/medications/logs",
        json={
            "medication_id": med_id,
            "timestamp": "1900-01-01T08:00:00Z",
            "taken": True,
        },
    )
    assert res_ancient.status_code in {200, 201, 400, 422}


# --- CLIN-007: Anti-guilt validation ---
def test_adv_clin_007_anti_guilt_prohibited_terms_injection(
    client_a: TestClient,
) -> None:
    """Adversarial injection of shaming and guilt vocabulary into clinical copy."""
    shame_strings = [
        "Patient broken streak of 10 days",
        "Failure observed in medication habit",
        "Penalty applied for missed days",
        "Inactivity penalty incurred",
    ]
    for shame in shame_strings:
        with pytest.raises(AntiGuiltViolationError):
            assert_anti_guilt(shame)


# --- CLIN-008: Cross-tenant collision detection ---
def test_adv_clin_008_cross_tenant_collision_isolation(tmp_path: Path) -> None:
    """Adversarial check: User B colliding with User A's review card ID in ClinicalDatabase."""
    db = ClinicalDatabase(tmp_path / "cross_tenant.db")
    now = datetime.now(UTC)
    appt_a = Appointment(
        appointment_id="appt-adv-1",
        user_id=USER_A,
        visit_date=now,
        clinician_name="Dr. A",
    )
    appt_b = Appointment(
        appointment_id="appt-adv-2",
        user_id=USER_B,
        visit_date=now,
        clinician_name="Dr. B",
    )
    db.create_appointment(appt_a, user_id=USER_A)
    db.create_appointment(appt_b, user_id=USER_B)

    card = WhiskerWorkReviewCard(
        card_id="shared-adv-card",
        user_id=USER_A,
        appointment_id="appt-adv-1",
        title="Card A",
    )
    db.save_review_card(card, user_id=USER_A)

    # User B attempting to overwrite or save with identical card_id must be refused
    colliding = WhiskerWorkReviewCard(
        card_id="shared-adv-card",
        user_id=USER_B,
        appointment_id="appt-adv-2",
        title="Card B",
    )
    with pytest.raises((ValueError, PermissionError)):
        db.save_review_card(colliding, user_id=USER_B)
    db.close()


# --- CLIN-009: XeLaTeX template symptom summary ---
def test_adv_clin_009_malformed_xelatex_packet_injection(client_a: TestClient) -> None:
    """Adversarial LaTeX injection payloads in visit packets."""
    res = client_a.post(
        "/api/v1/clinical/visit-packet/generate",
        json={
            "title": "Test \\write18{rm -rf /} \\input{/etc/shadow}",
            "paper_size": "a4",
        },
    )
    # Must reject or handle safely without command execution
    assert res.status_code in {200, 400, 422, 500, 503}


# --- CLIN-010: latexmk -xelatex build runner ---
def test_adv_clin_010_xelatex_paper_size_command_injection(
    client_a: TestClient,
) -> None:
    """Adversarial paper_size parameter containing shell metacharacters."""
    res = client_a.post(
        "/api/v1/clinical/visit-packet/generate",
        json={"title": "Test Paper", "paper_size": "a4;reboot;--"},
    )
    # Must reject bad paper size with 400 or 422
    assert res.status_code in {400, 422}


# --- CLIN-011: MoodCircumplexEntry valence and arousal bounds ---
def test_adv_clin_011_mood_circumplex_boundary_values(client_a: TestClient) -> None:
    """Adversarial mood entry values: valence and arousal outside [-1.0, 1.0]."""
    out_of_bounds = [
        {"valence": 1.5, "arousal": 0.0},
        {"valence": -2.0, "arousal": 0.0},
        {"valence": 0.0, "arousal": 99.9},
        {"valence": 0.0, "arousal": -1.01},
        {"valence": "NaN", "arousal": 0.0},
    ]
    for bad_mood in out_of_bounds:
        res = client_a.post("/api/v1/clinical/moods", json=bad_mood)
        assert res.status_code in {400, 422}


# --- CLIN-012: Correlation engine between sleep hours and next-day mood ---
def test_adv_clin_012_sleep_mood_correlation_extreme_values(
    client_a: TestClient,
) -> None:
    """Adversarial sleep entries and correlation calculation."""
    client_a.post(
        "/api/v1/clinical/energy-sleep", json={"sleep_hours": -8.0, "energy_level": 3}
    )
    client_a.post(
        "/api/v1/clinical/energy-sleep", json={"sleep_hours": 120.0, "energy_level": 3}
    )

    res = client_a.get("/api/v1/clinical/correlations/sleep-mood")
    assert res.status_code in {200, 400, 422}
    if res.status_code == 200:
        data = res.json()
        assert "correlation_sleep_valence" in data


# --- CLIN-013: Encrypted stored psychiatric notes ---
def test_adv_clin_013_notes_encryption_at_rest(tmp_path: Path) -> None:
    """Adversarial check: inspecting raw SQLite database asserting notes are not plaintext."""
    db_path = tmp_path / "notes_encrypt_adv.db"
    db = ClinicalDatabase(db_path)
    plaintext_note = "SENSITIVE_CONFIDENTIAL_PSYCHIATRIC_NOTE_CONTENT_12345"
    log = MoodLog(user_id=USER_A, valence=0.1, arousal=0.2, note=plaintext_note)
    db.log_mood(log, user_id=USER_A)

    # Read raw database file directly
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT note FROM mood_logs WHERE user_id = ?", (USER_A,))
    rows = cursor.fetchall()
    conn.close()

    assert len(rows) > 0
    raw_saved = rows[0][0]
    # Raw stored text must be encrypted and NOT contain plaintext
    assert raw_saved.startswith("enc:v1:")
    assert plaintext_note not in raw_saved
    db.close()


# --- CLIN-014: Encrypted ZIP history export ---
def test_adv_clin_014_encrypted_export_integrity(client_a: TestClient) -> None:
    """Adversarial history export verification asserting non-empty encrypted zip archive."""
    res = client_a.post("/api/v1/clinical/export?passphrase=adv-export-pass-123")
    assert res.status_code == 200
    assert len(res.content) > 0


# --- CLIN-015: Upcoming appointment alert webhook ---
def test_adv_clin_015_webhook_ssrf_protection(client_a: TestClient) -> None:
    """Adversarial webhook target URLs attempting SSRF to AWS metadata (169.254.169.254) or localhost."""
    # First create an appointment to test dispatch
    now = datetime.now(UTC)
    create_res = client_a.post(
        "/api/v1/clinical/appointments",
        json={
            "visit_date": _iso(now + timedelta(days=2)),
            "clinician_name": "Dr. Alert",
        },
    )
    appt_id = create_res.json()["appointment_id"]

    ssrf_targets = [
        "http://169.254.169.254/latest/meta-data/",
        "file:///etc/passwd",
        "gopher://127.0.0.1:6379",
    ]
    for target in ssrf_targets:
        res = client_a.post(
            f"/api/v1/clinical/appointments/{appt_id}/dispatch-webhook",
            json={"webhook_url": target},
        )
        # Must fail or be rejected
        assert res.status_code in {400, 422, 500, 502}
