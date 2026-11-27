"""Unit tests for the WhiskerWork Oficina Supervisor and cognitive energy scaling."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from whisker.core import (
    CognitiveEnergyMode,
    Database,
    KanbanCard,
    OfficeTeam,
    OficinaSupervisor,
    SupervisorEvent,
    SupervisorTask,
    VerificationReport,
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
async def test_supervisor_initialization_and_mode_toggle(
    supervisor: OficinaSupervisor,
) -> None:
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
    ok, msg, _card = await supervisor.transition_card("card-dep-b", "in_progress")
    assert not ok
    assert "dependency 'card-dep-a' is in status 'backlog'" in msg

    # Transition A to done with valid test verification report
    rep = VerificationReport(exit_code=0, passed=True)
    ok_a, _, _ = await supervisor.transition_card(
        "card-dep-a", "done", verification_report=rep
    )
    assert ok_a

    # Now transitioning B to in_progress must succeed
    ok_b, _msg_b, updated_b = await supervisor.transition_card(
        "card-dep-b", "in_progress"
    )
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
    card = KanbanCard(
        card_id="card-arch", title="Architecture Fork", status="in_progress"
    )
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
    card = KanbanCard(
        card_id="card-flaky", title="Flaky Remote Worker", status="in_progress"
    )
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


@pytest.mark.anyio
async def test_supervisor_team_routing(supervisor: OficinaSupervisor) -> None:
    task = SupervisorTask(
        task_id="task-routing-1",
        title="Design Data Pipeline",
        assigned_team=OfficeTeam.PLANNER,
        status="planning",
    )
    created = await supervisor.enqueue_task(task)
    assert created.assigned_team == OfficeTeam.PLANNER

    # Route task to CODER
    routed = await supervisor.route_task(
        "task-routing-1", OfficeTeam.CODER, reason="Planning decomposition complete"
    )
    assert routed is not None
    assert routed.assigned_team == OfficeTeam.CODER

    # Query tasks by team
    coder_tasks = await supervisor.get_team_tasks(OfficeTeam.CODER)
    assert any(t.task_id == "task-routing-1" for t in coder_tasks)

    planner_tasks = await supervisor.get_team_tasks(OfficeTeam.PLANNER)
    assert not any(t.task_id == "task-routing-1" for t in planner_tasks)


@pytest.mark.anyio
async def test_supervisor_zero_self_certification(
    supervisor: OficinaSupervisor,
) -> None:
    task = SupervisorTask(
        task_id="task-zsc-1",
        title="Feature Implementation",
        assigned_team=OfficeTeam.CODER,
        status="in_progress",
    )
    await supervisor.enqueue_task(task)

    # 1. Attempting transition to 'done' without verification report fails
    ok_no_rep, err_no_rep, _ = await supervisor.transition_task(
        "task-zsc-1", "done", verification_report=None
    )
    assert not ok_no_rep
    assert "Zero self-certification" in err_no_rep

    # 2. Attempting transition to 'done' with failing verification report (exit_code != 0) fails
    fail_report = VerificationReport(
        exit_code=1,
        passed=False,
        output="FAILED tests/test_core.py::test_feature",
        test_suite="pytest",
        verified_at=datetime.now(UTC),
        verifier="verifier",
    )
    ok_fail, err_fail, _ = await supervisor.transition_task(
        "task-zsc-1", "done", verification_report=fail_report
    )
    assert not ok_fail
    assert "Zero self-certification" in err_fail

    # 3. Transition to 'done' with valid verification report (exit_code == 0) succeeds
    pass_report = VerificationReport(
        exit_code=0,
        passed=True,
        output="1 passed in 0.04s",
        test_suite="pytest",
        verified_at=datetime.now(UTC),
        verifier="verifier",
    )
    ok_pass, err_pass, finished_task = await supervisor.transition_task(
        "task-zsc-1", "done", verification_report=pass_report
    )
    assert ok_pass
    assert "successfully transitioned" in err_pass
    assert finished_task is not None
    assert finished_task.status == "done"
    assert finished_task.verification_report is not None
    assert finished_task.verification_report.exit_code == 0


@pytest.mark.anyio
async def test_supervisor_card_zero_self_certification_by_agent(
    supervisor: OficinaSupervisor, temp_db: Database
) -> None:
    card = KanbanCard(
        card_id="card-zsc-agent",
        title="Agent Self Cert Task",
        status="in_progress",
    )
    await temp_db.create_card(card)

    # An agent actor cannot mark a card as 'done' without verification
    ok, msg, _ = await supervisor.transition_card(
        "card-zsc-agent", "done", actor="coder"
    )
    assert not ok
    assert "Zero self-certification" in msg

    # With verification report, it succeeds
    report = VerificationReport(exit_code=0, passed=True)
    ok_v, _, card_done = await supervisor.transition_card(
        "card-zsc-agent", "done", actor="coder", verification_report=report
    )
    assert ok_v
    assert card_done is not None
    assert card_done.status == "done"


@pytest.mark.anyio
async def test_supervisor_question_bubbling_tray_verbatim_root(
    supervisor: OficinaSupervisor,
) -> None:
    root_question = (
        "Which database schema migration strategy should be executed for v2?"
    )
    query = await supervisor.bubble_question(
        root_problem=root_question,
        source_agent="coder",
        card_id="task-db-mig",
        options=[
            {"label": "Apply WAL migration", "recommended": True},
            {"label": "Keep legacy store", "recommended": False},
        ],
    )
    assert bool(query.query_id)
    assert query.root_problem == root_question

    # Append middle-manager thoughts
    updated = await supervisor.append_appeal_thought(
        query.query_id,
        thought="Planner evaluated risk as low and backwards-compatible.",
        agent="planner",
    )
    assert updated is not None
    assert any(a.get("agent") == "planner" for a in updated.appeal_thoughts)
    # Root problem must remain strictly verbatim
    assert updated.root_problem == root_question

    # Check tray contains the question
    tray = await supervisor.get_bubbled_tray()
    assert any(q.query_id == query.query_id for q in tray)


@pytest.mark.anyio
async def test_supervisor_sqlite_wal_backing_and_inactivity_timeout(
    supervisor: OficinaSupervisor,
) -> None:
    # Verify WAL-backed mode
    assert await supervisor.is_wal_backed()

    # Create task with simulated 15 minutes of inactivity
    old_time = datetime.now(UTC) - timedelta(minutes=15)
    task = SupervisorTask(
        task_id="task-stale-1",
        title="Stale Abandoned Task",
        assigned_team=OfficeTeam.CODER,
        status="in_progress",
        last_activity_at=old_time,
    )
    await supervisor.enqueue_task(task)

    # Check timeouts
    cancelled = await supervisor.check_task_timeouts(now=datetime.now(UTC))
    assert any(t.task_id == "task-stale-1" for t in cancelled)

    stale_task = await supervisor.get_task("task-stale-1")
    assert stale_task is not None
    assert stale_task.status == "cancelled"
    assert "Inactivity timeout" in str(stale_task.metadata.get("cancellation_reason"))


@pytest.mark.anyio
async def test_supervisor_sse_events_streaming(
    supervisor: OficinaSupervisor,
) -> None:
    stream = supervisor.stream_events()
    first_chunk = await stream.__anext__()
    assert "event: connected" in first_chunk

    # Publish an event
    evt = SupervisorEvent(
        event_type="test_event",
        message="SSE event pipeline active",
        data={"test_key": "test_val"},
    )
    await supervisor.publish_event(evt)

    # Read next event from stream
    second_chunk = await stream.__anext__()
    assert "event: test_event" in second_chunk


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
    fail_data = fail_res.json()
    assert "circuit_tripped" in fail_data
    assert "message" in fail_data
    assert fail_data["circuit_tripped"] is False
    assert "Failure recorded" in fail_data["message"]

    # 6. Supervisor Tasks API
    sup_task_res = client.post(
        "/api/v1/work/supervisor/tasks",
        json={
            "title": "API Supervised Task",
            "assigned_team": "planner",
            "status": "planning",
        },
    )
    assert sup_task_res.status_code == 201
    created_task = sup_task_res.json()
    task_id = created_task["task_id"]
    assert created_task["assigned_team"] == "planner"

    # Route task
    route_res = client.post(
        f"/api/v1/work/supervisor/tasks/{task_id}/route",
        json={"target_team": "coder", "reason": "Planning complete"},
    )
    assert route_res.status_code == 200
    assert route_res.json()["task"]["assigned_team"] == "coder"

    # Transition with zero self-cert check: transition to done without verification report fails
    done_fail_res = client.post(
        f"/api/v1/work/supervisor/tasks/{task_id}/transition",
        json={"target_status": "done"},
    )
    assert done_fail_res.status_code == 400
    assert "Zero self-certification" in done_fail_res.json()["detail"]

    # Transition to done with exit_code 0 report succeeds
    done_ok_res = client.post(
        f"/api/v1/work/supervisor/tasks/{task_id}/transition",
        json={
            "target_status": "done",
            "verification_report": {
                "exit_code": 0,
                "passed": True,
                "output": "1 passed in 0.01s",
            },
        },
    )
    assert done_ok_res.status_code == 200
    assert done_ok_res.json()["task"]["status"] == "done"

    # 7. Tray API & Appeal
    tray_res = client.get("/api/v1/work/supervisor/tray")
    assert tray_res.status_code == 200
    assert isinstance(tray_res.json(), list)

    # 8. Timeout check API
    timeout_res = client.post("/api/v1/work/supervisor/timeouts/check")
    assert timeout_res.status_code == 200
    assert isinstance(timeout_res.json(), list)
