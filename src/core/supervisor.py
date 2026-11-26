"""Oficina Supervisor: Autonomous Kanban DAG management, circuit breaking, and lossless bubbling."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

from .database import Database
from .models import (
    VALID_KANBAN_STATUSES,
    BubbledOption,
    BubbledQuery,
    CognitiveEnergyMode,
    KanbanCard,
    OfficeTeam,
    SupervisorEvent,
    SupervisorStatusResponse,
    SupervisorTask,
    VerificationReport,
)

logger = logging.getLogger(__name__)


class KanbanColumn:
    BACKLOG = "backlog"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    BLOCKED = "blocked"


class SupervisorEngine:
    """Synchronous / in-memory Kanban supervisor engine enforcing zero-certification."""

    def __init__(self) -> None:
        self.cards: dict[str, Any] = {}

    def transition_card(
        self,
        card_id: str,
        target_column: Any,
        actor: str = "worker",
        verification_report: Any = None,
    ) -> tuple[bool, str]:
        card = self.cards.get(card_id)
        if not card:
            return False, "Card not found"
        target_val = getattr(target_column, "value", str(target_column))
        if target_val == "done" or target_column == KanbanColumn.DONE:
            if (
                verification_report is None
                or getattr(verification_report, "exit_code", -1) != 0
                or not getattr(verification_report, "passed", False)
            ):
                return (
                    False,
                    "Zero self-certification: task completion requires automated test exit code 0 and passed=True",
                )
        if hasattr(card, "column"):
            card.column = target_column
        if hasattr(card, "status"):
            card.status = target_val
        return True, f"Card successfully transitioned to '{target_val}'"


class OficinaSupervisor:
    """Middle-manager supervisor engine for WhiskerWork task orchestration."""

    def __init__(
        self,
        db: Database,
        ambiguity_threshold: float = 0.25,
        max_failures: int = 2,
        timeout_seconds: float = 600.0,
    ) -> None:
        self.db = db
        self.ambiguity_threshold = ambiguity_threshold
        self.max_failures = max_failures
        self.timeout_seconds = timeout_seconds
        self.cognitive_mode = CognitiveEnergyMode.STEADY
        self._failure_counts: dict[str, int] = {}
        self._circuit_trips = 0
        self._subscribers: set[asyncio.Queue[SupervisorEvent | None]] = set()

    def set_cognitive_mode(self, mode: str | CognitiveEnergyMode) -> None:
        """Update active cognitive energy mode."""
        if isinstance(mode, str):
            self.cognitive_mode = CognitiveEnergyMode(mode)
        else:
            self.cognitive_mode = mode
        logger.info(
            "Oficina supervisor cognitive mode set to: %s", self.cognitive_mode.value
        )

    def get_cognitive_mode(self) -> str:
        """Return current cognitive mode slug."""
        return self.cognitive_mode.value

    # --- Server-Sent Events (SSE) Streaming (WORK-002) ---

    async def publish_event(self, event: SupervisorEvent) -> None:
        """Broadcast state transition event to all connected SSE subscriber queues, dropping oldest on overflow."""
        for q in list(self._subscribers):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
                try:
                    q.put_nowait(event)
                except asyncio.QueueFull:
                    pass

    async def stream_events(self, maxsize: int = 1000) -> AsyncIterator[str]:
        """Async generator yielding Server-Sent Events (SSE) formatted state transition frames."""
        q: asyncio.Queue[SupervisorEvent | None] = asyncio.Queue(maxsize=maxsize)
        self._subscribers.add(q)
        try:
            connect_payload = json.dumps(
                {"status": "connected", "timestamp": datetime.now(UTC).isoformat()}
            )
            yield f"event: connected\ndata: {connect_payload}\n\n"
            while True:
                event = await q.get()
                if event is None:
                    break
                yield f"event: {event.event_type}\ndata: {event.model_dump_json()}\n\n"
        finally:
            self._subscribers.discard(q)

    # --- Team Router (WORK-001) ---

    async def route_task(
        self,
        task_id: str,
        target_team: OfficeTeam | str,
        reason: str | None = None,
    ) -> SupervisorTask | None:
        """Route task to specialized functional team role (Planner, Coder, or Verifier)."""
        team_enum = (
            target_team
            if isinstance(target_team, OfficeTeam)
            else OfficeTeam(target_team)
        )
        task = await self.db.get_supervisor_task(task_id)
        if task is None:
            return None

        task.assigned_team = team_enum
        task.last_activity_at = datetime.now(UTC)
        task.updated_at = datetime.now(UTC)
        updated = await self.db.update_supervisor_task(task)

        event_data: dict[str, Any] = {
            "action": "routed",
            "assigned_team": team_enum.value,
        }
        if reason:
            event_data["reason"] = reason

        await self.publish_event(
            SupervisorEvent(
                event_type="state_transition",
                task_id=task.task_id,
                previous_state=task.status,
                new_state=task.status,
                team_role=task.assigned_team,
                timestamp=datetime.now(UTC),
                data=event_data,
            )
        )
        logger.info("Task '%s' routed to team '%s'", task_id, team_enum.value)
        return updated

    async def get_team_tasks(self, team: OfficeTeam | str) -> list[SupervisorTask]:
        """List tasks assigned to a specific Oficina team role."""
        team_str = team.value if isinstance(team, OfficeTeam) else str(team)
        return await self.db.list_supervisor_tasks(team=team_str)

    # --- Persistent Task Queue backed by SQLite WAL (WORK-014) ---

    async def enqueue_task(self, task: SupervisorTask) -> SupervisorTask:
        """Enqueue task into the SQLite WAL-backed supervisor task queue."""
        created = await self.db.create_supervisor_task(task)
        await self.publish_event(
            SupervisorEvent(
                event_type="task_queued",
                task_id=created.task_id,
                previous_state=None,
                new_state=created.status,
                team_role=created.assigned_team,
                timestamp=datetime.now(UTC),
                data={"title": created.title},
            )
        )
        logger.info("Task '%s' queued in SQLite WAL store", created.task_id)
        return created

    async def get_task(self, task_id: str) -> SupervisorTask | None:
        """Retrieve task by ID from the persistent store."""
        return await self.db.get_supervisor_task(task_id)

    async def list_tasks(
        self,
        status: str | None = None,
        team: OfficeTeam | str | None = None,
    ) -> list[SupervisorTask]:
        """List tasks from the persistent queue matching optional status and team criteria."""
        team_str = team.value if isinstance(team, OfficeTeam) else team
        return await self.db.list_supervisor_tasks(status=status, team=team_str)

    async def is_wal_backed(self) -> bool:
        """Verify whether persistent backing database is operating in SQLite WAL mode."""
        return await self.db.is_sqlite_wal_mode()

    # --- Zero Self-Certification & State Transitions (WORK-003, WORK-004) ---

    async def transition_task(
        self,
        task_id: str,
        target_status: str,
        verification_report: VerificationReport | None = None,
        actor: str = "agent",
    ) -> tuple[bool, str, SupervisorTask | None]:
        """Transition task status, strictly enforcing zero self-certification for task completion."""
        task = await self.db.get_supervisor_task(task_id)
        if task is None:
            return False, f"Task '{task_id}' not found", None

        # Verify DAG dependencies when transitioning to in_progress, verifying, or done
        if target_status in {"in_progress", "verifying", "done"}:
            for dep_id in task.dependencies:
                dep_task = await self.db.get_supervisor_task(dep_id)
                if dep_task is None:
                    return False, f"Dependency task '{dep_id}' does not exist", task
                if dep_task.status != "done":
                    return (
                        False,
                        f"Cannot transition to '{target_status}': dependency '{dep_id}' is in status '{dep_task.status}' (must be 'done')",
                        task,
                    )

        # Zero Self-Certification Invariant: 'done' requires deterministic test verification exit code 0
        if target_status == "done":
            if verification_report is None or verification_report.exit_code != 0:
                logger.warning(
                    "Zero self-certification triggered: task '%s' rejected completion without exit code 0",
                    task_id,
                )
                return (
                    False,
                    "Zero self-certification: task completion requires automated test exit code 0",
                    task,
                )
            if not verification_report.passed:
                return (
                    False,
                    "Zero self-certification: verification report marked as not passed",
                    task,
                )
            task.verification_report = verification_report

        prev_status = task.status
        task.status = target_status
        task.updated_at = datetime.now(UTC)
        task.last_activity_at = datetime.now(UTC)

        # Auto-route functional team based on lifecycle stage
        if target_status in {"queued", "planning"}:
            task.assigned_team = OfficeTeam.PLANNER
        elif target_status == "in_progress":
            task.assigned_team = OfficeTeam.CODER
        elif target_status == "verifying":
            task.assigned_team = OfficeTeam.VERIFIER

        updated = await self.db.update_supervisor_task(task)

        event_type = "task_verified" if target_status == "done" else "state_transition"
        await self.publish_event(
            SupervisorEvent(
                event_type=event_type,
                task_id=task.task_id,
                previous_state=prev_status,
                new_state=target_status,
                team_role=task.assigned_team,
                timestamp=datetime.now(UTC),
                verification_report=verification_report,
                data={"actor": actor},
            )
        )
        return True, f"Task successfully transitioned to '{target_status}'", updated

    async def transition_card(
        self,
        card_id: str,
        target_status: str,
        actor: str = "supervisor",
        verification_report: VerificationReport | None = None,
    ) -> tuple[bool, str, KanbanCard | None]:
        """Transition a Kanban card while strictly validating DAG dependency resolution and zero self-certification."""
        if target_status not in VALID_KANBAN_STATUSES:
            return False, f"Invalid status '{target_status}'", None

        card = await self.db.get_card(card_id)
        if card is None:
            return False, f"Card '{card_id}' not found", None

        # Verify DAG dependencies when moving to in_progress or done
        if target_status in {"in_progress", "done"}:
            for dep_id in card.dependencies:
                dep_card = await self.db.get_card(dep_id)
                if dep_card is None:
                    return False, f"Dependency card '{dep_id}' does not exist", card
                if dep_card.status != "done":
                    return (
                        False,
                        f"Cannot transition to '{target_status}': dependency '{dep_id}' is in status '{dep_card.status}' (must be 'done')",
                        card,
                    )

        # Zero Self-Certification: task completion unconditionally requires exit code 0 and passed=True
        if target_status == "done":
            if (
                verification_report is None
                or getattr(verification_report, "exit_code", -1) != 0
                or not getattr(verification_report, "passed", False)
            ):
                return (
                    False,
                    "Zero self-certification: task completion requires automated test exit code 0 and passed=True",
                    card,
                )

        updated = await self.db.update_card_status(card_id, target_status)
        logger.info(
            "Card '%s' transitioned to '%s' by %s", card_id, target_status, actor
        )
        return True, f"Card successfully transitioned to '{target_status}'", updated

    # --- Question Bubbling Tray & Cumulative Appeal History (WORK-005, WORK-006) ---

    async def bubble_question(
        self,
        root_question: str | None = None,
        card_id: str | None = None,
        agent: str = "worker",
        thought: str = "",
        options: list[BubbledOption] | list[dict[str, Any]] | None = None,
        *,
        root_problem: str | None = None,
        source_agent: str | None = None,
    ) -> BubbledQuery:
        """Bubble up question preserving lowest-level root question verbatim into human review tray."""
        effective_question = root_problem or root_question or "Unspecified issue"
        effective_agent = source_agent or agent
        converted_options: list[BubbledOption] | None = None
        if options is not None:
            converted_options = [
                opt if isinstance(opt, BubbledOption) else BubbledOption(**opt)
                for opt in options
            ]
        _, query = await self.evaluate_and_bubble(
            card_id=card_id,
            root_problem=effective_question,
            uncertainty=1.0,
            appeal_agent=effective_agent,
            appeal_thought=thought or "Escalated for human operator decision",
            options=converted_options,
        )
        assert query is not None
        await self.publish_event(
            SupervisorEvent(
                event_type="question_bubbled",
                task_id=card_id or query.query_id,
                previous_state="in_progress" if card_id else None,
                new_state="blocked",
                team_role=OfficeTeam.PLANNER,
                timestamp=datetime.now(UTC),
                data={"query_id": query.query_id, "root_problem": effective_question},
            )
        )
        return query

    async def append_appeal_thought(
        self,
        query_id: str,
        thought: str,
        agent: str = "middle_manager",
    ) -> BubbledQuery | None:
        """Append middle-manager thought to cumulative appeal history while preserving root question verbatim."""
        query = await self.db.get_bubbled_query(query_id)
        if query is None:
            return None
        entry = {
            "agent": agent,
            "thought": thought,
            "timestamp": datetime.now(UTC).isoformat(),
        }
        return await self.db.append_appeal_thought(query_id, entry)

    async def get_bubbled_tray(self, status: str = "pending") -> list[BubbledQuery]:
        """Return questions in the bubbling tray, preserving lowest-level root questions verbatim."""
        return await self.db.list_bubbled_queries(status=status)

    async def evaluate_and_bubble(
        self,
        card_id: str | None,
        root_problem: str,
        uncertainty: float,
        appeal_agent: str,
        appeal_thought: str,
        options: list[BubbledOption] | None = None,
    ) -> tuple[str, BubbledQuery | None]:
        """Evaluate operational uncertainty; bubble up if uncertainty > 25% without lossy rephrasing."""
        if uncertainty <= self.ambiguity_threshold:
            logger.info(
                "Uncertainty %.2f <= threshold %.2f; resolving autonomously",
                uncertainty,
                self.ambiguity_threshold,
            )
            return "resolved_autonomously", None

        # Ensure 2-3 options with one recommended default if not provided
        resolved_options = options
        if not resolved_options:
            resolved_options = [
                BubbledOption(
                    label="Proceed with safe default configuration", recommended=True
                ),
                BubbledOption(
                    label="Hold execution for operator manual review", recommended=False
                ),
            ]

        query = BubbledQuery(
            root_problem=root_problem,
            appeal_thoughts=[
                {
                    "agent": appeal_agent,
                    "thought": appeal_thought,
                    "timestamp": datetime.now(UTC).isoformat(),
                }
            ],
            options=resolved_options,
        )
        created_query = await self.db.create_bubbled_query(query)

        if card_id:
            await self.db.update_card_status(card_id, "blocked")
            logger.warning(
                "Card '%s' blocked due to bubbled query '%s' (uncertainty: %.2f)",
                card_id,
                created_query.query_id,
                uncertainty,
            )

        return "bubbled_to_manager", created_query

    # --- Task Timeout Circuit-Breaker (WORK-015) ---

    async def record_task_activity(self, task_id: str) -> None:
        """Record activity on a task to reset the inactivity timeout counter."""
        task = await self.db.get_supervisor_task(task_id)
        if task:
            task.last_activity_at = datetime.now(UTC)
            await self.db.update_supervisor_task(task)

    async def check_task_timeouts(
        self,
        now: datetime | None = None,
    ) -> list[SupervisorTask]:
        """Cancel tasks exceeding the inactivity timeout limit (default 10m) and trip circuit breaker."""
        current_time = now or datetime.now(UTC)
        tasks = await self.db.list_supervisor_tasks()
        timed_out: list[SupervisorTask] = []

        for task in tasks:
            if task.status in {"in_progress", "verifying"}:
                inactivity_seconds = (
                    current_time - task.last_activity_at
                ).total_seconds()
                if inactivity_seconds >= self.timeout_seconds:
                    logger.warning(
                        "Task '%s' exceeded inactivity timeout (%.1fs >= %.1fs). Cancelling.",
                        task.task_id,
                        inactivity_seconds,
                        self.timeout_seconds,
                    )
                    task.status = "cancelled"
                    task.metadata["cancellation_reason"] = (
                        f"Inactivity timeout exceeded ({int(inactivity_seconds)}s >= {int(self.timeout_seconds)}s)"
                    )
                    task.updated_at = current_time
                    updated = await self.db.update_supervisor_task(task)
                    if updated:
                        timed_out.append(updated)

                    self._circuit_trips += 1
                    minutes = int(self.timeout_seconds // 60)
                    query = BubbledQuery(
                        root_problem=f"Task timeout circuit-breaker tripped on '{task.task_id}': inactive for over {minutes}m",
                        appeal_thoughts=[
                            {
                                "agent": "circuit_breaker",
                                "thought": f"Task '{task.title}' cancelled after {int(inactivity_seconds)}s inactivity. Execution halted.",
                                "timestamp": current_time.isoformat(),
                            }
                        ],
                        options=[
                            BubbledOption(
                                label="Requeue task with fresh timeout",
                                recommended=False,
                            ),
                            BubbledOption(
                                label="Keep cancelled and inspect logs",
                                recommended=True,
                            ),
                        ],
                    )
                    await self.db.create_bubbled_query(query)

                    await self.publish_event(
                        SupervisorEvent(
                            event_type="circuit_tripped",
                            task_id=task.task_id,
                            previous_state="in_progress",
                            new_state="cancelled",
                            team_role=task.assigned_team,
                            timestamp=current_time,
                            data={
                                "reason": "inactivity_timeout",
                                "inactivity_seconds": inactivity_seconds,
                            },
                        )
                    )

        return timed_out

    # --- Failure Recording & Status Snapshot ---

    async def record_failure(
        self,
        card_id: str,
        error_message: str,
        agent_id: str | None = None,
    ) -> tuple[bool, str, BubbledQuery | None]:
        """Record execution failure; trigger circuit breaking if consecutive failures hit threshold."""
        current = self._failure_counts.get(card_id, 0) + 1
        self._failure_counts[card_id] = current

        if current >= self.max_failures:
            self._circuit_trips += 1
            await self.db.update_card_status(card_id, "blocked")

            query = BubbledQuery(
                root_problem=f"Circuit breaker tripped on card '{card_id}': {error_message}",
                appeal_thoughts=[
                    {
                        "agent": agent_id or "circuit_breaker",
                        "thought": f"Failed {current} consecutive times (limit {self.max_failures}). Execution halted to protect system invariants.",
                        "timestamp": datetime.now(UTC).isoformat(),
                    }
                ],
                options=[
                    BubbledOption(
                        label="Reset failure counter and retry task", recommended=False
                    ),
                    BubbledOption(
                        label="Keep blocked and inspect logs", recommended=True
                    ),
                ],
            )
            created_query = await self.db.create_bubbled_query(query)
            logger.error(
                "Circuit breaker tripped on card '%s' after %d failures. Query '%s' created.",
                card_id,
                current,
                created_query.query_id,
            )
            await self.publish_event(
                SupervisorEvent(
                    event_type="circuit_tripped",
                    task_id=card_id,
                    previous_state="in_progress",
                    new_state="blocked",
                    team_role=OfficeTeam.VERIFIER,
                    timestamp=datetime.now(UTC),
                    data={"error_message": error_message, "failure_count": current},
                )
            )
            return (
                True,
                f"Circuit breaker tripped after {current} failures",
                created_query,
            )

        return False, f"Failure recorded ({current}/{self.max_failures})", None

    def reset_failures(self, card_id: str) -> None:
        """Reset failure counter for a specific card."""
        self._failure_counts.pop(card_id, None)

    async def get_status(self) -> SupervisorStatusResponse:
        """Return operational status snapshot."""
        cards = await self.db.list_cards()
        queries = await self.db.list_bubbled_queries(status="pending")

        active_count = sum(
            1 for c in cards if c.status in {"in_progress", "needs_review"}
        )
        blocked_count = sum(1 for c in cards if c.status == "blocked")

        return SupervisorStatusResponse(
            cognitive_mode=self.cognitive_mode.value,
            active_cards_count=active_count,
            blocked_cards_count=blocked_count,
            open_bubbled_queries_count=len(queries),
            circuit_breaker_trips=self._circuit_trips,
        )
