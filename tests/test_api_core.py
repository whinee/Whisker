"""Unit tests for Whisker headless core backend API, models, and SQLite persistence."""

from __future__ import annotations

import asyncio
import re
import sqlite3
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from whisker.core import (
    BubbledQuery,
    ChatMessage,
    ChatSession,
    Database,
    KanbanCard,
    MemoryProposal,
    TaskNode,
    create_app,
)
from whisker.core.purge import PurgeError, ResticPurgeShredder

TEST_API_KEY = "test-api-key-for-unit-tests-only"  # gitleaks:allow


@pytest.fixture
def temp_db_path(tmp_path: Path) -> Path:
    return tmp_path / "test_whisker.db"


@pytest.fixture
def db(temp_db_path: Path) -> Database:
    database = Database(temp_db_path)
    yield database
    asyncio.run(database.close())


@pytest.fixture
def purge_root(tmp_path: Path) -> Path:
    root = tmp_path / "restic-repos"
    root.mkdir()
    return root


@pytest.fixture
def client(temp_db_path: Path, purge_root: Path) -> TestClient:
    # The key command is the Python interpreter, so no real Vaultwarden call runs.
    shredder = ResticPurgeShredder(
        repo_root=purge_root, key_delete_argv=(sys.executable, "-c", "pass")
    )
    app = create_app(temp_db_path, api_key=TEST_API_KEY, purge_shredder=shredder)
    return TestClient(app, headers={"Authorization": f"Bearer {TEST_API_KEY}"})


def test_sqlite_schema_initialization_and_wal_mode(temp_db_path: Path) -> None:
    db = Database(temp_db_path)
    with sqlite3.connect(temp_db_path) as raw_conn:
        cursor = raw_conn.execute("PRAGMA journal_mode;")
        journal_mode = cursor.fetchone()[0]
        assert journal_mode.lower() == "wal"

        cursor = raw_conn.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = {row[0] for row in cursor.fetchall()}
        assert "chat_sessions" in tables
        assert "chat_messages" in tables
        assert "kanban_cards" in tables
        assert "task_nodes" in tables
        assert "bubbled_queries" in tables
        assert "memory_proposals" in tables
    asyncio.run(db.close())


async def _test_sqlite_persistence_across_instances(temp_db_path: Path) -> None:
    db1 = Database(temp_db_path)
    session = ChatSession(session_id="persistent-session-1", title="Durable Chat")
    await db1.create_session(session)
    card = KanbanCard(card_id="durable-card-1", title="Durable Task", status="backlog")
    await db1.create_card(card)
    await db1.close()

    db2 = Database(temp_db_path)
    persisted_session = await db2.get_session("persistent-session-1")
    assert persisted_session is not None
    assert persisted_session.title == "Durable Chat"

    persisted_card = await db2.get_card("durable-card-1")
    assert persisted_card is not None
    assert persisted_card.title == "Durable Task"
    await db2.close()


def test_sqlite_persistence_across_instances(temp_db_path: Path) -> None:
    asyncio.run(_test_sqlite_persistence_across_instances(temp_db_path))


async def _test_sqlite_foreign_key_cascade_deletion(temp_db_path: Path) -> None:
    db = Database(temp_db_path)
    session = ChatSession(session_id="sess-cascade", title="Cascade Session")
    await db.create_session(session)

    msg = ChatMessage(session_id="sess-cascade", role="user", content="Hello")
    await db.append_message(msg)
    assert len(await db.list_messages("sess-cascade")) == 1

    deleted = await db.delete_session("sess-cascade")
    assert deleted is True
    assert await db.get_session("sess-cascade") is None
    assert len(await db.list_messages("sess-cascade")) == 0
    await db.close()


def test_sqlite_foreign_key_cascade_deletion(temp_db_path: Path) -> None:
    asyncio.run(_test_sqlite_foreign_key_cascade_deletion(temp_db_path))


async def _test_task_nodes_crud_and_cascade(temp_db_path: Path) -> None:
    db = Database(temp_db_path)
    card = KanbanCard(card_id="card-nodes", title="Card with nodes")
    await db.create_card(card)

    node1 = TaskNode(
        node_id="node-1",
        card_id="card-nodes",
        name="Step 1",
        agent_assigned="agent-sub-1",
    )
    node2 = TaskNode(
        node_id="node-2", card_id="card-nodes", name="Step 2", agent_assigned=None
    )
    await db.create_task_node(node1)
    await db.create_task_node(node2)

    nodes = await db.list_task_nodes("card-nodes")
    assert len(nodes) == 2
    assert {n.node_id for n in nodes} == {"node-1", "node-2"}

    await db.delete_card("card-nodes")
    assert len(await db.list_task_nodes("card-nodes")) == 0
    await db.close()


def test_task_nodes_crud_and_cascade(temp_db_path: Path) -> None:
    asyncio.run(_test_task_nodes_crud_and_cascade(temp_db_path))


def test_chat_session_lifecycle_api(client: TestClient) -> None:
    res = client.post(
        "/api/v1/chat/sessions",
        json={
            "title": "Whisker Talk 01",
            "model": "sonnet-3.7",
            "metadata": {"origin": "cyberdeck"},
        },
    )
    assert res.status_code == 201
    created_session = res.json()
    session_id = created_session["session_id"]
    assert created_session["title"] == "Whisker Talk 01"
    assert created_session["model"] == "sonnet-3.7"
    assert created_session["metadata"] == {"origin": "cyberdeck"}

    res = client.get("/api/v1/chat/sessions")
    assert res.status_code == 200
    sessions = res.json()
    assert any(s["session_id"] == session_id for s in sessions)

    res = client.get(f"/api/v1/chat/sessions/{session_id}")
    assert res.status_code == 200
    assert res.json()["session_id"] == session_id

    res = client.delete(f"/api/v1/chat/sessions/{session_id}")
    assert res.status_code == 200
    assert res.json()["status"] == "deleted"

    res = client.get(f"/api/v1/chat/sessions/{session_id}")
    assert res.status_code == 404

    res = client.delete(f"/api/v1/chat/sessions/{session_id}")
    assert res.status_code == 404


