"""FastAPI application instance and routing for Whisker headless core backend."""

from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal

import httpx
import yaml
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError

from ..backup import governor, throttle
from ..clinical import ClinicalDatabase, ClinicalService
from ..clinical.models import AntiGuiltViolationError
from ..clinical.routes import router as clinical_router
from ..db.engine import async_transaction
from ..music import PlayerCtl, PlayTracker, get_effects_switcher
from ..privacy import BoundaryGuard, BoundaryViolation, System, safe_read_file
from ..sync.routes import router as sync_router
from .auth import require_api_key
from .chat_failover import ChatProvider, stream_with_failover
from .client_review_scan import restic_snapshot_times, run_scan
from .database import Database
from .models import (
    AppealThoughtCreate,
    BubbledQuery,
    BubbledQueryCreate,
    BubbledQueryResolve,
    ChatMessage,
    ChatMessageCreate,
    ChatSession,
    ChatSessionCreate,
    ChatStreamCreate,
    ClientReviewActionRequest,
    ClientReviewCard,
    ClientReviewCreate,
    CognitiveModeUpdate,
    HealthCheckResponse,
    KanbanCard,
    KanbanCardCreate,
    KanbanCardUpdate,
    MemoryProposal,
    MemoryProposalCreate,
    MemoryProposalReview,
    OfficeTeam,
    ProposalFileItem,
    ProposalFileReviewRequest,
    SupervisorEvaluateRequest,
    SupervisorFailureRequest,
    SupervisorStatusResponse,
    SupervisorTask,
    SupervisorTaskCreate,
    SupervisorTaskRouteRequest,
    SupervisorTaskTransitionRequest,
    SupervisorTransitionRequest,
)
from .purge import PurgeError, PurgeShredder, purge_shredder_from_env
from .supervisor import OficinaSupervisor


def get_db(request: Request) -> Database:
    """Extract database instance from application state."""
    return request.app.state.db  # type: ignore[no-any-return]


DbDep = Annotated[Database, Depends(get_db)]


def get_supervisor(request: Request) -> OficinaSupervisor:
    """Extract Oficina supervisor instance from application state."""
    return request.app.state.supervisor  # type: ignore[no-any-return]


SupervisorDep = Annotated[OficinaSupervisor, Depends(get_supervisor)]


def require_boundary(
    request: Request,
    x_whisker_system: Annotated[str | None, Header()] = None,
) -> None:
    """Refuse cross-system access (P01/K11/R41) unless the session override is active.

    The caller names the system it acts for in ``X-Whisker-System``. A missing header
    means the instance's own system, so same-system access never needs an override.
    """
    owner: System = request.app.state.system
    try:
        accessor = System(x_whisker_system) if x_whisker_system else owner
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown system '{x_whisker_system}'",
        ) from exc
    try:
        request.app.state.boundary_guard.check(
            accessor, owner, context=str(request.url), operation="http_request"
        )
    except BoundaryViolation as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc


AuthDeps = [Depends(require_api_key), Depends(require_boundary)]

chat_router = APIRouter(prefix="/api/v1/chat", tags=["chat"], dependencies=AuthDeps)
work_router = APIRouter(prefix="/api/v1/work", tags=["work"], dependencies=AuthDeps)
backup_router = APIRouter(
    prefix="/api/v1/backup", tags=["backup"], dependencies=AuthDeps
)
proposals_router = APIRouter(
    prefix="/api/v1/proposals", tags=["proposals"], dependencies=AuthDeps
)
music_router = APIRouter(prefix="/api/v1/music", tags=["music"], dependencies=AuthDeps)
# Boundary status and override are API-key gated only. Requiring the boundary check here
# would block the override from ever being turned on from a cross-system caller.
system_router = APIRouter(
    prefix="/api/v1/system", tags=["system"], dependencies=[Depends(require_api_key)]
)


@system_router.get("/boundary")
def get_boundary_status(request: Request) -> dict[str, Any]:
    """Report this instance's system and whether the session cross-system override is on."""
    return {
        "system": request.app.state.system.value,
        "override_active": request.app.state.boundary_guard.override_active,
    }


@system_router.post("/override")
def activate_boundary_override(request: Request) -> dict[str, Any]:
    """Allow cross-system access until the session closes."""
    request.app.state.boundary_guard.override_until_session_close()
    return {"status": "active", "override_active": True}


@system_router.delete("/override")
def close_boundary_override(request: Request) -> dict[str, Any]:
    """End the session and revoke cross-system access."""
    request.app.state.boundary_guard.close_session()
    return {"status": "closed", "override_active": False}


class FileReadRequest(BaseModel):
    """Payload to read a file with multi-entity boundary check."""

    file_path: str


