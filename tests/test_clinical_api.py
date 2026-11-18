"""API and persistence tests for Pebble Clinical (LIFE-02A): F1-F8 routes, R1 edit log, R2 packet.

Test data uses neutral placeholder values only. No real patient data and no seed credentials
are used, because the clinical routes do not implement auth (Pebble F9 is not ported).
"""

from __future__ import annotations

import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.clinical import ClinicalDatabase
from src.clinical.routes import attach_clinical

TEST_USER_SUB = "test-user-sub-a"


@pytest.fixture
def app(tmp_path: Path) -> FastAPI:
    fastapi_app = FastAPI()
    attach_clinical(fastapi_app, db_path=tmp_path / "clinical.db")
    return fastapi_app


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app, headers={"X-Authentik-Sub": TEST_USER_SUB})


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def test_missing_authentik_sub_fails_closed(app: FastAPI) -> None:
    anonymous = TestClient(app)
    assert anonymous.get("/api/v1/clinical/moods").status_code == 401
    assert anonymous.post("/api/v1/clinical/moods", json={"valence": 0.0, "arousal": 0.0}).status_code == 401
    assert anonymous.get("/api/v1/clinical/medications").status_code == 401


def test_blank_authentik_sub_fails_closed(app: FastAPI) -> None:
    blank = TestClient(app, headers={"X-Authentik-Sub": "   "})
    assert blank.get("/api/v1/clinical/moods").status_code == 401


def test_user_a_cannot_read_user_b_rows(app: FastAPI) -> None:
    user_a = TestClient(app, headers={"X-Authentik-Sub": "user-a"})
    user_b = TestClient(app, headers={"X-Authentik-Sub": "user-b"})

    created = user_a.post("/api/v1/clinical/moods", json={"valence": 0.2, "arousal": 0.2, "note": "a only"})
    assert created.status_code == 201
    med = user_a.post(
        "/api/v1/clinical/medications",
        json={"name": "placeholder-med", "dosage_amount": 1, "dosage_unit": "mg"},
    )
    assert med.status_code == 201
    appt = user_a.post(
        "/api/v1/clinical/appointments",
        json={"visit_date": _iso(datetime.now(UTC) + timedelta(days=4)), "clinician_name": "Placeholder Clinician"},
    )
    assert appt.status_code == 201
    appt_id = appt.json()["appointment_id"]
    card = user_a.post(f"/api/v1/clinical/appointments/{appt_id}/review-card")
    assert card.status_code == 201
    card_id = card.json()["card_id"]

    assert len(user_a.get("/api/v1/clinical/moods").json()) == 1
    assert user_b.get("/api/v1/clinical/moods").json() == []
    assert user_b.get("/api/v1/clinical/medications").json() == []
    assert user_b.get(f"/api/v1/clinical/appointments/{appt_id}/pre-visit-status").status_code == 404
    assert user_b.get(f"/api/v1/clinical/review-cards/{card_id}").status_code == 404
    assert user_b.post(f"/api/v1/clinical/review-cards/{card_id}/packet/latex").status_code == 404
    assert user_b.get("/api/v1/clinical/appointments").json() == []


def test_mood_routes_roundtrip(client: TestClient) -> None:
    now = datetime.now(UTC)
    created = client.post("/api/v1/clinical/moods", json={"valence": 0.4, "arousal": 0.1, "timestamp": _iso(now - timedelta(days=1))})
    assert created.status_code == 201
    assert created.json()["emotion_label"] is not None

    listed = client.get("/api/v1/clinical/moods")
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert client.get("/api/v1/clinical/moods/latest").json()["valence"] == pytest.approx(0.4)


def test_mood_rejects_out_of_range(client: TestClient) -> None:
    assert client.post("/api/v1/clinical/moods", json={"valence": 2.0, "arousal": 0.0}).status_code == 422


def test_empty_states_are_neutral(client: TestClient) -> None:
    assert client.get("/api/v1/clinical/moods").json() == []
    assert client.get("/api/v1/clinical/moods/latest").json() is None
    assert client.get("/api/v1/clinical/medications/logs/latest").json() is None


def test_adherence_day_view_and_backdating(client: TestClient) -> None:
    client.post("/api/v1/clinical/medications", json={"name": "Placeholder A", "dosage_amount": 10, "dosage_unit": "mg"})
    yesterday = datetime.now(UTC) - timedelta(days=1)
    client.post("/api/v1/clinical/medications/logs", json={"medication_name": "Placeholder A", "taken": True, "timestamp": _iso(yesterday)})

    assert len(client.get("/api/v1/clinical/medications/logs").json()) == 1
    day_rows = client.get(f"/api/v1/clinical/medications/logs/{yesterday.date().isoformat()}").json()
    assert len(day_rows) == 1
    assert client.get(f"/api/v1/clinical/medications/logs/{datetime.now(UTC).date().isoformat()}").json() == []