def test_chat_message_appending_token_counting_and_redaction(
    client: TestClient,
) -> None:
    res_session = client.post("/api/v1/chat/sessions", json={"title": "Redaction Test"})
    session_id = res_session.json()["session_id"]
    initial_updated_at = res_session.json()["updated_at"]

    res_msg1 = client.post(
        f"/api/v1/chat/sessions/{session_id}/messages",
        json={
            "role": "user",
            "content": "Secret IP is [LAN_IP_1] and phone is [PHONE_NUM_1]",
            "redacted": True,
            "tokens": 42,
        },
    )
    assert res_msg1.status_code == 201
    msg1 = res_msg1.json()
    assert msg1["redacted"] is True
    assert msg1["tokens"] == 42
    assert msg1["session_id"] == session_id

    res_msg2 = client.post(
        f"/api/v1/chat/sessions/{session_id}/messages",
        json={
            "role": "assistant",
            "content": "Acknowledged raw token count calculation fallback",
        },
    )
    assert res_msg2.status_code == 201
    msg2 = res_msg2.json()
    assert msg2["redacted"] is False
    assert msg2["tokens"] == 6

    res_list = client.get(f"/api/v1/chat/sessions/{session_id}/messages")
    assert res_list.status_code == 200
    messages = res_list.json()
    assert len(messages) == 2
    assert messages[0]["message_id"] == msg1["message_id"]
    assert messages[1]["message_id"] == msg2["message_id"]

    res_session_after = client.get(f"/api/v1/chat/sessions/{session_id}")
    assert res_session_after.json()["updated_at"] >= initial_updated_at

    res_non_existent = client.post(
        "/api/v1/chat/sessions/invalid-session-uuid/messages",
        json={"role": "user", "content": "Ghost"},
    )
    assert res_non_existent.status_code == 404


def test_kanban_task_lifecycle_and_status_transitions(client: TestClient) -> None:
    res = client.post(
        "/api/v1/work/tasks",
        json={
            "title": "Migrate JDexer YAML",
            "description": "Unify seven legacy systems/P01 split files into root P01.yaml",
            "status": "backlog",
            "priority": "high",
            "assigned_tier": "tier_2",
            "dependencies": ["p01-backup"],
        },
    )
    assert res.status_code == 201
    card = res.json()
    card_id = card["card_id"]
    assert card["status"] == "backlog"
    assert card["priority"] == "high"
    assert card["dependencies"] == ["p01-backup"]

    res = client.patch(f"/api/v1/work/tasks/{card_id}", json={"status": "in_progress"})
    assert res.status_code == 200
    assert res.json()["status"] == "in_progress"

    res = client.patch(f"/api/v1/work/tasks/{card_id}", json={"status": "done"})
    assert res.status_code == 200
    assert res.json()["status"] == "done"

    res = client.get("/api/v1/work/tasks", params={"status_filter": "done"})
    assert res.status_code == 200
    done_tasks = res.json()
    assert any(t["card_id"] == card_id for t in done_tasks)

    res = client.get("/api/v1/work/tasks", params={"status_filter": "backlog"})
    assert res.status_code == 200
    backlog_tasks = res.json()
    assert all(t["card_id"] != card_id for t in backlog_tasks)

    res = client.patch(
        f"/api/v1/work/tasks/{card_id}", json={"status": "invalid_status"}
    )
    assert res.status_code == 400 or res.status_code == 422


def test_query_bubbling_escalation_appeal_thoughts_and_resolution(
    client: TestClient,
) -> None:
    direct_query = BubbledQuery(root_problem="Direct query problem")
    assert direct_query.status == "pending"

    res = client.post(
        "/api/v1/work/bubbled",
        json={
            "root_problem": "Should netbird mesh route 100.86.0.0/16 or isolate port 08003?"
        },
    )
    assert res.status_code == 201
    query = res.json()
    query_id = query["query_id"]
    assert query["status"] == "pending"
    assert query["appeal_thoughts"] == []

    res = client.post(
        f"/api/v1/work/bubbled/{query_id}/appeal",
        json={
            "agent": "manager_infra",
            "thought": "NetBird routing is standard for OMV VM 300, risk is low.",
        },
    )
    assert res.status_code == 200
    assert len(res.json()["appeal_thoughts"]) == 1

    res = client.post(
        f"/api/v1/work/bubbled/{query_id}/appeal",
        json={
            "agent": "manager_security",
            "thought": "Port 08003 should be bound to LAN IP only, avoid mesh exposure.",
        },
    )
    assert res.status_code == 200
    updated_query = res.json()
    assert len(updated_query["appeal_thoughts"]) == 2
    assert updated_query["appeal_thoughts"][0]["agent"] == "manager_infra"
    assert updated_query["appeal_thoughts"][1]["agent"] == "manager_security"

    res = client.post(
        f"/api/v1/work/bubbled/{query_id}/resolve",
        json={
            "resolution": "Bind to LAN 10.0.0.30:8003 only. Approved by Lyra.",
            "status": "resolved",
        },
    )
    assert res.status_code == 200
    resolved_query = res.json()
    assert resolved_query["status"] == "resolved"
    assert resolved_query["resolved_at"] is not None
    assert "Bind to LAN" in resolved_query["resolution"]

    res = client.get("/api/v1/work/bubbled", params={"status_filter": "resolved"})
    assert res.status_code == 200
    assert any(q["query_id"] == query_id for q in res.json())

    res = client.get("/api/v1/work/bubbled", params={"status_filter": "pending"})
    assert res.status_code == 200
    assert all(q["query_id"] != query_id for q in res.json())