@system_router.post("/file-read")
def read_system_file(
    payload: FileReadRequest,
    request: Request,
    x_whisker_system: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """Read a file enforcing strict multi-entity partitioning under RA 10173."""
    owner: System = request.app.state.system
    try:
        accessor = System(x_whisker_system) if x_whisker_system else owner
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown system '{x_whisker_system}'",
        ) from exc
    guard: BoundaryGuard = request.app.state.boundary_guard
    try:
        content = safe_read_file(payload.file_path, accessor, guard)
        return {"file_path": payload.file_path, "content": content}
    except BoundaryViolation as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"File not found: {payload.file_path}",
        ) from exc


# Browser origins allowed by CORS: localhost, 127.0.0.1, 100.86.* (any port) and *.lyra-on.top over https.
CORS_ORIGIN_REGEX = r"^(https?://(localhost|127\.0\.0\.1|100\.86\.\d{1,3}\.\d{1,3})(:\d+)?|https://([a-z0-9-]+\.)*lyra-on\.top)$"


class ThrottleUpdate(BaseModel):
    """Payload to set the backup throttle mode."""

    mode: Literal["on", "off", "pause"]


# --- Chat Session Endpoints ---


@chat_router.get("/sessions", response_model=list[ChatSession])
async def list_chat_sessions(db: DbDep) -> list[ChatSession]:
    return await db.list_sessions()


@chat_router.post(
    "/sessions", response_model=ChatSession, status_code=status.HTTP_201_CREATED
)
async def create_chat_session(
    db: DbDep,
    payload: ChatSessionCreate | None = None,
) -> ChatSession:
    data = payload or ChatSessionCreate()
    session = ChatSession(title=data.title, model=data.model, metadata=data.metadata)
    return await db.create_session(session)


@chat_router.get("/sessions/{session_id}", response_model=ChatSession)
async def get_chat_session(session_id: str, db: DbDep) -> ChatSession:
    session = await db.get_session(session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{session_id}' not found",
        )
    return session


@chat_router.delete("/sessions/{session_id}")
async def delete_chat_session(session_id: str, db: DbDep) -> dict[str, Any]:
    deleted = await db.delete_session(session_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{session_id}' not found",
        )
    return {"status": "deleted", "session_id": session_id}


# --- Chat Message Endpoints ---


@chat_router.get("/sessions/{session_id}/messages", response_model=list[ChatMessage])
async def list_chat_messages(session_id: str, db: DbDep) -> list[ChatMessage]:
    session = await db.get_session(session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{session_id}' not found",
        )
    return await db.list_messages(session_id)


@chat_router.post(
    "/sessions/{session_id}/messages",
    response_model=ChatMessage,
    status_code=status.HTTP_201_CREATED,
)
async def append_chat_message(
    session_id: str,
    payload: ChatMessageCreate,
    db: DbDep,
) -> ChatMessage:
    session = await db.get_session(session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{session_id}' not found",
        )
    tokens = (
        payload.tokens if payload.tokens is not None else len(payload.content.split())
    )
    message = ChatMessage(
        session_id=session_id,
        role=payload.role,
        content=payload.content,
        tokens=tokens,
        redacted=payload.redacted,
    )
    return await db.append_message(message)


@chat_router.post("/stream")
async def stream_chat_turn(
    payload: ChatStreamCreate, request: Request, db: DbDep
) -> StreamingResponse:
    """Store the user turn, then stream the model reply as SSE events."""
    session = await db.get_session(payload.session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{payload.session_id}' not found",
        )
    user_message = await db.append_message(
        ChatMessage(
            session_id=payload.session_id,
            role="user",
            content=payload.content,
            tokens=len(payload.content.split()),
        )
    )
    history = [
        {"role": m.role, "content": m.content}
        for m in await db.list_messages(payload.session_id)
    ]
    providers: list[ChatProvider] = request.app.state.chat_providers

    async def events() -> AsyncIterator[str]:
        reply: list[str] = []
        yield f"data: {json.dumps({'type': 'user', 'message_id': user_message.message_id})}\n\n"
        # The provider stream is sync and may block on network I/O, so each step runs on a worker thread.
        stream = iter(stream_with_failover(providers, history))
        done_marker = object()
        while True:
            event = await asyncio.to_thread(next, stream, done_marker)
            if event is done_marker:
                break
            if event["type"] == "token":
                reply.append(event["text"])
            if event["type"] == "done" and reply:
                await db.append_message(
                    ChatMessage(
                        session_id=payload.session_id,
                        role="assistant",
                        content="".join(reply),
                        tokens=len(reply),
                    )
                )
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


# --- Kanban Task Endpoints ---


@work_router.get("/tasks", response_model=list[KanbanCard])
async def list_kanban_tasks(
    db: DbDep, status_filter: str | None = None
) -> list[KanbanCard]:
    return await db.list_cards(status=status_filter)


