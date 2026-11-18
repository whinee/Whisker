"""MPRIS2 control through playerctl for YouTube Music, Spotify Web and Jellyfin."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass

Runner = Callable[[list[str]], subprocess.CompletedProcess[str]]

# Substrings matched against the MPRIS player name (playerctl -l).
SOURCE_PLAYERS: dict[str, str] = {
    "youtube_music": "chromium",
    "spotify_web": "chromium",
    "jellyfin": "jellyfin",
}


def default_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
    """Run a command without a shell."""
    return subprocess.run(argv, capture_output=True, text=True, check=False)


@dataclass(frozen=True)
class NowPlaying:
    player: str
    track_id: str
    title: str
    artist: str
    duration_s: float
    position_s: float
    status: str
    url: str = ""


class PlayerCtl:
    """Thin playerctl wrapper. Every call is one argv list, never a shell string."""

    def __init__(self, runner: Runner = default_runner, source: str = "") -> None:
        self._run = runner
        self._source = source

    def _argv(self, *args: str) -> list[str]:
        base = ["playerctl"]
        if self._source:
            base += ["--player", self._source]
        return base + list(args)

    def _text(self, *args: str) -> str | None:
        result = self._run(self._argv(*args))
        return result.stdout.strip() if result.returncode == 0 else None

    def play_pause(self) -> bool:
        return self._text("play-pause") is not None

    def play(self) -> bool:
        return self._text("play") is not None

    def pause(self) -> bool:
        return self._text("pause") is not None

    def stop(self) -> bool:
        return self._text("stop") is not None

    def next(self) -> bool:
        return self._text("next") is not None

    def previous(self) -> bool:
        return self._text("previous") is not None

    def status(self) -> str | None:
        return self._text("status")

    def volume(self, level: float | None = None) -> float | None:
        """Get or set player volume (0.0 to 1.0)."""
        if level is not None:
            return level if self._text("volume", f"{level:.2f}") is not None else None
        raw = self._text("volume")
        if raw is not None:
            try:
                return float(raw)
            except ValueError:
                return None
        return None

    def volume_up(self, delta: float = 0.05) -> bool:
        """Increase volume by delta."""
        return self._text("volume", f"{delta:+}") is not None

    def volume_down(self, delta: float = 0.05) -> bool:
        """Decrease volume by delta."""
        return self._text("volume", f"{-abs(delta):+}") is not None

    def position(self, offset_s: float | None = None) -> float | None:
        """Get current position in seconds, or seek to offset_s."""
        if offset_s is not None:
            return offset_s if self._text("position", str(offset_s)) is not None else None
        raw = self._text("position")
        if raw is not None:
            try:
                return float(raw)
            except ValueError:
                return None
        return None

    def list_players(self) -> list[str]:
        """List active MPRIS players via playerctl -l."""
        result = self._run(["playerctl", "-l"])
        if result.returncode == 0 and result.stdout.strip():
            return [p.strip() for p in result.stdout.strip().splitlines() if p.strip()]
        return []

    def now_playing(self) -> NowPlaying | None:
        """Read metadata for the active player. Returns None when nothing plays."""
        fmt = "{{playerName}}\t{{mpris:trackid}}\t{{title}}\t{{artist}}\t{{mpris:length}}\t{{position}}\t{{status}}\t{{xesam:url}}"
        raw = self._text("metadata", "--format", fmt)
        if not raw:
            return None
        parts = raw.split("\t")
        url = ""
        if len(parts) == 8:
            player, track_id, title, artist, length_us, position_us, status, url = parts
        elif len(parts) == 7:
            player, track_id, title, artist, length_us, position_us, status = parts
        else:
            return None
        return NowPlaying(
            player=player,
            track_id=track_id,
            title=title,
            artist=artist,
            duration_s=_micro_to_s(length_us),
            position_s=_micro_to_s(position_us),
            status=status,
            url=url,
        )


def _micro_to_s(value: str) -> float:
    try:
        return int(value) / 1_000_000
    except ValueError:
        return 0.0
