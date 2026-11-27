"""MPRIS2 control through playerctl for YouTube Music, Spotify Web and Jellyfin."""

from __future__ import annotations

import io
import random
import struct
import subprocess
import wave
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .downloader import purge_file, purge_from_205
from .sync import TARGET_205_HOST, TARGET_205_PATH

Runner = Callable[[list[str]], subprocess.CompletedProcess[str]]

try:
    from gi.repository import GLib  # type: ignore
except (ImportError, ModuleNotFoundError):

    class _GLib:
        class Error(Exception):
            """GLib Error placeholder."""

    GLib = _GLib()

try:
    from dbus.exceptions import DBusException  # type: ignore
except (ImportError, ModuleNotFoundError):

    class DBusException(Exception):  # type: ignore
        """DBus Exception placeholder."""


# Substrings matched against the MPRIS player name (playerctl -l).
SOURCE_PLAYERS: dict[str, str] = {
    "youtube_music": "chromium",
    "spotify_web": "chromium",
    "jellyfin": "jellyfin",
}


def default_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
    """Run a command without a shell."""
    return subprocess.run(argv, capture_output=True, text=True, check=False)


class PlayerNotFoundError(FileNotFoundError):
    """Raised when playerctl or audio playback dependency is not found."""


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


class PlaybackMonitor:
    """Tracks playback position and track length via playerctl/D-Bus, logging tracks played >= 50% threshold."""

    def __init__(
        self,
        player: PlayerCtl | None = None,
        tracker: Any = None,
        threshold: float = 0.5,
        on_played: Callable[[str, str, float, float], None] | None = None,
    ) -> None:
        self.player = player
        self.tracker = tracker
        self.threshold = threshold
        self.on_played = on_played
        self.current_track_id: str | None = None
        self.current_duration_s: float = 0.0
        self.current_max_position_s: float = 0.0
        self.logged_for_current: bool = False

    def build_monitor_command(self, player: str = "") -> list[str]:
        """Build argv for playerctl D-Bus monitor following metadata changes."""
        fmt = "{{playerName}}\t{{mpris:trackid}}\t{{title}}\t{{artist}}\t{{mpris:length}}\t{{position}}\t{{status}}\t{{xesam:url}}"
        cmd = ["playerctl"]
        p = player or (self.player._source if self.player else "")
        if p:
            cmd.extend(["--player", p])
        cmd.extend(["--follow", "metadata", "--format", fmt])
        return cmd

    def update(self, now: NowPlaying | None = None) -> bool:
        """Process current track position; return True if track just reached >= 50% threshold and was logged."""
        if now is None and self.player is not None:
            now = self.player.now_playing()
        if now is None:
            return False
        if not now.track_id:
            self.current_track_id = None
            self.logged_for_current = False
            return False

        if now.track_id != self.current_track_id:
            self.current_track_id = now.track_id
            self.current_duration_s = now.duration_s
            self.current_max_position_s = now.position_s
            self.logged_for_current = False
        else:
            self.current_max_position_s = max(
                self.current_max_position_s, now.position_s
            )

        if (
            not self.logged_for_current
            and self.current_duration_s > 0
            and self.current_max_position_s >= self.threshold * self.current_duration_s
        ):
            self.logged_for_current = True
            if self.tracker is not None:
                self.tracker.record_listen(
                    now.track_id,
                    now.player,
                    self.current_duration_s,
                    self.current_max_position_s,
                    title=now.title,
                    artist=now.artist,
                )
            if self.on_played is not None:
                self.on_played(
                    now.track_id,
                    now.player,
                    self.current_duration_s,
                    self.current_max_position_s,
                )
            return True
        return False

    def poll_once(self) -> bool:
        """Poll active player once and evaluate 50% playback threshold."""
        return self.update()


def dislike_purge(
    track_id: str,
    tracker: Any,
    library_dir: Path | None = None,
    runner: Runner = default_runner,
    target_host: str = TARGET_205_HOST,
    target_path: str = TARGET_205_PATH,
) -> bool:
    """Dislike purge: immediately delete audio file and blacklist track ID."""
    old_file = tracker.dislike(track_id)
    if old_file:
        purge_file(Path(old_file))
    if library_dir is not None:
        local_flac = library_dir / f"{track_id}.flac"
        if local_flac.exists():
            purge_file(local_flac)
    purge_from_205(
        track_id,
        runner=runner,
        target_host=target_host,
        target_path=target_path,
    )
    return True