def test_medication_unit_validation(client: TestClient) -> None:
    bad = client.post("/api/v1/clinical/medications", json={"name": "X", "dosage_amount": 1, "dosage_unit": "furlongs"})
    assert bad.status_code == 422


def test_side_effects_matrix_retrieve(client: TestClient) -> None:
    client.post("/api/v1/clinical/side-effects/new", json={"medications": ["Placeholder A", "Placeholder B"], "side_effects_text": "dry mouth"})
    client.post("/api/v1/clinical/side-effects/new", json={"medications": ["Placeholder B"], "side_effects_text": "headache"})

    only_a = client.post("/api/v1/clinical/side-effects/retrieve", json={"medications": ["Placeholder A"]}).json()
    assert [row["side_effects_text"] for row in only_a] == ["dry mouth"]
    assert len(client.post("/api/v1/clinical/side-effects/retrieve", json={}).json()) == 2


def test_energy_sleep_routes(client: TestClient) -> None:
    created = client.post("/api/v1/clinical/energy-sleep", json={"energy_level": 0.6, "sleep_hours": 7.5})
    assert created.status_code == 201
    assert client.get("/api/v1/clinical/energy-sleep/latest").json()["sleep_hours"] == pytest.approx(7.5)


def test_stats_and_csv_export(client: TestClient) -> None:
    client.post("/api/v1/clinical/moods", json={"valence": 0.2, "arousal": 0.0})
    stats = client.get("/api/v1/clinical/stats/mood").json()
    assert stats["record_count"] == 1
    assert stats["source_citation"]["table_source"] == "mood_logs"

    csv_resp = client.post("/api/v1/clinical/export/csv/mood")
    assert csv_resp.status_code == 200
    assert csv_resp.text.splitlines()[0] == "timestamp,valence,arousal,emotion_label,note"


def test_appointment_and_review_card_edit_log(client: TestClient) -> None:
    now = datetime.now(UTC)
    client.post("/api/v1/clinical/moods", json={"valence": 0.3, "arousal": 0.1, "timestamp": _iso(now - timedelta(days=2))})
    appt = client.post(
        "/api/v1/clinical/appointments",
        json={"visit_date": _iso(now + timedelta(days=4)), "clinician_name": "Placeholder Clinician"},
    ).json()
    assert appt["clinician_title"] == "Psychiatrist"

    status = client.get(f"/api/v1/clinical/appointments/{appt['appointment_id']}/pre-visit-status").json()
    assert status["window_min_days"] == 3
    assert status["window_max_days"] == 5

    card = client.post(f"/api/v1/clinical/appointments/{appt['appointment_id']}/review-card").json()
    field = card["fields"][0]
    original = field["original_value"]

    edited = client.patch(
        f"/api/v1/clinical/review-cards/{card['card_id']}/fields/{field['field_id']}",
        json={"new_value": 0.55, "annotation": "Entered by hand from notes"},
    ).json()
    edited_field = next(f for f in edited["fields"] if f["field_id"] == field["field_id"])
    assert edited_field["original_value"] == original
    assert edited_field["edited_value"] == 0.55
    assert edited_field["is_edited"] is True

    log = client.get(f"/api/v1/clinical/review-cards/{card['card_id']}/edits").json()
    assert len(log) == 1
    assert log[0]["previous_value"] == original
    assert log[0]["new_value"] == 0.55


def test_edit_rejects_guilt_copy(client: TestClient) -> None:
    now = datetime.now(UTC)
    appt = client.post(
        "/api/v1/clinical/appointments",
        json={"visit_date": _iso(now + timedelta(days=4)), "clinician_name": "Placeholder Clinician"},
    ).json()
    card = client.post(f"/api/v1/clinical/appointments/{appt['appointment_id']}/review-card").json()
    field_id = card["fields"][0]["field_id"]
    resp = client.patch(
        f"/api/v1/clinical/review-cards/{card['card_id']}/fields/{field_id}",
        json={"new_value": 0.1, "annotation": "you missed a day"},
    )
    assert resp.status_code == 422


