"""Backup governor loop and CLI for Whisker backups.

Run as ``python -m whisker.backup governor`` from whisker-backup-governor.service.
Run as ``python -m whisker.backup throttle <on|off|pause>`` for operator control.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Sequence

from . import throttle

JOB_UNIT = "whisker-backup-job.service"
THROTTLED_QUOTA = "CPUQuota=15%"
FULL_QUOTA = "CPUQuota="
POLL_SECONDS = 30


def user_idle_ms() -> int | None:
    """Return user idle time from xprintidle, or None when it is unavailable."""
    binary = shutil.which("xprintidle")
    if binary is None:
        return None
    try:
        out = subprocess.run(
            [binary],
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
            env={**os.environ, "DISPLAY": os.environ.get("DISPLAY", ":0")},
        )
        return int(out.stdout.strip())
    except (subprocess.SubprocessError, ValueError, OSError):
        return None


def load_ratio() -> float:
    """Return 1-minute load average divided by CPU count."""
    one_min = os.getloadavg()[0]
    return one_min / max(os.cpu_count() or 1, 1)


def apply_action(action: str) -> None:
    """Apply the decided action to the backup job unit via systemctl."""
    if action == "pause":
        subprocess.run(["systemctl", "stop", JOB_UNIT], check=False)
    elif action == "throttle":
        subprocess.run(
            ["systemctl", "set-property", "--runtime", JOB_UNIT, THROTTLED_QUOTA],
            check=False,
        )
    else:
        subprocess.run(
            ["systemctl", "set-property", "--runtime", JOB_UNIT, FULL_QUOTA],
            check=False,
        )


def _notify_watchdog() -> None:
    """Send WATCHDOG=1 heartbeat ping to systemd NOTIFY_SOCKET if configured."""
    notify_socket = os.environ.get("NOTIFY_SOCKET")
    if not notify_socket:
        return
    try:
        import socket

        if notify_socket.startswith("@"):
            notify_socket = "\0" + notify_socket[1:]
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
            sock.sendto(b"WATCHDOG=1", notify_socket)
    except OSError:
        pass


def run_governor(poll_seconds: int = POLL_SECONDS) -> None:
    """Poll mode, idle, and load forever, applying the decided action each cycle."""
    while True:
        action = throttle.decide(throttle.read_mode(), user_idle_ms(), load_ratio())
        apply_action(action)
        _notify_watchdog()
        print(f"[whisker-backup-governor] action={action}", flush=True)
        time.sleep(poll_seconds)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="whisker backup")
    sub = parser.add_subparsers(dest="command", required=True)
    thr = sub.add_parser("throttle", help="Set backup throttle mode")
    thr.add_argument("mode", choices=sorted(throttle.VALID_MODES))
    sub.add_parser("governor", help="Run the governor loop (systemd service)")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "throttle":
        path = throttle.write_mode(args.mode)
        print(f"[whisker-backup] mode={args.mode} state={path}")
        return 0
    run_governor()
    return 0


if __name__ == "__main__":
    sys.exit(main())
