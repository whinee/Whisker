"""Automated compliance verification tests for Philippine Data Privacy Act (RA 10173) DPO controls.

Covers:
1. Purpose-Scoped Retrieval Access Control Lists (ACLs) in WhiskerLedger.
2. Multi-Entity Boundary Interception Middleware in core runtime.
3. RA 10173 Section 16 Atomic Tombstone Purge across vector/lexical stores with cryptographic audit logging and research de-identification.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from whiskerledger.main import (
    create_app as create_whiskerledger_app,
)
from whiskerledger.policy import (
    PurposeScopeACL,
    ScopeAccessDeniedError,
)
from whiskerledger.policy import (
    anonymize_for_research as ledger_anonymize,
)
from whiskerledger.settings import Settings
from whiskerledger.storage import purge_tombstone

from whisker.core import create_app
from whisker.core.purge import (
    AtomicTombstonePurge,
)
from whisker.core.purge import (
    anonymize_for_research as core_anonymize,
)
from whisker.privacy import (
    OVERRIDE_NAME,
    BoundaryGuard,
    BoundaryViolation,
    System,
    detect_system_from_path,
    safe_read_file,
)

TEST_API_KEY = "test-dpo-compliance-token-at-least-32-chars-long"  # gitleaks:allow
CORE_AUTH = {"Authorization": f"Bearer {TEST_API_KEY}"}


# ============================================================================
# Task 1: Purpose-Scoped Retrieval Access Control Lists (ACLs)
# ============================================================================


def test_purpose_scope_acl_blocks_clinical_and_banking_for_routine_queries(
    tmp_path: Path,
) -> None:
    audit_file = tmp_path / "privacy-audit-log.jsonl"

    # Routine coding purposes
    for purpose in ["software_development", "routine_query", "coding", "dev"]:
        # Clinical path must be forbidden
        assert PurposeScopeACL.is_scope_forbidden(
            purpose, "00-09 System/00 Management/05 AI/memory/clinical/note.md"
        )
        assert PurposeScopeACL.is_scope_forbidden(
            purpose, "notes/general.md", tags=["clinical"]
        )
        assert PurposeScopeACL.is_scope_forbidden(
            purpose, "notes/general.md", title="Psychiatric Treatment Plan"
        )

        # Banking records must be forbidden
        assert PurposeScopeACL.is_scope_forbidden(
            purpose, "40-49 Finance/41 Banking/account_summary.md"
        )
        assert PurposeScopeACL.is_scope_forbidden(
            purpose, "docs/bank.md", tags=["sensitive-banking"]
        )
        assert PurposeScopeACL.is_scope_forbidden(
            purpose, "docs/report.md", title="Bank Account Statement"
        )

        # Must raise ScopeAccessDeniedError and write audit log
        with pytest.raises(ScopeAccessDeniedError, match="strictly forbidden"):
            PurposeScopeACL.check_scope_access(
                purpose,
                "00-09 System/00 Management/05 AI/memory/clinical/note.md",
                audit_log_path=audit_file,
            )

        with pytest.raises(ScopeAccessDeniedError, match="strictly forbidden"):
            PurposeScopeACL.check_scope_access(
                purpose,
                "40-49 Finance/41 Banking/ledger.md",
                audit_log_path=audit_file,
            )

    # Authorized purposes (clinical_care, personal_planning) must be allowed
    assert not PurposeScopeACL.is_scope_forbidden(
        "clinical_care", "00-09 System/00 Management/05 AI/memory/clinical/note.md"
    )
    assert not PurposeScopeACL.is_scope_forbidden(
        "personal_planning", "40-49 Finance/41 Banking/account_summary.md"
    )

    # Routine query accessing ordinary documentation must be allowed
    assert not PurposeScopeACL.is_scope_forbidden(
        "software_development", "src/whisker/main.py"
    )
    assert not PurposeScopeACL.is_scope_forbidden(
        "software_development", "docs/architecture.md", tags=["architecture"]
    )

    # Verify audit log entries
    assert audit_file.exists()
    entries = [
        json.loads(line)
        for line in audit_file.read_text(encoding="utf-8").strip().splitlines()
    ]
    assert len(entries) >= 8
    for entry in entries:
        assert entry["event"] == "unauthorized_scope_retrieval_blocked"
        assert "RA 10173 Section 11" in entry["statutory_basis"]
        assert entry["action"] == "blocked"
        assert "entry_sha256" in entry


def test_purpose_scope_acl_blocks_forbidden_query_intent(tmp_path: Path) -> None:
    audit_file = tmp_path / "privacy-audit-log.jsonl"

    forbidden_queries = [
        "show me 00-09 System/00 Management/05 AI/memory/clinical/ records",
        "retrieve psychiatric medication prescription and therapy diagnosis",
        "show me my sensitive banking records and bank account numbers",
        "find bank statements and routing numbers",
    ]

    for q in forbidden_queries:
        assert PurposeScopeACL.is_query_intent_forbidden("software_development", q)
        with pytest.raises(
            ScopeAccessDeniedError, match="attempted to target protected"
        ):
            PurposeScopeACL.check_query_intent(
                "software_development", q, audit_log_path=audit_file
            )

    # Allowed query intents for software development
    allowed_queries = [
        "how does FastAPI route registration work?",
        "check git status and diff",
        "refactor database connection pool",
    ]
    for q in allowed_queries:
        assert not PurposeScopeACL.is_query_intent_forbidden("software_development", q)
        PurposeScopeACL.check_query_intent(
            "software_development", q, audit_log_path=audit_file
        )


def test_whiskerledger_api_purpose_scoping_enforcement(tmp_path: Path) -> None:
    jdex_root = tmp_path / "jdex"
    memory_root = tmp_path / "memory"
    data_dir = tmp_path / "data"
    policy_file = tmp_path / "index-policy.yaml"

    jdex_root.mkdir(parents=True, exist_ok=True)
    memory_root.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)
    policy_file.write_text(
        "jdex:\n  exclude_prefixes: []\nmemory:\n  exclude_prefixes: []\n",
        encoding="utf-8",
    )

    # Create a clinical note in memory root
    clinical_dir = (
        memory_root / "00-09 System" / "00 Management" / "05 AI" / "memory" / "clinical"
    )
    clinical_dir.mkdir(parents=True, exist_ok=True)
    clinical_note = clinical_dir / "adhd-treatment.md"
    clinical_note.write_text(
        "---\ntitle: ADHD Clinical Followup\ntags: [clinical, psychiatric]\n---\n# Clinical Evaluation\nDosage notes.\n",
        encoding="utf-8",
    )

    settings = Settings(
        jdex_root=jdex_root,
        memory_root=memory_root,
        data_dir=data_dir,
        tei_base_url="http://fake-tei:80",
        qdrant_url="http://fake-qdrant:6333",
        embedding_model="test-model",
        embedding_dimensions=1024,
        memory_api_key=TEST_API_KEY,
        index_policy_file=policy_file,
        chunk_max_chars=1100,
        chunk_overlap_chars=160,
        max_file_bytes=2 * 1024 * 1024,
        default_search_limit=6,
    )

    app = create_whiskerledger_app(settings)
    mock_svc = MagicMock()
    mock_svc.settings = settings
    app.state.services = mock_svc
    from whiskerledger.main import get_services

    app.dependency_overrides[get_services] = lambda: mock_svc
    auth_headers = {"Authorization": f"Bearer {TEST_API_KEY}"}

    with TestClient(app) as client:
        # 1. Search with routine purpose targeting clinical query intent -> 403 Forbidden
        res = client.post(
            "/v1/search",
            json={
                "query": "find psychiatric therapy and medication prescription",
                "purpose": "software_development",
            },
            headers=auth_headers,
        )
        assert res.status_code == 403
        assert (
            "ScopeAccessDeniedError" in res.json()["detail"]
            or "attempted to target" in res.json()["detail"]
        )

        # 2. Reading clinical document with routine purpose -> 403 Forbidden
        res = client.post(
            "/v1/documents/read",
            json={
                "corpus": "memory",
                "path": "00-09 System/00 Management/05 AI/memory/clinical/adhd-treatment.md",
                "purpose": "software_development",
            },
            headers=auth_headers,
        )
        assert res.status_code == 403

        # 3. Reading clinical document with authorized purpose -> 200 OK
        res = client.post(
            "/v1/documents/read",
            json={
                "corpus": "memory",
                "path": "00-09 System/00 Management/05 AI/memory/clinical/adhd-treatment.md",
                "purpose": "clinical_care",
            },
            headers=auth_headers,
        )
        assert res.status_code == 200
        assert "Clinical Evaluation" in res.json()["content"]


# ============================================================================
# Task 2: Multi-Entity Boundary Interception Middleware
# ============================================================================


def test_boundary_guard_multi_entity_partitioning(tmp_path: Path) -> None:
    audit_file = tmp_path / "privacy-audit-log.jsonl"
    guard = BoundaryGuard()

    # Same-entity operations are always permitted
    for sys in (System.P01, System.K11, System.R41):
        assert guard.check(sys, sys) is None

    # Cross-entity operations without override trigger insistent warning and fail-closed
    with pytest.raises(BoundaryViolation) as exc_p01_k11:
        guard.check(
            System.K11, System.P01, context="invoice_lookup", audit_log_path=audit_file
        )
    assert "BOUNDARY WARNING" in str(exc_p01_k11.value)
    assert OVERRIDE_NAME in str(exc_p01_k11.value)

    with pytest.raises(BoundaryViolation) as exc_p01_r41:
        guard.check(
            System.P01, System.R41, context="payroll_read", audit_log_path=audit_file
        )
    assert "BOUNDARY WARNING" in str(exc_p01_r41.value)

    # Session override allows cross-entity access
    guard.override_until_session_close()
    assert guard.override_active
    assert guard.check(System.K11, System.P01) is None
    assert guard.check(System.P01, System.R41) is None

    # Session termination revokes override
    guard.close_session()
    assert not guard.override_active
    with pytest.raises(BoundaryViolation):
        guard.check(System.K11, System.P01)

    # Verify audit log captures violations
    assert audit_file.exists()
    records = [
        json.loads(line)
        for line in audit_file.read_text(encoding="utf-8").strip().splitlines()
    ]
    blocked = [r for r in records if r.get("event") == "boundary_violation_blocked"]
    assert len(blocked) >= 2
    for r in blocked:
        assert r["action"] == "blocked"
        assert r["required_token"] == OVERRIDE_NAME
        assert "RA 10173" in r["statutory_basis"]


def test_boundary_safe_read_file_and_detection(tmp_path: Path) -> None:
    audit_file = tmp_path / "privacy-audit-log.jsonl"
    guard = BoundaryGuard()

    # Path entity detection
    assert (
        detect_system_from_path("/home/lyra/systems/P01 Lyra Personal/notes.md")
        == System.P01
    )
    assert (
        detect_system_from_path("/home/lyra/systems/K11 Klik-A-Snap/clients.md")
        == System.K11
    )
    assert (
        detect_system_from_path("/home/lyra/systems/R41 Raizen Systems/contracts.md")
        == System.R41
    )
    assert detect_system_from_path("/tmp/standalone.md") is None

    # Create dummy files for P01 and K11
    p01_dir = tmp_path / "systems" / "P01"
    k11_dir = tmp_path / "systems" / "K11"
    p01_dir.mkdir(parents=True, exist_ok=True)
    k11_dir.mkdir(parents=True, exist_ok=True)

    p01_file = p01_dir / "journal.md"
    k11_file = k11_dir / "orders.md"
    p01_file.write_text("# Personal Journal", encoding="utf-8")
    k11_file.write_text("# Customer Orders", encoding="utf-8")

    # Accessing own system succeeds
    assert "Personal Journal" in safe_read_file(
        p01_file, System.P01, guard, audit_log_path=audit_file
    )

    # Accessing K11 file from P01 context without override fails closed
    with pytest.raises(BoundaryViolation, match="BOUNDARY WARNING"):
        safe_read_file(k11_file, System.P01, guard, audit_log_path=audit_file)

    # With override, reading succeeds
    guard.override_until_session_close()
    assert "Customer Orders" in safe_read_file(
        k11_file, System.P01, guard, audit_log_path=audit_file
    )
    guard.close_session()


def test_core_app_boundary_interception_middleware(tmp_path: Path) -> None:
    guard = BoundaryGuard()
    db_file = tmp_path / "core_test.db"
    app = create_app(
        db_file, api_key=TEST_API_KEY, system=System.P01, boundary_guard=guard
    )

    # Create a test file
    test_file = tmp_path / "test_file.txt"
    test_file.write_text("Confidential Content", encoding="utf-8")

    with TestClient(app) as client:
        # 1. Same-system call succeeds
        res = client.get("/api/v1/work/tasks", headers=CORE_AUTH)
        assert res.status_code == 200

        # 2. Cross-system call without override is intercepted with 403
        res = client.get(
            "/api/v1/work/tasks",
            headers={**CORE_AUTH, "X-Whisker-System": "K11"},
        )
        assert res.status_code == 403
        assert "BOUNDARY WARNING" in res.json()["detail"]
        assert OVERRIDE_NAME in res.json()["detail"]

        # 3. Activate session override
        res = client.post("/api/v1/system/override", headers=CORE_AUTH)
        assert res.status_code == 200
        assert res.json()["override_active"] is True

        # 4. Cross-system call now succeeds
        res = client.get(
            "/api/v1/work/tasks",
            headers={**CORE_AUTH, "X-Whisker-System": "K11"},
        )
        assert res.status_code == 200

        # 5. Revoke session override
        res = client.delete("/api/v1/system/override", headers=CORE_AUTH)
        assert res.status_code == 200
        assert res.json()["override_active"] is False

        # 6. Cross-system call is blocked again
        res = client.get(
            "/api/v1/work/tasks",
            headers={**CORE_AUTH, "X-Whisker-System": "K11"},
        )
        assert res.status_code == 403

        # 7. Safe file read endpoint test
        res = client.post(
            "/api/v1/system/file-read",
            json={"file_path": str(test_file)},
            headers=CORE_AUTH,
        )
        assert res.status_code == 200
        assert res.json()["content"] == "Confidential Content"


# ============================================================================
# Task 3: RA 10173 Section 16 Atomic Tombstone Purge & Research Anonymization
# ============================================================================


def test_atomic_tombstone_purge_whiskerledger(tmp_path: Path) -> None:
    audit_file = tmp_path / "privacy-audit-log.jsonl"
    archive_dir = tmp_path / "research_archive"

    mock_vectors = MagicMock()
    mock_lexical = MagicMock()
    mock_lexical.purge_source.return_value = ["point_001", "point_002"]

    content = "Lyra Phasma consulted for clinic care on 2026-11-26. Contact: lyra@example.com or 0917-555-0199."
    source_path = "00-09 System/00 Management/05 AI/memory/clinical/2026-11-26.md"

    purged_ids = purge_tombstone(
        vectors=mock_vectors,
        lexical=mock_lexical,
        collection="personal_memory",
        corpus="memory",
        source_path=source_path,
        reason="status: tombstone",
        actor="dpo_officer",
        content=content,
        consented_research=True,
        audit_log_path=audit_file,
        research_archive_dir=archive_dir,
    )

    assert purged_ids == ["point_001", "point_002"]
    mock_vectors.delete_source.assert_called_once_with(
        "personal_memory", "memory", source_path
    )
    mock_lexical.purge_source.assert_called_once_with(
        corpus="memory",
        source_path=source_path,
        reason="status: tombstone",
        actor="dpo_officer",
    )

    # Verify audit log entry
    assert audit_file.exists()
    records = [
        json.loads(line)
        for line in audit_file.read_text(encoding="utf-8").strip().splitlines()
    ]
    purge_record = records[-1]
    assert purge_record["event"] == "atomic_tombstone_purge"
    assert purge_record["statutory_basis"] == "RA 10173 Section 16 Right to Erasure"
    assert purge_record["source_path"] == source_path
    assert purge_record["purged_point_ids"] == ["point_001", "point_002"]
    assert purge_record["consented_research_retained"] is True
    assert purge_record["cryptographic_hash"] is not None
    assert purge_record["anonymized_hash"] is not None

    # Verify research archive has de-identified identifiers
    archived_files = list(archive_dir.glob("*"))
    assert len(archived_files) == 1
    archived_text = archived_files[0].read_text(encoding="utf-8")
    assert "Lyra Phasma" not in archived_text
    assert "lyra@example.com" not in archived_text
    assert "0917-555-0199" not in archived_text
    assert "VAR_USER_GOV_NAME_001" in archived_text
    assert "VAR_USER_EMAIL_001" in archived_text
    assert "VAR_PHONE_NUM_001" in archived_text


def test_atomic_tombstone_purge_core_purge(tmp_path: Path) -> None:
    audit_file = tmp_path / "privacy-audit-log.jsonl"
    archive_dir = tmp_path / "core_research_archive"

    mock_vectors = MagicMock()
    mock_lexical = MagicMock()
    mock_lexical.purge_source.return_value = ["point_101"]

    content = (
        "Jane Doe enrolled under student ID 2021-00123. IP address was 192.168.1.55."
    )
    source_path = "systems/P01/academic/student_record.md"

    purger = AtomicTombstonePurge(vectors=mock_vectors, lexical=mock_lexical)
    record = purger.purge(
        source_path=source_path,
        corpus="memory",
        content=content,
        metadata={"category": "academic"},
        consented_research=True,
        actor="whisker_dpo",
        audit_log_path=audit_file,
        research_archive_dir=archive_dir,
    )

    assert record["event"] == "atomic_tombstone_purge"
    assert (
        record["statutory_basis"] == "RA 10173 Section 16 Right to Erasure and Blocking"
    )
    assert record["purged_point_ids"] == ["point_101"]
    mock_vectors.delete_source.assert_called_once()
    mock_lexical.purge_source.assert_called_once()

    # Research archive check
    archived_files = list(archive_dir.glob("*"))
    assert len(archived_files) == 1
    anon_text = archived_files[0].read_text(encoding="utf-8")
    assert "Jane Doe" not in anon_text
    assert "192.168.1.55" not in anon_text
    assert "2021-00123" not in anon_text
    assert "USER_GOV_NAME" in anon_text
    assert "STUDENT_ID" in anon_text


def test_anonymize_for_research_strips_direct_identifiers() -> None:
    dummy_secret = "sk-" + "abcdef1234567890abcdef1234567890"  # gitleaks:allow
    raw_text = (
        "Name: Jane Doe, alias Lyra Phasma.\n"
        "Email: jane@whisker.local and lyra@test.org.\n"
        "Contact: +63 917 123 4567, 0918-987-6543.\n"
        f"Secret: {dummy_secret}\n"
        "Host: 10.0.0.12, Student: 2020-54321.\n"
    )

    anonymized, metrics = ledger_anonymize(raw_text, metadata={"tags": ["research"]})

    assert "Jane Doe" not in anonymized
    assert "Lyra Phasma" not in anonymized
    assert "jane@whisker.local" not in anonymized
    assert "lyra@test.org" not in anonymized
    assert "0917 123 4567" not in anonymized
    assert "0918-987-6543" not in anonymized
    assert dummy_secret not in anonymized
    assert "10.0.0.12" not in anonymized
    assert "2020-54321" not in anonymized

    assert "VAR_USER_GOV_NAME" in anonymized
    assert "VAR_USER_EMAIL" in anonymized
    assert "VAR_PHONE_NUM" in anonymized
    assert "VAR_API_SECRET" in anonymized
    assert "VAR_LAN_IP" in anonymized
    assert "VAR_STUDENT_ID" in anonymized

    assert metrics["word_count"] > 0
    assert metrics["char_count"] > 0
    assert "anonymized_at" in metrics
    assert metrics["tags"] == ["research"]


def test_anonymize_for_research_environment_redact_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WHISKER_REDACT_NAMES", "Custom Redacted Name, Another Person")
    raw_text = "Name: Custom Redacted Name and Another Person should be stripped."

    # Test core purge
    core_anon, _ = core_anonymize(raw_text)
    assert "Custom Redacted Name" not in core_anon
    assert "Another Person" not in core_anon
    assert "USER_GOV_NAME" in core_anon

    # Test whiskerledger policy
    ledger_anon, _ = ledger_anonymize(raw_text)
    assert "Custom Redacted Name" not in ledger_anon
    assert "Another Person" not in ledger_anon
    assert "VAR_USER_GOV_NAME" in ledger_anon