@work_router.post(
    "/tasks", response_model=KanbanCard, status_code=status.HTTP_201_CREATED
)
async def create_kanban_task(payload: KanbanCardCreate, db: DbDep) -> KanbanCard:
    card = KanbanCard(
        title=payload.title,
        description=payload.description,
        status=payload.status,
        priority=payload.priority,
        assigned_tier=payload.assigned_tier,
        category=payload.category,
        is_pinned=payload.is_pinned,
        dependencies=payload.dependencies,
    )
    return await db.create_card(card)


@work_router.get("/tasks/{card_id}", response_model=KanbanCard)
async def get_kanban_task(card_id: str, db: DbDep) -> KanbanCard:
    card = await db.get_card(card_id)
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task card '{card_id}' not found",
        )
    return card


@work_router.patch("/tasks/{card_id}", response_model=KanbanCard)
async def update_kanban_task(
    card_id: str,
    payload: KanbanCardUpdate,
    db: DbDep,
) -> KanbanCard:
    card = await db.get_card(card_id)
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task card '{card_id}' not found",
        )

    # Cooling-off anti-bypass guard: direct update to done must pass attempt_unlock
    if payload.status == "done" and (
        card.title.startswith("Cooling-Off: ")
        or "Cooling-Off Vault" in card.description
    ):
        # Imported here: cooling_off imports src.core.models, so a module-level import is circular.
        from ..finance.cooling_off import CoolingOffActiveError, CoolingOffVault

        vault_id_match = re.search(r"Vault ID:\*\*\s*([a-f0-9-]+)", card.description)
        cooldown_until_match = re.search(
            r"Cooldown Until:\*\*\s*(\S+)", card.description
        )
        now_utc = datetime.now(UTC)

        if vault_id_match:
            vault = CoolingOffVault(db_path=db.db_path)
            try:
                await vault.attempt_unlock(vault_id_match.group(1), now=now_utc)
            except CoolingOffActiveError as exc:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=str(exc),
                ) from exc
            except (KeyError, PermissionError) as exc:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=(
                        f"Bypass prevented: {exc}"
                        if isinstance(exc, PermissionError)
                        else "Bypass prevented: linked vault item not found"
                    ),
                ) from exc
            finally:
                await vault.aclose()
        elif cooldown_until_match:
            try:
                cooldown_until = datetime.fromisoformat(cooldown_until_match.group(1))
                if cooldown_until.tzinfo is None:
                    cooldown_until = cooldown_until.replace(tzinfo=UTC)
                if now_utc < cooldown_until:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail=f"Bypass prevented: cooling-off period active until {cooldown_until.isoformat()}",
                    )
            except ValueError:
                pass

    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    updated = await db.update_card(card_id, updates)
    return updated


class VoiceInboxProcessPayload(BaseModel):
    audio_path: str
    proposals_dir: str | None = None
    archive_dir: str | None = None


@work_router.post(
    "/voice-inbox/process",
    response_model=KanbanCard,
    status_code=status.HTTP_201_CREATED,
)
async def process_voice_memo_endpoint(
    payload: VoiceInboxProcessPayload,
    db: DbDep,
    request: Request,
) -> KanbanCard:
    from ..life.voice_inbox import VoiceInboxProcessor

    ai_root: Path | None = getattr(request.app.state, "ai_root", None)
    default_proposals = (
        str(ai_root / "12 memory-proposals")
        if ai_root
        else "00.05 AI/12 memory-proposals"
    )
    proposals_dir = payload.proposals_dir or os.environ.get(
        "WHISKER_PROPOSALS_DIR", default_proposals
    )
    processor = (
        getattr(request.app.state, "voice_inbox_processor", None)
        or VoiceInboxProcessor()
    )
    try:
        _prop, card = await processor.a_process_audio(
            audio_path=payload.audio_path,
            proposals_dir=proposals_dir,
            archive_dir=payload.archive_dir,
            db=db,
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process voice memo: {exc}",
        ) from exc
    return card or _prop.to_kanban_card()


# --- Bubbled Query Endpoints ---


@work_router.get("/bubbled", response_model=list[BubbledQuery])
async def list_bubbled_queries(
    db: DbDep, status_filter: str | None = None
) -> list[BubbledQuery]:
    return await db.list_bubbled_queries(status=status_filter)


@work_router.post(
    "/bubbled", response_model=BubbledQuery, status_code=status.HTTP_201_CREATED
)
async def escalate_bubbled_query(
    payload: BubbledQueryCreate,
    db: DbDep,
) -> BubbledQuery:
    query = BubbledQuery(
        root_problem=payload.root_problem,
        appeal_thoughts=payload.appeal_thoughts,
        options=payload.options,
    )
    return await db.create_bubbled_query(query)


@work_router.post("/bubbled/{query_id}/appeal", response_model=BubbledQuery)
async def appeal_bubbled_query(
    query_id: str,
    payload: dict[str, Any],
    db: DbDep,
) -> BubbledQuery:
    updated = await db.append_appeal_thought(query_id, payload)
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bubbled query '{query_id}' not found",
        )
    return updated