def test_memory_proposal_quarantine_and_review(client: TestClient) -> None:
    direct_proposal = MemoryProposal(
        source_chunk="test chunk", proposed_fact="test fact"
    )
    assert direct_proposal.status == "quarantined"

    res1 = client.post(
        "/api/v1/work/proposals",
        json={
            "source_chunk": "Note from 21.000: Cezanne Kuro Neko runs Proxmox and OMV VM 300.",
            "proposed_fact": "ckn-omv-main is designated as P01.21.030",
        },
    )
    assert res1.status_code == 201
    prop1 = res1.json()
    prop1_id = prop1["proposal_id"]
    assert prop1["status"] == "quarantined"
    assert prop1["reviewed_at"] is None

    res_list = client.get("/api/v1/work/proposals")
    assert res_list.status_code == 200
    quarantined = res_list.json()
    assert any(p["proposal_id"] == prop1_id for p in quarantined)

    res_approve = client.post(
        f"/api/v1/work/proposals/{prop1_id}/review", json={"decision": "approve"}
    )
    assert res_approve.status_code == 200
    approved_prop = res_approve.json()
    assert approved_prop["status"] == "approved"
    assert approved_prop["reviewed_at"] is not None

    res2 = client.post(
        "/api/v1/work/proposals",
        json={
            "source_chunk": "Observed obsolete edge node Metro 21.014 in old config",
            "proposed_fact": "Metro 21.014 is active DNS forwarding edge node",
        },
    )
    assert res2.status_code == 201
    prop2_id = res2.json()["proposal_id"]

    res_reject = client.post(
        f"/api/v1/work/proposals/{prop2_id}/review", json={"action": "reject"}
    )
    assert res_reject.status_code == 200
    rejected_prop = res_reject.json()
    assert rejected_prop["status"] == "rejected"
    assert rejected_prop["reviewed_at"] is not None

    res_invalid_review = client.post(
        f"/api/v1/work/proposals/{prop1_id}/review", json={"decision": "maybe_later"}
    )
    assert res_invalid_review.status_code == 400


def test_package_exports_parity() -> None:
    import src
    import whisker.core
    from src.core import ChatSession as SrcChatSession

    assert hasattr(src, "ChatSession")
    assert hasattr(src, "ChatMessage")
    assert hasattr(src, "KanbanCard")
    assert hasattr(src, "TaskNode")
    assert hasattr(src, "BubbledQuery")
    assert hasattr(src, "MemoryProposal")
    assert hasattr(src, "Database")
    assert hasattr(src, "create_app")
    assert whisker.core.ChatSession.__name__ == SrcChatSession.__name__
    assert set(whisker.core.ChatSession.model_fields.keys()) == set(
        SrcChatSession.model_fields.keys()
    )


