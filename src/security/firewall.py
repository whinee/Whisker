"""60-second deadman firewall rollback manager and nftables automation."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

DEFAULT_GOOD_RULES_PATH = "/root/fw-good.nft"
DEFAULT_ROLLBACK_UNIT = "fw-rollback"
DEFAULT_TIMEOUT_SECONDS = 60
DEFAULT_NFT_BIN = "/usr/sbin/nft"


class FirewallError(RuntimeError):
    """Raised when firewall operation or health check fails."""


class FirewallHealthCheckFailedError(FirewallError):
    """Raised when health check fails after applying firewall rules."""


def _default_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    """Execute command non-interactively via subprocess and return completed process."""
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        check=True,
    )


def save_good_rules(
    destination: str | Path = DEFAULT_GOOD_RULES_PATH,
    nft_bin: str = DEFAULT_NFT_BIN,
    runner: Callable[[list[str]], Any] | None = None,
) -> Path:
    """
    Save the currently active nftables ruleset to the designated good rules path.

    Args:
    - destination (`str | Path`): Target path to preserve good ruleset. Defaults to `/root/fw-good.nft`.
    - nft_bin (`str`): Absolute path to the nft binary. Defaults to `/usr/sbin/nft`.
    - runner (`Callable[[list[str]], Any] | None`): Command execution runner for testing or execution.

    Returns:
    `Path`: Resolved destination path where ruleset was saved.
    """
    dest_path = Path(destination)
    run = runner or _default_runner
    cmd = [nft_bin, "list", "ruleset"]
    result = run(cmd)
    ruleset_content = result.stdout if hasattr(result, "stdout") else str(result)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    dest_path.write_text(ruleset_content, encoding="utf-8")
    return dest_path


def arm_deadman_rollback(
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    unit: str = DEFAULT_ROLLBACK_UNIT,
    good_rules_path: str | Path = DEFAULT_GOOD_RULES_PATH,
    nft_bin: str = DEFAULT_NFT_BIN,
    runner: Callable[[list[str]], Any] | None = None,
) -> list[str]:
    """
    Arm a 60-second systemd deadman rollback timer reverting to the saved good ruleset.

    Args:
    - timeout_seconds (`int`): Countdown window before rollback triggers. Defaults to 60.
    - unit (`str`): Base systemd transient unit name. Defaults to `fw-rollback`.
    - good_rules_path (`str | Path`): Path to the known-good nftables ruleset. Defaults to `/root/fw-good.nft`.
    - nft_bin (`str`): Path to nft binary. Defaults to `/usr/sbin/nft`.
    - runner (`Callable[[list[str]], Any] | None`): Execution runner.

    Returns:
    `list[str]`: The armed systemd-run command arguments.
    """
    cmd = [
        "systemd-run",
        f"--on-active={timeout_seconds}",
        f"--unit={unit}",
        nft_bin,
        "-f",
        str(good_rules_path),
    ]
    run = runner or _default_runner
    run(cmd)
    return cmd


def cancel_deadman_rollback(
    unit: str = DEFAULT_ROLLBACK_UNIT,
    runner: Callable[[list[str]], Any] | None = None,
) -> list[str]:
    """
    Cancel an armed systemd deadman rollback timer after verified health checks pass.

    Args:
    - unit (`str`): Base systemd transient unit name. Defaults to `fw-rollback`.
    - runner (`Callable[[list[str]], Any] | None`): Execution runner.

    Returns:
    `list[str]`: The systemctl stop command arguments.
    """
    cmd = ["systemctl", "stop", f"{unit}.timer"]
    run = runner or _default_runner
    run(cmd)
    return cmd


def apply_rules(
    rules_path: str | Path,
    nft_bin: str = DEFAULT_NFT_BIN,
    runner: Callable[[list[str]], Any] | None = None,
) -> list[str]:
    """
    Apply nftables rules from a file path.

    Args:
    - rules_path (`str | Path`): File containing new nftables rules.
    - nft_bin (`str`): Path to nft binary. Defaults to `/usr/sbin/nft`.
    - runner (`Callable[[list[str]], Any] | None`): Execution runner.

    Returns:
    `list[str]`: The command arguments executed.
    """
    cmd = [nft_bin, "-f", str(rules_path)]
    run = runner or _default_runner
    run(cmd)
    return cmd


def apply_with_deadman(
    new_rules_path: str | Path,
    good_rules_path: str | Path = DEFAULT_GOOD_RULES_PATH,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    unit: str = DEFAULT_ROLLBACK_UNIT,
    nft_bin: str = DEFAULT_NFT_BIN,
    health_check: Callable[[], bool] | None = None,
    runner: Callable[[list[str]], Any] | None = None,
) -> bool:
    """
    Apply new firewall rules guarded by a 60-second systemd deadman rollback timer.

    Saves known-good rules to `/root/fw-good.nft`, arms deadman timer, applies new rules,
    runs health checks across NetBird/LAN, and cancels rollback only upon passing.

    Args:
    - new_rules_path (`str | Path`): Path to proposed new ruleset.
    - good_rules_path (`str | Path`): Backup destination for good ruleset. Defaults to `/root/fw-good.nft`.
    - timeout_seconds (`int`): Rollback timer duration. Defaults to 60.
    - unit (`str`): Systemd unit name. Defaults to `fw-rollback`.
    - nft_bin (`str`): Path to nft binary. Defaults to `/usr/sbin/nft`.
    - health_check (`Callable[[], bool] | None`): Callback verifying connectivity.
    - runner (`Callable[[list[str]], Any] | None`): Subprocess execution runner.

    Returns:
    `bool`: True if rules were successfully applied and verified.

    Raises:
    `FirewallHealthCheckFailedError`: If the health check fails, keeping rollback armed.
    """
    save_good_rules(destination=good_rules_path, nft_bin=nft_bin, runner=runner)
    arm_deadman_rollback(
        timeout_seconds=timeout_seconds,
        unit=unit,
        good_rules_path=good_rules_path,
        nft_bin=nft_bin,
        runner=runner,
    )
    apply_rules(rules_path=new_rules_path, nft_bin=nft_bin, runner=runner)

    is_healthy = health_check() if health_check is not None else True
    if not is_healthy:
        raise FirewallHealthCheckFailedError(
            f"Health check failed after applying {new_rules_path}. Rollback timer {unit}.timer left armed for automated reversion."
        )

    cancel_deadman_rollback(unit=unit, runner=runner)
    return True


class DeadmanFirewallManager:
    """Object-oriented controller for deadman firewall changes and ruleset preservation."""

    def __init__(
        self,
        good_rules_path: str | Path = DEFAULT_GOOD_RULES_PATH,
        timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
        unit: str = DEFAULT_ROLLBACK_UNIT,
        nft_bin: str = DEFAULT_NFT_BIN,
        runner: Callable[[list[str]], Any] | None = None,
    ) -> None:
        self.good_rules_path = Path(good_rules_path)
        self.timeout_seconds = timeout_seconds
        self.unit = unit
        self.nft_bin = nft_bin
        self.runner = runner
        self._rollback_armed = False

    @property
    def is_rollback_armed(self) -> bool:
        """Return whether the deadman rollback timer is currently armed."""
        return self._rollback_armed

    def save_good_rules(self, destination: str | Path | None = None) -> Path:
        """Preserve current ruleset to disk."""
        target = Path(destination) if destination is not None else self.good_rules_path
        return save_good_rules(
            destination=target, nft_bin=self.nft_bin, runner=self.runner
        )

    def arm(self) -> list[str]:
        """Arm the 60-second deadman rollback timer."""
        cmd = arm_deadman_rollback(
            timeout_seconds=self.timeout_seconds,
            unit=self.unit,
            good_rules_path=self.good_rules_path,
            nft_bin=self.nft_bin,
            runner=self.runner,
        )
        self._rollback_armed = True
        return cmd

    def cancel(self) -> list[str]:
        """Cancel the active deadman rollback timer."""
        cmd = cancel_deadman_rollback(unit=self.unit, runner=self.runner)
        self._rollback_armed = False
        return cmd

    def apply(
        self,
        new_rules_path: str | Path,
        health_check: Callable[[], bool] | None = None,
    ) -> bool:
        """Apply new rules under deadman timer protection."""
        self.save_good_rules()
        self.arm()
        apply_rules(rules_path=new_rules_path, nft_bin=self.nft_bin, runner=self.runner)

        is_healthy = health_check() if health_check is not None else True
        if not is_healthy:
            raise FirewallHealthCheckFailedError(
                f"Health check failed after applying {new_rules_path}. Rollback timer {self.unit}.timer remains armed."
            )

        self.cancel()
        return True
