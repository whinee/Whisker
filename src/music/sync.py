"""Incremental rsync synchronization for downloaded FLAC tracks to mobile phone node 205 (tapas-aoi-neko)."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

Runner = Callable[[list[str]], subprocess.CompletedProcess[str]]

TARGET_205_HOST = "tapas-aoi-neko.local"
TARGET_205_PATH = "/storage/emulated/0/systems/Music"
TARGET_205_NODE = 205
DEFAULT_TIMEOUT_S = 15.0


def default_runner(
    argv: list[str], timeout: float = DEFAULT_TIMEOUT_S
) -> subprocess.CompletedProcess[str]:
    """Execute command without shell with timeout protection."""
    try:
        return subprocess.run(
            argv, capture_output=True, text=True, check=False, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(
            argv, returncode=124, stdout="", stderr="command timed out"
        )


def build_sync_to_205_command(
    file_path: Path,
    target_host: str = TARGET_205_HOST,
    target_path: str = TARGET_205_PATH,
    method: str = "rsync",
) -> list[str]:
    """Build argv to sync a single FLAC track to device 205 (tapas-aoi-neko)."""
    if method == "adb":
        return ["adb", "push", str(file_path), f"{target_path}/"]
    return ["rsync", "-avz", str(file_path), f"{target_host}:{target_path}/"]


def build_incremental_rsync_command(
    source_path: Path,
    target_host: str = TARGET_205_HOST,
    target_path: str = TARGET_205_PATH,
    *,
    partial: bool = True,
    update: bool = True,
    include_flac_only: bool = False,
) -> list[str]:
    """Build argv for incremental rsync synchronization of directory or file to node 205."""
    argv = ["rsync", "-avz"]
    if partial:
        argv.append("--partial")
    if update:
        argv.append("--update")
    if include_flac_only:
        argv.extend(["--include=*/", "--include=*.flac", "--exclude=*"])
    src_str = str(source_path)
    if source_path.is_dir() and not src_str.endswith("/"):
        src_str += "/"
    argv.extend([src_str, f"{target_host}:{target_path}/"])
    return argv


def sync_to_205(
    file_path: Path,
    *,
    runner: Runner = default_runner,
    target_host: str = TARGET_205_HOST,
    target_path: str = TARGET_205_PATH,
    method: str = "rsync",
) -> bool:
    """Sync a single file to device 205 (tapas-aoi-neko). Returns True on success."""
    cmd = build_sync_to_205_command(file_path, target_host, target_path, method=method)
    try:
        result = runner(cmd)
        return result.returncode == 0
    except (subprocess.SubprocessError, OSError):
        return False


def incremental_sync_flac(
    source_dir: Path,
    *,
    runner: Runner = default_runner,
    target_host: str = TARGET_205_HOST,
    target_path: str = TARGET_205_PATH,
) -> bool:
    """Incrementally sync directory of FLAC tracks to node 205 via rsync."""
    cmd = build_incremental_rsync_command(
        source_dir,
        target_host=target_host,
        target_path=target_path,
        include_flac_only=True,
    )
    try:
        result = runner(cmd)
        return result.returncode == 0
    except (subprocess.SubprocessError, OSError):
        return False


def sync_pending_tracks(
    tracker: Any,
    *,
    runner: Runner = default_runner,
    target_host: str = TARGET_205_HOST,
    target_path: str = TARGET_205_PATH,
) -> list[str]:
    """Sync all tracks currently pending in tracker sync_queue to node 205."""
    synced: list[str] = []
    items = tracker.staging_list()
    for item in items:
        track_id = str(item.get("track_id") or "")
        file_path_str = str(item.get("file_path") or "")
        if not track_id or not file_path_str:
            continue
        p = Path(file_path_str)
        if not p.exists():
            tracker.mark_synced(track_id)
            continue
        if sync_to_205(
            p, runner=runner, target_host=target_host, target_path=target_path
        ):
            tracker.mark_synced(track_id)
            synced.append(file_path_str)
    return synced
