"""FastAPI routes for deterministic offline WAL mutation sync and remote pull."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from .conflicts import handle_conflict, resolve_triage

MAX_PULL_LIMIT = 1000
DEFAULT_PULL_LIMIT = 200


def require_sync_api_key(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    """Require ``Authorization: Bearer <WHISKER_API_KEY>``. Fails closed when no key is set.

    Mirrors ``src.core.app.require_api_key``. It is duplicated here because ``src.core.app``
    imports this router, so importing back from it would be circular.
    """
    expected: str = getattr(request.app.state, "api_key", "") or ""
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="API key not configured (WHISKER_API_KEY)",
        )
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token"
        )
    supplied = authorization.removeprefix("Bearer ").strip()
    if not hmac.compare_digest(supplied, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid bearer token"
        )


router = APIRouter(
    prefix="/api/v1/sync", tags=["sync"], dependencies=[Depends(require_sync_api_key)]
)
sync_router = router


class WalMutation(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str | None = None
    timestamp: float | int | None = None
    mutationType: str | None = None
    mutation_type: str | None = None
    entityId: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    client_node: str | None = None


class BatchMutationsIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    mutations: list[WalMutation]
    client_node: str | None = None


MutationsBody = BatchMutationsIn | list[WalMutation] | WalMutation


def get_canonical_note_root(request: Request | None = None) -> Path:
    if (
        request is not None
        and hasattr(request.app.state, "note_root")
        and request.app.state.note_root
    ):
        return Path(request.app.state.note_root).resolve()
    for env_var in (
        "WHISKER_NOTE_ROOT",
        "WHISKER_NOTES_ROOT",
        "WHISKER_SYNC_ROOT",
        "WHISKER_AI_ROOT",
    ):
        val = os.environ.get(env_var, "").strip()
        if val:
            return Path(val).expanduser().resolve()
    return (Path.cwd() / "notes").resolve()


def _safe_resolve(root: Path, relative_str: str) -> Path:
    clean = relative_str.strip().lstrip("/")
    target = (root / clean).resolve()
    try:
        target.relative_to(root.resolve())
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Path traversal detected: {relative_str!r}",
        ) from exc
    return target


def _contained_path(root: Path, raw: str) -> Path:
    """Resolve a path supplied by a client (absolute or root-relative) and refuse anything outside ``root``."""
    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Path outside note root: {raw!r}",
        ) from exc
    return resolved


def _atomic_write(path: Path, content: str) -> None:
    """Write via a hidden sibling temp file and os.replace so a crash never leaves a partial note."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


def _set_mtime(path: Path, timestamp_ms: float) -> None:
    ts_s = float(timestamp_ms) / 1000.0
    os.utime(path, (ts_s, ts_s))


