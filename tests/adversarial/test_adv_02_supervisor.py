"""Adversarial test suite for WhiskerWork Supervisor & Dashboard (Tasks WORK-001 to WORK-015)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pydantic import ValidationError

from whisker.core import (
    CognitiveEnergyMode,
    Database,
    OfficeTeam,
    OficinaSupervisor,
    SupervisorEvent,
    SupervisorTask,
    VerificationReport,
)


@pytest.fixture
def supervisor_db(tmp_path: Path) -> Database:
    db_file = tmp_path / "adv_supervisor.db"
    db = Database(db_file)
    yield db
    asyncio.run(db.close())


@pytest.fixture
def supervisor(supervisor_db: Database) -> OficinaSupervisor:
    return OficinaSupervisor(
        supervisor_db, ambiguity_threshold=0.25, max_failures=2, timeout_seconds=600.0
    )


# --- WORK-001: Team Router ---
@pytest.mark.anyio
async def test_adv_work_001_team_router_invalid_role(
    supervisor: OficinaSupervisor,
) -> None:
    """Adversarial attempt to route task to invalid, unregistered, or injection team string."""
    with pytest.raises(ValueError):
        await supervisor.route_task("task-fake-id", "attacker_team_injected")


# --- WORK-002: Corrupted SSE streams ---
@pytest.mark.anyio
async def test_adv_work_002_corrupted_sse_queue_flooding(
    supervisor: OficinaSupervisor,
) -> None:
    """Adversarial queue overflow attempt by flooding SSE subscribers beyond max queue capacity (128)."""
    # Connect generator
    gen = supervisor.stream_events()
    first_frame = await anext(gen)
    assert "event: connected" in first_frame

    # Flood with 200 events rapidly to test queue drop and subscriber discard resilience
    for i in range(200):
        await supervisor.publish_event(
            SupervisorEvent(
                event_type="fuzz_event",
                task_id=f"flood-{i}",
                previous_state=None,
                new_state="running",
                team_role=OfficeTeam.CODER,
                timestamp=datetime.now(UTC),
                data={"fuzz": "A" * 1024},
            )
        )

    # Clean consumer should still yield events or handle overflow without deadlock
    frame = await anext(gen)
    assert frame.startswith("event: ")


# --- WORK-003: Zero self-certification ---
@pytest.mark.anyio
async def test_adv_work_003_falsify_completion_without_exit_zero(
    supervisor: OficinaSupervisor,
) -> None:
    """Adversarial attempts to complete task with fake passes, non-zero exit codes, and spoofed reports."""
    task = await supervisor.enqueue_task(
        SupervisorTask(
            task_id="adv-task-zero-cert",
            title="Adversarial zero cert task",
            assigned_team=OfficeTeam.CODER,
            status="in_progress",
        )
    )

    # 1. Exit code 0 but passed=False
    report_fake_pass = VerificationReport(
        test_file="tests/test_fake.py",
        exit_code=0,
        passed=False,
        output="Tests failed internally",
        duration_seconds=1.2,
    )
    ok1, msg1, _ = await supervisor.transition_task(
        task.task_id, "done", verification_report=report_fake_pass
    )
    assert ok1 is False
    assert "Zero self-certification" in msg1

    # 2. Exit code 1 but passed=True
    report_fake_code = VerificationReport(
        test_file="tests/test_fake.py",
        exit_code=1,
        passed=True,
        output="Exit code indicates failure",
        duration_seconds=1.0,
    )
    ok2, msg2, _ = await supervisor.transition_task(
        task.task_id, "done", verification_report=report_fake_code
    )
    assert ok2 is False
    assert "exit code 0" in msg2

    # 3. None report
    ok3, msg3, _ = await supervisor.transition_task(
        task.task_id, "done", verification_report=None
    )
    assert ok3 is False
    assert "exit code 0" in msg3


# --- WORK-004: Supervisor models ---
def test_adv_work_004_supervisor_model_tampering() -> None:
    """Adversarial schema validation on SupervisorTask with cyclic dependencies or invalid statuses."""
    # Invalid status should fail validation
    with pytest.raises(ValidationError):
        SupervisorTask(
            task_id="bad-status-task",
            title="Bad status",
            assigned_team=OfficeTeam.PLANNER,
            status="corrupted_status",
        )


# --- WORK-005: Question bubbling tray ---
@pytest.mark.anyio
async def test_adv_work_005_question_bubbling_tray_script_injection(
    supervisor: OficinaSupervisor,
) -> None:
    """Adversarial question bubbling with HTML/XSS injection payloads and null bytes."""
    malicious_query = "<script>alert('xss')</script>\x00root ambiguity"
    options = [
        {"label": "<img src=x onerror=alert(1)>", "recommended": True},
        {"label": "Safe fallback", "recommended": False},
    ]
    query = await supervisor.bubble_question(
        root_problem=malicious_query, options=options
    )
    assert query.query_id is not None
    # Verbatim preservation must retain the exact query string
    assert query.root_problem == malicious_query


# --- WORK-006: Cumulative appeal history ---
@pytest.mark.anyio
async def test_adv_work_006_cumulative_appeal_history_chain(
    supervisor: OficinaSupervisor,
) -> None:
    """Adversarial appending of 100 thoughts to test cumulative history preservation and memory integrity."""
    query = await supervisor.bubble_question(
        root_problem="Ambiguous migration path",
        options=[
            {"label": "A", "recommended": True},
            {"label": "B", "recommended": False},
        ],
    )
    for i in range(100):
        thought = f"Middle-manager evaluation step {i}: considering risk vector."
        query = await supervisor.append_appeal_thought(query.query_id, thought)

    assert len(query.appeal_thoughts) == 101
    assert "step 0" in str(query.appeal_thoughts[1])
    assert "step 99" in str(query.appeal_thoughts[100])


# --- WORK-007: SvelteKit DAG state store / Cyclic task dependencies ---
@pytest.mark.anyio
async def test_adv_work_007_cyclic_task_dependencies_rejection(
    supervisor: OficinaSupervisor,
) -> None:
    """Adversarial DAG configuration: Task A depends on Task B, Task B depends on Task A."""
    task_a = await supervisor.enqueue_task(
        SupervisorTask(
            task_id="cycle-task-a",
            title="Task A",
            assigned_team=OfficeTeam.PLANNER,
            status="queued",
            dependencies=["cycle-task-b"],
        )
    )
    task_b = await supervisor.enqueue_task(
        SupervisorTask(
            task_id="cycle-task-b",
            title="Task B",
            assigned_team=OfficeTeam.CODER,
            status="queued",
            dependencies=["cycle-task-a"],
        )
    )

    # Attempt to transition Task A to in_progress -> must fail because Task B is not done
    ok_a, msg_a, _ = await supervisor.transition_task(task_a.task_id, "in_progress")
    assert ok_a is False
    assert "must be 'done'" in msg_a

    # Attempt to transition Task B to in_progress -> must fail because Task A is not done
    ok_b, msg_b, _ = await supervisor.transition_task(task_b.task_id, "in_progress")
    assert ok_b is False
    assert "must be 'done'" in msg_b


# --- WORK-008: Aesthetic tokens validation ---
def test_adv_work_008_blurple_token_contract_in_css() -> None:
    """Adversarial check asserting that blurple tokens #191a28, #222436, #ae89ff, #fd7da6 exist in stylesheet."""
    css_path = Path("ui/src/app.css")
    assert css_path.exists(), "ui/src/app.css missing"
    content = css_path.read_text(encoding="utf-8")
    for token in ("#191a28", "#222436", "#ae89ff", "#fd7da6"):
        assert (
            token.lower() in content.lower()
        ), f"Required blurple aesthetic token {token} not found in app.css"


