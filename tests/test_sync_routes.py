"""HTTP tests for the offline WAL sync routes: POST /api/v1/sync/mutations and GET /api/v1/sync/pull."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.sync.routes import router as sync_router


@pytest.fixture
def note_root(tmp_path: Path) -> Path:
    root = tmp_path / "notes"
    root.mkdir()
    return root


API_KEY = "test-key"
AUTH = {"Authorization": f"Bearer {API_KEY}"}


@pytest.fixture
def client(note_root: Path) -> TestClient:
    app = FastAPI()
    app.include_router(sync_router)
    app.state.note_root = note_root
    app.state.api_key = API_KEY
    return TestClient(app, headers=AUTH)


def test_sync_rejects_missing_bearer_token(note_root: Path) -> None:
    app = FastAPI()
    app.include_router(sync_router)
    app.state.note_root = note_root
    app.state.api_key = API_KEY
    anon = TestClient(app)
    assert anon.get("/api/v1/sync/pull", params={"since": 0}).status_code == 401
    assert anon.post("/api/v1/sync/mutations", json=[]).status_code == 401
    assert not any(note_root.iterdir())


def test_sync_fails_closed_without_configured_key(note_root: Path) -> None:
    app = FastAPI()
    app.include_router(sync_router)
    app.state.note_root = note_root
    app.state.api_key = ""
    assert TestClient(app, headers=AUTH).get("/api/v1/sync/pull").status_code == 503


def _mutation(
    path: str, content: str, timestamp_ms: int, mutation_type: str = "note_upsert"
) -> dict:
    return {
        "id": f"m-{path}-{timestamp_ms}",
        "timestamp": timestamp_ms,
        "mutationType": mutation_type,
        "entityId": path,
        "payload": {"path": path, "content": content},
        "client_node": "205",
    }


def test_single_mutation_creates_note(client: TestClient, note_root: Path) -> None:
    resp = client.post(
        "/api/v1/sync/mutations",
        json=_mutation("inbox/a.md", "hello", 1_700_000_000_000),
    )
    assert resp.status_code == 200
    assert resp.json()["applied"] == 1
    assert resp.json()["conflicts"] == []
    assert (note_root / "inbox" / "a.md").read_text(encoding="utf-8") == "hello"


def test_batch_mutations_are_applied(client: TestClient, note_root: Path) -> None:
    body = {
        "client_node": "205",
        "mutations": [
            _mutation("a.md", "one", 1_700_000_000_000),
            _mutation("nested/b.md", "two", 1_700_000_000_000),
        ],
    }
    resp = client.post("/api/v1/sync/mutations", json=body)
    assert resp.status_code == 200
    assert resp.json()["applied"] == 2
    assert (note_root / "nested" / "b.md").read_text(encoding="utf-8") == "two"


def test_array_body_is_accepted(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/sync/mutations", json=[_mutation("c.md", "three", 1_700_000_000_000)]
    )
    assert resp.status_code == 200
    assert resp.json()["applied"] == 1


def test_path_traversal_is_rejected(client: TestClient, tmp_path: Path) -> None:
    resp = client.post(
        "/api/v1/sync/mutations",
        json=_mutation("../escape.md", "bad", 1_700_000_000_000),
    )
    assert resp.status_code == 400
    assert not (tmp_path / "escape.md").exists()


def test_invalid_json_is_rejected(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/sync/mutations",
        content=b"{not json",
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 422


def test_unknown_mutation_type_is_reported_not_counted(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/sync/mutations",
        json=_mutation("z.md", "x", 1_700_000_000_000, mutation_type="bogus"),
    )
    body = resp.json()
    assert body["applied"] == 0
    assert body["success"] is False
    assert body["rejected"][0]["reason"].startswith("unknown mutationType")


def test_keep_incoming_triage_promotes_conflict_copy(
    client: TestClient, note_root: Path
) -> None:
    from datetime import UTC, datetime

    from src.sync.conflicts import handle_conflict

    original = note_root / "triage.md"
    original.write_text("canonical", encoding="utf-8")
    copy = note_root / "triage.incoming-205.tmp.md"
    copy.write_text("incoming", encoding="utf-8")
    card = handle_conflict(
        original, copy, host="205", now=datetime.now(UTC), hosts=("030", "205")
    )

    resp = client.post(
        "/api/v1/sync/mutations",
        json={
            "mutations": [
                {
                    "mutationType": "triage_action",
                    "payload": {"action": "keep:205", "card": dict(card)},
                }
            ]
        },
    )
    assert resp.json()["applied"] == 1
    assert original.read_text(encoding="utf-8") == "incoming"
    assert not [p for p in note_root.iterdir() if ".conflict-" in p.name]


def test_keep_canonical_triage_discards_only_conflict(
    client: TestClient, note_root: Path
) -> None:
    from datetime import UTC, datetime

    from src.sync.conflicts import handle_conflict

    original = note_root / "keep.md"
    original.write_text("canonical", encoding="utf-8")
    copy = note_root / "keep.incoming-205.tmp.md"
    copy.write_text("incoming", encoding="utf-8")
    card = handle_conflict(
        original, copy, host="205", now=datetime.now(UTC), hosts=("030", "205")
    )

    resp = client.post(
        "/api/v1/sync/mutations",
        json={
            "mutations": [
                {
                    "mutationType": "triage_action",
                    "payload": {"action": "keep:030", "card": dict(card)},
                }
            ]
        },
    )
    assert resp.json()["applied"] == 1
    assert original.read_text(encoding="utf-8") == "canonical"
    assert not [p for p in note_root.iterdir() if ".conflict-" in p.name]


def test_triage_path_outside_note_root_is_rejected(
    client: TestClient, tmp_path: Path
) -> None:
    victim = tmp_path / "outside.md"
    victim.write_text("keep me", encoding="utf-8")
    card = {
        "original": str(victim),
        "conflict": str(tmp_path / "other.md"),
        "hosts": ["030", "205"],
        "actions": [],
    }
    resp = client.post(
        "/api/v1/sync/mutations",
        json={
            "mutations": [
                {
                    "mutationType": "triage_action",
                    "payload": {"action": "keep:030", "card": card},
                }
            ]
        },
    )
    assert resp.status_code == 400
    assert victim.read_text(encoding="utf-8") == "keep me"


def test_pull_paginates_with_limit_and_offset(
    client: TestClient, note_root: Path
) -> None:
    for name in ("a.md", "b.md", "c.md"):
        (note_root / name).write_text(name, encoding="utf-8")
        os.utime(note_root / name, (1_800_000_000, 1_800_000_000))

    first = client.get("/api/v1/sync/pull", params={"since": 0, "limit": 2}).json()
    assert [d["path"] for d in first["deltas"]] == ["a.md", "b.md"]
    assert first["hasMore"] is True and first["nextOffset"] == 2 and first["total"] == 3

    second = client.get(
        "/api/v1/sync/pull", params={"since": 0, "limit": 2, "offset": 2}
    ).json()
    assert [d["path"] for d in second["deltas"]] == ["c.md"]
    assert second["hasMore"] is False and second["nextOffset"] is None


def test_pull_rejects_out_of_range_limit(client: TestClient) -> None:
    assert client.get("/api/v1/sync/pull", params={"limit": 0}).status_code == 422
    assert client.get("/api/v1/sync/pull", params={"limit": 5000}).status_code == 422


def test_stale_incoming_mutation_produces_triage_card(
    client: TestClient, note_root: Path
) -> None:
    target = note_root / "shared.md"
    target.write_text("server edit", encoding="utf-8")
    # Disk mtime is "now". An incoming timestamp from 2023 is older, so it must not overwrite.
    os.utime(target, (1_800_000_000, 1_800_000_000))

    resp = client.post(
        "/api/v1/sync/mutations",
        json=_mutation("shared.md", "phone edit", 1_700_000_000_000),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["applied"] == 0
    assert len(body["conflicts"]) == 1
    assert target.read_text(encoding="utf-8") == "server edit"

    conflict_copies = [p for p in note_root.iterdir() if ".conflict-" in p.name]
    assert conflict_copies, "conflict copy must be preserved on disk"
    assert "phone edit" in conflict_copies[0].read_text(encoding="utf-8")


def test_newer_incoming_mutation_overwrites(
    client: TestClient, note_root: Path
) -> None:
    target = note_root / "fresh.md"
    target.write_text("old", encoding="utf-8")
    os.utime(target, (1_700_000_000, 1_700_000_000))

    resp = client.post(
        "/api/v1/sync/mutations", json=_mutation("fresh.md", "new", 1_800_000_000_000)
    )
    assert resp.status_code == 200
    assert resp.json()["conflicts"] == []
    assert target.read_text(encoding="utf-8") == "new"


def test_pull_returns_only_notes_newer_than_since(
    client: TestClient, note_root: Path
) -> None:
    old = note_root / "old.md"
    old.write_text("old note", encoding="utf-8")
    os.utime(old, (1_600_000_000, 1_600_000_000))
    recent = note_root / "recent.md"
    recent.write_text("recent note", encoding="utf-8")
    os.utime(recent, (1_800_000_000, 1_800_000_000))

    resp = client.get(
        "/api/v1/sync/pull", params={"since": 1_700_000_000_000, "client_node": "205"}
    )
    assert resp.status_code == 200
    body = resp.json()
    paths = [d["path"] for d in body["deltas"]]
    assert paths == ["recent.md"]
    assert body["deltas"][0]["content"] == "recent note"
    assert isinstance(body["currentTimestamp"], int)


def test_pull_skips_conflict_copies_and_hidden_files(
    client: TestClient, note_root: Path
) -> None:
    (note_root / "x.conflict-205.md").write_text("copy", encoding="utf-8")
    (note_root / ".hidden.md").write_text("hidden", encoding="utf-8")
    (note_root / "visible.md").write_text("visible", encoding="utf-8")

    resp = client.get("/api/v1/sync/pull", params={"since": 0})
    paths = [d["path"] for d in resp.json()["deltas"]]
    assert paths == ["visible.md"]


def test_pull_with_empty_root_returns_no_deltas(client: TestClient) -> None:
    resp = client.get("/api/v1/sync/pull", params={"since": 0})
    assert resp.status_code == 200
    assert resp.json()["deltas"] == []


def test_mutation_without_timestamp_is_rejected(
    client: TestClient, note_root: Path
) -> None:
    target = note_root / "notimestamp.md"
    target.write_text("server edit", encoding="utf-8")
    payload = _mutation("notimestamp.md", "phone edit", None)
    resp = client.post("/api/v1/sync/mutations", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["applied"] == 0
    assert target.read_text(encoding="utf-8") == "server edit"


def test_conflict_alert_uses_ntfy_env(
    client: TestClient, note_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import src.sync.routes as sync_routes

    seen: dict[str, object] = {}

    def fake_handle_conflict(**kwargs: object) -> dict[str, object]:
        seen.update(kwargs)
        return {"id": "t1", "reason": "conflict"}

    monkeypatch.setattr(sync_routes, "handle_conflict", fake_handle_conflict)
    monkeypatch.setenv("WHISKER_NTFY_URL", "http://ntfy.test:8003")
    target = note_root / "alert.md"
    target.write_text("server edit", encoding="utf-8")
    os.utime(target, (1_800_000_000, 1_800_000_000))
    client.post(
        "/api/v1/sync/mutations",
        json=_mutation("alert.md", "phone edit", 1_700_000_000_000),
    )
    assert seen.get("ntfy_base_url") == "http://ntfy.test:8003"