@work_router.post("/bubbled/{query_id}/resolve", response_model=BubbledQuery)
async def resolve_bubbled_query(
    query_id: str,
    payload: BubbledQueryResolve,
    db: DbDep,
) -> BubbledQuery:
    updated = await db.resolve_bubbled_query(
        query_id, resolution=payload.resolution, status=payload.status
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bubbled query '{query_id}' not found",
        )
    return updated


# --- Oficina Supervisor Endpoints ---


@work_router.get("/supervisor/status", response_model=SupervisorStatusResponse)
async def get_supervisor_status(supervisor: SupervisorDep) -> SupervisorStatusResponse:
    return await supervisor.get_status()


@work_router.post("/supervisor/mode", response_model=SupervisorStatusResponse)
async def set_supervisor_mode(
    payload: CognitiveModeUpdate,
    supervisor: SupervisorDep,
) -> SupervisorStatusResponse:
    supervisor.set_cognitive_mode(payload.mode)
    return await supervisor.get_status()


@work_router.post("/supervisor/transition")
async def supervisor_transition_card(
    payload: SupervisorTransitionRequest,
    supervisor: SupervisorDep,
) -> dict[str, Any]:
    ok, message, card = await supervisor.transition_card(
        card_id=payload.card_id,
        target_status=payload.target_status,
        actor=payload.actor,
    )
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)
    return {"success": True, "message": message, "card": card}


@work_router.post("/supervisor/evaluate")
async def supervisor_evaluate_query(
    payload: SupervisorEvaluateRequest,
    supervisor: SupervisorDep,
) -> dict[str, Any]:
    action, query = await supervisor.evaluate_and_bubble(
        card_id=payload.card_id,
        root_problem=payload.root_problem,
        uncertainty=payload.uncertainty,
        appeal_agent=payload.appeal_agent,
        appeal_thought=payload.appeal_thought,
        options=payload.options,
    )
    return {"action": action, "query": query}


@work_router.post("/supervisor/failure")
async def supervisor_record_failure(
    payload: SupervisorFailureRequest,
    supervisor: SupervisorDep,
) -> dict[str, Any]:
    tripped, message, query = await supervisor.record_failure(
        card_id=payload.card_id,
        error_message=payload.error_message,
        agent_id=payload.agent_id,
    )
    return {"circuit_tripped": tripped, "message": message, "query": query}


@work_router.get("/supervisor/events")
async def supervisor_events_stream(
    supervisor: SupervisorDep,
) -> StreamingResponse:
    """Stream supervisor state transitions, bubbled queries, and circuit breaker events over SSE."""
    return StreamingResponse(
        supervisor.stream_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@work_router.post(
    "/supervisor/tasks",
    response_model=SupervisorTask,
    status_code=status.HTTP_201_CREATED,
)
async def supervisor_enqueue_task(
    payload: SupervisorTaskCreate,
    supervisor: SupervisorDep,
) -> SupervisorTask:
    """Enqueue a new task into the persistent SQLite WAL-backed supervisor queue."""
    task = SupervisorTask(
        title=payload.title,
        description=payload.description,
        assigned_team=payload.assigned_team,
        dependencies=payload.dependencies,
        metadata=payload.metadata,
    )
    return await supervisor.enqueue_task(task)


@work_router.get("/supervisor/tasks", response_model=list[SupervisorTask])
async def supervisor_list_tasks(
    supervisor: SupervisorDep,
    status_filter: str | None = None,
    team_filter: OfficeTeam | None = None,
) -> list[SupervisorTask]:
    """List tasks from the supervisor queue, optionally filtered by status or assigned team."""
    return await supervisor.list_tasks(status=status_filter, team=team_filter)


@work_router.get("/supervisor/tasks/{task_id}", response_model=SupervisorTask)
async def supervisor_get_task(
    task_id: str,
    supervisor: SupervisorDep,
) -> SupervisorTask:
    """Retrieve supervisor task by ID."""
    task = await supervisor.get_task(task_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supervisor task '{task_id}' not found",
        )
    return task


@work_router.post("/supervisor/tasks/{task_id}/transition")
async def supervisor_transition_task(
    task_id: str,
    payload: SupervisorTaskTransitionRequest,
    supervisor: SupervisorDep,
) -> dict[str, Any]:
    """Transition supervisor task state with strict zero self-certification enforcement."""
    ok, message, task = await supervisor.transition_task(
        task_id=task_id,
        target_status=payload.target_status,
        verification_report=payload.verification_report,
        actor=payload.actor,
    )
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)
    return {"success": True, "message": message, "task": task}


@work_router.post("/supervisor/tasks/{task_id}/route")
async def supervisor_route_task(
    task_id: str,
    payload: SupervisorTaskRouteRequest,
    supervisor: SupervisorDep,
) -> dict[str, Any]:
    """Route task to specialized team role (Planner, Coder, or Verifier)."""
    task = await supervisor.route_task(task_id, payload.target_team)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supervisor task '{task_id}' not found",
        )
    return {"success": True, "task": task}


