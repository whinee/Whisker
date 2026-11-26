"""Headless pytest verification for desktop UI static asset serving and Svelte route health (DESK-020)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from whisker.core import create_app

E2E_API_KEY = "test-ui-routes-key"  # gitleaks:allow


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("WHISKER_BACKUP_STATE_DIR", str(tmp_path / "backup-state"))
    app = create_app(tmp_path / "ui_test.db", api_key=E2E_API_KEY, purge_shredder=None)
    with TestClient(
        app, headers={"Authorization": f"Bearer {E2E_API_KEY}"}
    ) as test_client:
        return test_client


def test_ui_build_static_assets_exist() -> None:
    """Validate that the SvelteKit build output exists and contains essential assets."""
    repo_root = Path(__file__).parent.parent
    build_dir = repo_root / "ui" / "build"
    assert build_dir.exists(), "ui/build directory should exist after npm run build"

    index_html = build_dir / "index.html"
    assert (
        index_html.exists()
    ), "ui/build/index.html must exist for static SPA deployment"
    content = index_html.read_text(encoding="utf-8")
    assert "Whisker Oficina Supervisor" in content
    assert 'rel="manifest"' in content


def test_pwa_manifest_json_validity() -> None:
    """Validate that manifest.json conforms to expected PWA metadata standards (DESK-008)."""
    repo_root = Path(__file__).parent.parent
    manifest_path = repo_root / "ui" / "static" / "manifest.json"
    assert manifest_path.exists(), "ui/static/manifest.json must exist"

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert data.get("name") == "Whisker Oficina Supervisor"
    assert data.get("short_name") == "Whisker"
    assert data.get("display") == "standalone"
    assert data.get("start_url") == "/"


def test_backend_health_and_supervisor_routes_for_ui(client: TestClient) -> None:
    """Validate that all backend endpoints consumed by the SvelteKit UI respond with valid schemas."""
    health_resp = client.get("/healthz")
    assert health_resp.status_code == 200
    assert health_resp.json().get("status") in {"ok", "degraded"}

    status_resp = client.get("/api/v1/work/supervisor/status")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert "cognitive_mode" in status_data
    assert "active_cards_count" in status_data

    tasks_resp = client.get("/api/v1/work/supervisor/tasks")
    assert tasks_resp.status_code == 200
    assert isinstance(tasks_resp.json(), list)

    tray_resp = client.get("/api/v1/work/supervisor/tray")
    assert tray_resp.status_code == 200
    assert isinstance(tray_resp.json(), list)


def test_supervisor_evaluate_decision_route_for_ui(client: TestClient) -> None:
    """Validate orchestrator decision evaluation endpoint consumed by the UI evaluation form."""
    eval_payload = {
        "card_id": "test-card-ui-001",
        "root_problem": "Ambiguity in schema synchronization model",
        "uncertainty": 0.15,
        "appeal_agent": "claude-ui-worker",
        "appeal_thought": "Dry run verified cleanly",
        "options": [
            {"label": "Apply Migration", "recommended": True},
            {"label": "Hold for Operator", "recommended": False},
        ],
    }
    resp = client.post("/api/v1/work/supervisor/evaluate", json=eval_payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data.get("action") == "resolved_autonomously"

    # Test bubble threshold escalation when uncertainty exceeds 0.25
    eval_payload["uncertainty"] = 0.85
    resp_bubble = client.post("/api/v1/work/supervisor/evaluate", json=eval_payload)
    assert resp_bubble.status_code == 200
    assert resp_bubble.json().get("action") == "bubbled_to_manager"
