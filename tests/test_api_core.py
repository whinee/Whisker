"""Unit tests for Whisker headless core backend API, models, and SQLite persistence."""

from __future__ import annotations

import sqlite3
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


@pytest.fixture
def temp_db_path(tmp_path: Path) -> Path:
    return tmp_path / "test_whisker.db"


@pytest.fixture
def db(temp_db_path: Path) -> Database:
    database = Database(temp_db_path)
    yield database
    database.close()


@pytest.fixture
def client(temp_db_path: Path) -> TestClient:
    app = create_app(temp_db_path)
    return TestClient(app)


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
    db.close()


def test_sqlite_persistence_across_instances(temp_db_path: Path) -> None:
    db1 = Database(temp_db_path)
    session = ChatSession(session_id="persistent-session-1", title="Durable Chat")
    db1.create_session(session)
    card = KanbanCard(card_id="durable-card-1", title="Durable Task", status="backlog")
    db1.create_card(card)
    db1.close()

    db2 = Database(temp_db_path)
    persisted_session = db2.get_session("persistent-session-1")
    assert persisted_session is not None
    assert persisted_session.title == "Durable Chat"

    persisted_card = db2.get_card("durable-card-1")
    assert persisted_card is not None
    assert persisted_card.title == "Durable Task"
    db2.close()


def test_sqlite_foreign_key_cascade_deletion(temp_db_path: Path) -> None:
    db = Database(temp_db_path)
    session = ChatSession(session_id="sess-cascade", title="Cascade Session")
    db.create_session(session)

    msg = ChatMessage(session_id="sess-cascade", role="user", content="Hello")
    db.append_message(msg)
    assert len(db.list_messages("sess-cascade")) == 1

    deleted = db.delete_session("sess-cascade")
    assert deleted is True
    assert db.get_session("sess-cascade") is None
    assert len(db.list_messages("sess-cascade")) == 0
    db.close()


def test_task_nodes_crud_and_cascade(temp_db_path: Path) -> None:
    db = Database(temp_db_path)
    card = KanbanCard(card_id="card-nodes", title="Card with nodes")
    db.create_card(card)

    node1 = TaskNode(
        node_id="node-1",
        card_id="card-nodes",
        name="Step 1",
        agent_assigned="agent-sub-1",
    )
    node2 = TaskNode(
        node_id="node-2", card_id="card-nodes", name="Step 2", agent_assigned=None
    )
    db.create_task_node(node1)
    db.create_task_node(node2)

    nodes = db.list_task_nodes("card-nodes")
    assert len(nodes) == 2
    assert {n.node_id for n in nodes} == {"node-1", "node-2"}

    db.delete_card("card-nodes")
    assert len(db.list_task_nodes("card-nodes")) == 0
    db.close()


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
