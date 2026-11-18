"""FastAPI application instance and routing for Whisker headless core backend."""

from __future__ import annotations

import hmac
import os
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from ..backup import throttle
from ..privacy import BoundaryGuard, BoundaryViolation, System
from .database import Database
from .models import (
    BubbledQuery,
    BubbledQueryCreate,
    BubbledQueryResolve,
    ChatMessage,
    ChatMessageCreate,
    ChatSession,
    ChatSessionCreate,
    ClientReviewActionRequest,
    ClientReviewCard,
    ClientReviewCreate,
    KanbanCard,
    KanbanCardCreate,
    KanbanCardUpdate,
    MemoryProposal,
    MemoryProposalCreate,
    MemoryProposalReview,
)
from .purge import PurgeError, PurgeShredder, purge_shredder_from_env


def get_db(request: Request) -> Database:
    """Extract database instance from application state."""
    return request.app.state.db  # type: ignore[no-any-return]


DbDep = Annotated[Database, Depends(get_db)]


def require_api_key(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    """Require ``Authorization: Bearer <WHISKER_API_KEY>``. Fails closed when no key is set."""
    expected: str = request.app.state.api_key
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="API key not configured (WHISKER_API_KEY)",
        )
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    supplied = authorization.removeprefix("Bearer ").strip()
    if not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid bearer token")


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
        request.app.state.boundary_guard.check(accessor, owner)
    except BoundaryViolation as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


AuthDeps = [Depends(require_api_key), Depends(require_boundary)]

chat_router = APIRouter(prefix="/api/v1/chat", tags=["chat"], dependencies=AuthDeps)
work_router = APIRouter(prefix="/api/v1/work", tags=["work"], dependencies=AuthDeps)
backup_router = APIRouter(prefix="/api/v1/backup", tags=["backup"], dependencies=AuthDeps)

# Browser origins allowed by CORS: localhost, 127.0.0.1 (any port) and *.lyra-on.top over https.
CORS_ORIGIN_REGEX = r"^(https?://(localhost|127\.0\.0\.1)(:\d+)?|https://([a-z0-9-]+\.)*lyra-on\.top)$"


class ThrottleUpdate(BaseModel):
    """Payload to set the backup throttle mode."""

    mode: Literal["on", "off", "pause"]


# --- Chat Session Endpoints ---


@chat_router.get("/sessions", response_model=list[ChatSession])
def list_chat_sessions(db: DbDep) -> list[ChatSession]:
    return db.list_sessions()


@chat_router.post(
    "/sessions", response_model=ChatSession, status_code=status.HTTP_201_CREATED
)
def create_chat_session(
    db: DbDep,
    payload: ChatSessionCreate | None = None,
) -> ChatSession:
    data = payload or ChatSessionCreate()
    session = ChatSession(title=data.title, model=data.model, metadata=data.metadata)
    return db.create_session(session)


@chat_router.get("/sessions/{session_id}", response_model=ChatSession)
def get_chat_session(session_id: str, db: DbDep) -> ChatSession:
    session = db.get_session(session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{session_id}' not found",
        )
    return session


@chat_router.delete("/sessions/{session_id}")
def delete_chat_session(session_id: str, db: DbDep) -> dict[str, Any]:
    deleted = db.delete_session(session_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{session_id}' not found",
        )
    return {"status": "deleted", "session_id": session_id}


# --- Chat Message Endpoints ---


@chat_router.get("/sessions/{session_id}/messages", response_model=list[ChatMessage])
def list_chat_messages(session_id: str, db: DbDep) -> list[ChatMessage]:
    session = db.get_session(session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{session_id}' not found",
        )
    return db.list_messages(session_id)


@chat_router.post(
    "/sessions/{session_id}/messages",
    response_model=ChatMessage,
    status_code=status.HTTP_201_CREATED,
)
def append_chat_message(
    session_id: str,
    payload: ChatMessageCreate,
    db: DbDep,
) -> ChatMessage:
    session = db.get_session(session_id)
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
    return db.append_message(message)


# --- Kanban Task Endpoints ---


@work_router.get("/tasks", response_model=list[KanbanCard])
def list_kanban_tasks(db: DbDep, status_filter: str | None = None) -> list[KanbanCard]:
    return db.list_cards(status=status_filter)


@work_router.post(
    "/tasks", response_model=KanbanCard, status_code=status.HTTP_201_CREATED
)
def create_kanban_task(payload: KanbanCardCreate, db: DbDep) -> KanbanCard:
    card = KanbanCard(
        title=payload.title,
        description=payload.description,
        status=payload.status,
        priority=payload.priority,
        assigned_tier=payload.assigned_tier,
        dependencies=payload.dependencies,
    )
    return db.create_card(card)


@work_router.get("/tasks/{card_id}", response_model=KanbanCard)
def get_kanban_task(card_id: str, db: DbDep) -> KanbanCard:
    card = db.get_card(card_id)
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task card '{card_id}' not found",
        )
    return card


@work_router.patch("/tasks/{card_id}", response_model=KanbanCard)
def update_kanban_task(
    card_id: str,
    payload: KanbanCardUpdate,
    db: DbDep,
) -> KanbanCard:
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    updated = db.update_card(card_id, updates)
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task card '{card_id}' not found",
        )
    return updated


# --- Bubbled Query Endpoints ---


@work_router.get("/bubbled", response_model=list[BubbledQuery])
def list_bubbled_queries(
    db: DbDep, status_filter: str | None = None
) -> list[BubbledQuery]:
    return db.list_bubbled_queries(status=status_filter)