def generate_brown_noise_pcm(
    duration_s: float = 1.0,
    sample_rate: int = 44100,
    amplitude: float = 0.5,
) -> bytes:
    """Generate 16-bit mono PCM brown noise WAV bytes with a leaky integrator."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        val = 0.0
        frames = bytearray()
        total_samples = int(sample_rate * duration_s)
        for _ in range(total_samples):
            white = random.uniform(-1.0, 1.0)
            val = (val + (0.02 * white)) / 1.02
            clamped = max(-1.0, min(1.0, val * amplitude * 3.5))
            sample = int(clamped * 32767)
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(frames)
    return buf.getvalue()


class BrownNoiseGenerator:
    """Ambient brown noise generator loop for deep focus sessions."""

    def __init__(self, runner: Runner = default_runner) -> None:
        self.runner = runner
        self._proc: subprocess.Popen[str] | None = None

    def build_command(
        self,
        duration_s: float | None = None,
        amplitude: float = 0.5,
        sample_rate: int = 44100,
        output: str = "-",
        format_: str = "pulse",
    ) -> list[str]:
        """Build ffmpeg command to generate and stream brown noise."""
        filter_expr = f"anoisesrc=c=brown:r={sample_rate}:a={amplitude}"
        if duration_s is not None and duration_s > 0:
            filter_expr = (
                f"anoisesrc=d={duration_s}:c=brown:r={sample_rate}:a={amplitude}"
            )
        cmd = ["ffmpeg", "-re", "-f", "lavfi", "-i", filter_expr]
        if format_:
            cmd.extend(["-f", format_])
        cmd.append(output)
        return cmd

    def generate_file(
        self,
        output_path: Path | str,
        duration_s: float = 10.0,
        amplitude: float = 0.5,
        sample_rate: int = 44100,
    ) -> Path:
        """Render brown noise audio to a local WAV/audio file."""
        p = Path(output_path)
        cmd = [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"anoisesrc=d={duration_s}:c=brown:r={sample_rate}:a={amplitude}",
            str(p),
        ]
        try:
            res = self.runner(cmd)
            if res.returncode != 0 and not p.exists():
                data = generate_brown_noise_pcm(
                    duration_s=duration_s, sample_rate=sample_rate, amplitude=amplitude
                )
                p.write_bytes(data)
        except FileNotFoundError:
            if not p.exists():
                data = generate_brown_noise_pcm(
                    duration_s=duration_s, sample_rate=sample_rate, amplitude=amplitude
                )
                p.write_bytes(data)
        return p

    def is_running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def start(
        self,
        duration_s: float | None = None,
        amplitude: float = 0.5,
        popen_fn: Any = subprocess.Popen,
    ) -> bool:
        """Start ambient brown noise loop in background."""
        if self.is_running():
            return True
        cmd = self.build_command(duration_s=duration_s, amplitude=amplitude)
        try:
            self._proc = popen_fn(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            return True
        except (OSError, FileNotFoundError):
            return False

    def stop(self) -> bool:
        """Stop ambient brown noise loop."""
        if self._proc is not None:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=2.0)
            except (OSError, subprocess.TimeoutExpired):
                self._proc.kill()
            finally:
                self._proc = None
            return True
        return False


class PlayerCtl:
    """Thin playerctl wrapper. Every call is one argv list, never a shell string."""

    def __init__(
        self,
        runner: Runner = default_runner,
        source: str = "",
        raise_on_missing: bool = False,
    ) -> None:
        self._run = runner
        self._source = source
        self._raise_on_missing = raise_on_missing
        self._brown_noise = BrownNoiseGenerator(runner=runner)

    def _argv(self, *args: str) -> list[str]:
        base = ["playerctl"]
        if self._source:
            base += ["--player", self._source]
        return base + list(args)

    def _run_with_retry(
        self,
        argv: list[str],
        max_retries: int = 2,
        delay: float = 0.01,
    ) -> subprocess.CompletedProcess[str] | None:
        """Execute runner with retry loop catching GLib.Error, DBusException, and SubprocessError."""
        import time

        for attempt in range(max_retries + 1):
            try:
                return self._run(argv)
            except FileNotFoundError as err:
                if self._raise_on_missing:
                    raise PlayerNotFoundError(
                        "playerctl binary not found in PATH"
                    ) from err
                return None
            except (GLib.Error, DBusException, subprocess.SubprocessError, OSError):
                if attempt < max_retries:
                    time.sleep(delay)
                    continue
                return None
        return None

    def _text(self, *args: str) -> str | None:
        result = self._run_with_retry(self._argv(*args))
        if result is not None and result.returncode == 0:
            return result.stdout.strip()
        return None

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
            return (
                offset_s if self._text("position", str(offset_s)) is not None else None
            )
        raw = self._text("position")
        if raw is not None:
            try:
                return float(raw)
            except ValueError:
                return None
        return None

    def list_players(self) -> list[str]:
        """List active MPRIS players via playerctl -l."""
        result = self._run_with_retry(["playerctl", "-l"])
        if result is not None and result.returncode == 0 and result.stdout.strip():
            return [p.strip() for p in result.stdout.strip().splitlines() if p.strip()]
        return []

    def now_playing(self) -> NowPlaying | None:
        """Read metadata for the active player. Returns None when nothing plays."""
        fmt = "{{playerName}}\t{{mpris:trackid}}\t{{title}}\t{{artist}}\t{{mpris:length}}\t{{position}}\t{{status}}\t{{xesam:url}}"
        raw = self._text("metadata", "--format", fmt)
        if not raw:
            return None
        line = raw.strip().splitlines()[0] if raw.strip() else ""
        if not line:
            return None
        parts = line.split("\t")
        url = ""
        if len(parts) == 8:
            player, track_id, title, artist, length_us, position_us, status, url = parts
        elif len(parts) == 7:
            player, track_id, title, artist, length_us, position_us, status = parts
        else:
            return None
        try:
            duration_s = _micro_to_s(length_us)
            position_s = _micro_to_s(position_us)
        except (ValueError, TypeError):
            return None
        return NowPlaying(
            player=player,
            track_id=track_id,
            title=title,
            artist=artist,
            duration_s=duration_s,
            position_s=position_s,
            status=status,
            url=url,
        )

    def build_monitor_command(self) -> list[str]:
        """Build playerctl command to follow player D-Bus metadata changes."""
        return PlaybackMonitor(player=self).build_monitor_command()

    def create_monitor(
        self,
        tracker: Any = None,
        threshold: float = 0.5,
        on_played: Callable[[str, str, float, float], None] | None = None,
    ) -> PlaybackMonitor:
        """Create a PlaybackMonitor attached to this player."""
        return PlaybackMonitor(
            player=self, tracker=tracker, threshold=threshold, on_played=on_played
        )

    def dislike_purge(
        self,
        track_id: str | None = None,
        tracker: Any = None,
        library_dir: Path | None = None,
    ) -> bool:
        """Purge audio file and blacklist track ID."""
        target_id = track_id
        if not target_id:
            current = self.now_playing()
            if current and current.track_id:
                target_id = current.track_id
        if not target_id or tracker is None:
            return False
        return dislike_purge(
            target_id, tracker, library_dir=library_dir, runner=self._run
        )

    def start_brown_noise(
        self,
        duration_s: float | None = None,
        amplitude: float = 0.5,
        popen_fn: Any = subprocess.Popen,
    ) -> bool:
        """Start ambient brown noise generator loop for deep focus sessions."""
        return self._brown_noise.start(
            duration_s=duration_s, amplitude=amplitude, popen_fn=popen_fn
        )

    def stop_brown_noise(self) -> bool:
        """Stop ambient brown noise loop."""
        return self._brown_noise.stop()

    def is_brown_noise_running(self) -> bool:
        """Check if ambient brown noise loop is currently running."""
        return self._brown_noise.is_running()


def _micro_to_s(value: str) -> float:
    return float(value) / 1_000_000