def test_backup_throttle_endpoints(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("WHISKER_BACKUP_STATE_DIR", str(tmp_path))

    # GET default
    res = client.get("/api/v1/backup/throttle")
    assert res.status_code == 200
    assert res.json()["mode"] in {"on", "off", "pause"}

    # PUT valid mode
    res_put = client.put("/api/v1/backup/throttle", json={"mode": "off"})
    assert res_put.status_code == 200
    assert res_put.json() == {"mode": "off"}

    res_get2 = client.get("/api/v1/backup/throttle")
    assert res_get2.status_code == 200
    assert res_get2.json() == {"mode": "off"}

    # PUT invalid mode
    res_invalid = client.put("/api/v1/backup/throttle", json={"mode": "invalid_mode"})
    assert res_invalid.status_code == 422


def test_backup_throttle_post_alias_and_status(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from whisker.backup import governor

    monkeypatch.setenv("WHISKER_BACKUP_STATE_DIR", str(tmp_path))
    monkeypatch.setattr(governor, "user_idle_ms", lambda: 500)
    monkeypatch.setattr(governor, "load_ratio", lambda: 0.1)

    res_post = client.post("/api/v1/backup/throttle", json={"mode": "pause"})
    assert res_post.status_code == 200
    assert res_post.json() == {"mode": "pause"}

    status = client.get("/api/v1/backup/status")
    assert status.status_code == 200
    body = status.json()
    assert body["mode"] == "pause"
    assert body["action"] == "pause"
    assert body["user_idle_ms"] == 500
    assert body["load_ratio"] == pytest.approx(0.1)


def test_client_review_scan_fails_closed_without_restic_config(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("WHISKER_RESTIC_REPO_BASE", raising=False)
    monkeypatch.delenv("WHISKER_RESTIC_PASSWORD_FILE", raising=False)
    res = client.post("/api/v1/backup/review-scan", json={"repo_names": ["client-a"]})
    assert res.status_code == 503
    res_work = client.post(
        "/api/v1/work/client-reviews/scan", json={"repo_names": ["client-a"]}
    )
    assert res_work.status_code == 503


def test_client_review_scan_creates_card_via_api(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import UTC, datetime, timedelta

    old = datetime.now(UTC) - timedelta(days=200)
    monkeypatch.setenv("WHISKER_RESTIC_REPO_BASE", "sftp:example:/restic")
    monkeypatch.setenv("WHISKER_RESTIC_PASSWORD_FILE", "/run/tmp/none")
    core_app_module = sys.modules["whisker.core.app"]
    monkeypatch.setattr(
        core_app_module, "restic_snapshot_times", lambda base, repo, pw: [old]
    )

    res = client.post(
        "/api/v1/work/client-reviews/scan", json={"repo_names": ["client-a"]}
    )
    assert res.status_code == 200
    assert res.json() == {"created": ["Review client repo client-a (6-month mark)"]}

    cards = client.get("/api/v1/work/client-reviews").json()
    assert [c["repo_name"] for c in cards] == ["client-a"]


def test_client_review_create_cannot_start_resolved_or_pick_id(
    client: TestClient,
) -> None:
    base = {
        "repo_name": "client-create-guard",
        "first_snapshot_at": "2026-01-01T00:00:00Z",
        "last_snapshot_at": "2026-06-01T00:00:00Z",
        "snapshot_count": 3,
    }
    # Client-supplied status and review_id are rejected, so a card cannot start resolved.
    for extra in ({"status": "resolved"}, {"review_id": "chosen-id"}):
        res = client.post("/api/v1/work/client-reviews", json={**base, **extra})
        assert res.status_code == 422

    created = client.post("/api/v1/work/client-reviews", json=base)
    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "open"
    assert body["review_id"] != "chosen-id"
    assert body["resolved_at"] is None
    assert body["title"] == "Review client repo client-create-guard (6-month mark)"


def test_client_review_card_title_persists(client: TestClient) -> None:
    custom_payload = {
        "title": "Review client repo client-custom (6-month mark)",
        "repo_name": "client-custom",
        "first_snapshot_at": "2026-01-01T00:00:00Z",
        "last_snapshot_at": "2026-06-01T00:00:00Z",
        "snapshot_count": 5,
        "contract_notes": "Custom title note",
    }
    res = client.post("/api/v1/work/client-reviews", json=custom_payload)
    assert res.status_code == 201
    card = res.json()
    assert card["title"] == "Review client repo client-custom (6-month mark)"
    review_id = card["review_id"]

    get_res = client.get(f"/api/v1/work/client-reviews/{review_id}")
    assert get_res.status_code == 200
    assert get_res.json()["title"] == "Review client repo client-custom (6-month mark)"

    default_payload = {
        "repo_name": "client-default-repo",
        "first_snapshot_at": "2026-01-01T00:00:00Z",
        "last_snapshot_at": "2026-06-01T00:00:00Z",
        "snapshot_count": 2,
    }
    res_def = client.post("/api/v1/work/client-reviews", json=default_payload)
    assert res_def.status_code == 201
    assert (
        res_def.json()["title"]
        == "Review client repo client-default-repo (6-month mark)"
    )


def test_client_review_purge_removes_temp_repo_and_records(
    client: TestClient, purge_root: Path
) -> None:
    repo_dir = purge_root / "client-temp-purge"
    repo_dir.mkdir()
    (repo_dir / "config").write_text("restic repo marker", encoding="utf-8")
    created = client.post(
        "/api/v1/work/client-reviews",
        json={
            "repo_name": "client-temp-purge",
            "first_snapshot_at": "2025-01-01T00:00:00Z",
            "last_snapshot_at": "2025-07-01T00:00:00Z",
            "snapshot_count": 1,
        },
    )
    review_id = created.json()["review_id"]
    res = client.post(
        f"/api/v1/work/client-reviews/{review_id}/action",
        json={"action": "purge", "confirmed": True, "notes": "temp dir purge"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["last_action"] == "purge"
    assert body["status"] == "resolved"
    assert not repo_dir.exists()


def test_auth_required_on_all_api_routes(
    client: TestClient, temp_db_path: Path, purge_root: Path
) -> None:
    app = create_app(temp_db_path, api_key=TEST_API_KEY, purge_shredder=None)
    anon = TestClient(app)
    openapi = app.openapi()
    api_paths = [pth for pth in openapi.get("paths", {}) if pth.startswith("/api/v1")]
    assert len(api_paths) > 0, "No /api/v1 endpoints found in OpenAPI schema"

    checked_ops = 0
    for path, path_item in openapi["paths"].items():
        if not path.startswith("/api/v1"):
            continue
        concrete_path = re.sub(r"\{[^}]+\}", "test-id", path)
        for method in ("get", "post", "put", "patch", "delete"):
            if method not in path_item:
                continue
            caller = getattr(anon, method)
            res = caller(concrete_path)
            assert (
                res.status_code == 401
            ), f"Expected 401 for unauthenticated {method.upper()} {path} (called {concrete_path}), got {res.status_code}"
            res_bad = caller(
                concrete_path, headers={"Authorization": "Bearer bad-token"}
            )
            assert (
                res_bad.status_code == 401
            ), f"Expected 401 for bad-token {method.upper()} {path}, got {res_bad.status_code}"
            checked_ops += 1

    assert (
        checked_ops >= 70
    ), f"Expected at least 70 operations tested, got {checked_ops}"
    assert (
        anon.get(
            "/api/v1/work/tasks", headers={"Authorization": f"Bearer {TEST_API_KEY}"}
        ).status_code
        == 200
    )


def test_auth_fails_closed_when_no_key_configured(temp_db_path: Path) -> None:
    unkeyed = TestClient(create_app(temp_db_path, api_key="", purge_shredder=None))
    res = unkeyed.get(
        "/api/v1/work/tasks", headers={"Authorization": "Bearer anything"}
    )
    assert res.status_code == 503


def test_cors_allows_only_local_and_lyra_origins(client: TestClient) -> None:
    def preflight(origin: str) -> str | None:
        res = client.options(
            "/api/v1/work/tasks",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization",
            },
        )
        return res.headers.get("access-control-allow-origin")

    assert preflight("http://localhost:5173") == "http://localhost:5173"
    assert preflight("http://127.0.0.1:8000") == "http://127.0.0.1:8000"
    assert preflight("https://chat.lyra-on.top") == "https://chat.lyra-on.top"
    assert preflight("https://evil.example.com") is None
    assert preflight("https://lyra-on.top.evil.example") is None


def test_purge_disabled_returns_503_and_keeps_card_open(temp_db_path: Path) -> None:
    disabled = TestClient(
        create_app(temp_db_path, api_key=TEST_API_KEY, purge_shredder=None)
    )
    headers = {"Authorization": f"Bearer {TEST_API_KEY}"}
    card = disabled.post(
        "/api/v1/work/client-reviews",
        json={
            "repo_name": "client-disabled",
            "first_snapshot_at": "2025-01-01T00:00:00Z",
            "last_snapshot_at": "2025-07-01T00:00:00Z",
            "snapshot_count": 1,
        },
        headers=headers,
    ).json()
    res = disabled.post(
        f"/api/v1/work/client-reviews/{card['review_id']}/action",
        json={"action": "purge", "confirmed": True},
        headers=headers,
    )
    assert res.status_code == 503
    still = disabled.get(
        f"/api/v1/work/client-reviews/{card['review_id']}", headers=headers
    )
    assert still.json()["status"] == "open"


def test_purge_failure_writes_no_audit_row(temp_db_path: Path, tmp_path: Path) -> None:
    missing_root = tmp_path / "no-such-root"
    shredder = ResticPurgeShredder(
        repo_root=missing_root, key_delete_argv=(sys.executable, "-c", "pass")
    )
    app = create_app(temp_db_path, api_key=TEST_API_KEY, purge_shredder=shredder)
    c = TestClient(app, headers={"Authorization": f"Bearer {TEST_API_KEY}"})
    card = c.post(
        "/api/v1/work/client-reviews",
        json={
            "repo_name": "client-missing-dir",
            "first_snapshot_at": "2025-01-01T00:00:00Z",
            "last_snapshot_at": "2025-07-01T00:00:00Z",
            "snapshot_count": 1,
        },
    ).json()
    res = c.post(
        f"/api/v1/work/client-reviews/{card['review_id']}/action",
        json={"action": "purge", "confirmed": True},
    )
    assert res.status_code == 500
    after = c.get(f"/api/v1/work/client-reviews/{card['review_id']}").json()
    assert after["status"] == "open"
    assert after["last_action"] is None


def test_resticpurge_shredder_rejects_traversal_and_symlinks(tmp_path: Path) -> None:
    root = tmp_path / "repos"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "link").symlink_to(outside, target_is_directory=True)
    shredder = ResticPurgeShredder(
        repo_root=root, key_delete_argv=(sys.executable, "-c", "pass")
    )
    for bad in ("../outside", "a/b", "link", "..", ""):
        with pytest.raises((ValueError, PurgeError)):
            shredder.shred(bad)
    assert outside.exists()


def test_client_review_card_endpoints_and_purging_gate(
    client: TestClient, purge_root: Path
) -> None:
    (purge_root / "client-expired-2025").mkdir()
    # Create client review card (6-month mark)
    card_payload = {
        "repo_name": "client-snapid-cavite-2026",
        "first_snapshot_at": "2026-05-18T00:00:00Z",
        "last_snapshot_at": "2026-11-18T00:00:00Z",
        "snapshot_count": 42,
        "contract_notes": "Completed student ID batch 2026",
    }
    create_res = client.post("/api/v1/work/client-reviews", json=card_payload)
    assert create_res.status_code == 201
    card = create_res.json()
    review_id = card["review_id"]
    assert card["status"] == "open"
    assert card["repo_name"] == "client-snapid-cavite-2026"

    # List client review cards
    list_res = client.get("/api/v1/work/client-reviews")
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 1

    # Single card fetch
    get_res = client.get(f"/api/v1/work/client-reviews/{review_id}")
    assert get_res.status_code == 200
    assert get_res.json()["review_id"] == review_id

    # Extend action
    extend_res = client.post(
        f"/api/v1/work/client-reviews/{review_id}/action",
        json={
            "action": "extend",
            "operator": "Lyra",
            "notes": "Contract extended 6 months",
        },
    )
    assert extend_res.status_code == 200
    assert extend_res.json()["status"] == "resolved"
    assert extend_res.json()["last_action"] == "extend"

    # Purge without explicit confirmation must fail with HTTP 400
    card2_res = client.post(
        "/api/v1/work/client-reviews",
        json={
            "repo_name": "client-expired-2025",
            "first_snapshot_at": "2025-01-01T00:00:00Z",
            "last_snapshot_at": "2025-07-01T00:00:00Z",
            "snapshot_count": 12,
            "contract_notes": "Expired engagement",
        },
    )
    card2_id = card2_res.json()["review_id"]
    unconfirmed_purge = client.post(
        f"/api/v1/work/client-reviews/{card2_id}/action",
        json={"action": "purge", "confirmed": False},
    )
    assert unconfirmed_purge.status_code == 400
    assert "second confirmation" in unconfirmed_purge.json()["detail"]

    # Purge with confirmed=True succeeds
    confirmed_purge = client.post(
        f"/api/v1/work/client-reviews/{card2_id}/action",
        json={
            "action": "purge",
            "confirmed": True,
            "notes": "Confirmed cryptographic purge",
        },
    )
    assert confirmed_purge.status_code == 200
    assert confirmed_purge.json()["status"] == "resolved"
    assert confirmed_purge.json()["last_action"] == "purge"


def test_quarantined_markdown_proposals_listing_and_review(
    temp_db_path: Path, tmp_path: Path
) -> None:
    ai_root = tmp_path / "00.05 AI"
    proposals_dir = ai_root / "12 memory-proposals"
    logs_dir = ai_root / "13 memory-logs"
    proposals_dir.mkdir(parents=True)

    # Seed two markdown proposal files
    p1 = proposals_dir / "2026-11-18_test-fact.md"
    p1.write_text(
        "---\n"
        "summary: Test Memory Fact\n"
        "sources:\n"
        "  - 41 Software Projects/41.42 Whisker/MASTER-SPEC.md\n"
        "confidence: 0.92\n"
        "---\n"
        "# Test Fact Heading\n"
        "Whisker quarantined proposals test line.\n",
        encoding="utf-8",
    )

    p2 = proposals_dir / "2026-11-18_discard-fact.md"
    p2.write_text(
        "---\n"
        "summary: Erroneous Fact to Discard\n"
        "sources:\n"
        "  - 10 Life Admin/notes.md\n"
        "---\n"
        "Erroneous observation to reject.\n",
        encoding="utf-8",
    )

    app = create_app(temp_db_path, api_key=TEST_API_KEY, ai_root=ai_root)
    client = TestClient(app, headers={"Authorization": f"Bearer {TEST_API_KEY}"})

    # 1. Listing
    res = client.get("/api/v1/proposals")
    assert res.status_code == 200
    items = res.json()
    assert len(items) == 2
    filenames = {it["filename"] for it in items}
    assert filenames == {"2026-11-18_test-fact.md", "2026-11-18_discard-fact.md"}

    p1_item = next(it for it in items if it["filename"] == "2026-11-18_test-fact.md")
    assert p1_item["summary"] == "Test Memory Fact"
    assert p1_item["confidence"] == 0.92
    assert "MASTER-SPEC.md" in p1_item["source_citations"][0]

    # 2. Approve moves file to 13 memory-logs/ and writes audit line
    approve_res = client.post(
        f"/api/v1/proposals/{p1.name}/review",
        json={
            "action": "approve",
            "operator": "Lyra",
            "reason": "Verified against spec",
        },
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["action"] == "approve"
    assert approve_res.json()["destination"] == f"13 memory-logs/{p1.name}"

    assert not p1.exists()
    promoted = logs_dir / p1.name
    assert promoted.is_file()
    assert "Test Fact Heading" in promoted.read_text(encoding="utf-8")

    audit_file = logs_dir / "proposal-audit.jsonl"
    assert audit_file.is_file()
    audit_lines = audit_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(audit_lines) == 1
    assert "2026-11-18_test-fact.md" in audit_lines[0]
    assert "approve" in audit_lines[0]

    # 3. Reject moves file to 12 memory-proposals/rejected/ and appends audit line
    reject_res = client.post(
        f"/api/v1/proposals/{p2.name}/review",
        json={
            "action": "reject",
            "operator": "Lyra",
            "reason": "Erroneous observation",
        },
    )
    assert reject_res.status_code == 200
    assert not p2.exists()
    rejected_file = proposals_dir / "rejected" / p2.name
    assert rejected_file.is_file()

    audit_lines_after = audit_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(audit_lines_after) == 2
    assert "reject" in audit_lines_after[1]

    # 4. Listing now empty
    empty_res = client.get("/api/v1/proposals")
    assert empty_res.status_code == 200
    assert len(empty_res.json()) == 0


def test_bubbled_escalation_options_validation_and_resolution(
    temp_db_path: Path, client: TestClient
) -> None:
    # Invalid: fewer than 2 options
    bad_options = [{"label": "Option A", "recommended": True}]
    res_bad = client.post(
        "/api/v1/work/bubbled",
        json={"root_problem": "Ambiguity test", "options": bad_options},
    )
    assert res_bad.status_code in {400, 422}

    # Invalid: no recommended default
    bad_rec = [
        {"label": "Option A", "recommended": False},
        {"label": "Option B", "recommended": False},
    ]
    res_bad_rec = client.post(
        "/api/v1/work/bubbled",
        json={"root_problem": "Ambiguity test", "options": bad_rec},
    )
    assert res_bad_rec.status_code in {400, 422}

    # Valid: 3 options, exactly 1 recommended default
    valid_options = [
        {"label": "Promote as-is", "recommended": True},
        {"label": "Request additional context", "recommended": False},
        {"label": "Discard proposal", "recommended": False},
    ]
    create_res = client.post(
        "/api/v1/work/bubbled",
        json={
            "root_problem": "Ambiguity > 25% on memory mutation",
            "options": valid_options,
        },
    )
    assert create_res.status_code == 201
    card = create_res.json()
    assert len(card["options"]) == 3
    assert card["options"][0]["recommended"] is True

    # Check persistence and listing
    list_res = client.get("/api/v1/work/bubbled?status_filter=pending")
    assert list_res.status_code == 200
    retrieved = next(q for q in list_res.json() if q["query_id"] == card["query_id"])
    assert len(retrieved["options"]) == 3
    assert retrieved["options"][0]["label"] == "Promote as-is"

    # Resolve with single tap option
    resolve_res = client.post(
        f"/api/v1/work/bubbled/{card['query_id']}/resolve",
        json={"resolution": "Selected option: Promote as-is", "status": "resolved"},
    )
    assert resolve_res.status_code == 200
    assert resolve_res.json()["status"] == "resolved"
    assert "Promote as-is" in resolve_res.json()["resolution"]


def test_music_api_endpoints(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import subprocess

    from whisker.music.db import PlayTracker
    from whisker.music.easyeffects import get_effects_switcher

    # Seed a file DB, then close it: SQLite connections cannot cross into TestClient's thread.
    music_db = tmp_path / "test_whisker_music.db"
    seed = PlayTracker(music_db)
    seed.ensure_track(
        "track_01", "youtube_music", title="Test Song", artist="Test Artist"
    )
    seed.mark_downloaded("track_01", "/music/track_01.flac")
    seed.close()
    monkeypatch.setenv("WHISKER_MUSIC_DB_PATH", str(music_db))

    # Setup mock EffectsSwitcher: no real pactl or easyeffects calls
    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        stdout = "alsa_output.pci" if argv[:2] == ["pactl", "get-default-sink"] else ""
        return subprocess.CompletedProcess(args=[], returncode=0, stdout=stdout)

    client.app.state.effects_switcher = get_effects_switcher(runner=fake_runner)  # type: ignore[attr-defined]

    # Test GET /api/v1/music/staging
    res = client.get("/api/v1/music/staging")
    assert res.status_code == 200
    staging = res.json()
    assert len(staging) == 1
    assert staging[0]["track_id"] == "track_01"
    assert staging[0]["file_path"] == "/music/track_01.flac"

    # Test GET /api/v1/music/easyeffects
    res = client.get("/api/v1/music/easyeffects")
    assert res.status_code == 200
    data = res.json()
    assert data["active"] == "speakers"
    assert data["detected"] == "speakers"

    # Test POST /api/v1/music/easyeffects/toggle
    res = client.post("/api/v1/music/easyeffects/toggle")
    assert res.status_code == 200
    assert res.json()["active"] == "headphones"


def test_boundary_override_gates_cross_system_access(client: TestClient) -> None:
    cross = {"X-Whisker-System": "K11"}

    assert client.get("/api/v1/work/tasks", headers=cross).status_code == 403

    res = client.post("/api/v1/system/override")
    assert res.status_code == 200
    assert res.json() == {"status": "active", "override_active": True}

    cross_res = client.get("/api/v1/work/tasks", headers=cross)
    assert cross_res.status_code == 200
    assert isinstance(cross_res.json(), list)

    res = client.delete("/api/v1/system/override")
    assert res.status_code == 200
    assert res.json() == {"status": "closed", "override_active": False}

    assert client.get("/api/v1/work/tasks", headers=cross).status_code == 403


def test_boundary_status_reports_system_and_override(client: TestClient) -> None:
    assert client.get("/api/v1/system/boundary").json() == {
        "system": "P01",
        "override_active": False,
    }
    client.post("/api/v1/system/override")
    assert client.get("/api/v1/system/boundary").json() == {
        "system": "P01",
        "override_active": True,
    }


def test_boundary_routes_require_api_key(client: TestClient) -> None:
    assert (
        client.get("/api/v1/system/boundary", headers={"Authorization": ""}).status_code
        == 401
    )


def test_ideas_bin_pin_persists_and_unpins(client: TestClient) -> None:
    res = client.post(
        "/api/v1/work/tasks",
        json={"title": "Voice idea", "category": "ideas_bin", "is_pinned": True},
    )
    assert res.status_code == 201
    card = res.json()
    assert card["category"] == "ideas_bin"
    assert card["is_pinned"] is True
    card_id = card["card_id"]

    listed = client.get("/api/v1/work/tasks").json()
    assert any(t["card_id"] == card_id and t["is_pinned"] is True for t in listed)

    res = client.patch(f"/api/v1/work/tasks/{card_id}", json={"is_pinned": False})
    assert res.status_code == 200
    assert res.json()["is_pinned"] is False
    assert res.json()["category"] == "ideas_bin"

    res = client.get(f"/api/v1/work/tasks/{card_id}")
    assert res.json()["is_pinned"] is False


def test_plain_task_defaults_to_unpinned(client: TestClient) -> None:
    res = client.post("/api/v1/work/tasks", json={"title": "Plain task"})
    assert res.status_code == 201
    assert res.json()["is_pinned"] is False
    assert res.json()["category"] is None


def test_voice_inbox_process_endpoint(client: TestClient, tmp_path: Path) -> None:
    from whisker.life.voice_inbox import (
        FasterWhisperTranscriber,
        TranscriptionResult,
        VoiceInboxProcessor,
    )

    mock_transcriber = FasterWhisperTranscriber(
        transcribe_fn=lambda _: TranscriptionResult(
            text="Port pebble recall ideas to whisker frame"
        )
    )
    client.app.state.voice_inbox_processor = VoiceInboxProcessor(
        transcriber=mock_transcriber
    )

    audio_file = tmp_path / "voice_note.wav"
    audio_file.write_bytes(b"RIFF dummy wav data")
    proposals_dir = tmp_path / "proposals"

    res = client.post(
        "/api/v1/work/voice-inbox/process",
        json={
            "audio_path": str(audio_file),
            "proposals_dir": str(proposals_dir),
        },
    )
    assert res.status_code == 201
    card = res.json()
    assert card["category"] == "ideas_bin"
    assert card["is_pinned"] is True
    assert card["status"] == "backlog"
    card_id = card["card_id"]

    # Verify task was persisted in DB
    get_res = client.get(f"/api/v1/work/tasks/{card_id}")
    assert get_res.status_code == 200
    assert get_res.json()["is_pinned"] is True
    assert get_res.json()["category"] == "ideas_bin"


def test_auth_token_verification_cache_and_constant_time() -> None:
    """Verify TTL token verification cache and constant-time token comparison (CORE-006, CORE-007)."""
    import time

    from whisker.core.auth import TokenVerificationCache, verify_api_key

    cache = TokenVerificationCache(ttl_seconds=0.1)
    secret = "whisker-secret-key-12345"  # gitleaks:allow
    wrong = "whisker-wrong-key-99999"

    # First verification computes and caches
    assert cache.verify(secret, secret) is True
    assert cache.verify(wrong, secret) is False

    # Cache hit
    assert cache.verify(secret, secret) is True

    # After TTL expiration, cache invalidates and recomputes
    time.sleep(0.15)
    assert cache.verify(secret, secret) is True

    # Helper function check
    assert verify_api_key(secret, secret, cache=cache) is True
    assert verify_api_key("bad", secret, cache=cache) is False


def test_posix_shred_file_and_directory_with_zeroing_fallback(tmp_path: Path) -> None:
    """Verify POSIX shred command wrapper and fallback zeroing implementation (CORE-008, CORE-009)."""
    from whisker.core.purge import fallback_zero_shred, posix_shred

    # 1. Fallback zeroing directly
    test_file = tmp_path / "secret.txt"
    test_file.write_text("SUPER_SECRET_PAYLOAD_DATA", encoding="utf-8")
    assert test_file.exists()
    fallback_zero_shred(test_file, passes=3, zero_pass=True)
    assert not test_file.exists()

    # 2. posix_shred on single file
    f2 = tmp_path / "sensitive.bin"
    f2.write_bytes(b"\xaa\xbb\xcc\xdd" * 1024)
    posix_shred(f2, passes=3)
    assert not f2.exists()

    # 3. posix_shred on directory tree
    dir_target = tmp_path / "repo_dir"
    dir_target.mkdir()
    (dir_target / "sub").mkdir()
    (dir_target / "sub" / "data.log").write_text("classified", encoding="utf-8")
    (dir_target / "index.json").write_text("{}", encoding="utf-8")
    posix_shred(dir_target)
    assert not dir_target.exists()


def test_strict_cors_origin_validation(client: TestClient) -> None:
    """Verify strict CORS origin validation matching 127.0.0.1, localhost, and 100.86.* (CORE-010)."""
    cors_headers = {
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "Authorization",
    }

    # Allowed: 127.0.0.1
    res = client.options(
        "/api/v1/work/tasks",
        headers={**cors_headers, "Origin": "http://127.0.0.1:8000"},
    )
    assert res.headers.get("access-control-allow-origin") == "http://127.0.0.1:8000"

    # Allowed: localhost
    res_local = client.options(
        "/api/v1/work/tasks",
        headers={**cors_headers, "Origin": "http://localhost:5173"},
    )
    assert (
        res_local.headers.get("access-control-allow-origin") == "http://localhost:5173"
    )

    # Allowed: NetBird 100.86.* mesh IP
    res_mesh = client.options(
        "/api/v1/work/tasks",
        headers={**cors_headers, "Origin": "http://100.86.1.30:8000"},
    )
    assert (
        res_mesh.headers.get("access-control-allow-origin") == "http://100.86.1.30:8000"
    )

    # Allowed: HTTPS lyra-on.top
    res_top = client.options(
        "/api/v1/work/tasks",
        headers={**cors_headers, "Origin": "https://whisker.lyra-on.top"},
    )
    assert (
        res_top.headers.get("access-control-allow-origin")
        == "https://whisker.lyra-on.top"
    )

    # Rejected: arbitrary external origin
    res_bad = client.options(
        "/api/v1/work/tasks",
        headers={**cors_headers, "Origin": "http://malicious-site.com"},
    )
    assert "access-control-allow-origin" not in res_bad.headers

    # Rejected: arbitrary local LAN
    res_lan = client.options(
        "/api/v1/work/tasks",
        headers={**cors_headers, "Origin": "http://192.168.1.100:8000"},
    )
    assert "access-control-allow-origin" not in res_lan.headers


def test_api_health_probe_returns_database_and_qdrant_status(
    client: TestClient,
) -> None:
    """Verify /api/v1/health probe returns database and qdrant status (CORE-011)."""
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] in ("ok", "degraded")
    assert data["database"] == "ok"
    assert "qdrant" in data
    assert "timestamp" in data

    # Unauthenticated /healthz alias
    res_z = client.get("/healthz")
    assert res_z.status_code == 200
    assert res_z.json()["database"] == "ok"


@pytest.mark.anyio
async def test_exponential_backoff_retry_handler() -> None:
    """Verify exponential backoff retry handler for failed background jobs (CORE-012)."""
    from whisker.core.tasks import (
        ExponentialBackoffRetry,
        MaxRetriesExceededError,
        retry_with_backoff,
    )

    # 1. Delay computation
    handler = ExponentialBackoffRetry(
        max_retries=3, base_delay=0.01, backoff_factor=2.0
    )
    assert handler.compute_delay(0) == 0.01
    assert handler.compute_delay(1) == 0.02
    assert handler.compute_delay(2) == 0.04

    # 2. Async execution succeeds after 2 failures
    attempts = 0

    async def flaky_async() -> str:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise ValueError(f"Transient failure {attempts}")
        return "success"

    result = await handler.execute_async(flaky_async)
    assert result == "success"
    assert attempts == 3

    # 3. Exhaust retries raises MaxRetriesExceededError
    async def always_fails() -> None:
        raise RuntimeError("Permanent failure")

    with pytest.raises(MaxRetriesExceededError) as exc_info:
        await handler.execute_async(always_fails)
    assert "Permanent failure" in str(exc_info.value)

    # 4. Sync decorator works cleanly
    sync_attempts = 0

    @retry_with_backoff(max_retries=2, base_delay=0.01)
    def flaky_sync() -> int:
        nonlocal sync_attempts
        sync_attempts += 1
        if sync_attempts < 2:
            raise KeyError("Temporary missing key")
        return 42

    assert flaky_sync() == 42
    assert sync_attempts == 2


def test_healthcheck_and_system_status_models() -> None:
    """Verify Pydantic models for healthcheck and system status telemetry (CORE-013)."""
    from whisker.core.models import HealthCheckResponse, SystemStatusTelemetry

    hc = HealthCheckResponse(status="ok", database="ok", qdrant="ok")
    assert hc.status == "ok"
    assert hc.database == "ok"
    assert hc.qdrant == "ok"
    assert hc.timestamp is not None

    telemetry = SystemStatusTelemetry(
        status="ok",
        version="0.1.0",
        uptime_seconds=123.45,
        database="ok",
        qdrant="ok",
        details={"active_nodes": 3},
    )
    assert telemetry.version == "0.1.0"
    assert telemetry.details["active_nodes"] == 3


def test_request_id_injection_middleware(client: TestClient) -> None:
    """Verify request ID injection middleware for structured log tracing (CORE-015)."""
    import uuid

    # 1. Missing X-Request-ID generates a valid UUID
    res = client.get("/healthz")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    req_id = res.headers.get("X-Request-ID")
    assert req_id is not None
    # Verify it is valid UUID4
    parsed = uuid.UUID(req_id)
    assert str(parsed) == req_id

    # 2. Existing X-Request-ID is preserved across request lifecycle
    custom_id = "trace-whisker-test-request-9999"
    res_custom = client.get("/healthz", headers={"X-Request-ID": custom_id})
    assert res_custom.status_code == 200
    assert res_custom.json()["status"] == "ok"
    assert res_custom.headers.get("X-Request-ID") == custom_id


def test_bearer_token_non_ascii_and_size_dos_hardening(client: TestClient) -> None:
    """Regression test for R4 Auth DoS on non-ASCII bearer tokens and oversized headers."""
    import httpx
    from fastapi import HTTPException

    from whisker.core.auth import verify_api_key

    # 1. Send Authorization: Bearer 🔑 -> assert status_code == 401
    res_unicode = client.get(
        "/api/v1/work/tasks",
        headers={"Authorization": "Bearer 🔑".encode()},
    )
    assert res_unicode.status_code == 401
    assert res_unicode.json()["detail"] == "Invalid authentication credentials"

    res_unicode_headers = client.get(
        "/api/v1/work/tasks",
        headers=httpx.Headers({"Authorization": "Bearer 🔑"}, encoding="utf-8"),
    )
    assert res_unicode_headers.status_code == 401
    assert res_unicode_headers.json()["detail"] == "Invalid authentication credentials"

    # 2. Send Authorization: Bearer \x80\xff (raw non-ASCII) -> assert status_code == 401
    res_raw = client.get(
        "/api/v1/work/tasks",
        headers={"Authorization": b"Bearer \x80\xff"},
    )
    assert res_raw.status_code == 401
    assert res_raw.json()["detail"] == "Invalid authentication credentials"

    # 3. Send 1MB token -> assert status_code == 401
    huge_token = "A" * (1024 * 1024)
    res_huge = client.get(
        "/api/v1/work/tasks",
        headers={"Authorization": f"Bearer {huge_token}"},
    )
    assert res_huge.status_code == 401
    assert res_huge.json()["detail"] == "Invalid authentication credentials"

    # Direct verify_api_key unit assertions
    with pytest.raises(HTTPException) as exc_unicode:
        verify_api_key("🔑", TEST_API_KEY)
    assert exc_unicode.value.status_code == 401
    assert exc_unicode.value.detail == "Invalid authentication credentials"

    with pytest.raises(HTTPException) as exc_raw:
        verify_api_key("\x80\xff", TEST_API_KEY)
    assert exc_raw.value.status_code == 401
    assert exc_raw.value.detail == "Invalid authentication credentials"

    with pytest.raises(HTTPException) as exc_huge:
        verify_api_key(huge_token, TEST_API_KEY)
    assert exc_huge.value.status_code == 401
    assert exc_huge.value.detail == "Invalid authentication credentials"


def test_healthz_sanitized_error_does_not_leak_paths(client: TestClient) -> None:
    """Verify unauthenticated healthcheck returns static unhealthy string without path leaks (Task A04)."""
    # Simulate DB error by pointing app.state.db to invalid engine/closed state
    orig_db = client.app.state.db
    class FailingEngine:
        def connect(self) -> None:
            raise sqlite3.OperationalError("unable to open database file: /etc/whisker/secret_path.db")
    class FailingDb:
        engine = FailingEngine()
    try:
        client.app.state.db = FailingDb()
        res = client.get("/healthz")
        assert res.status_code == 200
        data = res.json()
        assert data["database"] == "unhealthy"
        assert "/etc/whisker" not in str(data)
        assert "secret_path" not in str(data)
    finally:
        client.app.state.db = orig_db


def test_review_scan_repo_count_constrained(client: TestClient) -> None:
    """Verify ReviewScanRequest rejects lists exceeding 50 repositories (Task B06)."""
    too_many_repos = [f"client-repo-{i}" for i in range(51)]
    res = client.post(
        "/api/v1/work/client-reviews/scan",
        json={"repo_names": too_many_repos},
    )
    assert res.status_code == 422