@work_router.post(
    "/bubbled", response_model=BubbledQuery, status_code=status.HTTP_201_CREATED
)
def escalate_bubbled_query(
    payload: BubbledQueryCreate,
    db: DbDep,
) -> BubbledQuery:
    query = BubbledQuery(
        root_problem=payload.root_problem,
        appeal_thoughts=payload.appeal_thoughts,
    )
    return db.create_bubbled_query(query)


@work_router.post("/bubbled/{query_id}/appeal", response_model=BubbledQuery)
def appeal_bubbled_query(
    query_id: str,
    payload: dict[str, Any],
    db: DbDep,
) -> BubbledQuery:
    updated = db.append_appeal_thought(query_id, payload)
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bubbled query '{query_id}' not found",
        )
    return updated


@work_router.post("/bubbled/{query_id}/resolve", response_model=BubbledQuery)
def resolve_bubbled_query(
    query_id: str,
    payload: BubbledQueryResolve,
    db: DbDep,
) -> BubbledQuery:
    updated = db.resolve_bubbled_query(
        query_id, resolution=payload.resolution, status=payload.status
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bubbled query '{query_id}' not found",
        )
    return updated


# --- Memory Proposal Endpoints ---


@work_router.get("/proposals", response_model=list[MemoryProposal])
def list_memory_proposals(
    db: DbDep, status_filter: str | None = "quarantined"
) -> list[MemoryProposal]:
    return db.list_memory_proposals(status=status_filter)


@work_router.post(
    "/proposals", response_model=MemoryProposal, status_code=status.HTTP_201_CREATED
)
def submit_memory_proposal(
    payload: MemoryProposalCreate,
    db: DbDep,
) -> MemoryProposal:
    proposal = MemoryProposal(
        source_chunk=payload.source_chunk,
        proposed_fact=payload.proposed_fact,
    )
    return db.create_memory_proposal(proposal)


@work_router.post("/proposals/{proposal_id}/review", response_model=MemoryProposal)
def review_memory_proposal(
    proposal_id: str,
    payload: MemoryProposalReview,
    db: DbDep,
) -> MemoryProposal:
    target_status = payload.target_status
    updated = db.review_memory_proposal(proposal_id, target_status)
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Memory proposal '{proposal_id}' not found",
        )
    return updated


# --- 6-Month Client Review Endpoints (Purge Gate) ---


@work_router.get("/client-reviews", response_model=list[ClientReviewCard])
def list_client_reviews(
    db: DbDep, status_filter: str | None = None
) -> list[ClientReviewCard]:
    return db.list_client_review_cards(status=status_filter)


@work_router.post(
    "/client-reviews",
    response_model=ClientReviewCard,
    status_code=status.HTTP_201_CREATED,
)
def create_client_review(
    payload: ClientReviewCreate,
    db: DbDep,
) -> ClientReviewCard:
    card = ClientReviewCard(**payload.model_dump())
    return db.create_client_review_card(card)


@work_router.get("/client-reviews/{review_id}", response_model=ClientReviewCard)
def get_client_review(review_id: str, db: DbDep) -> ClientReviewCard:
    card = db.get_client_review_card(review_id)
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Client review card '{review_id}' not found",
        )
    return card


@work_router.post("/client-reviews/{review_id}/action", response_model=ClientReviewCard)
def action_client_review(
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
        card = db.get_client_review_card(review_id)
        if card is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Client review card '{review_id}' not found",
            )
        try:
            shredder.shred(card.repo_name)
        except PurgeError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Purge failed; no audit row written: {exc}",
            ) from exc
    updated = db.record_client_review_action(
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
def set_backup_throttle(payload: ThrottleUpdate) -> dict[str, str]:
    throttle.write_mode(payload.mode)
    return {"mode": payload.mode}


# --- Application Factory ---


def create_app(
    db_path: str | Path | None = None,
    api_key: str | None = None,
    purge_shredder: PurgeShredder | None = None,
    system: System = System.P01,
    boundary_guard: BoundaryGuard | None = None,
) -> FastAPI:
    """Create and configure FastAPI application instance.

    ``api_key`` defaults to ``WHISKER_API_KEY``. ``purge_shredder`` defaults to the
    environment-configured shredder, which is None unless ``WHISKER_PURGE_ENABLED`` is set.
    ``system`` is the entity whose data this database holds. ``boundary_guard`` gates
    cross-system access; the operator opens an override on it in-process.
    """
    app_instance = FastAPI(title="Whisker Core", version="0.1.0")

    app_instance.add_middleware(
        CORSMiddleware,
        allow_origin_regex=CORS_ORIGIN_REGEX,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    resolved_path = db_path or os.environ.get("WHISKER_DB_PATH", "whisker.db")
    app_instance.state.db = Database(resolved_path)
    app_instance.state.api_key = (
        api_key if api_key is not None else os.environ.get("WHISKER_API_KEY", "").strip()
    )
    app_instance.state.purge_shredder = (
        purge_shredder if purge_shredder is not None else purge_shredder_from_env()
    )
    app_instance.state.system = system
    app_instance.state.boundary_guard = (
        boundary_guard if boundary_guard is not None else BoundaryGuard()
    )

    @app_instance.exception_handler(ValueError)
    async def handle_value_error(request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST, content={"detail": str(exc)}
        )

    app_instance.include_router(chat_router)
    app_instance.include_router(work_router)
    app_instance.include_router(backup_router)

    return app_instance


app = create_app()