def test_zero_streak_and_no_shame_rejected_across_api_endpoints(client: TestClient) -> None:
    """Verify zero-streak and no-shame assertions are enforced across all clinical API endpoints."""
    # Mood note with streak
    assert client.post("/api/v1/clinical/moods", json={"valence": 0.0, "arousal": 0.0, "note": "Keep up your streak"}).status_code == 422

    # Medication adherence note with shame/unproductive
    assert client.post("/api/v1/clinical/medications/logs", json={"medication_name": "TestMed", "taken": False, "side_effects_note": "unproductive day"}).status_code == 422

    # Side effect journal text with guilt
    assert client.post("/api/v1/clinical/side-effects/new", json={"medications": ["TestMed"], "side_effects_text": "broken streak caused anxiety"}).status_code == 422

    # Energy and sleep notes with penalty
    assert client.post("/api/v1/clinical/energy-sleep", json={"notes": "inactivity penalty applied"}).status_code == 422

    # Review card annotations with shame
    now = datetime.now(UTC)
    appt = client.post("/api/v1/clinical/appointments", json={"visit_date": _iso(now + timedelta(days=4)), "clinician_name": "Dr. Cruz"}).json()
    card = client.post(f"/api/v1/clinical/appointments/{appt['appointment_id']}/review-card").json()
    assert client.patch(f"/api/v1/clinical/review-cards/{card['card_id']}/annotations", json={"annotations": "Total failure to maintain routine"}).status_code == 422


def test_pre_visit_window_boundary_api(client: TestClient) -> None:
    """Test 3-5 day pre-visit packet window status over API."""
    now = datetime.now(UTC)
    # Appointment in 4 days (within 3-5 day window)
    appt = client.post("/api/v1/clinical/appointments", json={"visit_date": _iso(now + timedelta(days=4)), "clinician_name": "Dr. Cruz"}).json()
    status_in = client.get(f"/api/v1/clinical/appointments/{appt['appointment_id']}/pre-visit-status?as_of={_iso(now)}").json()
    assert status_in["in_pre_visit_window"] is True

    # Check at 2 days prior (outside 3-5 window)
    status_too_close = client.get(f"/api/v1/clinical/appointments/{appt['appointment_id']}/pre-visit-status?as_of={_iso(now + timedelta(days=2))}").json()
    assert status_too_close["in_pre_visit_window"] is False

    # Check at 6 days prior (outside 3-5 window)
    status_too_early = client.get(f"/api/v1/clinical/appointments/{appt['appointment_id']}/pre-visit-status?as_of={_iso(now - timedelta(days=2))}").json()
    assert status_too_early["in_pre_visit_window"] is False


def test_packet_latex_a4_and_letter(client: TestClient) -> None:
    now = datetime.now(UTC)
    appt = client.post(
        "/api/v1/clinical/appointments",
        json={"visit_date": _iso(now + timedelta(days=4)), "clinician_name": "Placeholder Clinician"},
    ).json()
    card = client.post(f"/api/v1/clinical/appointments/{appt['appointment_id']}/review-card").json()
    url = f"/api/v1/clinical/review-cards/{card['card_id']}/packet/latex"

    a4 = client.post(url)
    assert a4.status_code == 200
    assert r"\documentclass[11pt,a4paper]{article}" in a4.text

    letter = client.post(url, params={"paper_size": "letter"})
    assert letter.status_code == 200
    assert r"\documentclass[11pt,letterpaper]{article}" in letter.text

    assert client.post(url, params={"paper_size": "a5"}).status_code == 422


def test_packet_latex_omits_redacted_fields(client: TestClient) -> None:
    now = datetime.now(UTC)
    appt = client.post(
        "/api/v1/clinical/appointments",
        json={"visit_date": _iso(now + timedelta(days=4)), "clinician_name": "Placeholder Clinician"},
    ).json()
    card = client.post(f"/api/v1/clinical/appointments/{appt['appointment_id']}/review-card").json()
    field_id = card["fields"][0]["field_id"]
    client.post(f"/api/v1/clinical/review-cards/{card['card_id']}/fields/{field_id}/redact", json={"redact": True})
    tex = client.post(f"/api/v1/clinical/review-cards/{card['card_id']}/packet/latex").text
    assert card["fields"][0]["label"] not in tex


@pytest.mark.skipif(shutil.which("latexmk") is None or shutil.which("xelatex") is None, reason="needs latexmk and xelatex")
def test_packet_pdf_compiles(client: TestClient) -> None:
    now = datetime.now(UTC)
    appt = client.post(
        "/api/v1/clinical/appointments",
        json={"visit_date": _iso(now + timedelta(days=4)), "clinician_name": "Placeholder Clinician"},
    ).json()
    card = client.post(f"/api/v1/clinical/appointments/{appt['appointment_id']}/review-card").json()
    resp = client.post(f"/api/v1/clinical/review-cards/{card['card_id']}/packet/pdf", params={"paper_size": "letter"})
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content.startswith(b"%PDF")


def test_visit_packet_unknown_appointment_is_404(client: TestClient) -> None:
    res = client.post("/api/v1/clinical/visit-packet/generate", json={"appointment_id": "missing"})
    assert res.status_code == 404
    assert client.get("/api/v1/clinical/visit-packet/missing/pdf").status_code == 404


