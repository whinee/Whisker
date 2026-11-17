"""Tests for backup throttle state and decision logic."""

from __future__ import annotations

from pathlib import Path

import pytest

from whisker.backup import throttle


def test_decide_pause_always_pauses() -> None:
    assert throttle.decide("pause", None, 0.0) == "pause"


def test_decide_off_never_throttles() -> None:
    assert throttle.decide("off", 0, 9.9) == "full"


def test_decide_on_throttles_when_user_active() -> None:
    assert throttle.decide("on", 1_000, 0.0) == "throttle"


def test_decide_on_throttles_when_load_high() -> None:
    assert throttle.decide("on", 999_999, 0.41) == "throttle"


def test_decide_on_full_when_idle_and_quiet() -> None:
    assert throttle.decide("on", 999_999, 0.10) == "full"


def test_decide_without_idle_signal_uses_load_only() -> None:
    assert throttle.decide("on", None, 0.10) == "full"
    assert throttle.decide("on", None, 0.80) == "throttle"


def test_read_mode_defaults_to_on_when_missing(tmp_path: Path) -> None:
    assert throttle.read_mode(tmp_path) == "on"


def test_write_then_read_round_trip(tmp_path: Path) -> None:
    throttle.write_mode("pause", tmp_path)
    assert throttle.read_mode(tmp_path) == "pause"


def test_read_mode_ignores_garbage(tmp_path: Path) -> None:
    (tmp_path / "mode").write_text("bogus\n", encoding="utf-8")
    assert throttle.read_mode(tmp_path) == "on"


def test_write_mode_rejects_invalid(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        throttle.write_mode("fast", tmp_path)
