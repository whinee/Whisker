"""API and persistence tests for Pebble Clinical (LIFE-02A): F1-F8 routes, R1 edit log, R2 packet.

Test data uses neutral placeholder values only. No real patient data and no seed credentials
are used, because the clinical routes do not implement auth (Pebble F9 is not ported).
"""

from __future__ import annotations

import base64
import json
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
    assert (
        anonymous.post(
            "/api/v1/clinical/moods", json={"valence": 0.0, "arousal": 0.0}
        ).status_code
        == 401
    )
    assert anonymous.get("/api/v1/clinical/medications").status_code == 401


def test_blank_authentik_sub_fails_closed(app: FastAPI) -> None:
    blank = TestClient(app, headers={"X-Authentik-Sub": "   "})
    assert blank.get("/api/v1/clinical/moods").status_code == 401


def test_user_a_cannot_read_user_b_rows(app: FastAPI) -> None:
    user_a = TestClient(app, headers={"X-Authentik-Sub": "user-a"})
    user_b = TestClient(app, headers={"X-Authentik-Sub": "user-b"})

    created = user_a.post(
        "/api/v1/clinical/moods",
        json={"valence": 0.2, "arousal": 0.2, "note": "a only"},
    )
    assert created.status_code == 201
    med = user_a.post(
        "/api/v1/clinical/medications",
        json={"name": "placeholder-med", "dosage_amount": 1, "dosage_unit": "mg"},
    )
    assert med.status_code == 201
    appt = user_a.post(
        "/api/v1/clinical/appointments",
        json={
            "visit_date": _iso(datetime.now(UTC) + timedelta(days=4)),
            "clinician_name": "Placeholder Clinician",
        },
    )
    assert appt.status_code == 201
    appt_id = appt.json()["appointment_id"]
    card = user_a.post(f"/api/v1/clinical/appointments/{appt_id}/review-card")
    assert card.status_code == 201
    card_id = card.json()["card_id"]

    assert len(user_a.get("/api/v1/clinical/moods").json()) == 1
    assert user_b.get("/api/v1/clinical/moods").json() == []
    assert user_b.get("/api/v1/clinical/medications").json() == []
    assert (
        user_b.get(
            f"/api/v1/clinical/appointments/{appt_id}/pre-visit-status"
        ).status_code
        == 404
    )
    assert user_b.get(f"/api/v1/clinical/review-cards/{card_id}").status_code == 404
    assert (
        user_b.post(f"/api/v1/clinical/review-cards/{card_id}/packet/latex").status_code
        == 404
    )
    assert user_b.get("/api/v1/clinical/appointments").json() == []


def test_mood_routes_roundtrip(client: TestClient) -> None:
    now = datetime.now(UTC)
    created = client.post(
        "/api/v1/clinical/moods",
        json={
            "valence": 0.4,
            "arousal": 0.1,
            "timestamp": _iso(now - timedelta(days=1)),
        },
    )
    assert created.status_code == 201
    assert created.json()["emotion_label"] is not None

    listed = client.get("/api/v1/clinical/moods")
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert client.get("/api/v1/clinical/moods/latest").json()[
        "valence"
    ] == pytest.approx(0.4)


def test_mood_rejects_out_of_range(client: TestClient) -> None:
    assert (
        client.post(
            "/api/v1/clinical/moods", json={"valence": 2.0, "arousal": 0.0}
        ).status_code
        == 422
    )


def test_empty_states_are_neutral(client: TestClient) -> None:
    assert client.get("/api/v1/clinical/moods").json() == []
    assert client.get("/api/v1/clinical/moods/latest").json() is None
    assert client.get("/api/v1/clinical/medications/logs/latest").json() is None