def test_visit_packet_pdf_get_requires_existing_card(client: TestClient) -> None:
    now = datetime.now(UTC)
    appt = client.post(
        "/api/v1/clinical/appointments",
        json={"visit_date": _iso(now + timedelta(days=4)), "clinician_name": "Placeholder Clinician"},
    ).json()
    assert client.get(f"/api/v1/clinical/visit-packet/{appt['appointment_id']}/pdf").status_code == 404


def test_visit_packet_rejects_bad_paper_size(client: TestClient) -> None:
    assert client.post(
        "/api/v1/clinical/visit-packet/generate",
        json={"appointment_id": "x", "paper_size": "a5"},
    ).status_code == 422


@pytest.mark.skipif(shutil.which("latexmk") is None or shutil.which("xelatex") is None, reason="needs latexmk and xelatex")
def test_visit_packet_generate_and_fetch_pdf(client: TestClient) -> None:
    now = datetime.now(UTC)
    appt = client.post(
        "/api/v1/clinical/appointments",
        json={"visit_date": _iso(now + timedelta(days=4)), "clinician_name": "Placeholder Clinician"},
    ).json()
    appt_id = appt["appointment_id"]
    generated = client.post("/api/v1/clinical/visit-packet/generate", json={"appointment_id": appt_id})
    assert generated.status_code == 200
    assert generated.content.startswith(b"%PDF")
    fetched = client.get(f"/api/v1/clinical/visit-packet/{appt_id}/pdf")
    assert fetched.status_code == 200
    assert fetched.content.startswith(b"%PDF")


def test_migration_creates_tables_without_raw_ddl(tmp_path: Path) -> None:
    db = ClinicalDatabase(tmp_path / "migrated.db")
    try:
        from sqlalchemy import inspect

        names = set(inspect(db.engine).get_table_names())
        assert {"medications", "mood_logs", "review_card_edit_logs", "review_cards"} <= names
    finally:
        db.close()


def test_oidc_sub_validation_rejects_malformed_subjects(app: FastAPI) -> None:
    for bad_sub in ["user\nname", "user\rname", "user\x00name", "../escape", "user' OR '1'='1"]:
        c = TestClient(app, headers={"X-Authentik-Sub": bad_sub})
        assert c.get("/api/v1/clinical/moods").status_code == 401


def test_oidc_bearer_token_validation(app: FastAPI) -> None:
    app.state.api_key = "secret-key"
    c_good = TestClient(app, headers={"X-Authentik-Sub": "valid-sub", "Authorization": "Bearer secret-key"})
    assert c_good.get("/api/v1/clinical/moods").status_code == 200

    c_bad = TestClient(app, headers={"X-Authentik-Sub": "valid-sub", "Authorization": "Bearer wrong-key"})
    assert c_bad.get("/api/v1/clinical/moods").status_code == 401


def test_utc_normalization_in_timezone_ranges(client: TestClient) -> None:
    from datetime import timezone
    tz_p8 = timezone(timedelta(hours=8))
    # 08:30 UTC+8 is 00:30 UTC
    start_tz = datetime(2026, 11, 18, 8, 30, 0, tzinfo=tz_p8)
    t_utc = datetime(2026, 11, 18, 1, 0, 0, tzinfo=UTC)

    client.post("/api/v1/clinical/moods", json={"valence": 0.5, "arousal": 0.0, "timestamp": _iso(t_utc)})
    logs = client.get("/api/v1/clinical/moods", params={"start_date": _iso(start_tz)}).json()
    assert len(logs) == 1
    assert logs[0]["valence"] == pytest.approx(0.5)


def test_cross_tenant_review_card_collision_prevention(tmp_path: Path) -> None:
    from src.clinical.models import Appointment, WhiskerWorkReviewCard

    db = ClinicalDatabase(tmp_path / "collision.db")
    try:
        now = datetime.now(UTC)
        appt_a = Appointment(appointment_id="appt-1", user_id="user_a", visit_date=now, clinician_name="Dr. A")
        appt_b = Appointment(appointment_id="appt-2", user_id="user_b", visit_date=now, clinician_name="Dr. B")
        db.create_appointment(appt_a, user_id="user_a")
        db.create_appointment(appt_b, user_id="user_b")

        card = WhiskerWorkReviewCard(
            card_id="shared-card-id",
            user_id="user_a",
            appointment_id="appt-1",
            title="Card A",
        )
        db.save_review_card(card, user_id="user_a")

        # User B attempting to save a colliding card_id must be refused
        colliding = WhiskerWorkReviewCard(
            card_id="shared-card-id",
            user_id="user_b",
            appointment_id="appt-2",
            title="Card B",
        )
        with pytest.raises(PermissionError, match="Cross-tenant access denied"):
            db.save_review_card(colliding, user_id="user_b")
    finally:
        db.close()