@work_router.get("/supervisor/tray", response_model=list[BubbledQuery])
async def supervisor_get_bubbled_tray(
    supervisor: SupervisorDep,
    status_filter: str = "pending",
) -> list[BubbledQuery]:
    """Retrieve pending question tray with verbatim root problems."""
    return await supervisor.get_bubbled_tray(status=status_filter)


@work_router.post("/supervisor/tray/{query_id}/appeal", response_model=BubbledQuery)
async def supervisor_append_appeal_thought(
    query_id: str,
    payload: AppealThoughtCreate,
    supervisor: SupervisorDep,
) -> BubbledQuery:
    """Append middle-manager thought to cumulative appeal audit trail."""
    query = await supervisor.append_appeal_thought(
        query_id=query_id,
        thought=payload.thought,
        agent=payload.agent or "middle_manager",
    )
    if query is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bubbled query '{query_id}' not found",
        )
    return query


@work_router.post("/supervisor/timeouts/check", response_model=list[SupervisorTask])
async def supervisor_check_timeouts(
    supervisor: SupervisorDep,
) -> list[SupervisorTask]:
    """Trigger task timeout circuit-breaker check for inactivity (10m threshold)."""
    return await supervisor.check_task_timeouts()


@work_router.put("/cognitive-mode", response_model=SupervisorStatusResponse)
async def supervisor_set_cognitive_mode_put(
    payload: CognitiveModeUpdate,
    supervisor: SupervisorDep,
) -> SupervisorStatusResponse:
    """Update active cognitive energy mode via PUT /api/v1/work/cognitive-mode."""
    supervisor.set_cognitive_mode(payload.mode)
    return await supervisor.get_status()


# --- Memory Proposal Endpoints ---


@work_router.get("/proposals", response_model=list[MemoryProposal])
async def list_memory_proposals(
    db: DbDep, status_filter: str | None = "quarantined"
) -> list[MemoryProposal]:
    return await db.list_memory_proposals(status=status_filter)


@work_router.post(
    "/proposals", response_model=MemoryProposal, status_code=status.HTTP_201_CREATED
)
async def submit_memory_proposal(
    payload: MemoryProposalCreate,
    db: DbDep,
) -> MemoryProposal:
    proposal = MemoryProposal(
        source_chunk=payload.source_chunk,
        proposed_fact=payload.proposed_fact,
    )
    return await db.create_memory_proposal(proposal)


@work_router.post("/proposals/{proposal_id}/review", response_model=MemoryProposal)
async def review_memory_proposal(
    proposal_id: str,
    payload: MemoryProposalReview,
    db: DbDep,
) -> MemoryProposal:
    try:
        target_status = payload.target_status
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    updated = await db.review_memory_proposal(proposal_id, target_status)
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Memory proposal '{proposal_id}' not found",
        )
    return updated


# --- Quarantined Markdown Proposal Files (REQ-MEM-03) ---
# Files live in <WHISKER_AI_ROOT>/12 memory-proposals/. Approve moves to 13 memory-logs/,
# reject moves to 12 memory-proposals/rejected/. Nothing is deleted. Both append a JSONL
# audit line to 13 memory-logs/proposal-audit.jsonl.

PROPOSALS_SUBDIR = "12 memory-proposals"
LOGS_SUBDIR = "13 memory-logs"
AUDIT_FILENAME = "proposal-audit.jsonl"


def get_ai_root(request: Request) -> Path:
    """Return the configured ``00.05 AI`` root. Fails closed when unset."""
    root: Path | None = request.app.state.ai_root
    if root is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Memory root not configured (WHISKER_AI_ROOT)",
        )
    return root


AiRootDep = Annotated[Path, Depends(get_ai_root)]


def _proposal_path(root: Path, filename: str) -> Path:
    """Resolve a proposal filename, rejecting anything that is not a plain .md name in the quarantine dir."""
    if (
        Path(filename).name != filename
        or not filename.endswith(".md")
        or filename.startswith(".")
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid proposal filename"
        )
    path = root / PROPOSALS_SUBDIR / filename
    if not path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Proposal '{filename}' not found",
        )
    return path


def _parse_proposal(path: Path) -> ProposalFileItem:
    """Read optional YAML frontmatter (summary, sources, confidence); fall back to the first body line."""
    text = path.read_text(encoding="utf-8")
    meta: dict[str, Any] = {}
    body = text
    if text.startswith("---\n"):
        head, sep, rest = text[4:].partition("\n---")
        if sep:
            loaded = yaml.safe_load(head)
            meta = loaded if isinstance(loaded, dict) else {}
            body = rest.lstrip("-\n")
    first_line = next(
        (ln.lstrip("# ").strip() for ln in body.splitlines() if ln.strip()), ""
    )
    sources = meta.get("sources", meta.get("source_citations", []))
    confidence = meta.get("confidence")
    return ProposalFileItem(
        filename=path.name,
        stem=path.stem,
        content=text,
        summary=str(meta.get("summary") or first_line),
        source_citations=(
            [str(s) for s in sources] if isinstance(sources, list) else [str(sources)]
        ),
        confidence=float(confidence) if isinstance(confidence, int | float) else None,
    )