def test_adherence_day_view_and_backdating(client: TestClient) -> None:
    client.post(
        "/api/v1/clinical/medications",
        json={"name": "Placeholder A", "dosage_amount": 10, "dosage_unit": "mg"},
    )
    yesterday = datetime.now(UTC) - timedelta(days=1)
    client.post(
        "/api/v1/clinical/medications/logs",
        json={
            "medication_name": "Placeholder A",
            "taken": True,
            "timestamp": _iso(yesterday),
        },
    )

    assert len(client.get("/api/v1/clinical/medications/logs").json()) == 1
    day_rows = client.get(
        f"/api/v1/clinical/medications/logs/{yesterday.date().isoformat()}"
    ).json()
    assert len(day_rows) == 1
    assert (
        client.get(
            f"/api/v1/clinical/medications/logs/{datetime.now(UTC).date().isoformat()}"
        ).json()
        == []
    )


def test_medication_unit_validation(client: TestClient) -> None:
    bad = client.post(
        "/api/v1/clinical/medications",
        json={"name": "X", "dosage_amount": 1, "dosage_unit": "furlongs"},
    )
    assert bad.status_code == 422


def test_side_effects_matrix_retrieve(client: TestClient) -> None:
    client.post(
        "/api/v1/clinical/side-effects/new",
        json={
            "medications": ["Placeholder A", "Placeholder B"],
            "side_effects_text": "dry mouth",
        },
    )
    client.post(
        "/api/v1/clinical/side-effects/new",
        json={"medications": ["Placeholder B"], "side_effects_text": "headache"},
    )

    only_a = client.post(
        "/api/v1/clinical/side-effects/retrieve",
        json={"medications": ["Placeholder A"]},
    ).json()
    assert [row["side_effects_text"] for row in only_a] == ["dry mouth"]
    assert (
        len(client.post("/api/v1/clinical/side-effects/retrieve", json={}).json()) == 2
    )


def test_energy_sleep_routes(client: TestClient) -> None:
    created = client.post(
        "/api/v1/clinical/energy-sleep", json={"energy_level": 0.6, "sleep_hours": 7.5}
    )
    assert created.status_code == 201
    assert client.get("/api/v1/clinical/energy-sleep/latest").json()[
        "sleep_hours"
    ] == pytest.approx(7.5)


def test_stats_and_csv_export(client: TestClient) -> None:
    client.post("/api/v1/clinical/moods", json={"valence": 0.2, "arousal": 0.0})
    stats = client.get("/api/v1/clinical/stats/mood").json()
    assert stats["record_count"] == 1
    assert stats["source_citation"]["table_source"] == "mood_logs"

    csv_resp = client.post("/api/v1/clinical/export/csv/mood")
    assert csv_resp.status_code == 200
    assert (
        csv_resp.text.splitlines()[0] == "timestamp,valence,arousal,emotion_label,note"
    )


def test_appointment_and_review_card_edit_log(client: TestClient) -> None:
    now = datetime.now(UTC)
    client.post(
        "/api/v1/clinical/moods",
        json={
            "valence": 0.3,
            "arousal": 0.1,
            "timestamp": _iso(now - timedelta(days=2)),
        },
    )
    appt = client.post(
        "/api/v1/clinical/appointments",
        json={
            "visit_date": _iso(now + timedelta(days=4)),
            "clinician_name": "Placeholder Clinician",
        },
    ).json()
    assert appt["clinician_title"] == "Psychiatrist"

    status = client.get(
        f"/api/v1/clinical/appointments/{appt['appointment_id']}/pre-visit-status"
    ).json()
    assert status["window_min_days"] == 3
    assert status["window_max_days"] == 5

    card = client.post(
        f"/api/v1/clinical/appointments/{appt['appointment_id']}/review-card"
    ).json()
    field = card["fields"][0]
    original = field["original_value"]

    edited = client.patch(
        f"/api/v1/clinical/review-cards/{card['card_id']}/fields/{field['field_id']}",
        json={"new_value": 0.55, "annotation": "Entered by hand from notes"},
    ).json()
    edited_field = next(
        f for f in edited["fields"] if f["field_id"] == field["field_id"]
    )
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
        json={
            "visit_date": _iso(now + timedelta(days=4)),
            "clinician_name": "Placeholder Clinician",
        },
    ).json()
    card = client.post(
        f"/api/v1/clinical/appointments/{appt['appointment_id']}/review-card"
    ).json()
    field_id = card["fields"][0]["field_id"]
    resp = client.patch(
        f"/api/v1/clinical/review-cards/{card['card_id']}/fields/{field_id}",
        json={"new_value": 0.1, "annotation": "you missed a day"},
    )
    assert resp.status_code == 422


