"""Tests for Restic backup script supporting offsite (Pulsed Media) and mesh sync targets with dry-run support."""

from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

import pytest

DEPLOY_BACKUP = Path(__file__).resolve().parents[1] / "deploy" / "backup"
BACKUP_SCRIPT = DEPLOY_BACKUP / "restic-backup.sh"
CANARY_SCRIPT = DEPLOY_BACKUP / "restic-canary.sh"


@pytest.fixture
def mock_restic_bin(tmp_path: Path) -> Path:
    """Create a mock restic binary that records all invocations to a log file."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    restic_bin = bin_dir / "restic"
    log_file = tmp_path / "restic_invocations.log"

    script_content = f"""#!/usr/bin/env bash
echo "$@" >> "{log_file}"
if [[ "$1" == "cat" && "$2" == "config" ]]; then
    exit 0
fi
exit 0
"""
    restic_bin.write_text(script_content, encoding="utf-8")
    restic_bin.chmod(
        restic_bin.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH
    )
    return bin_dir


def test_backup_script_requires_absolute_existing_source_directory(
    tmp_path: Path,
) -> None:
    env = {
        **os.environ,
        "RESTIC_PASSWORD_FILE": str(tmp_path / "key"),
        "MANIFEST_DIR": str(tmp_path / "manifests"),
        "RESTIC_OFFSITE_TARGET": "sftp:user@host:/restic",
    }
    result = subprocess.run(
        ["bash", str(BACKUP_SCRIPT), "repo-p01", "relative/path"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    assert "source must be an existing absolute directory" in result.stderr


def test_backup_script_fails_when_no_targets_configured(tmp_path: Path) -> None:
    src = tmp_path / "src"
    src.mkdir()
    env = {
        **os.environ,
        "RESTIC_PASSWORD_FILE": str(tmp_path / "key"),
        "MANIFEST_DIR": str(tmp_path / "manifests"),
        "RESTIC_OFFSITE_TARGET": "",
        "RESTIC_REPO_BASE": "",
        "RESTIC_MESH_TARGET": "",
        "RESTIC_LOCAL_REPO_BASE": "",
    }
    result = subprocess.run(
        ["bash", str(BACKUP_SCRIPT), "repo-p01", str(src)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    assert "neither RESTIC_OFFSITE_TARGET" in result.stderr


def test_backup_script_dry_run_invokes_restic_dry_run_and_skips_manifest(
    tmp_path: Path, mock_restic_bin: Path
) -> None:
    src = tmp_path / "source_data"
    src.mkdir()
    (src / "sample.txt").write_text("dry run test payload", encoding="utf-8")

    manifest_dir = tmp_path / "manifests"
    key_file = tmp_path / "key"
    key_file.write_text("mock-key", encoding="utf-8")
    log_file = tmp_path / "restic_invocations.log"

    env = {
        **os.environ,
        "PATH": f"{mock_restic_bin}:{os.environ.get('PATH', '')}",
        "RESTIC_OFFSITE_TARGET": "sftp:pulsed-user@pulsed-host:/restic",
        "RESTIC_MESH_TARGET": "/mnt/mesh/restic",
        "RESTIC_PASSWORD_FILE": str(key_file),
        "MANIFEST_DIR": str(manifest_dir),
    }

    result = subprocess.run(
        ["bash", str(BACKUP_SCRIPT), "--dry-run", "repo-p01", str(src)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "[DRY-RUN] Validating backup target (offsite)" in result.stdout
    assert "[DRY-RUN] Validating backup target (mesh)" in result.stdout
    assert "[DRY-RUN] Manifest would be written" in result.stdout

    # Manifest file must NOT exist on disk in dry-run mode
    assert not (manifest_dir / "repo-p01.sha256").exists()

    # Restic must have been invoked with --dry-run
    invocations = log_file.read_text(encoding="utf-8").splitlines()
    assert len(invocations) == 2
    for line in invocations:
        assert line.startswith("backup --dry-run --tag repo-p01")


def test_backup_script_target_selection_filter(
    tmp_path: Path, mock_restic_bin: Path
) -> None:
    src = tmp_path / "source_data"
    src.mkdir()
    (src / "sample.txt").write_text("target filter test", encoding="utf-8")

    manifest_dir = tmp_path / "manifests"
    key_file = tmp_path / "key"
    key_file.write_text("mock-key", encoding="utf-8")

    env = {
        **os.environ,
        "PATH": f"{mock_restic_bin}:{os.environ.get('PATH', '')}",
        "RESTIC_OFFSITE_TARGET": "sftp:pulsed-user@pulsed-host:/restic",
        "RESTIC_MESH_TARGET": "/mnt/mesh/restic",
        "RESTIC_PASSWORD_FILE": str(key_file),
        "MANIFEST_DIR": str(manifest_dir),
    }

    # Test only offsite target
    result_offsite = subprocess.run(
        [
            "bash",
            str(BACKUP_SCRIPT),
            "--dry-run",
            "--target",
            "offsite",
            "repo-k11",
            str(src),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result_offsite.returncode == 0
    assert "target (offsite)" in result_offsite.stdout
    assert "target (mesh)" not in result_offsite.stdout

    # Test only mesh target
    result_mesh = subprocess.run(
        ["bash", str(BACKUP_SCRIPT), "-n", "--target=mesh", "repo-k11", str(src)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result_mesh.returncode == 0
    assert "target (mesh)" in result_mesh.stdout
    assert "target (offsite)" not in result_mesh.stdout


def test_backup_script_live_execution_generates_manifest(
    tmp_path: Path, mock_restic_bin: Path
) -> None:
    src = tmp_path / "live_src"
    src.mkdir()
    (src / "file1.txt").write_text("file 1 content", encoding="utf-8")
    (src / "file2.txt").write_text("file 2 content", encoding="utf-8")

    manifest_dir = tmp_path / "manifests"
    key_file = tmp_path / "key"
    key_file.write_text("mock-key", encoding="utf-8")

    env = {
        **os.environ,
        "PATH": f"{mock_restic_bin}:{os.environ.get('PATH', '')}",
        "RESTIC_OFFSITE_TARGET": "sftp:pulsed-user@pulsed-host:/restic",
        "RESTIC_PASSWORD_FILE": str(key_file),
        "MANIFEST_DIR": str(manifest_dir),
    }

    result = subprocess.run(
        ["bash", str(BACKUP_SCRIPT), "repo-r41", str(src)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0

    manifest = manifest_dir / "repo-r41.sha256"
    assert manifest.exists()
    lines = manifest.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert any("file1.txt" in line for line in lines)
    assert any("file2.txt" in line for line in lines)


def test_canary_script_dry_run_syntax(tmp_path: Path) -> None:
    manifest_dir = tmp_path / "manifests"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    manifest = manifest_dir / "repo-test.sha256"
    manifest.write_text(
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  /mnt/hdd1/test/empty.txt\n",
        encoding="utf-8",
    )

    env = {
        **os.environ,
        "RESTIC_OFFSITE_TARGET": "sftp:pulsed-user@pulsed-host:/restic",
        "RESTIC_PASSWORD_FILE": str(tmp_path / "key"),
        "MANIFEST_DIR": str(manifest_dir),
    }

    result = subprocess.run(
        ["bash", str(CANARY_SCRIPT), "--dry-run", "repo-test", "1"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "[DRY-RUN] Canary restore simulation" in result.stdout
    assert "repo-test" in result.stdout