def _apply_triage(note_root: Path, item_id: Any, payload: dict[str, Any]) -> str | None:
    """Apply one triage action. Returns None on success, or a rejection reason."""
    action_id = str(payload.get("action") or payload.get("action_id") or "")
    card_data = payload.get("card")
    if not isinstance(card_data, dict) or not action_id:
        return "triage_action requires card and action"

    original = _contained_path(note_root, str(card_data.get("original", "")))
    conflict = _contained_path(note_root, str(card_data.get("conflict", "")))
    try:
        plan = resolve_triage(card_data, action_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    if plan.merge_inputs:
        return "merge_ai is not implemented"
    if not conflict.exists():
        return "conflict copy already resolved or missing"

    if plan.keep is not None and plan.keep.resolve() == conflict:
        # Keep the incoming copy: promote it to the canonical note path. os.replace is atomic.
        os.replace(conflict, original)
    else:
        # Keep the canonical note: drop only the conflict copy.
        conflict.unlink()
    return None


def _apply_mutations(
    note_root: Path, mutation_dicts: list[dict[str, Any]], top_client_node: str | None
) -> dict[str, Any]:
    note_root.mkdir(parents=True, exist_ok=True)

    applied_count = 0
    conflicts: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    for item in mutation_dicts:
        mut_type = item.get("mutationType") or item.get("mutation_type") or ""
        payload = item.get("payload") or {}
        client_node = item.get("client_node") or top_client_node or "205"
        timestamp_ms = item.get("timestamp") or payload.get("timestamp")

        if mut_type in {"note_upsert", "file_edit"}:
            rel_path_str = payload.get("path") or item.get("entityId")
            if not rel_path_str:
                rejected.append({"id": item.get("id"), "reason": "missing path"})
                continue

            target_path = _safe_resolve(note_root, str(rel_path_str))
            content = payload.get("content", "")
            force_wins = bool(
                payload.get("forceWins") or payload.get("force_wins", False)
            )

            if not target_path.exists():
                target_path.parent.mkdir(parents=True, exist_ok=True)
                _atomic_write(target_path, content)
                if timestamp_ms:
                    _set_mtime(target_path, timestamp_ms)
                applied_count += 1
            else:
                existing_content = target_path.read_text(encoding="utf-8")
                if existing_content == content:
                    applied_count += 1
                    continue

                if force_wins:
                    _atomic_write(target_path, content)
                    if timestamp_ms:
                        _set_mtime(target_path, timestamp_ms)
                    applied_count += 1
                elif not timestamp_ms:
                    rejected.append(
                        {"id": item.get("id"), "reason": "missing timestamp"}
                    )
                else:
                    disk_mtime_ms = int(target_path.stat().st_mtime * 1000)
                    incoming_ts = int(timestamp_ms)

                    if incoming_ts >= disk_mtime_ms:
                        _atomic_write(target_path, content)
                        _set_mtime(target_path, incoming_ts)
                        applied_count += 1
                    else:
                        temp_copy = target_path.with_name(
                            f"{target_path.stem}.incoming-{client_node}.tmp{target_path.suffix}"
                        )
                        temp_copy.write_text(content, encoding="utf-8")
                        now = datetime.now(UTC)
                        triage_card = handle_conflict(
                            original=target_path,
                            copy=temp_copy,
                            host=client_node,
                            now=now,
                            hosts=("030", client_node),
                            ntfy_base_url=os.environ.get("WHISKER_NTFY_URL", "").strip()
                            or None,
                        )
                        conflicts.append(dict(triage_card))
        elif mut_type == "triage_action":
            reason = _apply_triage(note_root, item.get("id"), payload)
            if reason is None:
                applied_count += 1
            else:
                rejected.append({"id": item.get("id"), "reason": reason})
        else:
            rejected.append(
                {"id": item.get("id"), "reason": f"unknown mutationType {mut_type!r}"}
            )

    return {
        "success": not rejected,
        "applied": applied_count,
        "conflicts": conflicts,
        "rejected": rejected,
    }


@router.post("/mutations", status_code=status.HTTP_200_OK)
async def ingest_mutations(request: Request, body: MutationsBody) -> dict[str, Any]:
    top_client_node: str | None = None
    if isinstance(body, BatchMutationsIn):
        top_client_node = body.client_node
        mutation_dicts = [m.model_dump() for m in body.mutations]
    elif isinstance(body, list):
        mutation_dicts = [m.model_dump() for m in body]
    else:
        mutation_dicts = [body.model_dump()]

    note_root = get_canonical_note_root(request)
    return await asyncio.to_thread(
        _apply_mutations, note_root, mutation_dicts, top_client_node
    )


def _pull_page(
    note_root: Path, since: float, limit: int, offset: int
) -> dict[str, Any]:
    candidates: list[tuple[Path, int]] = []
    if note_root.is_dir():
        for path in sorted(note_root.rglob("*.md")):
            if not path.is_file() or path.name.startswith("."):
                continue
            if ".conflict-" in path.name:
                continue
            try:
                mtime_ms = int(path.stat().st_mtime * 1000)
            except OSError:
                continue
            if mtime_ms > since:
                candidates.append((path, mtime_ms))

    total = len(candidates)
    deltas: list[dict[str, Any]] = []
    for path, mtime_ms in candidates[offset : offset + limit]:
        try:
            st = path.stat()
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel_path = path.relative_to(note_root).as_posix()
        deltas.append(
            {
                "id": f"delta_{st.st_mtime_ns}",
                "entityId": rel_path,
                "path": rel_path,
                "content": content,
                "timestamp": mtime_ms,
                "authorNode": "030",
                "hash": hashlib.sha256(content.encode("utf-8")).hexdigest(),
            }
        )

    next_offset = offset + limit
    return {
        "deltas": deltas,
        "total": total,
        "offset": offset,
        "limit": limit,
        "hasMore": next_offset < total,
        "nextOffset": next_offset if next_offset < total else None,
        "currentTimestamp": int(datetime.now(UTC).timestamp() * 1000),
    }


@router.get("/pull", status_code=status.HTTP_200_OK)
async def pull_deltas(
    request: Request,
    since: float = Query(
        0.0, ge=0, description="Pull notes modified after this millisecond timestamp"
    ),
    client_node: str | None = Query(
        None, description="Requesting client node identifier"
    ),
    limit: int = Query(
        DEFAULT_PULL_LIMIT,
        ge=1,
        le=MAX_PULL_LIMIT,
        description="Maximum deltas per page",
    ),
    offset: int = Query(0, ge=0, description="Number of matching deltas to skip"),
) -> dict[str, Any]:
    note_root = get_canonical_note_root(request)
    return await asyncio.to_thread(_pull_page, note_root, since, limit, offset)
