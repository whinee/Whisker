"""Unit tests for the WhiskerWork Oficina Supervisor and cognitive energy scaling."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from whisker.core import (
    BubbledOption,
    CognitiveEnergyMode,
    Database,
    KanbanCard,
    OficinaSupervisor,
    create_app,
)

TEST_API_KEY = "test-api-key-for-unit-tests-only"  # gitleaks:allow


@pytest.fixture
def temp_db(tmp_path: Path) -> Database:
    db_path = tmp_path / "test_supervisor.db"
    database = Database(db_path)
    yield database
    asyncio.run(database.close())


@pytest.fixture
def supervisor(temp_db: Database) -> OficinaSupervisor:
    return OficinaSupervisor(temp_db, ambiguity_threshold=0.25, max_failures=2)


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    db_path = tmp_path / "test_api_supervisor.db"
    app = create_app(db_path, api_key=TEST_API_KEY)
    return TestClient(app, headers={"Authorization": f"Bearer {TEST_API_KEY}"})


@pytest.mark.anyio
async def test_supervisor_initialization_and_mode_toggle(supervisor: OficinaSupervisor) -> None:
    assert supervisor.get_cognitive_mode() == "steady"
    supervisor.set_cognitive_mode("low_energy")
    assert supervisor.get_cognitive_mode() == "low_energy"
    supervisor.set_cognitive_mode(CognitiveEnergyMode.HIGH_DOPAMINE)
    assert supervisor.get_cognitive_mode() == "high_dopamine"


@pytest.mark.anyio
async def test_supervisor_transition_card_respects_dag_dependencies(
    supervisor: OficinaSupervisor, temp_db: Database
) -> None:
    card_a = KanbanCard(card_id="card-dep-a", title="Foundation Task", status="backlog")
    await temp_db.create_card(card_a)

    card_b = KanbanCard(
        card_id="card-dep-b",
        title="Dependent Task",
        status="backlog",
        dependencies=["card-dep-a"],
    )
    await temp_db.create_card(card_b)

    # Attempting to move B to in_progress must fail while A is not done
    ok, msg, card = await supervisor.transition_card("card-dep-b", "in_progress")
    assert not ok
    assert "dependency 'card-dep-a' is in status 'backlog'" in msg

    # Transition A to done
    ok_a, _, _ = await supervisor.transition_card("card-dep-a", "done")
    assert ok_a

    # Now transitioning B to in_progress must succeed
    ok_b, msg_b, updated_b = await supervisor.transition_card("card-dep-b", "in_progress")
    assert ok_b
    assert updated_b is not None
    assert updated_b.status == "in_progress"


@pytest.mark.anyio
async def test_supervisor_evaluate_and_bubble_under_threshold(
    supervisor: OficinaSupervisor,
) -> None:
    action, query = await supervisor.evaluate_and_bubble(
        card_id=None,
        root_problem="Minor ambiguous variable name in scratch script",
        uncertainty=0.15,
        appeal_agent="code-linter",
        appeal_thought="Can apply default convention without risk",
    )
    assert action == "resolved_autonomously"
    assert query is None


@pytest.mark.anyio
async def test_supervisor_evaluate_and_bubble_over_threshold(
    supervisor: OficinaSupervisor, temp_db: Database
) -> None:
    card = KanbanCard(card_id="card-arch", title="Architecture Fork", status="in_progress")
    await temp_db.create_card(card)

    action, query = await supervisor.evaluate_and_bubble(
        card_id="card-arch",
        root_problem="Incompatible schema migration between v1 and v2",
        uncertainty=0.45,
        appeal_agent="db-architect",
        appeal_thought="Needs operator decision on whether to drop legacy columns",
    )
    assert action == "bubbled_to_manager"
    assert query is not None
    assert query.root_problem == "Incompatible schema migration between v1 and v2"
    assert len(query.options) == 2
    assert sum(opt.recommended for opt in query.options) == 1

    # Card must now be marked as blocked
    updated_card = await temp_db.get_card("card-arch")
    assert updated_card is not None
    assert updated_card.status == "blocked"


@pytest.mark.anyio
async def test_supervisor_circuit_breaker_trips_after_max_failures(
    supervisor: OficinaSupervisor, temp_db: Database
) -> None:
    card = KanbanCard(card_id="card-flaky", title="Flaky Remote Worker", status="in_progress")
    await temp_db.create_card(card)

    # First failure - recorded, not tripped
    tripped_1, msg_1, query_1 = await supervisor.record_failure(
        "card-flaky", "Connection timed out on port 8000"
    )
    assert not tripped_1
    assert "1/2" in msg_1
    assert query_1 is None

    # Second failure - trips circuit breaker
    tripped_2, msg_2, query_2 = await supervisor.record_failure(
        "card-flaky", "Connection timed out on port 8000"
    )
    assert tripped_2
    assert "Circuit breaker tripped" in msg_2
    assert query_2 is not None
    assert "Circuit breaker tripped on card 'card-flaky'" in query_2.root_problem

    # Card must be blocked
    updated_card = await temp_db.get_card("card-flaky")
    assert updated_card is not None
    assert updated_card.status == "blocked"


def test_supervisor_api_endpoints(client: TestClient) -> None:
    # 1. Status
    res = client.get("/api/v1/work/supervisor/status")
    assert res.status_code == 200
    data = res.json()
    assert data["cognitive_mode"] == "steady"

    # 2. Mode update
    res = client.post("/api/v1/work/supervisor/mode", json={"mode": "low_energy"})
    assert res.status_code == 200
    assert res.json()["cognitive_mode"] == "low_energy"

    # 3. Create card and test transition endpoint
    create_res = client.post(
        "/api/v1/work/tasks",
        json={"title": "Supervised Task", "status": "backlog"},
    )
    assert create_res.status_code == 201
    card_id = create_res.json()["card_id"]

    trans_res = client.post(
        "/api/v1/work/supervisor/transition",
        json={"card_id": card_id, "target_status": "in_progress"},
    )
    assert trans_res.status_code == 200
    assert trans_res.json()["success"] is True
    assert trans_res.json()["card"]["status"] == "in_progress"

    # 4. Evaluate endpoint (over threshold)
    eval_res = client.post(
        "/api/v1/work/supervisor/evaluate",
        json={
            "card_id": card_id,
            "root_problem": "Disk quota exceeded on host",
            "uncertainty": 0.5,
            "appeal_agent": "infra-agent",
            "appeal_thought": "Cannot write to volume",
            "options": [
                {"label": "Purge temp cache", "recommended": True},
                {"label": "Request disk expansion", "recommended": False},
            ],
        },
    )
    assert eval_res.status_code == 200
    assert eval_res.json()["action"] == "bubbled_to_manager"

    # 5. Failure endpoint
    fail_res = client.post(
        "/api/v1/work/supervisor/failure",
        json={"card_id": card_id, "error_message": "Network reset by peer"},
    )
    assert fail_res.status_code == 200
