"""Data models for Whisker headless core backend."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from enum import Enum
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

VALID_KANBAN_STATUSES: frozenset[str] = frozenset(
    {"backlog", "in_progress", "needs_review", "blocked", "done"}
)
VALID_BUBBLED_STATUSES: frozenset[str] = frozenset({"pending", "resolved", "dismissed"})
VALID_PROPOSAL_STATUSES: frozenset[str] = frozenset(
    {"quarantined", "approved", "rejected"}
)
VALID_CLIENT_REVIEW_ACTIONS: frozenset[str] = frozenset(
    {"extend", "anonymize", "purge", "hold"}
)


class ChatSession(BaseModel):
    """Chat session metadata and configuration."""

    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str = "New Chat"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    model: str = "default"
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatMessage(BaseModel):
    """Single chat turn in a conversational thread."""

    message_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    role: str
    content: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    tokens: int = 0
    redacted: bool = False


class KanbanCard(BaseModel):
    """Kanban work card tracking operational status and dependency graphs."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    card_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str = ""
    status: str = "backlog"
    priority: str = "medium"
    assigned_tier: str = "tier_1"
    category: str | None = None
    is_pinned: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    dependencies: list[str] = Field(default_factory=list)

    def __init__(self, **data: Any) -> None:
        if "id" in data and "card_id" not in data:
            data["card_id"] = data["id"]
        if "column" in data and "status" not in data:
            col = data["column"]
            data["status"] = getattr(col, "value", str(col))
        super().__init__(**data)

    @property
    def id(self) -> str:
        return self.card_id

    @id.setter
    def id(self, value: str) -> None:
        self.card_id = value

    @property
    def column(self) -> str:
        return self.status

    @column.setter
    def column(self, value: Any) -> None:
        self.status = getattr(value, "value", str(value))

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        if v not in VALID_KANBAN_STATUSES:
            raise ValueError(
                f"Invalid status '{v}'. Allowed: {sorted(VALID_KANBAN_STATUSES)}"
            )
        return v


class TaskNode(BaseModel):
    """Sub-task node belonging to a Kanban card."""

    node_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    card_id: str
    name: str
    status: str = "pending"
    agent_assigned: str | None = None


class BubbledOption(BaseModel):
    """One discrete choice offered on an escalation card."""

    label: str
    recommended: bool = False


def _check_bubbled_options(options: list[BubbledOption]) -> list[BubbledOption]:
    """Options are optional, but when given there must be 2 to 3 with one recommended default."""
    if not options:
        return options
    if not 2 <= len(options) <= 3:
        raise ValueError("A bubbled query needs 2 or 3 options")
    if sum(opt.recommended for opt in options) != 1:
        raise ValueError("Exactly one bubbled option must be recommended")
    return options


class BubbledQuery(BaseModel):
    """Operational ambiguity or blocker bubbled up the agent escalation hierarchy."""

    query_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    root_problem: str
    status: str = "pending"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    resolved_at: datetime | None = None
    appeal_thoughts: list[dict[str, Any]] = Field(default_factory=list)
    resolution: str | None = None
    options: list[BubbledOption] = Field(default_factory=list)

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        if v not in VALID_BUBBLED_STATUSES:
            raise ValueError(
                f"Invalid status '{v}'. Allowed: {sorted(VALID_BUBBLED_STATUSES)}"
            )
        return v

    @field_validator("options")
    @classmethod
    def validate_options(cls, v: list[BubbledOption]) -> list[BubbledOption]:
        return _check_bubbled_options(v)


class MemoryProposal(BaseModel):
    """Quarantined agent memory proposal awaiting human review."""

    proposal_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source_chunk: str
    proposed_fact: str
    status: str = "quarantined"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    reviewed_at: datetime | None = None

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        if v not in VALID_PROPOSAL_STATUSES:
            raise ValueError(
                f"Invalid status '{v}'. Allowed: {sorted(VALID_PROPOSAL_STATUSES)}"
            )
        return v


class ChatSessionCreate(BaseModel):
    """Payload to create a new chat session."""

    title: str = "New Chat"
    model: str = "default"
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatMessageCreate(BaseModel):
    """Payload to append a message to a session."""

    role: str = "user"
    content: str
    tokens: int | None = None
    redacted: bool = False


class ChatStreamCreate(BaseModel):
    """Payload to stream a user turn and the model reply in a session."""

    session_id: str
    content: str


class KanbanCardCreate(BaseModel):
    """Payload to create a new Kanban card."""

    title: str
    description: str = ""
    status: str = "backlog"
    priority: str = "medium"
    assigned_tier: str = "tier_1"
    category: str | None = None
    is_pinned: bool = False
    dependencies: list[str] = Field(default_factory=list)

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        if v not in VALID_KANBAN_STATUSES:
            raise ValueError(
                f"Invalid status '{v}'. Allowed: {sorted(VALID_KANBAN_STATUSES)}"
            )
        return v


