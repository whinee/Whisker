"""Deterministic conflict handling: rename, ntfy alert, and triage cards."""

from __future__ import annotations

import difflib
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


class TriageCard(dict[str, Any]):
    """WhiskerWork 5-minute conflict triage card model.

    Inherits from dict to ensure 100% compatibility with existing dict-based
    consumers, while exposing typed properties and a `.resolve(action)` method.
    """

    def __init__(
        self,
        card_id: str,
        original: Path | str,
        conflict: Path | str,
        hosts: tuple[str, str] | list[str],
        diff: list[str],
        actions: list[dict[str, str]],
    ) -> None:
        super().__init__(
            card_id=card_id,
            original=str(original),
            conflict=str(conflict),
            hosts=list(hosts),
            diff=diff,
            actions=actions,
        )

    @property
    def card_id(self) -> str:
        return str(self["card_id"])

    @property
    def original(self) -> Path:
        return Path(self["original"])

    @property
    def conflict(self) -> Path:
        return Path(self["conflict"])

    @property
    def hosts(self) -> list[str]:
        return list(self["hosts"])

    @property
    def diff(self) -> list[str]:
        return list(self["diff"])

    @property
    def actions(self) -> list[dict[str, str]]:
        return list(self["actions"])

    def resolve(self, action: str) -> TriagePlan:
        """Resolve this triage card using the given action label or id."""
        return resolve_triage(self, action)


ConflictCard = TriageCard


def side_by_side_diff(original: Path, conflict: Path) -> list[str]:
    """Return a unified diff of the two copies, or [] when either is not readable text."""
    try:
        old = original.read_text(encoding="utf-8").splitlines(keepends=True)
        new = conflict.read_text(encoding="utf-8").splitlines(keepends=True)
    except (OSError, UnicodeDecodeError):
        return []
    return list(
        difflib.unified_diff(old, new, fromfile=original.name, tofile=conflict.name)
    )


def build_triage_card(
    original: Path, conflict: Path, hosts: tuple[str, str] = ("204", "200")
) -> TriageCard:
    """Build a WhiskerWork triage card for one conflict pair.

    `hosts` is (host that owns `original`, host that produced `conflict`).
    The card carries the diff so the side-by-side view needs no second read.
    """
    digest = hashlib.sha256(conflict.name.encode("utf-8")).hexdigest()[:12]
    first, second = hosts
    return TriageCard(
        card_id=digest,
        original=original,
        conflict=conflict,
        hosts=hosts,
        diff=side_by_side_diff(original, conflict),
        actions=[
            {"id": f"{KEEP_PREFIX}{first}", "label": f"Keep {first}"},
            {"id": f"{KEEP_PREFIX}{second}", "label": f"Keep {second}"},
            {"id": MERGE_AI_ACTION, "label": "Merge with AI"},
        ],
    )


def handle_conflict(
    original: Path,
    copy: Path,
    host: str,
    now: datetime,
    *,
    hosts: tuple[str, str] = ("204", "200"),
    ntfy_base_url: str | None = None,
    ntfy_topic: str = "whisker-sync",
    opener: Callable[..., Any] = urllib.request.urlopen,
) -> TriageCard:
    """Rename the conflicting copy, alert ntfy, and return the triage card.

    Never overwrites: rename_conflict raises FileExistsError on a name collision.
    The ntfy alert is sent only when `ntfy_base_url` is set.
    """
    renamed = rename_conflict(copy, host, now)
    if ntfy_base_url:
        send_ntfy(
            ntfy_base_url,
            ntfy_topic,
            title=f"Sync conflict: {original.name}",
            message=f"{original.name} conflicted. Kept both copies; triage in WhiskerWork.",
            opener=opener,
        )
    return build_triage_card(original, renamed, hosts)


def resolve_triage(card: dict[str, Any], action_id: str) -> TriagePlan:
    """Map a triage action to a plan. Does not touch the filesystem.

    Accepts action by id (e.g. 'keep:204', 'keep:200', 'merge_ai')
    or by human label (e.g. 'Keep 204', 'Keep 200', 'Merge with AI').
    """
    original = Path(card["original"])
    conflict = Path(card["conflict"])
    first, second = card["hosts"]
    versions = {first: original, second: conflict}

    act = action_id.strip()
    if act == MERGE_AI_ACTION or act.lower() in {"merge with ai", "merge_ai"}:
        return TriagePlan(keep=None, discard=None, merge_inputs=(original, conflict))

    for item in card.get("actions", []):
        if item.get("label", "").lower() == act.lower():
            act = item.get("id", act)
            break

    if act.lower().startswith("keep "):
        host = act[5:].strip()
    elif act.startswith(KEEP_PREFIX):
        host = act.removeprefix(KEEP_PREFIX).strip()
    else:
        raise ValueError(f"unknown triage action {action_id!r}")

    if host not in versions:
        raise ValueError(f"host {host!r} is not part of this conflict")
    kept = versions[host]
    other = conflict if kept == original else original
    return TriagePlan(keep=kept, discard=other, merge_inputs=())
