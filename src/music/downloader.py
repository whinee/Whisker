"""Background FLAC acquisition with yt-dlp and SponsorBlock trimming."""

from __future__ import annotations

import shlex
import subprocess
from collections.abc import Callable
from pathlib import Path

from .db import PlayTracker

Runner = Callable[[list[str]], subprocess.CompletedProcess[str]]

SPONSORBLOCK_CATEGORIES = "intro,outro"
AUDIO_FORMAT = "flac"
TARGET_205_HOST = "tapas-aoi-neko.local"
TARGET_205_PATH = "/storage/emulated/0/Music"


def default_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
    """Run a command without a shell. Arguments are passed as a list."""
    return subprocess.run(argv, capture_output=True, text=True, check=False)


def build_download_command(
    url: str, library_dir: Path, track_id: str, cookies: Path | None = None
) -> list[str]:
    """Build the yt-dlp argv for one track. The track id is an output name, not a path."""
    if not track_id.replace("-", "").replace("_", "").isalnum():
        raise ValueError(f"unsafe track id: {track_id!r}")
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
) -> list[str]:
    """Build argv to purge a file from device 205 (tapas-aoi-neko)."""
    if not track_id.replace("-", "").replace("_", "").isalnum():
        raise ValueError(f"unsafe track id: {track_id!r}")
    remote_path = f"{target_path}/{track_id}.{AUDIO_FORMAT}"
    if method == "adb":
        return ["adb", "shell", "rm", "-f", remote_path]
    return ["ssh", target_host, f"rm -f {shlex.quote(remote_path)}"]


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
        """Sync any pending files in sync_queue to 205."""
        synced: list[str] = []
        for file_path_str in self.tracker.pending_sync():
            p = Path(file_path_str)
            if p.exists():
                track_id = p.stem
                if sync_to_205(
                    p,
                    runner=self.runner,
                    target_host=self.target_205_host,
                    target_path=self.target_205_path,
                ):
                    self.tracker.mark_synced(track_id)
                    synced.append(file_path_str)
        return synced
