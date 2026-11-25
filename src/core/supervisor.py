"""Oficina Supervisor: Autonomous Kanban DAG management, circuit breaking, and lossless bubbling."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from .database import Database
from .models import (
    VALID_KANBAN_STATUSES,
    BubbledOption,
    BubbledQuery,
    CognitiveEnergyMode,
    KanbanCard,
    SupervisorStatusResponse,
)

logger = logging.getLogger(__name__)


class OficinaSupervisor:
    """Middle-manager supervisor engine for WhiskerWork task orchestration."""

    def __init__(
        self,
        db: Database,
        ambiguity_threshold: float = 0.25,
        max_failures: int = 2,
    ) -> None:
        self.db = db
        self.ambiguity_threshold = ambiguity_threshold
        self.max_failures = max_failures
        self.cognitive_mode = CognitiveEnergyMode.STEADY
        self._failure_counts: dict[str, int] = {}
        self._circuit_trips = 0

    def set_cognitive_mode(self, mode: str | CognitiveEnergyMode) -> None:
        """Update active cognitive energy mode."""
        if isinstance(mode, str):
            self.cognitive_mode = CognitiveEnergyMode(mode)
        else:
            self.cognitive_mode = mode
        logger.info("Oficina supervisor cognitive mode set to: %s", self.cognitive_mode.value)

    def get_cognitive_mode(self) -> str:
        """Return current cognitive mode slug."""
        return self.cognitive_mode.value

    async def transition_card(
        self,
        card_id: str,
        target_status: str,
        actor: str = "supervisor",
    ) -> tuple[bool, str, KanbanCard | None]:
        """Transition a Kanban card while strictly validating DAG dependency resolution."""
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

        updated = await self.db.update_card_status(card_id, target_status)
        logger.info("Card '%s' transitioned to '%s' by %s", card_id, target_status, actor)
        return True, f"Card successfully transitioned to '{target_status}'", updated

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
                BubbledOption(label="Proceed with safe default configuration", recommended=True),
                BubbledOption(label="Hold execution for operator manual review", recommended=False),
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
                    BubbledOption(label="Reset failure counter and retry task", recommended=False),
                    BubbledOption(label="Keep blocked and inspect logs", recommended=True),
                ],
            )
            created_query = await self.db.create_bubbled_query(query)
            logger.error(
                "Circuit breaker tripped on card '%s' after %d failures. Query '%s' created.",
                card_id,
                current,
                created_query.query_id,
            )
            return True, f"Circuit breaker tripped after {current} failures", created_query

        return False, f"Failure recorded ({current}/{self.max_failures})", None

    def reset_failures(self, card_id: str) -> None:
        """Reset failure counter for a specific card."""
        self._failure_counts.pop(card_id, None)

    async def get_status(self) -> SupervisorStatusResponse:
        """Return operational status snapshot."""
        cards = await self.db.list_cards()
        queries = await self.db.list_bubbled_queries(status="pending")

        active_count = sum(1 for c in cards if c.status in {"in_progress", "needs_review"})
        blocked_count = sum(1 for c in cards if c.status == "blocked")

        return SupervisorStatusResponse(
            cognitive_mode=self.cognitive_mode.value,
            active_cards_count=active_count,
            blocked_cards_count=blocked_count,
            open_bubbled_queries_count=len(queries),
            circuit_breaker_trips=self._circuit_trips,
        )
