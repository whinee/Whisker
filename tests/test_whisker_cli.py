"""Unit tests for Whisker CLI and IDE VSIX Sideloader."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest

from whisker.cli import build_parser, main
from whisker.ide.sideloader import (
    extract_vsix_package,
    install_vsix,
    parse_extension_id,
    resolve_extensions_dir,
    resolve_inherited_env,
)


def test_parse_extension_id_valid() -> None:
    pub, name = parse_extension_id("ms-python.python")
    assert pub == "ms-python"
    assert name == "python"


def test_parse_extension_id_invalid() -> None:
    with pytest.raises(ValueError):
        parse_extension_id("invalid-format")

    with pytest.raises(ValueError):
        parse_extension_id(".onlyname")


def test_resolve_extensions_dir_custom(tmp_path: Path) -> None:
    custom = tmp_path / "custom_exts"
    resolved = resolve_extensions_dir(custom)
    assert resolved == custom
    assert resolved.is_dir()


def test_resolve_inherited_env(tmp_path: Path) -> None:
    # Create synthetic .venv
    fake_venv = tmp_path / ".venv"
    fake_bin = fake_venv / "bin"
    fake_bin.mkdir(parents=True)

    env = resolve_inherited_env(tmp_path)
    assert env.get("VIRTUAL_ENV") == str(fake_venv)
    assert str(fake_bin) in env.get("PATH", "")


def test_extract_vsix_package(tmp_path: Path) -> None:
    # Build synthetic .vsix archive in memory
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        manifest = {"name": "test-ext", "publisher": "whisker", "version": "1.0.0"}
        zf.writestr("extension/package.json", json.dumps(manifest))
        zf.writestr("extension/dist/main.js", "console.log('hello');")

    target_dir = tmp_path / "installed_ext"
    installed = extract_vsix_package(buf.getvalue(), target_dir)

    assert installed == target_dir
    assert (target_dir / "package.json").is_file()
    assert (target_dir / "dist" / "main.js").is_file()

    with open(target_dir / "package.json", "r") as f:
        data = json.load(f)
    assert data["name"] == "test-ext"


def test_install_vsix_dry_run(tmp_path: Path) -> None:
    target = install_vsix(
        "charliermarsh.ruff",
        extensions_dir=tmp_path,
        dry_run=True,
    )
    assert target == tmp_path / "charliermarsh.ruff"


def test_cli_parser_ide_install_ext() -> None:
    parser = build_parser()
    args = parser.parse_args(["ide", "install-ext", "ms-python.python", "--dry-run"])
    assert args.command == "ide"
    assert args.ide_action == "install-ext"
    assert args.extension_id == "ms-python.python"
    assert args.dry_run is True


def test_cli_parser_ide_install_ext_options() -> None:
    parser = build_parser()
    args = parser.parse_args([
        "ide",
        "install-ext",
        "golang.go",
        "--extensions-dir",
        "/tmp/exts",
        "--version",
        "0.40.0",
    ])
    assert args.extension_id == "golang.go"
    assert args.extensions_dir == "/tmp/exts"
    assert args.version == "0.40.0"
    assert args.dry_run is False


def test_cli_parser_desktop() -> None:
    parser = build_parser()
    args = parser.parse_args(["desktop", "--mode", "single-work", "--window-type", "WhiskerWork"])
    assert args.command == "desktop"
    assert args.mode == "single-work"
    assert args.window_type == "WhiskerWork"


def test_cli_parser_desktop_window_type_music() -> None:
    parser = build_parser()
    args = parser.parse_args(["desktop", "--window-type", "WhiskerMusic"])
    assert args.window_type == "WhiskerMusic"


def test_cli_main_dry_run(tmp_path: Path) -> None:
    code = main(["ide", "install-ext", "charliermarsh.ruff", "--extensions-dir", str(tmp_path), "--dry-run"])
    assert code == 0


def test_cli_parser_backup_throttle() -> None:
    parser = build_parser()
    args = parser.parse_args(["backup", "throttle", "pause"])
    assert args.command == "backup"
    assert args.backup_action == "throttle"
    assert args.mode == "pause"


def test_cli_backup_throttle_execution(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WHISKER_BACKUP_STATE_DIR", str(tmp_path))
    code = main(["backup", "throttle", "pause"])
    assert code == 0
    assert (tmp_path / "mode").read_text(encoding="utf-8").strip() == "pause"
    code = main(["backup", "throttle", "off"])
    assert code == 0
    assert (tmp_path / "mode").read_text(encoding="utf-8").strip() == "off"


def test_cli_parser_backup_review_scan() -> None:
    parser = build_parser()
    args = parser.parse_args(["backup", "review-scan", "repo1", "repo2"])
    assert args.command == "backup"
    assert args.backup_action == "review-scan"
    assert args.repos == ["repo1", "repo2"]


def test_cli_parser_client_review_scan_top_level() -> None:
    parser = build_parser()
    args = parser.parse_args(["client-review-scan", "repo3"])
    assert args.command == "client-review-scan"
    assert args.repos == ["repo3"]


def test_cli_backup_review_scan_execution(monkeypatch: pytest.MonkeyPatch) -> None:
    called_with: list[list[str]] = []
    monkeypatch.setattr("whisker.core.client_review_scan.main", lambda repos: (called_with.append(repos), 0)[1])
    code = main(["backup", "review-scan", "repo1"])
    assert code == 0
    assert called_with == [["repo1"]]