def test_zero_streak_and_no_shame_rejected_across_api_endpoints(
    client: TestClient,
) -> None:
    """Verify zero-streak and no-shame assertions are enforced across all clinical API endpoints."""
    # Mood note with streak
    assert (
        client.post(
            "/api/v1/clinical/moods",
            json={"valence": 0.0, "arousal": 0.0, "note": "Keep up your streak"},
        ).status_code
        == 422
    )

    # Medication adherence note with shame/unproductive
    assert (
        client.post(
            "/api/v1/clinical/medications/logs",
            json={
                "medication_name": "TestMed",
                "taken": False,
                "side_effects_note": "unproductive day",
            },
        ).status_code
        == 422
    )

    # Side effect journal text with guilt
    assert (
        client.post(
            "/api/v1/clinical/side-effects/new",
            json={
                "medications": ["TestMed"],
                "side_effects_text": "broken streak caused anxiety",
            },
        ).status_code
        == 422
    )

    # Energy and sleep notes with penalty
    assert (
        client.post(
            "/api/v1/clinical/energy-sleep",
            json={"notes": "inactivity penalty applied"},
        ).status_code
        == 422
    )

    # Review card annotations with shame
    now = datetime.now(UTC)
    appt = client.post(
        "/api/v1/clinical/appointments",
        json={
            "visit_date": _iso(now + timedelta(days=4)),
            "clinician_name": "Dr. Cruz",
        },
    ).json()
    card = client.post(
        f"/api/v1/clinical/appointments/{appt['appointment_id']}/review-card"
    ).json()
    assert (
        client.patch(
            f"/api/v1/clinical/review-cards/{card['card_id']}/annotations",
            json={"annotations": "Total failure to maintain routine"},
        ).status_code
        == 422
    )


def test_pre_visit_window_boundary_api(client: TestClient) -> None:
    """Test 3-5 day pre-visit packet window status over API."""
    now = datetime.now(UTC)
    # Appointment in 4 days (within 3-5 day window)
    appt = client.post(
        "/api/v1/clinical/appointments",
        json={
            "visit_date": _iso(now + timedelta(days=4)),
            "clinician_name": "Dr. Cruz",
        },
    ).json()
    status_in = client.get(
        f"/api/v1/clinical/appointments/{appt['appointment_id']}/pre-visit-status?as_of={_iso(now)}"
    ).json()
    assert status_in["in_pre_visit_window"] is True

    # Check at 2 days prior (outside 3-5 window)
    status_too_close = client.get(
        f"/api/v1/clinical/appointments/{appt['appointment_id']}/pre-visit-status?as_of={_iso(now + timedelta(days=2))}"
    ).json()
    assert status_too_close["in_pre_visit_window"] is False

    # Check at 6 days prior (outside 3-5 window)
    status_too_early = client.get(
        f"/api/v1/clinical/appointments/{appt['appointment_id']}/pre-visit-status?as_of={_iso(now - timedelta(days=2))}"
    ).json()
    assert status_too_early["in_pre_visit_window"] is False


def test_packet_latex_a4_and_letter(client: TestClient) -> None:
    now = datetime.now(UTC)
    appt = client.post(
        "/api/v1/clinical/appointments",
        json={
            "visit_date": _iso(now + timedelta(days=4)),
            "clinician_name": "Placeholder Clinician",
        },
    ).json()
    card = client.post(
        f"/api/v1/clinical/appointments/{appt['appointment_id']}/review-card"
    ).json()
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
        json={
            "visit_date": _iso(now + timedelta(days=4)),
            "clinician_name": "Placeholder Clinician",
        },
    ).json()
    card = client.post(
        f"/api/v1/clinical/appointments/{appt['appointment_id']}/review-card"
    ).json()
    field_id = card["fields"][0]["field_id"]
    client.post(
        f"/api/v1/clinical/review-cards/{card['card_id']}/fields/{field_id}/redact",
        json={"redact": True},
    )
    tex = client.post(
        f"/api/v1/clinical/review-cards/{card['card_id']}/packet/latex"
    ).text
    assert card["fields"][0]["label"] not in tex


