"""Tests for OMV storage migration script: protected service isolation and selective component migration."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT_PATH = (
    Path(__file__).resolve().parents[1] / "scripts" / "infra" / "migrate_omv_storage.sh"
)

PROTECTED_SERVICES = [
    "vaultwarden",
    "openwebui",
    "open-webui",
    "authentik",
    "postgres",
    "mysql",
]

NON_DISRUPTIVE_COMPONENTS = [
    "whiskerledger-uploads",
    "qdrant-snapshots",
    "tei-cache",
    "backup-archives",
]


@pytest.fixture
def migration_env(tmp_path: Path) -> dict[str, str]:
    """Create a controlled scratch environment for migration testing."""
    source_root = tmp_path / "source"
    target_root = tmp_path / "target"
    fast_root = tmp_path / "fast"
    source_root.mkdir(parents=True, exist_ok=True)
    target_root.mkdir(parents=True, exist_ok=True)
    fast_root.mkdir(parents=True, exist_ok=True)

    env = {
        **os.environ,
        "SOURCE_ROOT": str(source_root),
        "TARGET_ROOT": str(target_root),
        "FAST_STORAGE_ROOT": str(fast_root),
        "TARGET_MOUNT": str(target_root),
        "COMPOSE_FILE": str(tmp_path / "nonexistent-compose.yaml"),
    }
    return env


def test_script_syntax_and_executable() -> None:
    """Ensure bash syntax is valid and script file exists."""
    assert SCRIPT_PATH.is_file(), f"Script not found at {SCRIPT_PATH}"
    result = subprocess.run(
        ["bash", "-n", str(SCRIPT_PATH)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"Bash syntax check failed: {result.stderr}"


def test_protected_service_aborts_on_full_migration(
    migration_env: dict[str, str],
) -> None:
    """When a protected service exists in source root and full migration is attempted without --force-protected, abort immediately."""
    source_root = Path(migration_env["SOURCE_ROOT"])
    (source_root / "vaultwarden").mkdir(parents=True, exist_ok=True)
    (source_root / "whiskerledger-uploads").mkdir(parents=True, exist_ok=True)

    result = subprocess.run(
        ["bash", str(SCRIPT_PATH), "--dry-run"],
        env=migration_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 3
    assert (
        "Protected service 'vaultwarden' detected in migration target" in result.stderr
    )
    assert "Aborting to protect live services" in result.stderr


@pytest.mark.parametrize("service_name", PROTECTED_SERVICES)
def test_each_protected_service_aborts_via_services_flag(
    migration_env: dict[str, str], service_name: str
) -> None:
    """Explicitly targeting any protected service via --services must abort with code 3 unless forced."""
    result = subprocess.run(
        ["bash", str(SCRIPT_PATH), "--dry-run", "--services", service_name],
        env=migration_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 3
    assert (
        f"Protected service '{service_name}' detected in migration target"
        in result.stderr
    )
    assert "--force-protected" in result.stderr


def test_protected_service_overridden_with_force_protected(
    migration_env: dict[str, str],
) -> None:
    """Passing --force-protected allows migration of protected services to proceed with a warning."""
    source_root = Path(migration_env["SOURCE_ROOT"])
    (source_root / "vaultwarden").mkdir(parents=True, exist_ok=True)

    result = subprocess.run(
        [
            "bash",
            str(SCRIPT_PATH),
            "--dry-run",
            "--services",
            "vaultwarden",
            "--force-protected",
        ],
        env=migration_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    combined_output = result.stdout + result.stderr
    assert (
        "Force override active: Protected service safety checks bypassed"
        in combined_output
    )


def test_selective_migration_skips_protected_service(
    migration_env: dict[str, str],
) -> None:
    """Selective migration targeting non-disruptive components succeeds even when protected services exist in source root."""
    source_root = Path(migration_env["SOURCE_ROOT"])
    (source_root / "vaultwarden").mkdir(parents=True, exist_ok=True)
    (source_root / "openwebui").mkdir(parents=True, exist_ok=True)
    (source_root / "whiskerledger-uploads").mkdir(parents=True, exist_ok=True)
    (source_root / "tei-cache").mkdir(parents=True, exist_ok=True)

    result = subprocess.run(
        [
            "bash",
            str(SCRIPT_PATH),
            "--dry-run",
            "--services",
            "whiskerledger-uploads,tei-cache",
        ],
        env=migration_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert (
        "Selective migration active: only migrating [whiskerledger-uploads tei-cache]"
        in result.stdout
    )
    assert (
        "Skipping unselected service 'vaultwarden' (selective migration mode)."
        in result.stdout
    )
    assert (
        "Skipping unselected service 'openwebui' (selective migration mode)."
        in result.stdout
    )
    assert "Migrating bulk capacity service 'whiskerledger-uploads'" in result.stdout
    assert "Migrating bulk capacity service 'tei-cache'" in result.stdout


def test_selective_migration_all_non_disruptive_components(
    migration_env: dict[str, str],
) -> None:
    """All authorized non-disruptive components migrate as bulk services to HDD tier."""
    source_root = Path(migration_env["SOURCE_ROOT"])
    for comp in NON_DISRUPTIVE_COMPONENTS:
        (source_root / comp).mkdir(parents=True, exist_ok=True)

    services_arg = ",".join(NON_DISRUPTIVE_COMPONENTS)
    result = subprocess.run(
        ["bash", str(SCRIPT_PATH), "--dry-run", f"--services={services_arg}"],
        env=migration_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    for comp in NON_DISRUPTIVE_COMPONENTS:
        assert (
            f"Migrating bulk capacity service '{comp}' to secondary 1TB HDD mount..."
            in result.stdout
        )


def test_target_root_named_protected_service_aborts(
    migration_env: dict[str, str],
) -> None:
    """If the target root directory itself targets a protected service path, abort."""
    env = {**migration_env, "TARGET_ROOT": "/srv/secondary/vaultwarden"}
    result = subprocess.run(
        ["bash", str(SCRIPT_PATH), "--dry-run", "--services", "whiskerledger-uploads"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 3
    assert (
        "Target root directory '/srv/secondary/vaultwarden' matches protected service name"
        in result.stderr
    )


def test_services_flag_missing_argument(migration_env: dict[str, str]) -> None:
    """Invoking --services without an argument must exit with code 1."""
    result = subprocess.run(
        ["bash", str(SCRIPT_PATH), "--dry-run", "--services"],
        env=migration_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "--services requires a comma-separated list of services." in result.stderr


def test_target_mount_empty_aborts(migration_env: dict[str, str]) -> None:
    """Empty TARGET_MOUNT must abort with code 1 and UUID/label verification message."""
    env = {**migration_env, "TARGET_MOUNT": ""}
    result = subprocess.run(
        ["bash", str(SCRIPT_PATH), "--dry-run"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "TARGET_MOUNT is empty or invalid" in result.stderr


def test_target_mount_invalid_aborts(migration_env: dict[str, str]) -> None:
    """Invalid TARGET_MOUNT (non-existent path or root/srv) must abort with code 1."""
    env = {**migration_env, "TARGET_MOUNT": "/nonexistent/dev-disk-invalid"}
    result = subprocess.run(
        ["bash", str(SCRIPT_PATH), "--dry-run"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "TARGET_MOUNT is empty or invalid" in result.stderr