class KanbanCardUpdate(BaseModel):
    """Payload to update an existing Kanban card."""

    title: str | None = None
    description: str | None = None
    status: str | None = None
    priority: str | None = None
    assigned_tier: str | None = None
    category: str | None = None
    is_pinned: bool | None = None
    dependencies: list[str] | None = None

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str | None) -> str | None:
        if v is not None and v not in VALID_KANBAN_STATUSES:
            raise ValueError(
                f"Invalid status '{v}'. Allowed: {sorted(VALID_KANBAN_STATUSES)}"
            )
        return v


class BubbledQueryCreate(BaseModel):
    """Payload to escalate a problem up the escalation hierarchy."""

    root_problem: str
    appeal_thoughts: list[dict[str, Any]] = Field(default_factory=list)
    options: list[BubbledOption] = Field(default_factory=list)

    @field_validator("options")
    @classmethod
    def validate_options(cls, v: list[BubbledOption]) -> list[BubbledOption]:
        return _check_bubbled_options(v)


class AppealThoughtCreate(BaseModel):
    """Payload to append a manager reasoning thought to an escalated query."""

    model_config = ConfigDict(extra="allow")

    thought: str
    agent: str | None = None
    timestamp: str | None = None


class BubbledQueryResolve(BaseModel):
    """Payload to resolve or dismiss a bubbled query."""

    resolution: str
    status: str = "resolved"

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        if v not in {"resolved", "dismissed"}:
            raise ValueError(
                f"Invalid resolution status '{v}'. Allowed: 'resolved', 'dismissed'"
            )
        return v


class ProposalFileItem(BaseModel):
    """Quarantined Markdown proposal file under 00.05 AI/12 memory-proposals/."""

    filename: str
    stem: str
    content: str
    summary: str
    source_citations: list[str] = Field(default_factory=list)
    confidence: float | None = None


class ProposalFileReviewRequest(BaseModel):
    """Payload to approve or reject a quarantined Markdown proposal file."""

    action: Literal["approve", "reject"]
    operator: str = "Lyra"
    reason: str = ""


class MemoryProposalCreate(BaseModel):
    """Payload to submit a proposed fact into quarantine."""

    source_chunk: str
    proposed_fact: str


class MemoryProposalReview(BaseModel):
    """Payload to approve or reject a quarantined memory proposal."""

    decision: str | None = None
    status: str | None = None
    action: str | None = None

    @property
    def target_status(self) -> str:
        raw = self.decision or self.status or self.action or ""
        normalized = raw.lower().strip()
        if normalized in {"approve", "approved"}:
            return "approved"
        if normalized in {"reject", "rejected"}:
            return "rejected"
        raise ValueError(
            f"Invalid review decision '{raw}'. Allowed: 'approve' or 'reject'"
        )


class ClientReviewCard(BaseModel):
    """6-month human-gated client review card for Restic repos (zero PII)."""

    review_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str = ""
    repo_name: str
    first_snapshot_at: datetime
    last_snapshot_at: datetime
    snapshot_count: int
    contract_notes: str = ""
    status: str = "open"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    resolved_at: datetime | None = None
    last_action: str | None = None

    @model_validator(mode="after")
    def set_default_title(self) -> Self:
        if not self.title and self.repo_name:
            self.title = f"Review client repo {self.repo_name} (6-month mark)"
        return self


class ClientReviewCreate(BaseModel):
    """Client payload to open a 6-month review card. Server sets id and status."""

    model_config = ConfigDict(extra="forbid")

    title: str = ""
    repo_name: str
    first_snapshot_at: datetime
    last_snapshot_at: datetime
    snapshot_count: int
    contract_notes: str = ""


class ClientReviewActionRequest(BaseModel):
    """Operator action payload on a 6-month client review card."""

    action: str
    operator: str = "Lyra"
    confirmed: bool = False
    notes: str = ""

    @field_validator("action")
    @classmethod
    def validate_action(cls, v: str) -> str:
        if v not in VALID_CLIENT_REVIEW_ACTIONS:
            raise ValueError(
                f"Invalid action '{v}'. Allowed: {sorted(VALID_CLIENT_REVIEW_ACTIONS)}"
            )
        return v


class CognitiveEnergyMode(str, Enum):
    """Cognitive energy modes adapting UI and supervisor behavior."""

    LOW_ENERGY = "low_energy"
    STEADY = "steady"
    HIGH_DOPAMINE = "high_dopamine"