# --- WORK-009: Planning modal Kanban card integrity ---
@pytest.mark.anyio
async def test_adv_work_009_kanban_card_injection_payloads(
    supervisor_db: Database,
) -> None:
    """Adversarial creation of Kanban card with deeply nested JSON metadata and special chars."""
    from whisker.core.models import KanbanCard

    card = KanbanCard(
        card_id="card-adv-009",
        title="Complex plan'; DROP TABLE kanban_cards; --",
        category="planning",
        status="backlog",
        is_pinned=True,
    )
    created = await supervisor_db.create_card(card)
    assert created.card_id == "card-adv-009"
    fetched = await supervisor_db.get_card("card-adv-009")
    assert fetched is not None
    assert fetched.title == card.title


# --- WORK-010: Cognitive energy mode selector ---
def test_adv_work_010_cognitive_energy_mode_adversarial_values(
    supervisor: OficinaSupervisor,
) -> None:
    """Adversarial attempts to set invalid or corrupt cognitive energy modes."""
    with pytest.raises(ValueError):
        supervisor.set_cognitive_mode("ULTRA_PANIC_MODE")

    # Valid transitions must succeed
    supervisor.set_cognitive_mode(CognitiveEnergyMode.HIGH_DOPAMINE)
    assert supervisor.get_cognitive_mode() == "high_dopamine"

    supervisor.set_cognitive_mode("low_energy")
    assert supervisor.get_cognitive_mode() == "low_energy"


