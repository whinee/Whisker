"""Tests for deploy/infra/firewall/apply-with-rollback.sh.

nft, systemd-run and systemctl are replaced by stubs on PATH. Each stub
appends its argv to a log file, so nothing real is touched.
"""

from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "deploy"
    / "infra"
    / "firewall"
    / "apply-with-rollback.sh"
)

STUB = """#!/bin/sh
echo "$(basename "$0") $*" >> "$STUB_LOG"
if [ "$(basename "$0")" = nft ] && [ "$1" = list ]; then
	echo "table inet whisker {}"
fi
exit 0
"""


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    stubs = tmp_path / "bin"
    stubs.mkdir()
    for name in ("nft", "systemd-run", "systemctl"):
        stub = stubs / name
        stub.write_text(STUB)
        stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    allowlist = tmp_path / "015-allowlist.nft"
    allowlist.write_text("table inet whisker {}\n")
    return {
        "PATH": f"{stubs}:/usr/bin:/bin",
        "STUB_LOG": str(tmp_path / "calls.log"),
        "FW_GOOD": str(tmp_path / "fw-good.nft"),
        "HOME": str(tmp_path),
        "ALLOWLIST": str(allowlist),
    }


def run(env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["sh", str(SCRIPT), *args],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def calls(env: dict[str, str]) -> list[str]:
    log = Path(env["STUB_LOG"])
    return log.read_text().splitlines() if log.exists() else []


def test_no_arguments_refused(env: dict[str, str]) -> None:
    result = run(env)
    assert result.returncode == 2
    assert "usage" in result.stderr
    assert calls(env) == []


def test_success_saves_arms_applies_then_cancels(env: dict[str, str]) -> None:
    result = run(env, "cezanne", env["ALLOWLIST"], "true")
    assert result.returncode == 0, result.stderr

    fw_good = Path(env["FW_GOOD"])
    assert fw_good.exists()
    assert stat.S_IMODE(os.stat(fw_good).st_mode) == 0o600

    expected_nft = env["PATH"].split(":")[0] + "/nft"
    assert calls(env) == [
        "nft list ruleset",
        f"systemd-run --on-active=60 --unit=fw-rollback {expected_nft} -f "
        + env["FW_GOOD"],
        "nft -f " + env["ALLOWLIST"],
        "systemctl stop fw-rollback.timer",
    ]


def test_failed_health_check_leaves_rollback_armed(env: dict[str, str]) -> None:
    result = run(env, "cezanne", env["ALLOWLIST"], "false")
    assert result.returncode == 1
    assert "rollback stays armed" in result.stderr.lower()

    seen = calls(env)
    assert any(c.startswith("systemd-run --on-active=60") for c in seen)
    assert any(c.startswith("nft -f " + env["ALLOWLIST"]) for c in seen)
    assert not any(c.startswith("systemctl") for c in seen)


def test_rejected_allowlist_leaves_rollback_armed(env: dict[str, str]) -> None:
    stub = Path(env["PATH"].split(":")[0]) / "nft"
    stub.write_text(
        "#!/bin/sh\n"
        'echo "nft $*" >> "$STUB_LOG"\n'
        'if [ "$1" = -f ]; then exit 1; fi\n'
        'echo "table inet whisker {}"\n'
    )
    result = run(env, "cezanne", env["ALLOWLIST"], "true")
    assert result.returncode == 1
    assert not any(c.startswith("systemctl") for c in calls(env))


def test_missing_allowlist_refused_before_changes(env: dict[str, str]) -> None:
    result = run(env, "cezanne", "/nonexistent/allow.nft", "true")
    assert result.returncode == 2
    assert calls(env) == []
    assert not Path(env["FW_GOOD"]).exists()