@proposals_router.get("", response_model=list[ProposalFileItem])
def list_proposal_files(root: AiRootDep) -> list[ProposalFileItem]:
    quarantine = root / PROPOSALS_SUBDIR
    if not quarantine.is_dir():
        return []
    return [
        _parse_proposal(p)
        for p in sorted(quarantine.glob("*.md"))
        if not p.name.startswith(".")
    ]


@proposals_router.get("/{filename}", response_model=ProposalFileItem)
def get_proposal_file(filename: str, root: AiRootDep) -> ProposalFileItem:
    return _parse_proposal(_proposal_path(root, filename))


@proposals_router.post("/{filename}/review")
def review_proposal_file(
    filename: str, payload: ProposalFileReviewRequest, root: AiRootDep
) -> dict[str, str]:
    source = _proposal_path(root, filename)
    logs_dir = root / LOGS_SUBDIR
    dest_dir = logs_dir if payload.action == "approve" else source.parent / "rejected"
    dest = dest_dir / filename
    if dest.exists():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"'{filename}' already exists in destination",
        )
    dest_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    source.rename(dest)
    record = {
        "timestamp": datetime.now(UTC).isoformat(),
        "action": payload.action,
        "filename": filename,
        "destination": str(dest.relative_to(root)),
        "operator": payload.operator,
        "reason": payload.reason,
    }
    with (logs_dir / AUDIT_FILENAME).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return {
        "filename": filename,
        "action": payload.action,
        "destination": record["destination"],
    }


# --- 6-Month Client Review Endpoints (Purge Gate) ---


@work_router.get("/client-reviews", response_model=list[ClientReviewCard])
async def list_client_reviews(
    db: DbDep, status_filter: str | None = None
) -> list[ClientReviewCard]:
    return await db.list_client_review_cards(status=status_filter)


@work_router.post(
    "/client-reviews",
    response_model=ClientReviewCard,
    status_code=status.HTTP_201_CREATED,
)
async def create_client_review(
    payload: ClientReviewCreate,
    db: DbDep,
) -> ClientReviewCard:
    card = ClientReviewCard(**payload.model_dump())
    return await db.create_client_review_card(card)


@work_router.get("/client-reviews/{review_id}", response_model=ClientReviewCard)
async def get_client_review(review_id: str, db: DbDep) -> ClientReviewCard:
    card = await db.get_client_review_card(review_id)
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Client review card '{review_id}' not found",
        )
    return card


@work_router.post("/client-reviews/{review_id}/action", response_model=ClientReviewCard)
async def action_client_review(
    request: Request,
    review_id: str,
    payload: ClientReviewActionRequest,
    db: DbDep,
) -> ClientReviewCard:
    if payload.action == "purge" and not payload.confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Purge action requires explicit confirmed=True second confirmation",
        )
    if payload.action == "purge":
        # Shred first. The audit row is written only after the shred succeeds.
        shredder: PurgeShredder | None = request.app.state.purge_shredder
        if shredder is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Purge is disabled. Set WHISKER_PURGE_ENABLED to enable it.",
            )
        card = await db.get_client_review_card(review_id)
        if card is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Client review card '{review_id}' not found",
            )
        try:
            shredder.shred(card.repo_name)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid repository slug: {exc}",
            ) from exc
        except PurgeError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Purge failed; no audit row written: {exc}",
            ) from exc
    updated = await db.record_client_review_action(
        review_id,
        action=payload.action,
        operator=payload.operator,
        notes=payload.notes,
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Client review card '{review_id}' not found",
        )
    return updated


# --- Backup Throttle Endpoints ---


@backup_router.get("/throttle")
def get_backup_throttle() -> dict[str, str]:
    return {"mode": throttle.read_mode()}


@backup_router.put("/throttle")
@backup_router.post("/throttle")
def set_backup_throttle(payload: ThrottleUpdate) -> dict[str, str]:
    throttle.write_mode(payload.mode)
    return {"mode": payload.mode}


@backup_router.get("/status")
def get_backup_status() -> dict[str, Any]:
    """Report the throttle mode, the action the governor would take now, and its two inputs."""
    mode = throttle.read_mode()
    idle_ms = governor.user_idle_ms()
    load = governor.load_ratio()
    return {
        "mode": mode,
        "action": throttle.decide(mode, idle_ms, load),
        "user_idle_ms": idle_ms,
        "load_ratio": load,
    }


class ReviewScanRequest(BaseModel):
    """Client repo slugs to check for the 6-month review mark."""

    repo_names: list[str] = Field(default_factory=list, max_length=50)


