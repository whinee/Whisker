"""Unit tests for Whisker version bumping and documentation freezing automation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dev.scripts.py.bump import (
    bump,
    calculate_next_version,
    main,
    read_version_from_pyproject,
    reset_unreleased_dev,
    update_changelog,
    update_pyproject_version,
    update_variables_json,
)


def create_mock_project(root: Path, current_version: str = "0.1.0") -> Path:
    """Helper to populate a mock project directory structure for testing."""
    pyproject_file = root / "pyproject.toml"
    pyproject_file.write_text(
        f'[project]\nname = "whisker"\nversion = "{current_version}"\ndescription = "Whisker test"\n',
        encoding="utf-8",
    )

    vars_file = root / "src" / "values" / "variables.json"
    vars_file.parent.mkdir(parents=True, exist_ok=True)
    vars_file.write_text(
        json.dumps({"version": current_version}, indent=2) + "\n", encoding="utf-8"
    )

    changelog_file = root / "docs" / "CHANGELOG.md"
    changelog_file.parent.mkdir(parents=True, exist_ok=True)
    changelog_file.write_text(
        "# Changelog\n\n"
        "## [Unreleased]\n\n"
        "### Added\n\n"
        "- Initial canonical feature set.\n",
        encoding="utf-8",
    )

    dev_specs = root / "docs" / "version" / "unreleased" / "dev" / "specifications"
    dev_specs.mkdir(parents=True, exist_ok=True)
    (dev_specs / "architecture.md").write_text(
        "# Spec Architecture\n", encoding="utf-8"
    )

    dev_contracts = dev_specs / "contracts"
    dev_contracts.mkdir(parents=True, exist_ok=True)
    (dev_contracts / "spec_contract.md").write_text("# Contract\n", encoding="utf-8")

    site_unreleased = root / "site" / "version" / "unreleased"
    site_unreleased.mkdir(parents=True, exist_ok=True)
    (site_unreleased / "index.html").write_text(
        "<html><body>API</body></html>\n", encoding="utf-8"
    )

    return root


def test_calculate_next_version_patch() -> None:
    """Verify SemVer calculation for patch level."""
    assert calculate_next_version("0.1.0", "patch") == "0.1.1"
    assert calculate_next_version("1.2.3", "patch") == "1.2.4"
    assert calculate_next_version("0.0.9", "patch") == "0.0.10"


def test_calculate_next_version_minor() -> None:
    """Verify SemVer calculation for minor level."""
    assert calculate_next_version("0.1.0", "minor") == "0.2.0"
    assert calculate_next_version("1.2.3", "minor") == "1.3.0"
    assert calculate_next_version("0.9.9", "minor") == "0.10.0"


def test_calculate_next_version_major() -> None:
    """Verify SemVer calculation for major level."""
    assert calculate_next_version("0.1.0", "major") == "1.0.0"
    assert calculate_next_version("1.2.3", "major") == "2.0.0"
    assert calculate_next_version("9.9.9", "major") == "10.0.0"


def test_calculate_next_version_invalid_inputs() -> None:
    """Verify exceptions for invalid version levels and malformed version strings."""
    with pytest.raises(ValueError, match="Invalid bump level"):
        calculate_next_version("0.1.0", "invalid")

    with pytest.raises(ValueError, match="does not match SemVer"):
        calculate_next_version("not_a_version", "patch")


def test_read_and_update_pyproject_version(tmp_path: Path) -> None:
    """Verify reading and updating pyproject.toml version field."""
    pyproject_file = tmp_path / "pyproject.toml"
    pyproject_file.write_text('[project]\nversion = "0.1.0"\n', encoding="utf-8")

    assert read_version_from_pyproject(pyproject_file) == "0.1.0"
    update_pyproject_version(pyproject_file, "0.1.1")
    assert read_version_from_pyproject(pyproject_file) == "0.1.1"
    assert 'version = "0.1.1"' in pyproject_file.read_text(encoding="utf-8")


def test_update_variables_json(tmp_path: Path) -> None:
    """Verify updating variables.json with new version."""
    vars_file = tmp_path / "src" / "values" / "variables.json"
    vars_file.parent.mkdir(parents=True, exist_ok=True)
    vars_file.write_text(
        json.dumps({"version": "0.1.0"}, indent=2) + "\n", encoding="utf-8"
    )

    update_variables_json(vars_file, "0.2.0")
    data = json.loads(vars_file.read_text(encoding="utf-8"))
    assert data["version"] == "0.2.0"


def test_update_changelog(tmp_path: Path) -> None:
    """Verify transformation of ## [Unreleased] header in CHANGELOG.md."""
    changelog_file = tmp_path / "CHANGELOG.md"
    changelog_file.write_text(
        "# Changelog\n\n## [Unreleased]\n\n### Added\n\n- Feature Alpha\n",
        encoding="utf-8",
    )

    update_changelog(changelog_file, "0.2.0", release_date="2026-11-07")
    content = changelog_file.read_text(encoding="utf-8")

    expected_block = (
        "## [Unreleased]\n\n"
        "### Added\n"
        "- \n\n"
        "## [0.2.0](docs/version/0.2.0/) - 2026-11-07\n\n"
        "### Added\n\n"
        "- Feature Alpha\n"
    )
    assert expected_block in content


