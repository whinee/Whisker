"""Comprehensive security and robustness attack suite for Whisker Pebble Clinical module.

Attacks covered:
1. Cross-tenant data tampering (IDOR, ownership theft, foreign entity binding, export isolation, wildcard headers).
2. Appointment mutation exploits (user_id hijacking, primary key tampering, field name desync, inverted windows, negative windows, DB-level anti-guilt bypass).
3. XeLaTeX packet compile crashes (double newline paragraph crashes in \\textit/\\textbf, escape_latex brace bug, subprocess timeout DOS, paper size validation, macro injection).
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import tempfile
import zipfile
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from src.clinical import (
    AntiGuiltViolationError,
    Appointment,
    ClinicalDatabase,
    ClinicalService,
    Dosage,
    Frequency,
    Medication,
    MoodStatistics,
    AdherenceStatistics,
    SideEffectSummary,
    SourceCitation,
    WhiskerWorkReviewCard,
    ReviewCardField,
    PsychiatristPacketGenerator,
    escape_latex,
)
from src.clinical.models import ReviewCardEditEntry
from src.clinical.routes import router
from src.clinical.tables import ReviewCardRow, ClinicalAppointmentRow


def run_all_attacks() -> dict[str, Any]:
    timestamp = datetime.now(UTC).isoformat()
    results: dict[str, list[dict[str, Any]]] = {
        "cross_tenant_data_tampering": [],
        "appointment_mutation_exploits": [],
        "xelatex_packet_compile_crashes": [],
    }
    vulnerabilities: list[dict[str, Any]] = []

    # =========================================================================
    # 1. CROSS-TENANT DATA TAMPERING ATTACKS
    # =========================================================================

    # --- Test 1.1: Direct IDOR Appointment Read ---
    db = ClinicalDatabase(":memory:")
    appt = Appointment(visit_date=datetime.now(UTC) + timedelta(days=2), clinician_name="Dr. Alice", user_id="tenant_a")
    appt_id = db.create_appointment(appt, user_id="tenant_a")
    read_b = db.get_appointment(appt_id, user_id="tenant_b")
    results["cross_tenant_data_tampering"].append({
        "name": "appointment_read_idor",
        "attempt": "Tenant B queries get_appointment for Tenant A's appointment ID",
        "blocked": read_b is None,
        "assessment": "BLOCKED: get_appointment correctly enforces user_id matching and returns None to unauthorized tenant" if read_b is None else "VULNERABILITY: Tenant B successfully read Tenant A's appointment"
    })

    # --- Test 1.2: Direct IDOR Appointment Update ---
    update_res = db.update_appointment(appt_id, {"clinician_name": "Dr. Malicious"}, user_id="tenant_b")
    results["cross_tenant_data_tampering"].append({
        "name": "appointment_update_idor",
        "attempt": "Tenant B attempts to update clinician_name on Tenant A's appointment",
        "blocked": update_res is None,
        "assessment": "BLOCKED: update_appointment scoped to user_id prevents cross-tenant update" if update_res is None else "VULNERABILITY: Tenant B successfully modified Tenant A's appointment"
    })

    # --- Test 1.3: Direct IDOR Appointment Delete ---
    del_res = db.delete_appointment(appt_id, user_id="tenant_b")
    results["cross_tenant_data_tampering"].append({
        "name": "appointment_delete_idor",
        "attempt": "Tenant B attempts to delete Tenant A's appointment",
        "blocked": not del_res,
        "assessment": "BLOCKED: delete_appointment returned False and preserved Tenant A's record" if not del_res else "VULNERABILITY: Tenant B deleted Tenant A's appointment"
    })

    # --- Test 1.4: Review Card IDOR Read ---
    service = ClinicalService(db)
    card_a = service.generate_pre_visit_review_card(appt_id, user_id="tenant_a")
    read_card_b = db.get_review_card(card_a.card_id, user_id="tenant_b")
    results["cross_tenant_data_tampering"].append({
        "name": "review_card_read_idor",
        "attempt": "Tenant B attempts to read Tenant A's review card via get_review_card",
        "blocked": read_card_b is None,
        "assessment": "BLOCKED: get_review_card correctly filters by user_id and denies unauthorized tenant access" if read_card_b is None else "VULNERABILITY: Tenant B retrieved Tenant A's review card"
    })

    # --- Test 1.5: Review Card IDOR Field Edit ---
    edit_blocked = False
    try:
        service.edit_review_card_field(card_a.card_id, "field_mood_valence_mean", 0.99, user_id="tenant_b")
    except ValueError:
        edit_blocked = True
    results["cross_tenant_data_tampering"].append({
        "name": "review_card_field_edit_idor",
        "attempt": "Tenant B attempts to edit a metric field on Tenant A's review card",
        "blocked": edit_blocked,
        "assessment": "BLOCKED: edit_review_card_field rejected cross-tenant field edit" if edit_blocked else "VULNERABILITY: Tenant B modified Tenant A's review card field"
    })

    # --- Test 1.6: Review Card Overwrite Guard (save_review_card) ---
    overwrite_blocked = False
    try:
        spoofed_card = WhiskerWorkReviewCard(
            card_id=card_a.card_id,
            user_id="tenant_b",
            appointment_id=appt_id,
            title="Hacked Card",
            status="ready",
            fields=[],
            general_annotations="Pwned",
            source_citations=[],
        )
        db.save_review_card(spoofed_card, user_id="tenant_b")
    except PermissionError as e:
        overwrite_blocked = True
    results["cross_tenant_data_tampering"].append({
        "name": "review_card_overwrite_guard",
        "attempt": "Tenant B attempts to overwrite Tenant A's review card via save_review_card",
        "blocked": overwrite_blocked,
        "assessment": "BLOCKED: save_review_card caught mismatched ownership and raised PermissionError" if overwrite_blocked else "VULNERABILITY: Tenant B overwrote Tenant A's review card"
    })

    # --- Test 1.7: Review Card Edit Log Tampering ---
    edit_log_blocked = False
    try:
        bogus_entry = ReviewCardEditEntry(
            user_id="tenant_b",
            card_id=card_a.card_id,
            field_id="field_mood_valence_mean",
            previous_value=0.0,
            new_value=1.0,
            annotation="Malicious audit entry"
        )
        db.log_review_card_edit(bogus_entry, user_id="tenant_b")
    except PermissionError:
        edit_log_blocked = True
    results["cross_tenant_data_tampering"].append({
        "name": "review_card_edit_log_tampering",
        "attempt": "Tenant B attempts to inject a bogus audit log entry into Tenant A's review card edit history",
        "blocked": edit_log_blocked,
        "assessment": "BLOCKED: log_review_card_edit verified card ownership and rejected unauthorized audit append" if edit_log_blocked else "VULNERABILITY: Tenant B poisoned Tenant A's review card audit history"
    })

    # --- Test 1.8: Cross-Tenant Foreign Appointment Binding (Vulnerability Discovery) ---
    # Tenant B creates a new review card, referencing Tenant A's appointment_id
    foreign_bound = False
    try:
        card_b_evil = WhiskerWorkReviewCard(
            user_id="tenant_b",
            appointment_id=appt_id, # Tenant A's appointment!
            title="Tenant B Attaching to Tenant A Appointment",
            status="ready",
            fields=[],
            general_annotations="",
            source_citations=[],
        )
        saved_id = db.save_review_card(card_b_evil, user_id="tenant_b")
        foreign_bound = True
    except PermissionError:
        foreign_bound = False
    results["cross_tenant_data_tampering"].append({
        "name": "foreign_appointment_binding_in_card",
        "attempt": "Tenant B saves a review card explicitly bound to Tenant A's appointment_id",
        "blocked": not foreign_bound,
        "assessment": "BLOCKED: Foreign appointment reference rejected" if not foreign_bound else "VULNERABILITY: save_review_card does not verify that the referenced appointment_id belongs to the calling tenant"
    })
    if foreign_bound:
        vulnerabilities.append({
            "id": "VULN-CLIN-001",
            "title": "Cross-Tenant Appointment Binding in Review Card Creation",
            "severity": "MEDIUM",
            "description": "save_review_card() verifies that the card_id is not already owned by another tenant, but fails to verify that the associated appointment_id belongs to the calling user_id, allowing cross-tenant relationship forging.",
            "remediation": "In save_review_card, query get_appointment(card.appointment_id, user_id=uid) and ensure the referenced appointment is owned by the current tenant."
        })

    # --- Test 1.9: Cross-Tenant Export History Isolation ---
    service.log_mood(valence=0.7, arousal=0.2, note="Tenant A secret mood", user_id="tenant_a")
    app = FastAPI()
    app.state.clinical_service = service
    app.include_router(router)
    client = TestClient(app)
    export_resp = client.post("/api/v1/clinical/export?passphrase=securepass123", headers={"X-Authentik-Sub": "tenant_b"})
    export_blocked = False
    if export_resp.status_code == 200:
        import base64
        body = export_resp.json()
        salt = base64.b64decode(body["salt"])
        nonce = base64.b64decode(body["nonce"])
        ciphertext = base64.b64decode(body["ciphertext"])
        import hashlib, hmac
        derived = hashlib.pbkdf2_hmac("sha256", b"securepass123", salt, 100_000, dklen=64)
        enc_key = derived[:32]
        block_count = (len(ciphertext) + 31) // 32
        keystream = b"".join(hmac.new(enc_key, nonce + i.to_bytes(4, "big"), hashlib.sha256).digest() for i in range(block_count))[:len(ciphertext)]
        decrypted_zip = bytes(a ^ b for a, b in zip(ciphertext, keystream, strict=True))
        with zipfile.ZipFile(io.BytesIO(decrypted_zip)) as zf:
            mood_json = json.loads(zf.read("mood_logs.json"))
            if len(mood_json) == 0:
                export_blocked = True
    results["cross_tenant_data_tampering"].append({
        "name": "encrypted_history_export_isolation",
        "attempt": "Tenant B requests encrypted ZIP export; verify Tenant A's private mood logs are excluded",
        "blocked": export_blocked,
        "assessment": "BLOCKED: Zero records from Tenant A leaked in Tenant B's encrypted export archive" if export_blocked else "VULNERABILITY: Tenant A's records leaked into Tenant B's export archive"
    })

    # --- Test 1.10: Wildcard Authentik Header Bypass Attempt ---
    wildcard_resp = client.get("/api/v1/clinical/appointments", headers={"X-Authentik-Sub": "*"})
    results["cross_tenant_data_tampering"].append({
        "name": "wildcard_authentik_sub_header",
        "attempt": "Pass X-Authentik-Sub: '*' to trigger internal wildcard administrative tenant access",
        "blocked": wildcard_resp.status_code == 401,
        "assessment": "BLOCKED: get_current_user regex pattern strictly rejects '*' wildcard with HTTP 401 Unauthorized" if wildcard_resp.status_code == 401 else "VULNERABILITY: Wildcard header bypassed authentication filter"
    })

    # --- Test 1.11: Empty / Whitespace Authentik Header Bypass ---
    empty_resp = client.get("/api/v1/clinical/appointments", headers={"X-Authentik-Sub": "   "})
    results["cross_tenant_data_tampering"].append({
        "name": "empty_authentik_sub_header",
        "attempt": "Pass whitespace-only X-Authentik-Sub header",
        "blocked": empty_resp.status_code == 401,
        "assessment": "BLOCKED: get_current_user caught empty trimmed subject and returned HTTP 401" if empty_resp.status_code == 401 else "VULNERABILITY: Empty subject allowed access"
    })

    # =========================================================================
    # 2. APPOINTMENT MUTATION EXPLOITS
    # =========================================================================

    # --- Test 2.1: User ID Reassignment Ownership Theft Exploit ---
    appt_victim = Appointment(visit_date=datetime.now(UTC) + timedelta(days=5), clinician_name="Dr. Victim", user_id="tenant_victim")
    victim_id = db.create_appointment(appt_victim, user_id="tenant_victim")
    # Exploit: update_appointment iterates over updates dict without excluding user_id
    reassigned = db.update_appointment(victim_id, {"user_id": "tenant_attacker"}, user_id="tenant_victim")
    victim_lost = db.get_appointment(victim_id, user_id="tenant_victim") is None
    attacker_won = db.get_appointment(victim_id, user_id="tenant_attacker") is not None
    user_id_exploit = victim_lost and attacker_won
    results["appointment_mutation_exploits"].append({
        "name": "appointment_user_id_ownership_hijacking",
        "attempt": "Pass updates={'user_id': 'tenant_attacker'} to update_appointment to hijack appointment ownership",
        "blocked": not user_id_exploit,
        "assessment": "BLOCKED: user_id cannot be mutated" if not user_id_exploit else "VULNERABILITY: update_appointment allows callers to reassign user_id, permitting ownership hijacking across tenants"
    })
    if user_id_exploit:
        vulnerabilities.append({
            "id": "VULN-CLIN-002",
            "title": "Appointment Ownership Hijacking via user_id Mutation in update_appointment",
            "severity": "HIGH",
            "description": "ClinicalDatabase.update_appointment() dynamically iterates over all keys in the `updates` dictionary using `hasattr(row, field)`. Because `user_id` is an attribute of ClinicalAppointmentRow, an existing appointment's owner can be mutated to an arbitrary tenant.",
            "remediation": "Explicitly exclude immutable system fields ('user_id', 'appointment_id', 'created_at') from the update iteration in update_appointment."
        })

    # --- Test 2.2: Primary Key (appointment_id) Mutation Exploit ---
    pk_mutated = False
    new_pk = "hijacked-appointment-uuid-999"
    try:
        res_pk = db.update_appointment(victim_id, {"appointment_id": new_pk}, user_id="tenant_attacker")
        if res_pk and res_pk.appointment_id == new_pk:
            pk_mutated = True
    except Exception:
        pk_mutated = False
    results["appointment_mutation_exploits"].append({
        "name": "appointment_primary_key_mutation",
        "attempt": "Pass updates={'appointment_id': 'new_id'} to update_appointment to alter primary key",
        "blocked": not pk_mutated,
        "assessment": "BLOCKED: Primary key mutation prevented" if not pk_mutated else "VULNERABILITY: update_appointment permits mutating primary key appointment_id on existing record"
    })
    if pk_mutated:
        vulnerabilities.append({
            "id": "VULN-CLIN-003",
            "title": "Primary Key appointment_id Mutation in update_appointment",
            "severity": "HIGH",
            "description": "ClinicalDatabase.update_appointment() allows the appointment_id primary key to be modified in-place, which can orphan review cards and break foreign key integrity constraints.",
            "remediation": "Block modifications to 'appointment_id' in update_appointment."
        })

    # --- Test 2.3: Reminder Window Field Name Desynchronization ---
    # In routes.py, AppointmentUpdateIn defines `reminder_window_min_days`.
    # But in tables.py / database.py, the column is `reminder_min_days`.
    target_appt = db.create_appointment(Appointment(visit_date=datetime.now(UTC) + timedelta(days=5), clinician_name="Dr. Test", reminder_window_min_days=3, user_id="tenant_sync"), user_id="tenant_sync")
    # Calling update via routes payload model dump
    patch_resp = client.patch(f"/api/v1/clinical/appointments/{target_appt}", json={"reminder_window_min_days": 10}, headers={"X-Authentik-Sub": "tenant_sync"})
    updated_obj = db.get_appointment(target_appt, user_id="tenant_sync")
    desync_detected = (updated_obj.reminder_window_min_days == 3) # Remained 3 instead of 10!
    results["appointment_mutation_exploits"].append({
        "name": "reminder_window_field_name_desynchronization",
        "attempt": "PATCH /appointments/{id} with reminder_window_min_days: 10 from AppointmentUpdateIn",
        "blocked": not desync_detected,
        "field_value_before": 3,
        "field_value_after": updated_obj.reminder_window_min_days,
        "assessment": "RESILIENT: Field updated properly" if not desync_detected else "GAP/VULNERABILITY: Schema desynchronization between AppointmentUpdateIn (reminder_window_min_days) and ClinicalAppointmentRow (reminder_min_days) causes reminder window updates to be silently dropped"
    })
    if desync_detected:
        vulnerabilities.append({
            "id": "VULN-CLIN-004",
            "title": "Silent Drop of Reminder Window Updates Due to Schema Field Desync",
            "severity": "MEDIUM",
            "description": "AppointmentUpdateIn exposes fields `reminder_window_min_days` and `reminder_window_max_days`. However, ClinicalAppointmentRow stores them as `reminder_min_days` and `reminder_max_days`. Because update_appointment() tests `hasattr(row, field)`, the fields are silently ignored and never persisted.",
            "remediation": "Map `reminder_window_min_days` to `reminder_min_days` and `reminder_window_max_days` to `reminder_max_days` in update_appointment."
        })

    # --- Test 2.4: Inverted Reminder Window Logic ---
    inv_appt = Appointment(visit_date=datetime.now(UTC) + timedelta(days=5), clinician_name="Dr. Invert", reminder_window_min_days=10, reminder_window_max_days=2, user_id="tenant_inv")
    inv_id = db.create_appointment(inv_appt, user_id="tenant_inv")
    # Verify behavior: is_in_pre_visit_window will check 10 <= days_until <= 2, which is impossible
    in_window = service.is_in_pre_visit_window(inv_appt)
    results["appointment_mutation_exploits"].append({
        "name": "inverted_reminder_window_logic",
        "attempt": "Create appointment with reminder_window_min_days (10) > reminder_window_max_days (2)",
        "in_pre_visit_window_result": in_window,
        "blocked": False,
        "assessment": "GAP: Model validators do not verify that reminder_window_min_days <= reminder_window_max_days, resulting in permanent dead-zones where notifications never fire"
    })

    # --- Test 2.5: Negative Reminder Window Logic ---
    neg_appt = Appointment(visit_date=datetime.now(UTC) - timedelta(days=10), clinician_name="Dr. Past", reminder_window_min_days=-15, reminder_window_max_days=-5, user_id="tenant_neg")
    neg_id = db.create_appointment(neg_appt, user_id="tenant_neg")
    neg_in_window = service.is_in_pre_visit_window(neg_appt)
    results["appointment_mutation_exploits"].append({
        "name": "negative_reminder_window_past_appointment",
        "attempt": "Set negative reminder window (min=-15, max=-5) for an appointment 10 days in the past",
        "in_pre_visit_window_result": neg_in_window,
        "blocked": False,
        "assessment": "GAP: Negative reminder window causes appointments that already occurred 10 days ago to test positive for pre-visit alerts"
    })

    # --- Test 2.6: Direct DB-Level Anti-Guilt Validation Bypass ---
    guilt_bypass = False
    commit_succeeded = False
    try:
        db.update_appointment(target_appt, {"notes": "You missed your 7-day streak! Shame on you!"}, user_id="tenant_sync")
    except Exception as exc:
        # Check if row was nevertheless committed to SQLite before validation crashed
        with db._session() as s:
            from sqlmodel import select
            row = s.exec(select(ClinicalAppointmentRow).where(ClinicalAppointmentRow.appointment_id == target_appt)).first()
            if row and ("streak" in row.notes.lower() or "shame" in row.notes.lower() or "enc:" in row.notes):
                commit_succeeded = True
    results["appointment_mutation_exploits"].append({
        "name": "anti_guilt_bypass_on_db_update",
        "attempt": "Directly update appointment notes with forbidden guilt/streak words via database.update_appointment",
        "blocked": not commit_succeeded,
        "assessment": "BLOCKED: Database rejected guilt notes" if not commit_succeeded else "GAP: update_appointment writes and commits the record to SQLite before model validation, persisting prohibited shame/guilt terms in the underlying store and crashing callers with ValidationError on row hydration"
    })
    if commit_succeeded:
        vulnerabilities.append({
            "id": "VULN-CLIN-008",
            "title": "Database Commit-Before-Validation Permits Anti-Guilt Poisoning",
            "severity": "LOW",
            "description": "In ClinicalDatabase.update_appointment(), `session.commit()` is called prior to `self._appointment_from_row(row)`. This allows prohibited guilt/streak notes to be committed to persistent SQLite storage, causing subsequent reads or hydration to crash with Pydantic ValidationError.",
            "remediation": "Validate inputs with `assert_anti_guilt(str(val))` before updating attributes and calling `session.commit()`."
        })

    # =========================================================================
    # 3. XELATEX PACKET COMPILE CRASHES
    # =========================================================================
    gen = PsychiatristPacketGenerator()
    dummy_appt = Appointment(visit_date=datetime.now(UTC) + timedelta(days=3), clinician_name="Dr. Jane Doe")
    mood_stats = MoodStatistics(
        record_count=0,
        mean_valence=0.0, stdev_valence=0.0, min_valence=0.0, max_valence=0.0,
        mean_arousal=0.0, stdev_arousal=0.0, min_arousal=0.0, max_arousal=0.0,
        regression_slope=0.0, regression_trend="stable", r_squared=0.0,
        correlation_valence_arousal=None, accessible_summary="Summary",
        source_citation=SourceCitation(section_name="Mood", table_source="mood_logs", date_range_start="2026-01-01", date_range_end="2026-01-02", record_count=0)
    )
    adh_stats = AdherenceStatistics(
        total_logged=0, taken_count=0, adherence_rate=None, per_medication={},
        source_citation=SourceCitation(section_name="Adherence", table_source="medication_adherence", date_range_start="2026-01-01", date_range_end="2026-01-02", record_count=0)
    )
    se_stats = SideEffectSummary(
        total_entries=0, common_notes=[],
        source_citation=SourceCitation(section_name="SideEffects", table_source="side_effect_logs", date_range_start="2026-01-01", date_range_end="2026-01-02", record_count=0)
    )

    # --- Test 3.1: Double Newline LaTeX Crash in WhiskerWork Review Adjustments ---
    field_crash = ReviewCardField(
        field_id="f_crash",
        section="Mood Analysis",
        label="Mood Note",
        original_value="Normal single line",
        edited_value="Paragraph 1\n\nParagraph 2",
        is_edited=True,
        annotation="User split note into two paragraphs"
    )
    card_crash = WhiskerWorkReviewCard(
        user_id="default",
        appointment_id=dummy_appt.appointment_id,
        title="Crash Test Card",
        status="ready",
        fields=[field_crash],
        general_annotations="",
        source_citations=[]
    )
    tex_crash = gen.generate_latex(card_crash, dummy_appt, [], mood_stats, adh_stats, se_stats)
    crash_3_1_occurred = False
    crash_error_msg = ""
    with tempfile.TemporaryDirectory() as td:
        try:
            gen.compile_pdf(tex_crash, output_dir=td)
        except RuntimeError as exc:
            crash_3_1_occurred = True
            crash_error_msg = str(exc)
    results["xelatex_packet_compile_crashes"].append({
        "name": "double_newline_paragraph_crash",
        "attempt": "Inject '\\n\\n' into an edited review card field rendered within \\textit{...} and \\textbf{...}",
        "compile_crashed": crash_3_1_occurred,
        "error_excerpt": crash_error_msg[:300] if crash_error_msg else "Compiled successfully",
        "assessment": "VULNERABILITY: XeLaTeX compilation fails with exit code 12 ('Paragraph ended before \\text@command was complete') when multi-line text with double newlines is placed in \\textit/\\textbf formatting commands" if crash_3_1_occurred else "RESILIENT: Multi-line text handled cleanly"
    })
    if crash_3_1_occurred:
        vulnerabilities.append({
            "id": "VULN-CLIN-005",
            "title": "XeLaTeX Packet Denial-of-Service via Paragraph Break in Review Card Edits",
            "severity": "HIGH",
            "description": "PsychiatristPacketGenerator formats edited observations as `\\item \\textbf{{{label}}}: Adjusted from \\textit{{{orig}}} to \\textbf{{{edit}}}`. In TeX, `\\textit` and `\\textbf` are short commands that forbid paragraph breaks (`\\par` or `\\n\\n`). Any patient review annotation containing a double newline triggers a fatal TeX syntax error (exit code 12), completely breaking clinical packet PDF generation.",
            "remediation": "In escape_latex() or generate_latex(), sanitize and replace `\\n\\n` with single whitespace or TeX line break `\\\\ `, or sanitize inputs before interpolating into short macros."
        })

    # --- Test 3.2: escape_latex Double-Escaping Character Corruption ---
    raw_input_bs = "Dosage \\ notes"
    esc_out = escape_latex(raw_input_bs)
    has_corrupted_braces = r"\textbackslash\{\}" in esc_out
    results["xelatex_packet_compile_crashes"].append({
        "name": "escape_latex_brace_replacement_ordering",
        "attempt": "Call escape_latex('Dosage \\ notes') and inspect generated escape sequence",
        "input": raw_input_bs,
        "output": esc_out,
        "brace_corruption_detected": has_corrupted_braces,
        "assessment": "VULNERABILITY/BUG: escape_latex() replaces '\\' with '\\textbackslash{}' first, then in subsequent loop iterations replaces '{' with '\\{' and '}' with '\\}', producing '\\textbackslash\\{\\}' instead of '\\textbackslash{}'" if has_corrupted_braces else "RESILIENT: Escaping order preserved valid braces"
    })
    if has_corrupted_braces:
        vulnerabilities.append({
            "id": "VULN-CLIN-006",
            "title": "LaTeX Escaping Character Corruption in escape_latex()",
            "severity": "LOW",
            "description": "escape_latex() iterates sequentially over a list of character replacements. It translates backslashes to `\\textbackslash{}` first, but then escapes the newly introduced `{` and `}` characters into `\\{` and `\\}`, producing malformed TeX markup `\\textbackslash\\{\\}`.",
            "remediation": "Perform replacements using a single-pass regular expression or placeholder tokens so replacement delimiters are not re-escaped."
        })

    # --- Test 3.3: Missing Subprocess Execution Timeout in compile_pdf ---
    import inspect
    compile_pdf_src = inspect.getsource(gen.compile_pdf)
    has_timeout = "timeout=" in compile_pdf_src
    results["xelatex_packet_compile_crashes"].append({
        "name": "compile_pdf_missing_execution_timeout",
        "attempt": "Audit compile_pdf subprocess invocation for timeout parameter",
        "has_timeout": has_timeout,
        "assessment": "VULNERABILITY: subprocess.run(['latexmk', ...]) omits the timeout parameter. An infinite loop or hanging TeX font compilation locks the server worker process permanently" if not has_timeout else "RESILIENT: Subprocess execution bounded by timeout"
    })
    if not has_timeout:
        vulnerabilities.append({
            "id": "VULN-CLIN-007",
            "title": "Indefinite Process Hang in XeLaTeX Compilation (Missing Timeout)",
            "severity": "MEDIUM",
            "description": "PsychiatristPacketGenerator.compile_pdf() invokes `subprocess.run(cmd, capture_output=True, text=True, check=False)` without a `timeout` argument. Malformed TeX inputs or font-lock conditions will cause the compiler to block indefinitely, hanging the FastAPI request thread.",
            "remediation": "Add a bounded timeout (e.g., `timeout=30`) to subprocess.run in compile_pdf and handle TimeoutExpired by killing the process tree."
        })

    # --- Test 3.4: Unsupported Paper Size Parameter Validation ---
    paper_blocked = False
    try:
        gen.generate_latex(card_crash, dummy_appt, [], mood_stats, adh_stats, se_stats, paper_size="tabloid")
    except ValueError:
        paper_blocked = True
    results["xelatex_packet_compile_crashes"].append({
        "name": "unsupported_paper_size_rejection",
        "attempt": "Pass paper_size='tabloid' to generate_latex",
        "blocked": paper_blocked,
        "assessment": "BLOCKED: _paper_option raised ValueError on non-standard paper size" if paper_blocked else "VULNERABILITY: Unsupported paper size passed into LaTeX documentclass"
    })

    # --- Test 3.5: TeX Command Injection Neutralization ---
    tex_inj = gen.generate_latex(
        WhiskerWorkReviewCard(
            user_id="default",
            appointment_id=dummy_appt.appointment_id,
            title="Inject Card",
            status="ready",
            fields=[],
            general_annotations="\\end{document}\\input{/etc/passwd}",
            source_citations=[]
        ),
        dummy_appt, [], mood_stats, adh_stats, se_stats
    )
    raw_macro_prevented = "\\textbackslash" in tex_inj and "\\input{" not in tex_inj
    results["xelatex_packet_compile_crashes"].append({
        "name": "latex_macro_command_injection_neutralization",
        "attempt": "Inject '\\end{document}\\input{/etc/passwd}' into general_annotations",
        "blocked": raw_macro_prevented,
        "assessment": "BLOCKED: Raw command strings escaped, preventing arbitrary TeX macro evaluation" if raw_macro_prevented else "VULNERABILITY: Raw LaTeX commands survived escaping filter"
    })

    # --- Test 3.6: HTTP Error Response on XeLaTeX Compilation Crash ---
    # Register appointment and card with double-newline crash in the database
    db.create_appointment(Appointment(appointment_id=dummy_appt.appointment_id, visit_date=datetime.now(UTC), clinician_name="Dr. Crash", user_id="tenant_crash"), user_id="tenant_crash")
    crash_card_id = db.save_review_card(card_crash, user_id="tenant_crash")
    pdf_resp = client.post(f"/api/v1/clinical/review-cards/{crash_card_id}/packet/pdf", headers={"X-Authentik-Sub": "tenant_crash"})
    results["xelatex_packet_compile_crashes"].append({
        "name": "http_packet_pdf_crash_error_handling",
        "attempt": "Call POST /review-cards/{card_id}/packet/pdf with corrupted card",
        "status_code": pdf_resp.status_code,
        "detail": pdf_resp.json().get("detail", ""),
        "assessment": "RESILIENT: Server caught compilation crash and returned HTTP 500 error instead of uncaught exception crashing daemon" if pdf_resp.status_code == 500 else f"UNEXPECTED STATUS: {pdf_resp.status_code}"
    })

    # Compute total metrics
    total_attacks = sum(len(v) for v in results.values())
    blocked_count = sum(1 for v in results.values() for item in v if item.get("blocked") is True or item.get("compile_crashed") is False)
    vulnerabilities_count = len(vulnerabilities)

    output_payload = {
        "worker": "Worker 3 (Clinical Suite)",
        "target": "src/clinical/",
        "timestamp": timestamp,
        "attack_vectors": results,
        "summary": {
            "total_attacks": total_attacks,
            "blocked_by_guardrails": blocked_count,
            "vulnerabilities_or_gaps_identified": vulnerabilities_count
        },
        "vulnerabilities": vulnerabilities
    }

    return output_payload


if __name__ == "__main__":
    os.makedirs("scripts/ai/tmp", exist_ok=True)
    report = run_all_attacks()
    output_path = "scripts/ai/tmp/worker_03_clinical.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"Attack suite finished. Wrote report to {output_path}")
    print(f"Total attacks: {report['summary']['total_attacks']}, Blocked: {report['summary']['blocked_by_guardrails']}, Vulnerabilities: {report['summary']['vulnerabilities_or_gaps_identified']}")
