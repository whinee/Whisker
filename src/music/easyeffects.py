"""EasyEffects preset switcher driven by the default PipeWire/PulseAudio sink."""

from __future__ import annotations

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
DEFAULT_HEADPHONE_MARKERS: tuple[str, ...] = ("bluez", "headphone", "iem")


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

    def default_sink(self) -> str | None:
        result = self.runner(["pactl", "get-default-sink"])
        name = result.stdout.strip()
        return name if result.returncode == 0 and name else None

    def detected_kind(self) -> OutputKind:
        sink = self.default_sink()
        if sink is None:
            return OutputKind.SPEAKERS
        return classify_sink(sink, self.headphone_markers)

    def active_kind(self) -> OutputKind:
        return self._manual if self._manual is not None else self.detected_kind()

    def apply(self) -> bool:
        """Load the preset for the active output kind. Returns True on success."""
        preset = self.presets[self.active_kind()]
        result = self.runner(["easyeffects", "-l", preset])
        return result.returncode == 0

    def on_sink_changed(self) -> bool:
        """Call when the default sink changes. Drops any manual override first."""
        self._manual = None
        return self.apply()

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


def get_effects_switcher(
    presets: dict[OutputKind, str] | None = None,
    headphone_markers: tuple[str, ...] | None = None,
    runner: Runner = default_runner,
) -> EffectsSwitcher:
    """Create an EffectsSwitcher configured with standard defaults."""
    return EffectsSwitcher(
        presets=presets if presets is not None else dict(DEFAULT_PRESETS),
        headphone_markers=headphone_markers if headphone_markers is not None else DEFAULT_HEADPHONE_MARKERS,
        runner=runner,
    )