@pytest.mark.skipif(
    shutil.which("latexmk") is None or shutil.which("xelatex") is None,
    reason="needs latexmk and xelatex",
)
def test_packet_pdf_compiles(client: TestClient) -> None:
    now = datetime.now(UTC)
    appt = client.post(
        "/api/v1/clinical/appointments",
        json={
            "visit_date": _iso(now + timedelta(days=4)),
            "clinician_name": "Placeholder Clinician",
        },
    ).json()
    card = client.post(
        f"/api/v1/clinical/appointments/{appt['appointment_id']}/review-card"
    ).json()
    resp = client.post(
        f"/api/v1/clinical/review-cards/{card['card_id']}/packet/pdf",
        params={"paper_size": "letter"},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content.startswith(b"%PDF")


def test_visit_packet_unknown_appointment_is_404(client: TestClient) -> None:
    res = client.post(
        "/api/v1/clinical/visit-packet/generate", json={"appointment_id": "missing"}
    )
    assert res.status_code == 404
    assert client.get("/api/v1/clinical/visit-packet/missing/pdf").status_code == 404


def test_visit_packet_pdf_get_requires_existing_card(client: TestClient) -> None:
    now = datetime.now(UTC)
    appt = client.post(
        "/api/v1/clinical/appointments",
        json={
            "visit_date": _iso(now + timedelta(days=4)),
            "clinician_name": "Placeholder Clinician",
        },
    ).json()
    assert (
        client.get(
            f"/api/v1/clinical/visit-packet/{appt['appointment_id']}/pdf"
        ).status_code
        == 404
    )


def test_visit_packet_rejects_bad_paper_size(client: TestClient) -> None:
    assert (
        client.post(
            "/api/v1/clinical/visit-packet/generate",
            json={"appointment_id": "x", "paper_size": "a5"},
        ).status_code
        == 422
    )


@pytest.mark.skipif(
    shutil.which("latexmk") is None or shutil.which("xelatex") is None,
    reason="needs latexmk and xelatex",
)
def test_visit_packet_generate_and_fetch_pdf(client: TestClient) -> None:
    now = datetime.now(UTC)
    appt = client.post(
        "/api/v1/clinical/appointments",
        json={
            "visit_date": _iso(now + timedelta(days=4)),
            "clinician_name": "Placeholder Clinician",
        },
    ).json()
    appt_id = appt["appointment_id"]
    generated = client.post(
        "/api/v1/clinical/visit-packet/generate", json={"appointment_id": appt_id}
    )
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
        assert {
            "medications",
            "mood_logs",
            "review_card_edit_logs",
            "review_cards",
        } <= names
    finally:
        db.close()


def test_oidc_sub_validation_rejects_malformed_subjects(app: FastAPI) -> None:
    for bad_sub in [
        "user\nname",
        "user\rname",
        "user\x00name",
        "../escape",
        "user' OR '1'='1",
    ]:
        c = TestClient(app, headers={"X-Authentik-Sub": bad_sub})
        assert c.get("/api/v1/clinical/moods").status_code == 401


def test_oidc_bearer_token_validation(app: FastAPI) -> None:
    app.state.api_key = "secret-key"
    c_good = TestClient(
        app,
        headers={"X-Authentik-Sub": "valid-sub", "Authorization": "Bearer secret-key"},
    )
    res_good = c_good.get("/api/v1/clinical/moods")
    assert res_good.status_code == 200
    assert isinstance(res_good.json(), list)

    c_bad = TestClient(
        app,
        headers={"X-Authentik-Sub": "valid-sub", "Authorization": "Bearer wrong-key"},
    )
    assert c_bad.get("/api/v1/clinical/moods").status_code == 401

    c_missing = TestClient(app, headers={"X-Authentik-Sub": "valid-sub"})
    assert c_missing.get("/api/v1/clinical/moods").status_code == 401

    c_malformed = TestClient(
        app,
        headers={"X-Authentik-Sub": "valid-sub", "Authorization": "Basic secret-key"},
    )
    assert c_malformed.get("/api/v1/clinical/moods").status_code == 401


def test_utc_normalization_in_timezone_ranges(client: TestClient) -> None:
    from datetime import timezone

    tz_p8 = timezone(timedelta(hours=8))
    # 08:30 UTC+8 is 00:30 UTC
    start_tz = datetime(2026, 11, 18, 8, 30, 0, tzinfo=tz_p8)
    t_utc = datetime(2026, 11, 18, 1, 0, 0, tzinfo=UTC)

    client.post(
        "/api/v1/clinical/moods",
        json={"valence": 0.5, "arousal": 0.0, "timestamp": _iso(t_utc)},
    )
    logs = client.get(
        "/api/v1/clinical/moods", params={"start_date": _iso(start_tz)}
    ).json()
    assert len(logs) == 1
    assert logs[0]["valence"] == pytest.approx(0.5)


def test_cross_tenant_review_card_collision_prevention(tmp_path: Path) -> None:
    from src.clinical.models import Appointment, WhiskerWorkReviewCard

    db = ClinicalDatabase(tmp_path / "collision.db")
    try:
        now = datetime.now(UTC)
        appt_a = Appointment(
            appointment_id="appt-1",
            user_id="user_a",
            visit_date=now,
            clinician_name="Dr. A",
        )
        appt_b = Appointment(
            appointment_id="appt-2",
            user_id="user_b",
            visit_date=now,
            clinician_name="Dr. B",
        )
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


def test_sleep_mood_correlation_endpoint(client: TestClient) -> None:
    now = datetime(2026, 11, 20, 10, 0, 0, tzinfo=UTC)
    day1 = now
    day2 = now + timedelta(days=1)

    client.post(
        "/api/v1/clinical/energy-sleep",
        json={
            "energy_level": 0.8,
            "sleep_hours": 8.5,
            "notes": "Solid rest",
            "timestamp": _iso(day1),
        },
    )
    client.post(
        "/api/v1/clinical/moods",
        json={
            "valence": 0.6,
            "arousal": 0.4,
            "note": "Woke up energized",
            "timestamp": _iso(day2),
        },
    )

    resp = client.get("/api/v1/clinical/correlations/sleep-mood")
    assert resp.status_code == 200
    data = resp.json()
    assert "sample_count" in data
    assert "correlation_sleep_valence" in data


def test_encrypted_history_export_and_decryption(client: TestClient) -> None:
    now = datetime.now(UTC)
    res = client.post(
        "/api/v1/clinical/moods",
        json={
            "valence": 0.5,
            "arousal": 0.2,
            "note": "Export testing",
            "timestamp": _iso(now),
        },
    )
    assert res.status_code == 201

    passphrase = "whisker-secure-passphrase-2026"
    resp = client.post(f"/api/v1/clinical/export?passphrase={passphrase}")
    assert resp.status_code == 200
    export_payload = resp.json()
    assert export_payload["format"] == "whisker-encrypted-clinical-archive"

    salt = base64.b64decode(export_payload["salt"])
    nonce = base64.b64decode(export_payload["nonce"])
    ciphertext = base64.b64decode(export_payload["ciphertext"])
    tag = base64.b64decode(export_payload["tag"])

    import hashlib
    import hmac
    import io
    import zipfile

    derived = hashlib.pbkdf2_hmac(
        "sha256", passphrase.encode("utf-8"), salt, 100_000, dklen=64
    )
    enc_key = derived[:32]
    mac_key = derived[32:]

    computed_mac = hmac.new(mac_key, salt + nonce + ciphertext, hashlib.sha256).digest()
    assert computed_mac == tag

    block_count = (len(ciphertext) + 31) // 32
    keystream_chunks = []
    for i in range(block_count):
        keystream_chunks.append(
            hmac.new(enc_key, nonce + i.to_bytes(4, "big"), hashlib.sha256).digest()
        )
    keystream = b"".join(keystream_chunks)[: len(ciphertext)]
    decrypted_bytes = bytes(a ^ b for a, b in zip(ciphertext, keystream, strict=True))

    with zipfile.ZipFile(io.BytesIO(decrypted_bytes), "r") as zf:
        namelist = zf.namelist()
        assert "mood_logs.json" in namelist
        assert "appointments.json" in namelist
        mood_json = json.loads(zf.read("mood_logs.json").decode("utf-8"))
        assert len(mood_json) >= 1


def test_appointment_dispatch_webhook(client: TestClient) -> None:
    now = datetime.now(UTC)
    appt = client.post(
        "/api/v1/clinical/appointments",
        json={
            "visit_date": _iso(now + timedelta(days=2)),
            "clinician_name": "Dr. NetBird",
            "clinic_location": "LAN Hospital",
        },
    ).json()
    appt_id = appt["appointment_id"]

    resp = client.post(
        f"/api/v1/clinical/appointments/{appt_id}/dispatch-webhook",
        json={},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "dispatched"
    assert data["payload"]["clinician_name"] == "Dr. NetBird"
    assert data["payload"]["target_network"] == "netbird-lan"


def test_note_encryption_at_rest_in_sqlite(tmp_path: Path) -> None:
    db = ClinicalDatabase(tmp_path / "enc_test.db")
    try:
        from src.clinical.models import MoodLog

        log = MoodLog(
            user_id="user_enc",
            valence=0.1,
            arousal=0.2,
            note="Sensitive psychiatric note",
        )
        db.log_mood(log, user_id="user_enc")

        # Inspect raw SQL row
        import sqlite3

        conn = sqlite3.connect(tmp_path / "enc_test.db")
        cursor = conn.cursor()
        cursor.execute("SELECT note FROM mood_logs WHERE user_id = 'user_enc'")
        row = cursor.fetchone()
        conn.close()

        assert row is not None
        raw_note = row[0]
        assert raw_note.startswith("enc:v1:")
        assert "Sensitive psychiatric note" not in raw_note

        # Decrypt on read
        read_logs = db.list_mood_logs(user_id="user_enc")
        assert len(read_logs) == 1
        assert read_logs[0].note == "Sensitive psychiatric note"
    finally:
        db.close()


def test_appointment_lifecycle_and_tenant_isolation(app: FastAPI) -> None:
    user_a = TestClient(app, headers={"X-Authentik-Sub": "user-a"})
    user_b = TestClient(app, headers={"X-Authentik-Sub": "user-b"})

    now = datetime.now(UTC)
    future_date = _iso(now + timedelta(days=7))
    past_date = _iso(now - timedelta(days=7))

    # User A creates upcoming appointment
    created = user_a.post(
        "/api/v1/clinical/appointments",
        json={
            "visit_date": future_date,
            "clinician_name": "Dr. Vega",
            "clinic_location": "Main Clinic",
        },
    )
    assert created.status_code == 201
    appt_id = created.json()["appointment_id"]

    # User A creates past appointment
    created_past = user_a.post(
        "/api/v1/clinical/appointments",
        json={"visit_date": past_date, "clinician_name": "Dr. Vega Past"},
    )
    assert created_past.status_code == 201

    # User A fetches single appointment
    fetched = user_a.get(f"/api/v1/clinical/appointments/{appt_id}")
    assert fetched.status_code == 200
    assert fetched.json()["clinician_name"] == "Dr. Vega"

    # User B cannot read User A's appointment (tenant isolation)
    assert user_b.get(f"/api/v1/clinical/appointments/{appt_id}").status_code == 404

    # User A updates appointment
    updated = user_a.patch(
        f"/api/v1/clinical/appointments/{appt_id}",
        json={"clinic_location": "Telehealth", "notes": "Follow-up discussion"},
    )
    assert updated.status_code == 200
    assert updated.json()["clinic_location"] == "Telehealth"

    # User B cannot update User A's appointment
    assert (
        user_b.patch(
            f"/api/v1/clinical/appointments/{appt_id}",
            json={"clinic_location": "Compromised"},
        ).status_code
        == 404
    )

    # Appointment update rejects guilt copy
    bad_update = user_a.patch(
        f"/api/v1/clinical/appointments/{appt_id}",
        json={"notes": "you missed your appointment"},
    )
    assert bad_update.status_code == 422

    # Filtering upcoming only
    all_appts = user_a.get("/api/v1/clinical/appointments").json()
    assert len(all_appts) == 2
    upcoming_appts = user_a.get(
        "/api/v1/clinical/appointments", params={"upcoming_only": "true"}
    ).json()
    assert len(upcoming_appts) == 1
    assert upcoming_appts[0]["appointment_id"] == appt_id

    # User B cannot delete User A's appointment
    assert user_b.delete(f"/api/v1/clinical/appointments/{appt_id}").status_code == 404

    # User A deletes appointment
    deleted = user_a.delete(f"/api/v1/clinical/appointments/{appt_id}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    # Fetched after deletion is 404
    assert user_a.get(f"/api/v1/clinical/appointments/{appt_id}").status_code == 404


def test_adherence_with_medication_id_and_auto_resolution(app: FastAPI) -> None:
    user_a = TestClient(app, headers={"X-Authentik-Sub": "user-a"})
    user_b = TestClient(app, headers={"X-Authentik-Sub": "user-b"})

    med_a = user_a.post(
        "/api/v1/clinical/medications",
        json={"name": "Sertraline", "dosage_amount": 50, "dosage_unit": "mg"},
    ).json()
    med_b = user_b.post(
        "/api/v1/clinical/medications",
        json={"name": "Sertraline", "dosage_amount": 100, "dosage_unit": "mg"},
    ).json()

    # User A logs adherence without explicit medication_id (auto-resolves against user A's active meds)
    log1 = user_a.post(
        "/api/v1/clinical/medications/logs",
        json={"medication_name": "Sertraline", "taken": True},
    ).json()
    assert log1["medication_id"] == med_a["medication_id"]

    # User A logs adherence with explicit valid medication_id
    log2 = user_a.post(
        "/api/v1/clinical/medications/logs",
        json={
            "medication_name": "Sertraline",
            "taken": True,
            "medication_id": med_a["medication_id"],
            "custom_date": "2026-11-20",
        },
    ).json()
    assert log2["medication_id"] == med_a["medication_id"]
    assert log2["custom_date"] == "2026-11-20"

    # User A cannot link to User B's medication_id (tenant boundary enforcement)
    bad_link = user_a.post(
        "/api/v1/clinical/medications/logs",
        json={
            "medication_name": "Sertraline",
            "taken": True,
            "medication_id": med_b["medication_id"],
        },
    )
    assert bad_link.status_code == 404


def test_cross_tenant_review_card_edit_log_prevention(tmp_path: Path) -> None:
    from src.clinical.models import (
        Appointment,
        ReviewCardEditEntry,
        WhiskerWorkReviewCard,
    )

    db = ClinicalDatabase(tmp_path / "edits_collision.db")
    try:
        now = datetime.now(UTC)
        appt_a = Appointment(
            appointment_id="appt-1",
            user_id="user_a",
            visit_date=now,
            clinician_name="Dr. A",
        )
        db.create_appointment(appt_a, user_id="user_a")
        card = WhiskerWorkReviewCard(
            card_id="card-a", user_id="user_a", appointment_id="appt-1", title="Card A"
        )
        db.save_review_card(card, user_id="user_a")

        # User B attempting to log an edit entry against User A's card must be blocked
        edit_entry = ReviewCardEditEntry(
            edit_id="edit-b",
            user_id="user_b",
            card_id="card-a",
            field_id="field-1",
            previous_value=1.0,
            new_value=2.0,
            annotation="Attempted cross-tenant tamper",
        )
        with pytest.raises(PermissionError, match="Cross-tenant access denied"):
            db.log_review_card_edit(edit_entry, user_id="user_b")
    finally:
        db.close()


def test_encrypted_history_export_request_body_and_validation(
    client: TestClient,
) -> None:
    now = datetime.now(UTC)
    client.post(
        "/api/v1/clinical/moods",
        json={
            "valence": 0.3,
            "arousal": 0.1,
            "note": "Body test",
            "timestamp": _iso(now),
        },
    )

    # Test export via request body
    body_passphrase = "body-secure-passphrase-2026"
    resp = client.post("/api/v1/clinical/export", json={"passphrase": body_passphrase})
    assert resp.status_code == 200
    export_payload = resp.json()
    assert export_payload["format"] == "whisker-encrypted-clinical-archive"

    # Test missing passphrase returns 422
    resp_missing = client.post("/api/v1/clinical/export")
    assert resp_missing.status_code == 422

    # Test short passphrase in body (<4 chars) returns 422
    resp_short_body = client.post("/api/v1/clinical/export", json={"passphrase": "abc"})
    assert resp_short_body.status_code == 422

    # Test short passphrase in query (<4 chars) returns 422
    resp_short_query = client.post("/api/v1/clinical/export?passphrase=abc")
    assert resp_short_query.status_code == 422


def test_compiled_pdf_background_task_cleans_tempdir(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = datetime.now(UTC)
    appt = client.post(
        "/api/v1/clinical/appointments",
        json={
            "visit_date": _iso(now + timedelta(days=4)),
            "clinician_name": "Dr. Cleanup",
        },
    ).json()
    card = client.post(
        f"/api/v1/clinical/appointments/{appt['appointment_id']}/review-card"
    ).json()

    captured_dirs: list[Path] = []

    def _mock_compile_pdf(
        self,
        tex: str,
        output_dir: Path,
        base_name: str = "packet",
        raise_on_error: bool = True,
    ) -> Path:
        captured_dirs.append(output_dir)
        fake_pdf = output_dir / f"{base_name}.pdf"
        fake_pdf.write_bytes(b"%PDF-1.4 mock")
        return fake_pdf

    monkeypatch.setattr(
        "src.clinical.routes.PsychiatristPacketGenerator.compile_pdf", _mock_compile_pdf
    )
    resp = client.post(f"/api/v1/clinical/review-cards/{card['card_id']}/packet/pdf")
    assert resp.status_code == 200
    assert resp.content == b"%PDF-1.4 mock"
    assert len(captured_dirs) == 1
    # BackgroundTask should have executed shutil.rmtree on captured_dirs[0]
    assert captured_dirs[0].exists() is False


def test_forgiving_fallbacks_and_pagination(client: TestClient) -> None:
    # Mood with omitted timestamp defaults to UTC now
    mood_resp = client.post(
        "/api/v1/clinical/moods", json={"valence": 0.5, "arousal": -0.5}
    )
    assert mood_resp.status_code == 201
    mood_data = mood_resp.json()
    assert mood_data["timestamp"] is not None

    # Adherence with omitted timestamp defaults to UTC now
    client.post(
        "/api/v1/clinical/medications",
        json={"name": "ForgivingMed", "dosage_amount": 25, "dosage_unit": "mg"},
    )
    adh_resp = client.post(
        "/api/v1/clinical/medications/logs",
        json={"medication_name": "ForgivingMed", "taken": True},
    )
    assert adh_resp.status_code == 201
    adh_data = adh_resp.json()
    assert adh_data["timestamp"] is not None

    # Pagination on /moods
    paged_moods = client.get("/api/v1/clinical/moods", params={"limit": 1, "offset": 0})
    assert paged_moods.status_code == 200
    assert len(paged_moods.json()) <= 1

    # Invalid pagination params rejected
    assert client.get("/api/v1/clinical/moods", params={"limit": 0}).status_code == 422
    assert (
        client.get("/api/v1/clinical/moods", params={"limit": 1001}).status_code == 422
    )
    assert (
        client.get("/api/v1/clinical/moods", params={"offset": -1}).status_code == 422
    )

    # Pagination on /energy-sleep
    client.post(
        "/api/v1/clinical/energy-sleep", json={"energy_level": 0.7, "sleep_hours": 7.5}
    )
    paged_es = client.get(
        "/api/v1/clinical/energy-sleep", params={"limit": 1, "offset": 0}
    )
    assert paged_es.status_code == 200
    assert len(paged_es.json()) <= 1
    assert (
        client.get("/api/v1/clinical/energy-sleep", params={"limit": 0}).status_code
        == 422
    )
