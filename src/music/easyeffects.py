"""EasyEffects preset switcher driven by the default PipeWire/PulseAudio sink."""

from __future__ import annotations

import contextlib
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

Runner = Callable[[list[str]], subprocess.CompletedProcess[str]]


class OutputKind(str, Enum):
    HEADPHONES = "headphones"
    SPEAKERS = "speakers"


DEFAULT_PRESETS: dict[OutputKind, str] = {
    OutputKind.HEADPHONES: "IEM-Preset",
    OutputKind.SPEAKERS: "Speaker-Preset",
}
DEFAULT_HEADPHONE_MARKERS: tuple[str, ...] = (
    "bluez",
    "headphone",
    "headphones",
    "iem",
    "analog-output-headphones",
)


def default_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
    """Run a command without a shell."""
    return subprocess.run(argv, capture_output=True, text=True, check=False)


def classify_sink(sink_name: str, headphone_markers: tuple[str, ...]) -> OutputKind:
    """Headphone and IEM sinks match by a configured substring. Everything else is speakers."""
    lowered = sink_name.lower()
    if any(marker.lower() in lowered for marker in headphone_markers):
        return OutputKind.HEADPHONES
    return OutputKind.SPEAKERS


@dataclass
class EffectsSwitcher:
    """Loads one EasyEffects preset per output kind.

    `headphone_markers` are substrings of the sink name (from `pactl`) that mean
    headphones or IEMs. `presets` maps each output kind to an EasyEffects preset name.
    """

    presets: dict[OutputKind, str]
    headphone_markers: tuple[str, ...]
    runner: Runner = default_runner
    _manual: OutputKind | None = None
    _last_sink: str | None = None

    @property
    def is_manual(self) -> bool:
        """Return True if a manual override is active."""
        return self._manual is not None

    def default_sink(self) -> str | None:
        try:
            result = self.runner(["pactl", "get-default-sink"])
            name = result.stdout.strip()
            return name if result.returncode == 0 and name else None
        except (subprocess.SubprocessError, OSError):
            return None

    def detected_kind(self) -> OutputKind:
        sink = self.default_sink()
        if sink is None:
            return OutputKind.SPEAKERS
        return classify_sink(sink, self.headphone_markers)

    def active_kind(self) -> OutputKind:
        return self._manual if self._manual is not None else self.detected_kind()

    def apply(self) -> bool:
        """Load the preset for the active output kind. Returns True on success."""
        try:
            preset = self.presets[self.active_kind()]
            result = self.runner(["easyeffects", "-l", preset])
            return result.returncode == 0
        except (subprocess.SubprocessError, OSError):
            return False

    def on_sink_changed(self, sink_name: str | None = None) -> bool:
        """Call when the default sink changes. Drops any manual override first."""
        self._manual = None
        if sink_name is not None:
            self._last_sink = sink_name
            try:
                preset = self.presets[classify_sink(sink_name, self.headphone_markers)]
                result = self.runner(["easyeffects", "-l", preset])
                return result.returncode == 0
            except (subprocess.SubprocessError, OSError):
                return False
        self._last_sink = self.default_sink()
        return self.apply()

    def reset_manual(self) -> bool:
        """Clear manual override and restore detected output preset."""
        self._manual = None
        return self.apply()

    def sync_sink(self) -> bool:
        """Poll the default sink and trigger on_sink_changed() if the physical sink changed."""
        try:
            current = self.default_sink()
            if current != self._last_sink:
                self._last_sink = current
                return self.on_sink_changed()
            return False
        except (subprocess.SubprocessError, OSError):
            return False

    def toggle(self) -> OutputKind:
        """Manual override: flip to the other output kind and load its preset."""
        other = (
            OutputKind.SPEAKERS
            if self.active_kind() is OutputKind.HEADPHONES
            else OutputKind.HEADPHONES
        )
        self._manual = other
        self.apply()
        return other

    def listen_pactl_events(
        self,
        on_change: Callable[[str | None], None] | None = None,
    ) -> None:
        """Listen for PipeWire/PulseAudio sink change events via pactl subscribe.

        Falls back cleanly if pactl is not installed or unavailable.
        """
        try:
            with subprocess.Popen(
                ["pactl", "subscribe"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
            ) as proc:
                if proc.stdout is None:
                    return
                for line in proc.stdout:
                    if (
                        ("sink" in line.lower() or "server" in line.lower())
                        and self.sync_sink()
                        and on_change
                    ):
                        with contextlib.suppress(Exception):
                            on_change(self.default_sink())
        except (subprocess.SubprocessError, FileNotFoundError, OSError):
            return


def get_effects_switcher(
    presets: dict[OutputKind, str] | None = None,
    headphone_markers: tuple[str, ...] | None = None,
    runner: Runner = default_runner,
) -> EffectsSwitcher:
    """Create an EffectsSwitcher configured with standard defaults."""
    return EffectsSwitcher(
        presets=presets if presets is not None else dict(DEFAULT_PRESETS),
        headphone_markers=(
            headphone_markers
            if headphone_markers is not None
            else DEFAULT_HEADPHONE_MARKERS
        ),
        runner=runner,
    )
