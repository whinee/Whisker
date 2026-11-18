"""FastAPI routes for deterministic offline WAL mutation sync and remote pull."""

from __future__ import annotations

import hashlib
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from .conflicts import handle_conflict, resolve_triage

router = APIRouter(prefix="/api/v1/sync", tags=["sync"])
sync_router = router


class WalMutation(BaseModel):
    id: str | None = None
    timestamp: float | int | None = None
    mutationType: str | None = None
    entityId: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    client_node: str | None = None


class BatchMutationsIn(BaseModel):
    mutations: list[WalMutation] = Field(default_factory=list)
    client_node: str | None = None


def get_canonical_note_root(request: Request | None = None) -> Path:
    if request is not None and hasattr(request.app.state, "note_root") and request.app.state.note_root:
        return Path(request.app.state.note_root).resolve()
    for env_var in ("WHISKER_NOTE_ROOT", "WHISKER_NOTES_ROOT", "WHISKER_SYNC_ROOT", "WHISKER_AI_ROOT"):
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


@router.post("/mutations", status_code=status.HTTP_200_OK)
async def ingest_mutations(request: Request) -> dict[str, Any]:
    try:
        raw_body = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON body") from exc

    mutation_dicts: list[dict[str, Any]] = []
    top_client_node: str | None = None

    if isinstance(raw_body, list):
        mutation_dicts = [item for item in raw_body if isinstance(item, dict)]
    elif isinstance(raw_body, dict):
        top_client_node = raw_body.get("client_node")
        if "mutations" in raw_body and isinstance(raw_body["mutations"], list):
            mutation_dicts = [item for item in raw_body["mutations"] if isinstance(item, dict)]
        else:
            mutation_dicts = [raw_body]

    note_root = get_canonical_note_root(request)
    note_root.mkdir(parents=True, exist_ok=True)

    applied_count = 0
    conflicts: list[dict[str, Any]] = []

    for item in mutation_dicts:
        mut_type = item.get("mutationType") or item.get("mutation_type") or ""
        payload = item.get("payload") or {}
        client_node = item.get("client_node") or top_client_node or "205"
        timestamp_ms = item.get("timestamp") or payload.get("timestamp")

        if mut_type in {"note_upsert", "file_edit"}:
            rel_path_str = payload.get("path") or item.get("entityId")
            if not rel_path_str:
                continue

            target_path = _safe_resolve(note_root, str(rel_path_str))
            content = payload.get("content", "")
            force_wins = bool(payload.get("forceWins") or payload.get("force_wins", False))

            if not target_path.exists():
                target_path.parent.mkdir(parents=True, exist_ok=True)
                target_path.write_text(content, encoding="utf-8")
                if timestamp_ms:
                    ts_s = float(timestamp_ms) / 1000.0
                    os.utime(target_path, (ts_s, ts_s))
                applied_count += 1
            else:
                existing_content = target_path.read_text(encoding="utf-8")
                if existing_content == content:
                    applied_count += 1
                    continue

                if force_wins:
                    target_path.write_text(content, encoding="utf-8")
                    if timestamp_ms:
                        ts_s = float(timestamp_ms) / 1000.0
                        os.utime(target_path, (ts_s, ts_s))
                    applied_count += 1
                else:
                    disk_mtime_ms = int(target_path.stat().st_mtime * 1000)
                    incoming_ts = int(timestamp_ms) if timestamp_ms else 0

                    if incoming_ts >= disk_mtime_ms:
                        target_path.write_text(content, encoding="utf-8")
                        if incoming_ts > 0:
                            ts_s = float(incoming_ts) / 1000.0
                            os.utime(target_path, (ts_s, ts_s))
                        applied_count += 1
                    else:
                        temp_copy = target_path.with_name(f"{target_path.stem}.incoming-{client_node}.tmp{target_path.suffix}")
                        temp_copy.write_text(content, encoding="utf-8")
                        now = datetime.now(UTC)
                        triage_card = handle_conflict(
                            original=target_path,
                            copy=temp_copy,
                            host=client_node,
                            now=now,
                            hosts=("030", client_node),
                        )
                        conflicts.append(dict(triage_card))
        elif mut_type == "triage_action":
            action_id = payload.get("action") or payload.get("action_id") or ""
            card_data = payload.get("card")
            if isinstance(card_data, dict) and action_id:
                plan = resolve_triage(card_data, str(action_id))
                if plan.keep and plan.discard and plan.discard.exists():
                    plan.discard.unlink()
                applied_count += 1
            else:
                applied_count += 1
        else:
            applied_count += 1

    return {
        "success": True,
        "applied": applied_count,
        "conflicts": conflicts,
    }


@router.get("/pull", status_code=status.HTTP_200_OK)
def pull_deltas(
    request: Request,
    since: float = Query(0.0, description="Pull notes modified after this millisecond timestamp"),
    client_node: str | None = Query(None, description="Requesting client node identifier"),
) -> dict[str, Any]:
    note_root = get_canonical_note_root(request)
    deltas: list[dict[str, Any]] = []

    if note_root.is_dir():
        for path in sorted(note_root.rglob("*.md")):
            if not path.is_file() or path.name.startswith("."):
                continue
            if ".conflict-" in path.name:
                continue

            try:
                st = path.stat()
                mtime_ms = int(st.st_mtime * 1000)
                if mtime_ms > since:
                    rel_path = path.relative_to(note_root).as_posix()
                    content = path.read_text(encoding="utf-8", errors="replace")
                    content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
                    deltas.append({
                        "id": f"delta_{st.st_mtime_ns}",
                        "entityId": rel_path,
                        "path": rel_path,
                        "content": content,
                        "timestamp": mtime_ms,
                        "authorNode": "030",
                        "hash": content_hash,
                    })
            except OSError:
                continue

    current_ts = int(datetime.now(UTC).timestamp() * 1000)
    return {
        "deltas": deltas,
        "currentTimestamp": current_ts,
    }
