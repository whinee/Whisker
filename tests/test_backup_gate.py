"""Tests for the backup job pause gate (ExecCondition script and unit wiring)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

DEPLOY = Path(__file__).resolve().parents[1] / "deploy" / "backup"
GATE = DEPLOY / "backup-gate.sh"
JOB_UNIT = DEPLOY / "whisker-backup-job.service"


def run_gate(state_dir: Path) -> int:
    env = {**os.environ, "WHISKER_BACKUP_STATE_DIR": str(state_dir)}
    result = subprocess.run(
        ["bash", str(GATE)], env=env, capture_output=True, text=True, check=False
    )
    return result.returncode


@pytest.mark.parametrize("content", ["pause\n", "pause", "  pause  \n"])
def test_gate_blocks_job_when_paused(tmp_path: Path, content: str) -> None:
    (tmp_path / "mode").write_text(content, encoding="utf-8")
    assert run_gate(tmp_path) == 1


@pytest.mark.parametrize("content", ["on\n", "off\n"])
def test_gate_allows_job_when_on_or_off(tmp_path: Path, content: str) -> None:
    (tmp_path / "mode").write_text(content, encoding="utf-8")
    assert run_gate(tmp_path) == 0


def test_gate_allows_job_when_mode_file_missing(tmp_path: Path) -> None:
    assert run_gate(tmp_path) == 0


def test_job_unit_runs_gate_before_backup() -> None:
    lines = JOB_UNIT.read_text(encoding="utf-8").splitlines()
    gate_line = "ExecCondition=/opt/whisker/deploy/backup/backup-gate.sh"
    assert gate_line in lines
    assert any(line.startswith("ExecStart=") for line in lines)
    assert any(line.strip() == "TimeoutStartSec=14400" for line in lines)


def test_governor_service_unit_properties() -> None:
    gov_unit = DEPLOY / "whisker-backup-governor.service"
    content = gov_unit.read_text(encoding="utf-8")
    assert "WatchdogSec=60s" in content
    assert "Environment=DISPLAY=:0" not in content


def test_governor_notify_watchdog(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import socket
    from whisker.backup.governor import _notify_watchdog

    # Test without NOTIFY_SOCKET
    monkeypatch.delenv("NOTIFY_SOCKET", raising=False)
    _notify_watchdog()  # No-op, no exception

    # Test with simulated UNIX domain socket
    sock_path = str(tmp_path / "notify.sock")
    server = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    server.bind(sock_path)
    monkeypatch.setenv("NOTIFY_SOCKET", sock_path)
    try:
        _notify_watchdog()
        data, _ = server.recvfrom(1024)
        assert data == b"WATCHDOG=1"
    finally:
        server.close()