async def _run_client_review_scan(repo_names: list[str], db: Database) -> list[str]:
    """Create 6-month review cards for client repos. Needs WHISKER_RESTIC_REPO_BASE and WHISKER_RESTIC_PASSWORD_FILE."""
    repo_base = os.environ.get("WHISKER_RESTIC_REPO_BASE", "").strip()
    password_file = os.environ.get("WHISKER_RESTIC_PASSWORD_FILE", "").strip()
    if not (repo_base and password_file):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Client review scan not configured (WHISKER_RESTIC_REPO_BASE, WHISKER_RESTIC_PASSWORD_FILE)",
        )
    open_repos = [c.repo_name for c in await db.list_client_review_cards(status="open")]
    payloads: list[dict[str, Any]] = []
    # restic runs as a subprocess per repo, so the scan runs on a worker thread.
    try:
        titles = await asyncio.to_thread(
            run_scan,
            repo_names=repo_names,
            list_snapshots=lambda repo: restic_snapshot_times(
                repo_base, repo, password_file
            ),
            open_repo_names=open_repos,
            post_card=payloads.append,
            now=datetime.now(UTC),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid repository slug: {exc}",
        ) from exc
    except (subprocess.SubprocessError, FileNotFoundError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Restic snapshot scan failed",
        ) from exc
    for payload in payloads:
        await db.create_client_review_card(ClientReviewCard(**payload))
    return titles


@backup_router.post("/review-scan")
async def scan_client_reviews_backup(
    payload: ReviewScanRequest, db: DbDep
) -> dict[str, list[str]]:
    return {"created": await _run_client_review_scan(payload.repo_names, db)}


@work_router.post("/client-reviews/scan")
async def scan_client_reviews(
    payload: ReviewScanRequest, db: DbDep
) -> dict[str, list[str]]:
    return {"created": await _run_client_review_scan(payload.repo_names, db)}


# --- Music Endpoints (WhiskerMusic) ---


@music_router.get("/staging")
async def get_music_staging(request: Request) -> list[dict[str, Any]]:
    tracker: PlayTracker | None = getattr(request.app.state, "music_tracker", None)
    if tracker is None:
        music_db_path = os.environ.get("WHISKER_MUSIC_DB_PATH", "whisker_music.db")
        tracker = PlayTracker(music_db_path)
        request.app.state.music_tracker = tracker
    return await tracker.a_staging_list()


@music_router.get("/easyeffects")
def get_easyeffects(request: Request) -> dict[str, str]:
    switcher = getattr(request.app.state, "effects_switcher", None)
    if switcher is None:
        switcher = get_effects_switcher()
        request.app.state.effects_switcher = switcher
    return {
        "active": switcher.active_kind().value,
        "detected": switcher.detected_kind().value,
    }


@music_router.post("/easyeffects/toggle")
def toggle_easyeffects(request: Request) -> dict[str, str]:
    switcher = getattr(request.app.state, "effects_switcher", None)
    if switcher is None:
        switcher = get_effects_switcher()
        request.app.state.effects_switcher = switcher
    new_kind = switcher.toggle()
    return {"active": new_kind.value}


@music_router.get("/player")
def get_now_playing(request: Request) -> dict[str, Any] | None:
    player: PlayerCtl | None = getattr(request.app.state, "playerctl", None)
    if player is None:
        player = PlayerCtl()
        request.app.state.playerctl = player
    np = player.now_playing()
    if np is None:
        return None
    return {
        "player": np.player,
        "track_id": np.track_id,
        "title": np.title,
        "artist": np.artist,
        "duration_s": np.duration_s,
        "position_s": np.position_s,
        "status": np.status,
    }


# --- Application Factory ---


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield
    db = getattr(app.state, "db", None)
    if db is not None:
        if hasattr(db, "engine") and hasattr(db.engine, "dispose"):
            res = db.engine.dispose()
            if asyncio.iscoroutine(res):
                await res
        elif hasattr(db, "close"):
            res = db.close()
            if asyncio.iscoroutine(res):
                await res
    clinical_service = getattr(app.state, "clinical_service", None)
    if clinical_service is not None:
        c_db = getattr(clinical_service, "db", None)
        if c_db is not None:
            if hasattr(c_db, "engine") and hasattr(c_db.engine, "dispose"):
                res = c_db.engine.dispose()
                if asyncio.iscoroutine(res):
                    await res
            elif hasattr(c_db, "close"):
                res = c_db.close()
                if asyncio.iscoroutine(res):
                    await res


