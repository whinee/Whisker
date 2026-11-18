"""FastAPI application instance and routing for Whisker headless core backend."""

from __future__ import annotations

import hmac
import json
import os
import re
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from ..backup import throttle
from ..clinical.routes import router as clinical_router
from ..music import PlayerCtl, PlayTracker, get_effects_switcher
from ..privacy import BoundaryGuard, BoundaryViolation, System
from ..sync.routes import router as sync_router
from .chat_failover import ChatProvider, stream_with_failover
from .database import Database
from .models import (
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
    KanbanCard,
    KanbanCardCreate,
    KanbanCardUpdate,
    MemoryProposal,
    MemoryProposalCreate,
    MemoryProposalReview,
    ProposalFileItem,
    ProposalFileReviewRequest,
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
proposals_router = APIRouter(prefix="/api/v1/proposals", tags=["proposals"], dependencies=AuthDeps)
music_router = APIRouter(prefix="/api/v1/music", tags=["music"], dependencies=AuthDeps)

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


@chat_router.post("/stream")
def stream_chat_turn(payload: ChatStreamCreate, request: Request, db: DbDep) -> StreamingResponse:
    """Store the user turn, then stream the model reply as SSE events."""
    session = db.get_session(payload.session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{payload.session_id}' not found",
        )
    user_message = db.append_message(
        ChatMessage(
            session_id=payload.session_id,
            role="user",
            content=payload.content,
            tokens=len(payload.content.split()),
        )
    )
    history = [
        {"role": m.role, "content": m.content}
        for m in db.list_messages(payload.session_id)
    ]
    providers: list[ChatProvider] = request.app.state.chat_providers

    def events() -> Iterator[str]:
        reply: list[str] = []
        yield f"data: {json.dumps({'type': 'user', 'message_id': user_message.message_id})}\n\n"
        for event in stream_with_failover(providers, history):
            if event["type"] == "token":
                reply.append(event["text"])
            if event["type"] == "done" and reply:
                db.append_message(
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
    card = db.get_card(card_id)
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task card '{card_id}' not found",
        )

    # Cooling-off anti-bypass guard: direct update to done must pass attempt_unlock
    if payload.status == "done" and (
        card.title.startswith("Cooling-Off: ") or "Cooling-Off Vault" in card.description
    ):
        # Imported here: cooling_off imports src.core.models, so a module-level import is circular.
        from ..finance.cooling_off import CoolingOffActiveError, CoolingOffVault

        vault_id_match = re.search(r"Vault ID:\*\*\s*([a-f0-9-]+)", card.description)
        cooldown_until_match = re.search(r"Cooldown Until:\*\*\s*(\S+)", card.description)
        now_utc = datetime.now(UTC)

        if vault_id_match:
            vault_db_path = os.environ.get("WHISKER_COOLING_OFF_DB", "cooling_off_vault.db")
            vault = CoolingOffVault(db_path=vault_db_path)
            try:
                vault.attempt_unlock(vault_id_match.group(1), now=now_utc)
            except CoolingOffActiveError as exc:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=str(exc),
                ) from exc
            except KeyError as exc:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Bypass prevented: linked vault item not found",
                ) from exc
            finally:
                vault.close()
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
    updated = db.update_card(card_id, updates)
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
        options=payload.options,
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
    if Path(filename).name != filename or not filename.endswith(".md") or filename.startswith("."):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid proposal filename")
    path = root / PROPOSALS_SUBDIR / filename
    if not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Proposal '{filename}' not found")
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
    first_line = next((ln.lstrip("# ").strip() for ln in body.splitlines() if ln.strip()), "")
    sources = meta.get("sources", meta.get("source_citations", []))
    confidence = meta.get("confidence")
    return ProposalFileItem(
        filename=path.name,
        stem=path.stem,
        content=text,
        summary=str(meta.get("summary") or first_line),
        source_citations=[str(s) for s in sources] if isinstance(sources, list) else [str(sources)],
        confidence=float(confidence) if isinstance(confidence, int | float) else None,
    )


@proposals_router.get("", response_model=list[ProposalFileItem])
def list_proposal_files(root: AiRootDep) -> list[ProposalFileItem]:
    quarantine = root / PROPOSALS_SUBDIR
    if not quarantine.is_dir():
        return []
    return [_parse_proposal(p) for p in sorted(quarantine.glob("*.md")) if not p.name.startswith(".")]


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
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"'{filename}' already exists in destination")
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
    return {"filename": filename, "action": payload.action, "destination": record["destination"]}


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


# --- Music Endpoints (WhiskerMusic) ---


@music_router.get("/staging")
def get_music_staging(request: Request) -> list[dict[str, Any]]:
    tracker: PlayTracker | None = getattr(request.app.state, "music_tracker", None)
    if tracker is None:
        music_db_path = os.environ.get("WHISKER_MUSIC_DB_PATH", "whisker_music.db")
        tracker = PlayTracker(music_db_path)
        request.app.state.music_tracker = tracker
    return tracker.staging_list()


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
    env_ai_root = os.environ.get("WHISKER_AI_ROOT", "").strip()
    app_instance.state.chat_providers = []
    app_instance.state.ai_root = (
        Path(ai_root).expanduser().resolve()
        if ai_root is not None
        else (Path(env_ai_root).expanduser().resolve() if env_ai_root else None)
    )

    @app_instance.exception_handler(ValueError)
    async def handle_value_error(request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST, content={"detail": str(exc)}
        )

    app_instance.include_router(chat_router)
    app_instance.include_router(work_router)
    app_instance.include_router(backup_router)
    app_instance.include_router(proposals_router)
    app_instance.include_router(music_router)
    app_instance.include_router(sync_router)
    app_instance.include_router(clinical_router)

    return app_instance


app = create_app()
