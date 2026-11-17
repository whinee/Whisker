"""Deterministic conflict handling: rename, ntfy alert, and triage cards."""

from __future__ import annotations

import hashlib
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

KEEP_PREFIX = "keep:"
MERGE_AI_ACTION = "merge_ai"


def conflict_path(original: Path, host: str, now: datetime) -> Path:
    """Return `<name>.conflict-<host>-<timestamp>.<ext>` beside original."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    stamp = now.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    return original.with_name(
        f"{original.stem}.conflict-{host}-{stamp}{original.suffix}"
    )


def rename_conflict(copy: Path, host: str, now: datetime) -> Path:
    """Rename the conflicting copy so both versions stay on disk.

    Refuses to overwrite an existing file.
    """
    target = conflict_path(copy, host, now)
    if target.exists():
        raise FileExistsError(target)
    return copy.rename(target)


def build_ntfy_request(
    base_url: str, topic: str, title: str, message: str
) -> urllib.request.Request:
    """Build a POST to an ntfy topic. Only http and https base URLs are accepted."""
    if not base_url.startswith(("http://", "https://")):
        raise ValueError("ntfy base URL must start with http:// or https://")
    url = f"{base_url.rstrip('/')}/{topic}"
    return urllib.request.Request(
        url,
        data=message.encode("utf-8"),
        headers={"Title": title, "Priority": "high", "Tags": "warning"},
        method="POST",
    )


def send_ntfy(
    base_url: str,
    topic: str,
    title: str,
    message: str,
    opener: Callable[..., Any] = urllib.request.urlopen,
) -> None:
    """Send an ntfy alert. `opener` is injectable for tests."""
    request = build_ntfy_request(base_url, topic, title, message)
    with opener(request, timeout=10):
        pass


@dataclass(frozen=True)
class TriagePlan:
    """What a triage action would do. Executing it needs user confirmation."""

    keep: Path | None
    discard: Path | None
    merge_inputs: tuple[Path, ...]


def build_triage_card(
    original: Path, conflict: Path, hosts: tuple[str, str]
) -> dict[str, Any]:
    """Build a WhiskerWork triage card for one conflict pair.

    `hosts` is (host that owns `original`, host that produced `conflict`).
    """
    digest = hashlib.sha256(conflict.name.encode("utf-8")).hexdigest()[:12]
    first, second = hosts
    return {
        "card_id": digest,
        "original": str(original),
        "conflict": str(conflict),
        "hosts": list(hosts),
        "actions": [
            {"id": f"{KEEP_PREFIX}{first}", "label": f"Keep {first}"},
            {"id": f"{KEEP_PREFIX}{second}", "label": f"Keep {second}"},
            {"id": MERGE_AI_ACTION, "label": "Merge with AI"},
        ],
    }


def resolve_triage(card: dict[str, Any], action_id: str) -> TriagePlan:
    """Map a triage action to a plan. Does not touch the filesystem."""
    original = Path(card["original"])
    conflict = Path(card["conflict"])
    first, second = card["hosts"]
    if action_id == MERGE_AI_ACTION:
        return TriagePlan(keep=None, discard=None, merge_inputs=(original, conflict))
    versions = {first: original, second: conflict}
    if not action_id.startswith(KEEP_PREFIX):
        raise ValueError(f"unknown triage action {action_id!r}")
    host = action_id.removeprefix(KEEP_PREFIX)
    if host not in versions:
        raise ValueError(f"host {host!r} is not part of this conflict")
    kept = versions[host]
    other = conflict if kept == original else original
    return TriagePlan(keep=kept, discard=other, merge_inputs=())