def create_app(
    db_path: str | Path | None = None,
    api_key: str | None = None,
    purge_shredder: PurgeShredder | None = None,
    system: System = System.P01,
    boundary_guard: BoundaryGuard | None = None,
    ai_root: str | Path | None = None,
) -> FastAPI:
    """Create and configure FastAPI application instance.

    ``api_key`` defaults to ``WHISKER_API_KEY``. ``purge_shredder`` defaults to the
    environment-configured shredder, which is None unless ``WHISKER_PURGE_ENABLED`` is set.
    ``system`` is the entity whose data this database holds. ``boundary_guard`` gates
    cross-system access; the operator opens an override on it in-process.
    """
    app_instance = FastAPI(title="Whisker Core", version="0.1.0", lifespan=lifespan)

    app_instance.add_middleware(
        CORSMiddleware,
        allow_origin_regex=CORS_ORIGIN_REGEX,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app_instance.middleware("http")
    async def inject_request_id_middleware(request: Request, call_next: Any) -> Any:
        raw_id = request.headers.get("X-Request-ID")
        if raw_id:
            req_id = raw_id.replace("\r", "").replace("\n", "")
        else:
            req_id = str(uuid.uuid4())
        request.state.request_id = req_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        for key, val in list(response.headers.items()):
            clean_key = key.replace("\r", "").replace("\n", "")
            clean_val = val.replace("\r", "").replace("\n", "")
            if clean_key != key or clean_val != val:
                del response.headers[key]
                response.headers[clean_key] = clean_val
        return response

    resolved_path = db_path or os.environ.get("WHISKER_DB_PATH", "whisker.db")
    app_instance.state.db = Database(resolved_path)
    app_instance.state.supervisor = OficinaSupervisor(app_instance.state.db)
    app_instance.state.api_key = (
        api_key
        if api_key is not None
        else os.environ.get("WHISKER_API_KEY", "").strip()
    )
    app_instance.state.purge_shredder = (
        purge_shredder if purge_shredder is not None else purge_shredder_from_env()
    )
    clinical_db_path = os.environ.get("WHISKER_CLINICAL_DB_PATH", "whisker_clinical.db")
    app_instance.state.clinical_service = ClinicalService(
        ClinicalDatabase(clinical_db_path)
    )
    app_instance.add_exception_handler(
        AntiGuiltViolationError,
        lambda _req, exc: JSONResponse(status_code=422, content={"detail": str(exc)}),
    )
    app_instance.state.system = system
    app_instance.state.boundary_guard = (
        boundary_guard if boundary_guard is not None else BoundaryGuard()
    )
    env_ai_root = os.environ.get("WHISKER_AI_ROOT", "").strip()
    app_instance.state.chat_providers = []
    app_instance.state.ai_root = (
        Path(ai_root).expanduser().resolve()
        if ai_root is not None
        else (Path(env_ai_root).expanduser().resolve() if env_ai_root else None)
    )

    app_instance.include_router(chat_router)
    app_instance.include_router(work_router)
    app_instance.include_router(backup_router)
    app_instance.include_router(proposals_router)
    app_instance.include_router(music_router)
    # Sync and clinical routers carry their own identity checks, but the core API key and
    # system boundary gates must also apply to them when mounted on the core app.
    app_instance.include_router(sync_router, dependencies=AuthDeps)
    app_instance.include_router(clinical_router, dependencies=AuthDeps)
    from ..finance.routes import router as finance_router

    app_instance.include_router(finance_router, dependencies=AuthDeps)
    app_instance.include_router(system_router)

    @app_instance.get("/healthz", tags=["health"], response_model=HealthCheckResponse)
    @app_instance.get(
        "/api/v1/health",
        tags=["health"],
        response_model=HealthCheckResponse,
        include_in_schema=False,
    )
    async def healthz(request: Request) -> HealthCheckResponse:
        """Unauthenticated healthcheck endpoint returning database and qdrant status."""
        db_status = "ok"
        try:
            db_inst: Database = request.app.state.db
            async with async_transaction(db_inst.engine) as tx:
                await tx.execute("SELECT 1")
        except Exception:
            db_status = "unhealthy"

        qdrant_status = "ok"
        qdrant_client = getattr(request.app.state, "qdrant_client", None)
        if qdrant_client is not None:
            try:
                if hasattr(qdrant_client, "health") and callable(qdrant_client.health):
                    res = qdrant_client.health()
                    if res is False:
                        qdrant_status = "unhealthy"
                elif hasattr(qdrant_client, "get_collections"):
                    qdrant_client.get_collections()
            except Exception:
                qdrant_status = "unhealthy"
        else:
            qdrant_url = os.environ.get("QDRANT_URL", "").strip()
            if qdrant_url:
                try:
                    async with httpx.AsyncClient(timeout=1.0) as client:
                        resp = await client.get(f"{qdrant_url.rstrip('/')}/healthz")
                        if resp.status_code != 200:
                            qdrant_status = "unhealthy"
                except Exception:
                    qdrant_status = "unhealthy"

        overall_status = (
            "ok"
            if (db_status == "ok" and "unhealthy" not in qdrant_status)
            else "degraded"
        )
        return HealthCheckResponse(
            status=overall_status,
            database=db_status,
            qdrant=qdrant_status,
            timestamp=datetime.now(UTC),
        )

    return app_instance


app = create_app()