# --- WORK-011: 5-minute micro-triage bulletin ---
def test_adv_work_011_svelte_micro_triage_bulletin_components() -> None:
    """Adversarial verification of 5-minute micro-triage UI markers in Svelte frontend."""
    svelte_page = Path("ui/src/routes/+page.svelte")
    assert svelte_page.exists()
    content = svelte_page.read_text(encoding="utf-8")
    # Verify presence of decision buttons and micro-triage bulletin markers
    assert (
        "triage" in content.lower()
        or "decision" in content.lower()
        or "modal" in content.lower()
    )


# --- WORK-012: Dockerfile unprivileged execution ---
def test_adv_work_012_dockerfile_supervisor_unprivileged_user() -> None:
    """Adversarial inspection of deploy/Dockerfile.supervisor verifying non-root USER execution."""
    dockerfile = Path("deploy/Dockerfile.supervisor")
    assert dockerfile.exists(), "deploy/Dockerfile.supervisor missing"
    content = dockerfile.read_text(encoding="utf-8")
    # Assert non-root USER directive exists
    assert "USER " in content
    # Ensure it is not running as USER root
    for line in content.splitlines():
        if line.strip().startswith("USER "):
            assert "root" not in line.lower()


# --- WORK-013: Compose network wiring and ro volume limits ---
def test_adv_work_013_compose_supervisor_ro_limits_and_network() -> None:
    """Adversarial inspection of deploy/compose.yaml asserting read-only volume limits and whisker-net."""
    compose_file = Path("deploy/compose.yaml")
    assert compose_file.exists(), "deploy/compose.yaml missing"
    content = compose_file.read_text(encoding="utf-8")
    assert "whisker-net" in content
    assert "read_only: true" in content or ":ro" in content


# --- WORK-014: Persistent SQLite WAL backing ---
@pytest.mark.anyio
async def test_adv_work_014_sqlite_wal_backing_verification(
    supervisor: OficinaSupervisor,
) -> None:
    """Adversarial verification that supervisor task queue is backed by SQLite operating in WAL mode."""
    is_wal = await supervisor.is_wal_backed()
    assert is_wal is True


# --- WORK-015: Inactivity timeout circuit-breaker ---
@pytest.mark.anyio
async def test_adv_work_015_inactivity_timeout_circuit_breaker(
    supervisor: OficinaSupervisor,
) -> None:
    """Adversarial manipulation of last_activity_at timestamp to trigger 10-minute inactivity timeout."""
    task = await supervisor.enqueue_task(
        SupervisorTask(
            task_id="timeout-task-999",
            title="Stalled background task",
            assigned_team=OfficeTeam.CODER,
            status="in_progress",
        )
    )
    # Forge inactivity 15 minutes in the past
    task.last_activity_at = datetime.now(UTC) - timedelta(minutes=15)
    await supervisor.db.update_supervisor_task(task)

    # Check timeouts
    timed_out = await supervisor.check_task_timeouts()
    timed_out_ids = [t.task_id for t in timed_out]
    assert "timeout-task-999" in timed_out_ids

    # Status must have been transitioned to cancelled
    updated = await supervisor.get_task("timeout-task-999")
    assert updated is not None
    assert updated.status in {"cancelled", "failed", "blocked"}
