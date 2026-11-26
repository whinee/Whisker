"""End-to-end route tests for the desktop renderer surfaces (E2E-INT-01).

One test per route group: chat, work Kanban, bubbled escalations, memory proposals,
6-month client review cards, and backup throttle. Each test drives the same paths and
payload shapes that ``desktop/src/main/api-bridge.js`` sends. The API key is passed
explicitly to ``create_app``, so the test does not depend on ``WHISKER_API_KEY``.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from whisker.core import create_app

E2E_API_KEY = "e2e-route-test-key-only"  # gitleaks:allow


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("WHISKER_BACKUP_STATE_DIR", str(tmp_path / "backup-state"))
    app = create_app(tmp_path / "e2e.db", api_key=E2E_API_KEY, purge_shredder=None)
    with TestClient(
        app, headers={"Authorization": f"Bearer {E2E_API_KEY}"}
    ) as test_client:
        yield test_client


def test_chat_route_group_session_and_message_flow(client: TestClient) -> None:
    created = client.post(
        "/api/v1/chat/sessions",
        json={"title": "Chat test", "model": "lyra-claude-premium"},
    )
    assert created.status_code == 201
    session_id = created.json()["session_id"]

    listed = client.get("/api/v1/chat/sessions")
    assert listed.status_code == 200
    assert [s["session_id"] for s in listed.json()] == [session_id]

    appended = client.post(
        f"/api/v1/chat/sessions/{session_id}/messages",
        json={"role": "user", "content": "one two three"},
    )
    assert appended.status_code == 201
    assert appended.json()["tokens"] == 3

    messages = client.get(f"/api/v1/chat/sessions/{session_id}/messages")
    assert messages.status_code == 200
    assert [m["content"] for m in messages.json()] == ["one two three"]

    deleted = client.delete(f"/api/v1/chat/sessions/{session_id}")
    assert deleted.json() == {"status": "deleted", "session_id": session_id}
    assert client.get(f"/api/v1/chat/sessions/{session_id}").status_code == 404


def test_work_kanban_route_group_create_filter_and_patch(client: TestClient) -> None:
    created = client.post(
        "/api/v1/work/tasks",
        json={"title": "Wire renderer", "description": "E2E", "priority": "high"},
    )
    assert created.status_code == 201
    card_id = created.json()["card_id"]
    assert created.json()["status"] == "backlog"

    backlog = client.get("/api/v1/work/tasks", params={"status_filter": "backlog"})
    assert [c["card_id"] for c in backlog.json()] == [card_id]

    patched = client.patch(
        f"/api/v1/work/tasks/{card_id}", json={"status": "in_progress"}
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "in_progress"

    assert client.get(f"/api/v1/work/tasks/{card_id}").json()["status"] == "in_progress"
    assert (
        client.get("/api/v1/work/tasks", params={"status_filter": "backlog"}).json()
        == []
    )

    invalid = client.patch(
        f"/api/v1/work/tasks/{card_id}", json={"status": "not_a_column"}
    )
    assert invalid.status_code == 422


def test_bubbled_escalation_route_group_escalate_appeal_resolve(
    client: TestClient,
) -> None:
    escalated = client.post(
        "/api/v1/work/bubbled",
        json={"root_problem": "Which backup target wins?", "appeal_thoughts": []},
    )
    assert escalated.status_code == 201
    query_id = escalated.json()["query_id"]
    assert escalated.json()["status"] == "pending"

    pending = client.get("/api/v1/work/bubbled", params={"status_filter": "pending"})
    assert [q["query_id"] for q in pending.json()] == [query_id]

    appealed = client.post(
        f"/api/v1/work/bubbled/{query_id}/appeal",
        json={
            "thought": "Pick the local target",
            "agent": "Operator",
            "timestamp": "2026-11-18T00:00:00Z",
        },
    )
    assert appealed.status_code == 200
    assert appealed.json()["appeal_thoughts"][-1]["thought"] == "Pick the local target"

    resolved = client.post(
        f"/api/v1/work/bubbled/{query_id}/resolve",
        json={"resolution": "Local target", "status": "resolved"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    assert (
        client.get("/api/v1/work/bubbled", params={"status_filter": "pending"}).json()
        == []
    )

    bad_status = client.post(
        f"/api/v1/work/bubbled/{query_id}/resolve",
        json={"resolution": "x", "status": "pending"},
    )
    assert bad_status.status_code == 422


def test_memory_proposal_route_group_submit_and_review(client: TestClient) -> None:
    submitted = client.post(
        "/api/v1/work/proposals",
        json={"source_chunk": "Operator note line", "proposed_fact": "Fact to review"},
    )
    assert submitted.status_code == 201
    proposal_id = submitted.json()["proposal_id"]
    assert submitted.json()["status"] == "quarantined"

    quarantined = client.get("/api/v1/work/proposals")
    assert [p["proposal_id"] for p in quarantined.json()] == [proposal_id]

    reviewed = client.post(
        f"/api/v1/work/proposals/{proposal_id}/review", json={"action": "approve"}
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["status"] == "approved"
    assert reviewed.json()["reviewed_at"] is not None
    assert client.get("/api/v1/work/proposals").json() == []

    invalid = client.post(
        f"/api/v1/work/proposals/{proposal_id}/review", json={"action": "maybe"}
    )
    assert invalid.status_code == 400


def test_client_review_route_group_open_action_and_purge_gate(
    client: TestClient,
) -> None:
    opened = client.post(
        "/api/v1/work/client-reviews",
        json={
            "repo_name": "placeholder-repo",
            "first_snapshot_at": datetime(2026, 1, 1, tzinfo=UTC).isoformat(),
            "last_snapshot_at": datetime(2026, 6, 1, tzinfo=UTC).isoformat(),
            "snapshot_count": 4,
            "contract_notes": "Neutral placeholder",
        },
    )
    assert opened.status_code == 201
    review_id = opened.json()["review_id"]
    assert opened.json()["status"] == "open"

    open_cards = client.get(
        "/api/v1/work/client-reviews", params={"status_filter": "open"}
    )
    assert [c["review_id"] for c in open_cards.json()] == [review_id]

    extended = client.post(
        f"/api/v1/work/client-reviews/{review_id}/action",
        json={
            "action": "extend",
            "operator": "Lyra",
            "notes": "Operator action: extend",
        },
    )
    assert extended.status_code == 200
    assert extended.json()["last_action"] == "extend"
    assert extended.json()["status"] == "resolved"

    # Purge needs a fresh open card. Purge without the second confirmation is refused.
    purge_card = client.post(
        "/api/v1/work/client-reviews",
        json={
            "repo_name": "placeholder-purge-repo",
            "first_snapshot_at": datetime(2026, 1, 1, tzinfo=UTC).isoformat(),
            "last_snapshot_at": datetime(2026, 6, 1, tzinfo=UTC).isoformat(),
            "snapshot_count": 2,
        },
    ).json()["review_id"]

    unconfirmed = client.post(
        f"/api/v1/work/client-reviews/{purge_card}/action",
        json={"action": "purge", "operator": "Lyra"},
    )
    assert unconfirmed.status_code == 400

    # With purge disabled (no shredder configured), a confirmed purge returns 503 and keeps the card open.
    disabled = client.post(
        f"/api/v1/work/client-reviews/{purge_card}/action",
        json={"action": "purge", "operator": "Lyra", "confirmed": True},
    )
    assert disabled.status_code == 503
    assert (
        client.get(f"/api/v1/work/client-reviews/{purge_card}").json()["status"]
        == "open"
    )


def test_backup_throttle_route_group_get_and_put(client: TestClient) -> None:
    assert client.get("/api/v1/backup/throttle").json()["mode"] in {
        "on",
        "off",
        "pause",
    }

    for mode in ("pause", "off", "on"):
        put = client.put("/api/v1/backup/throttle", json={"mode": mode})
        assert put.status_code == 200
        assert put.json() == {"mode": mode}
        assert client.get("/api/v1/backup/throttle").json() == {"mode": mode}

    assert (
        client.put("/api/v1/backup/throttle", json={"mode": "nope"}).status_code == 422
    )
