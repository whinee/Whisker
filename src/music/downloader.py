"""Background FLAC acquisition with yt-dlp and SponsorBlock trimming."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path

Runner = Callable[[list[str]], subprocess.CompletedProcess[str]]

SPONSORBLOCK_CATEGORIES = "intro,outro"
AUDIO_FORMAT = "flac"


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