def test_update_changelog_missing_unreleased(tmp_path: Path) -> None:
    """Verify ValueError is raised if ## [Unreleased] is missing in changelog."""
    changelog_file = tmp_path / "CHANGELOG.md"
    changelog_file.write_text("# Changelog\n\nNo unreleased block.\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Could not find '## \\[Unreleased\\]'"):
        update_changelog(changelog_file, "0.2.0")


def test_reset_unreleased_dev(tmp_path: Path) -> None:
    """Verify reset_unreleased_dev cleans dev files while preserving subdirectories and adding .gitkeep."""
    dev_dir = tmp_path / "dev"
    sub_dir = dev_dir / "specifications" / "contracts"
    sub_dir.mkdir(parents=True, exist_ok=True)

    file_a = dev_dir / "README.md"
    file_b = sub_dir / "contract.md"
    file_a.write_text("readme\n", encoding="utf-8")
    file_b.write_text("contract\n", encoding="utf-8")

    removed = reset_unreleased_dev(dev_dir)

    assert str(file_a) in removed
    assert str(file_b) in removed
    assert not file_a.exists()
    assert not file_b.exists()
    assert sub_dir.is_dir()
    assert (sub_dir / ".gitkeep").exists()


def test_bump_dry_run_leaves_disk_untouched(tmp_path: Path) -> None:
    """Verify --dry-run reports planned actions without altering any filesystem artifacts."""
    create_mock_project(tmp_path, current_version="0.1.0")

    result = bump(level="minor", dry_run=True, root=tmp_path)
    assert result == "0.2.0"

    pyproject_file = tmp_path / "pyproject.toml"
    assert read_version_from_pyproject(pyproject_file) == "0.1.0"

    vars_file = tmp_path / "src" / "values" / "variables.json"
    assert json.loads(vars_file.read_text(encoding="utf-8"))["version"] == "0.1.0"

    assert not (tmp_path / "docs" / "version" / "0.2.0").exists()
    assert not (tmp_path / "site" / "version" / "0.2.0").exists()

    arch_file = (
        tmp_path
        / "docs"
        / "version"
        / "unreleased"
        / "dev"
        / "specifications"
        / "architecture.md"
    )
    assert arch_file.exists()


def test_bump_patch_execution_on_tmp_path(tmp_path: Path) -> None:
    """Verify full end-to-end patch bump on a mock project tree."""
    create_mock_project(tmp_path, current_version="0.1.0")

    result = bump(level="patch", dry_run=False, root=tmp_path)
    assert result == "0.1.1"

    pyproject_file = tmp_path / "pyproject.toml"
    assert read_version_from_pyproject(pyproject_file) == "0.1.1"

    vars_file = tmp_path / "src" / "values" / "variables.json"
    assert json.loads(vars_file.read_text(encoding="utf-8"))["version"] == "0.1.1"

    # Verify frozen docs copy
    frozen_spec = (
        tmp_path
        / "docs"
        / "version"
        / "0.1.1"
        / "dev"
        / "specifications"
        / "architecture.md"
    )
    assert frozen_spec.exists()
    assert frozen_spec.read_text(encoding="utf-8") == "# Spec Architecture\n"

    # Verify frozen site copy
    frozen_site = tmp_path / "site" / "version" / "0.1.1" / "index.html"
    assert frozen_site.exists()

    # Verify changelog updated
    changelog_content = (tmp_path / "docs" / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [Unreleased]" in changelog_content
    assert "### Added\n- \n\n## [0.1.1](docs/version/0.1.1/)" in changelog_content
    assert "- Initial canonical feature set." in changelog_content

    # Verify unreleased/dev reset while maintaining subfolders
    unreleased_spec = (
        tmp_path
        / "docs"
        / "version"
        / "unreleased"
        / "dev"
        / "specifications"
        / "architecture.md"
    )
    assert not unreleased_spec.exists()
    assert (
        tmp_path
        / "docs"
        / "version"
        / "unreleased"
        / "dev"
        / "specifications"
        / "contracts"
    ).is_dir()


def test_bump_minor_and_major_execution_on_tmp_path(tmp_path: Path) -> None:
    """Verify minor and major bumps update files and create version directories."""
    create_mock_project(tmp_path, current_version="0.1.0")

    minor_version = bump(level="minor", dry_run=False, root=tmp_path)
    assert minor_version == "0.2.0"
    assert (tmp_path / "docs" / "version" / "0.2.0").is_dir()
    assert read_version_from_pyproject(tmp_path / "pyproject.toml") == "0.2.0"

    major_version = bump(level="major", dry_run=False, root=tmp_path)
    assert major_version == "1.0.0"
    assert (tmp_path / "docs" / "version" / "1.0.0").is_dir()
    assert read_version_from_pyproject(tmp_path / "pyproject.toml") == "1.0.0"


def test_cli_main_dry_run(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Verify CLI main entrypoint with --dry-run and --root flags."""
    create_mock_project(tmp_path, current_version="0.1.0")

    main(["minor", "--dry-run", "--root", str(tmp_path)])
    captured = capsys.readouterr()

    assert "[DRY-RUN]" in captured.out
    assert "0.2.0" in captured.out
