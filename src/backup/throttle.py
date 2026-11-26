"""Backup throttle state and pure decision logic for the Whisker backup governor.

Modes set by the operator with ``whisker backup throttle <on|off|pause>``:

- ``on``: governor throttles the backup job while the user is active or load is high.
- ``off``: governor never throttles; the job runs at full priority.
- ``pause``: backup job refuses to start and a running job is stopped.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

Mode = Literal["on", "off", "pause"]
Action = Literal["full", "throttle", "pause"]

VALID_MODES: frozenset[str] = frozenset({"on", "off", "pause"})
DEFAULT_STATE_DIR = Path("/var/lib/whisker-backup")
ACTIVE_IDLE_MS = 60_000
LOAD_RATIO_LIMIT = 0.40
STATE_FILE = "mode"


def state_dir() -> Path:
    """Return the state directory, overridable with WHISKER_BACKUP_STATE_DIR."""
    return Path(os.environ.get("WHISKER_BACKUP_STATE_DIR", DEFAULT_STATE_DIR))


def read_mode(directory: Path | None = None) -> Mode:
    """Return the stored mode, defaulting to ``on`` when unset or unreadable."""
    path = (directory or state_dir()) / STATE_FILE
    try:
        value = path.read_text(encoding="utf-8").strip()
    except OSError:
        return "on"
    return value if value in VALID_MODES else "on"  # type: ignore[return-value]


def write_mode(mode: str, directory: Path | None = None) -> Path:
    """Store a validated mode and return the state file path."""
    if mode not in VALID_MODES:
        raise ValueError(
            f"Invalid throttle mode '{mode}'. Allowed: {sorted(VALID_MODES)}"
        )
    base = directory or state_dir()
    base.mkdir(parents=True, exist_ok=True)
    path = base / STATE_FILE
    path.write_text(mode + "\n", encoding="utf-8")
    return path


def decide(mode: str, idle_ms: int | None, load_ratio: float) -> Action:
    """Map mode, user idle time, and load ratio to a job action.

    ``idle_ms`` is None when xprintidle is unavailable. In that case only the
    load signal applies. ``load_ratio`` is 1-minute load divided by CPU count.
    """
    if mode == "pause":
        return "pause"
    if mode == "off":
        return "full"
    user_active = idle_ms is not None and idle_ms < ACTIVE_IDLE_MS
    if user_active or load_ratio > LOAD_RATIO_LIMIT:
        return "throttle"
    return "full"
