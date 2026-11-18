"""Background FLAC acquisition with yt-dlp and SponsorBlock trimming."""

from __future__ import annotations

import re
import shlex
import subprocess
from collections.abc import Callable
from pathlib import Path

from .db import PlayTracker

Runner = Callable[[list[str]], subprocess.CompletedProcess[str]]

SPONSORBLOCK_CATEGORIES = "intro,outro,music_offtopic"
AUDIO_FORMAT = "flac"
TARGET_205_HOST = "tapas-aoi-neko.local"
TARGET_205_PATH = "/storage/emulated/0/systems/Music"

SAFE_TRACK_ID_RE = re.compile(r"^(?!.*\.\.)[a-zA-Z0-9_\-\.:]+$")


def validate_track_id(track_id: str) -> None:
    """Validate track identifier. One path component: alphanumerics, hyphens, colons, dots, no slashes or traversal."""
    if not track_id or not SAFE_TRACK_ID_RE.match(track_id):
        raise ValueError(f"unsafe track id: {track_id!r}")


YT_DLP_TIMEOUT_S = 600.0
DEFAULT_TIMEOUT_S = 15.0


def default_runner(argv: list[str], timeout: float | None = None) -> subprocess.CompletedProcess[str]:
    """Run a command without a shell. yt-dlp gets a long timeout (FLAC + SponsorBlock); others stay at 15 s."""
    if timeout is None:
        timeout = YT_DLP_TIMEOUT_S if argv[0] == "yt-dlp" else DEFAULT_TIMEOUT_S
    try:
        return subprocess.run(argv, capture_output=True, text=True, check=False, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(argv, returncode=124, stdout="", stderr="command timed out")


def build_download_command(
    url: str, library_dir: Path, track_id: str, cookies: Path | None = None
) -> list[str]:
    """Build the yt-dlp argv for one track. The track id is an output name, not a path."""
    validate_track_id(track_id)
    argv = [
        "yt-dlp",
        "--no-playlist",
        "--no-progress",
        "--extract-audio",
        "--audio-format",
        AUDIO_FORMAT,
        "--audio-quality",
        "0",
        "--embed-metadata",
        "--embed-thumbnail",
        "--sponsorblock-remove",
        SPONSORBLOCK_CATEGORIES,
        "--paths",
        str(library_dir),
        "--output",
        f"{track_id}.%(ext)s",
    ]
    if cookies is not None:
        argv += ["--cookies", str(cookies)]
    argv.append(url)
    return argv


def download_track(
    url: str,
    library_dir: Path,
    track_id: str,
    *,
    runner: Runner = default_runner,
    cookies: Path | None = None,
) -> Path | None:
    """Download one track as FLAC. Returns the file path, or None on failure."""
    library_dir.mkdir(parents=True, exist_ok=True)
    result = runner(build_download_command(url, library_dir, track_id, cookies))
    if result.returncode != 0:
        return None
    target = library_dir / f"{track_id}.{AUDIO_FORMAT}"
    return target if target.exists() else None


def purge_file(path: Path) -> bool:
    """Delete a downloaded file. Returns True if something was removed."""
    try:
        path.unlink()
    except FileNotFoundError:
        return False
    return True


def build_sync_to_205_command(
    file_path: Path,
    target_host: str = TARGET_205_HOST,
    target_path: str = TARGET_205_PATH,
    method: str = "rsync",
) -> list[str]:
    """Build argv to sync a downloaded FLAC file to device 205 (tapas-aoi-neko)."""
    if method == "adb":
        return ["adb", "push", str(file_path), f"{target_path}/"]
    return ["rsync", "-avz", str(file_path), f"{target_host}:{target_path}/"]


def sync_to_205(
    file_path: Path,
    *,
    runner: Runner = default_runner,
    target_host: str = TARGET_205_HOST,
    target_path: str = TARGET_205_PATH,
    method: str = "rsync",
) -> bool:
    """Sync a file to device 205 (tapas-aoi-neko). Returns True on success."""
    cmd = build_sync_to_205_command(file_path, target_host, target_path, method=method)
    result = runner(cmd)
    return result.returncode == 0


def build_purge_from_205_command(
    track_id: str,
    target_host: str = TARGET_205_HOST,
    target_path: str = TARGET_205_PATH,
    method: str = "ssh",
    connect_timeout: int = 5,
) -> list[str]:
    """Build argv to purge a file from device 205 (tapas-aoi-neko) with SSH timeout guard."""
    validate_track_id(track_id)
    remote_path = f"{target_path}/{track_id}.{AUDIO_FORMAT}"
    if method == "adb":
        return ["adb", "shell", "rm", "-f", remote_path]
    return [
        "ssh",
        "-o",
        f"ConnectTimeout={connect_timeout}",
        "-o",
        "BatchMode=yes",
        target_host,
        f"rm -f {shlex.quote(remote_path)}",
    ]


def purge_from_205(
    track_id: str,
    *,
    runner: Runner = default_runner,
    target_host: str = TARGET_205_HOST,
    target_path: str = TARGET_205_PATH,
    method: str = "ssh",
) -> bool:
    """Purge a track file from device 205 (tapas-aoi-neko). Returns True on success."""
    cmd = build_purge_from_205_command(track_id, target_host, target_path, method=method)
    result = runner(cmd)
    return result.returncode == 0


class WhiskerMusic:
    """Coordinates play tracking, FLAC offline acquisition, sync to 205, and dislike purge."""

    def __init__(
        self,
        tracker: PlayTracker,
        library_dir: Path,
        *,
        runner: Runner = default_runner,
        target_205_host: str = TARGET_205_HOST,
        target_205_path: str = TARGET_205_PATH,
    ) -> None:
        self.tracker = tracker
        self.library_dir = library_dir
        self.runner = runner
        self.target_205_host = target_205_host
        self.target_205_path = target_205_path

    def on_listen(
        self,
        track_id: str,
        source: str,
        duration_s: float,
        listened_s: float,
        *,
        url: str | None = None,
        skipped: bool = False,
        thumbs_down: bool = False,
        title: str = "",
        artist: str = "",
    ) -> bool:
        """Handle a listen event. Dislike triggers purge; 3rd listen >= 50% triggers FLAC download and sync."""
        if thumbs_down:
            self.on_dislike(track_id, source=source)
            return False

        counted = self.tracker.record_listen(
            track_id,
            source,
            duration_s,
            listened_s,
            skipped=skipped,
            thumbs_down=thumbs_down,
            title=title,
            artist=artist,
        )
        if counted and self.tracker.should_download(track_id) and url:
            self.download_and_sync(track_id, url)
        return counted

    def on_like(self, track_id: str, url: str | None = None, source: str = "unknown") -> bool:
        """Handle Like event: marks liked and immediately triggers FLAC download and sync to 205."""
        self.tracker.set_liked(track_id, True, source=source)
        if self.tracker.should_download(track_id) and url:
            return self.download_and_sync(track_id, url) is not None
        return True

    def on_dislike(self, track_id: str, source: str = "unknown") -> bool:
        """Handle Dislike event: purges local file, purges from 205, and adds to permanent disliked_tracks blacklist."""
        old_file = self.tracker.blacklist(track_id, source=source)
        local_purged = False
        if old_file:
            local_purged = purge_file(Path(old_file))
        purge_from_205(
            track_id,
            runner=self.runner,
            target_host=self.target_205_host,
            target_path=self.target_205_path,
        )
        return local_purged

    def download_and_sync(self, track_id: str, url: str) -> Path | None:
        """Acquire track as FLAC via yt-dlp + SponsorBlock, record download, and sync to 205."""
        path = download_track(url, self.library_dir, track_id, runner=self.runner)
        if path is not None:
            self.tracker.mark_downloaded(track_id, str(path))
            synced = sync_to_205(
                path,
                runner=self.runner,
                target_host=self.target_205_host,
                target_path=self.target_205_path,
            )
            if synced:
                self.tracker.mark_synced(track_id)
            return path
        return None

    def staging_list(self) -> list[dict[str, object]]:
        """Return full staging queue records for phone 205 sync."""
        return self.tracker.staging_list()

    def sync_pending(self) -> list[str]:
        """Sync any pending files in sync_queue to 205. Matches by exact track_id and cleans missing files."""
        synced: list[str] = []
        for item in self.tracker.staging_list():
            track_id = str(item.get("track_id") or "")
            file_path_str = str(item.get("file_path") or "")
            if not track_id or not file_path_str:
                continue
            p = Path(file_path_str)
            if not p.exists():
                # Clean up missing file record so it does not loop indefinitely
                self.tracker.mark_synced(track_id)
                continue
            if sync_to_205(
                p,
                runner=self.runner,
                target_host=self.target_205_host,
                target_path=self.target_205_path,
            ):
                self.tracker.mark_synced(track_id)
                synced.append(file_path_str)
        return synced