class CognitiveModeUpdate(BaseModel):
    """Payload to update the supervisor's active cognitive energy mode."""

    mode: CognitiveEnergyMode


class SupervisorTransitionRequest(BaseModel):
    """Payload to transition a Kanban card according to DAG dependency rules."""

    card_id: str
    target_status: str
    actor: str = "supervisor"

    @field_validator("target_status")
    @classmethod
    def validate_target_status(cls, v: str) -> str:
        if v not in VALID_KANBAN_STATUSES:
            raise ValueError(
                f"Invalid status '{v}'. Allowed: {sorted(VALID_KANBAN_STATUSES)}"
            )
        return v


class SupervisorEvaluateRequest(BaseModel):
    """Payload to evaluate an ambiguity and bubble if uncertainty exceeds 25%."""

    card_id: str | None = None
    root_problem: str
    uncertainty: float = Field(ge=0.0, le=1.0)
    appeal_agent: str
    appeal_thought: str
    options: list[BubbledOption] = Field(default_factory=list)

    @field_validator("options")
    @classmethod
    def validate_options(cls, v: list[BubbledOption]) -> list[BubbledOption]:
        return _check_bubbled_options(v)


class SupervisorFailureRequest(BaseModel):
    """Payload to record an execution failure and trigger circuit breaking if threshold reached."""

    card_id: str
    error_message: str
    agent_id: str | None = None


class SupervisorStatusResponse(BaseModel):
    """Status snapshot of the Oficina supervisor."""

    cognitive_mode: str
    active_cards_count: int
    blocked_cards_count: int
    open_bubbled_queries_count: int
    circuit_breaker_trips: int


class HealthCheckResponse(BaseModel):
    """Healthcheck response telemetry returning database and qdrant status."""

    status: str = "ok"
    database: str = "ok"
    qdrant: str = "ok"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class SystemStatusTelemetry(BaseModel):
    """System status and health telemetry snapshot."""

    status: str = "ok"
    version: str = "0.1.0"
    uptime_seconds: float = 0.0
    database: str = "ok"
    qdrant: str = "ok"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    details: dict[str, Any] = Field(default_factory=dict)


# --- Oficina Multi-Agent Supervision Models ---

VALID_SUPERVISOR_TASK_STATUSES: frozenset[str] = frozenset(
    {
        "queued",
        "planning",
        "in_progress",
        "verifying",
        "done",
        "blocked",
        "failed",
        "cancelled",
    }
)


class OfficeTeam(str, Enum):
    """Oficina-inspired functional roles for agent delegation."""

    PLANNER = "planner"
    CODER = "coder"
    VERIFIER = "verifier"


class VerificationReport(BaseModel):
    """Deterministic automated verification proof for zero self-certification."""

    exit_code: int = 0
    passed: bool = True
    output: str = ""
    test_suite: str = "pytest"
    verified_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    verifier: str = "verifier"
    gitleaks_passed: bool = True
    lint_passed: bool = True

    @model_validator(mode="after")
    def validate_passed_state(self) -> Self:
        if self.exit_code != 0:
            self.passed = False
        return self


class SupervisorTask(BaseModel):
    """Asynchronous task node orchestrated by the Oficina supervisor across team roles."""

    task_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str = ""
    status: str = "queued"
    assigned_team: OfficeTeam = OfficeTeam.PLANNER
    dependencies: list[str] = Field(default_factory=list)
    verification_report: VerificationReport | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    last_activity_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("status")
    @classmethod
    def validate_task_status(cls, v: str) -> str:
        if v not in VALID_SUPERVISOR_TASK_STATUSES:
            raise ValueError(
                f"Invalid status '{v}'. Allowed: {sorted(VALID_SUPERVISOR_TASK_STATUSES)}"
            )
        return v


class SupervisorEvent(BaseModel):
    """Server-Sent Event (SSE) payload for live task transitions and telemetry."""

    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    event_type: str = "state_transition"
    task_id: str = ""
    previous_state: str | None = None
    new_state: str = ""
    team_role: OfficeTeam = OfficeTeam.PLANNER
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    verification_report: VerificationReport | None = None
    data: dict[str, Any] = Field(default_factory=dict)
    message: str = ""


class SupervisorTaskCreate(BaseModel):
    """Payload to enqueue a new task into the supervisor task queue."""

    title: str
    description: str = ""
    assigned_team: OfficeTeam = OfficeTeam.PLANNER
    dependencies: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class SupervisorTaskTransitionRequest(BaseModel):
    """Payload to transition a supervisor task state."""

    target_status: str
    verification_report: VerificationReport | None = None
    actor: str = "agent"


class SupervisorTaskRouteRequest(BaseModel):
    """Payload to route a task to a different team role."""

    target_team: OfficeTeam
