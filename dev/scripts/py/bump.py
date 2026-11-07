#!/usr/bin/env python3
"""Version bump and documentation freeze automation for Whisker."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tomllib


def calculate_next_version(current_version: str, level: str) -> str:
    """Calculate next SemVer version given current version string and bump level."""
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)", current_version.strip())
    if not match:
        raise ValueError(f"Current version '{current_version}' does not match SemVer format X.Y.Z")
    major, minor, patch = map(int, match.groups())
    if level == "patch":
        return f"{major}.{minor}.{patch + 1}"
    elif level == "minor":
        return f"{major}.{minor + 1}.0"
    elif level == "major":
        return f"{major + 1}.0.0"
    else:
        raise ValueError(f"Invalid bump level: '{level}'. Expected 'patch', 'minor', or 'major'.")


def read_version_from_pyproject(pyproject_path: Path) -> str:
    """Read project.version from pyproject.toml."""
    if not pyproject_path.is_file():
        raise FileNotFoundError(f"pyproject.toml not found at {pyproject_path}")
    with open(pyproject_path, "rb") as f:
        data = tomllib.load(f)
    try:
        return str(data["project"]["version"])
    except KeyError:
        raise ValueError(f"Missing [project].version in {pyproject_path}")


def update_pyproject_version(pyproject_path: Path, new_version: str) -> None:
    """Update project.version inside pyproject.toml while preserving comments and structure."""
    content = pyproject_path.read_text(encoding="utf-8")
    pattern = r'(?m)^(\s*version\s*=\s*")[^"]+(")'
    if not re.search(pattern, content):
        raise ValueError(f"Could not find version field in {pyproject_path}")
    new_content = re.sub(pattern, rf"\g<1>{new_version}\g<2>", content)
    pyproject_path.write_text(new_content, encoding="utf-8")


def update_variables_json(variables_path: Path, new_version: str) -> None:
    """Update version property inside variables JSON file."""
    if variables_path.is_file():
        data = json.loads(variables_path.read_text(encoding="utf-8"))
    else:
        data = {}
    data["version"] = new_version
    variables_path.parent.mkdir(parents=True, exist_ok=True)
    variables_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def update_changelog(changelog_path: Path, new_version: str, release_date: str | None = None) -> None:
    """Transform active Unreleased block in CHANGELOG.md into a new versioned release header."""
    if not changelog_path.is_file():
        raise FileNotFoundError(f"Changelog not found at {changelog_path}")
    date_str = release_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    content = changelog_path.read_text(encoding="utf-8")
    pattern = re.compile(r"^##\s+\[?Unreleased\]?(?:\s*\([^)]*\))?", re.MULTILINE | re.IGNORECASE)
    if not pattern.search(content):
        raise ValueError(f"Could not find '## [Unreleased]' section in {changelog_path}")
    replacement = (
        "## [Unreleased]\n\n"
        "### Added\n"
        "- \n\n"
        f"## [{new_version}](docs/version/{new_version}/) - {date_str}"
    )
    new_content = pattern.sub(replacement, content, count=1)
    changelog_path.write_text(new_content, encoding="utf-8")


def reset_unreleased_dev(dev_dir: Path) -> list[str]:
    """Reset docs/version/unreleased/dev/ for next development cycle while maintaining subfolder structure."""
    removed_files: list[str] = []
    if not dev_dir.exists() or not dev_dir.is_dir():
        return removed_files
    for item in list(dev_dir.rglob("*")):
        if item.is_file():
            if item.name == ".gitkeep":
                continue
            removed_files.append(str(item))
            item.unlink()
    for root, dirs, files in os.walk(dev_dir):
        dir_path = Path(root)
        if not any(dir_path.iterdir()):
            (dir_path / ".gitkeep").touch()
    return removed_files


def bump(level: str = "patch", dry_run: bool = False, root: Path | None = None) -> str:
    """Execute version bump and freeze documentation."""
    if root is None:
        candidate = Path(__file__).resolve().parents[3]
        root = candidate if (candidate / "pyproject.toml").is_file() else Path.cwd()
    root = root.resolve()

    pyproject_path = root / "pyproject.toml"
    current_version = read_version_from_pyproject(pyproject_path)
    next_version = calculate_next_version(current_version, level)

    docs_unreleased = root / "docs" / "version" / "unreleased"
    docs_target = root / "docs" / "version" / next_version

    site_unreleased = root / "site" / "version" / "unreleased"
    site_target = root / "site" / "version" / next_version

    changelog_path = root / "docs" / "CHANGELOG.md"
    variables_path = root / "src" / "values" / "variables.json"
    unreleased_dev = root / "docs" / "version" / "unreleased" / "dev"

    if dry_run:
        print(f"[DRY-RUN] Current version: {current_version} -> Next version ({level}): {next_version}")
        if docs_unreleased.exists() and docs_unreleased.is_dir():
            print(f"[DRY-RUN] Would copy {docs_unreleased} -> {docs_target}")
        if site_unreleased.exists() and site_unreleased.is_dir():
            print(f"[DRY-RUN] Would copy {site_unreleased} -> {site_target}")
        if changelog_path.exists():
            print(f"[DRY-RUN] Would update {changelog_path} with release [{next_version}]")
        print(f"[DRY-RUN] Would update {pyproject_path} version to '{next_version}'")
        print(f"[DRY-RUN] Would update {variables_path} version to '{next_version}'")
        if unreleased_dev.exists() and unreleased_dev.is_dir():
            print(f"[DRY-RUN] Would reset {unreleased_dev} while maintaining subfolder structure")
        return next_version

    if docs_unreleased.exists() and docs_unreleased.is_dir():
        shutil.copytree(docs_unreleased, docs_target, dirs_exist_ok=True)

    if site_unreleased.exists() and site_unreleased.is_dir():
        shutil.copytree(site_unreleased, site_target, dirs_exist_ok=True)

    if changelog_path.exists():
        update_changelog(changelog_path, next_version)

    update_pyproject_version(pyproject_path, next_version)

    if variables_path.parent.exists() or variables_path.exists():
        update_variables_json(variables_path, next_version)

    if unreleased_dev.exists() and unreleased_dev.is_dir():
        reset_unreleased_dev(unreleased_dev)

    print(f"Successfully bumped version from {current_version} to {next_version} ({level})")
    return next_version


def main(argv: list[str] | None = None) -> None:
    """CLI entrypoint for version bumping."""
    parser = argparse.ArgumentParser(description="Bump project version and freeze documentation.")
    parser.add_argument(
        "level",
        nargs="?",
        default="patch",
        choices=["patch", "minor", "major"],
        help="Version bump level (patch, minor, major). Default: patch.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate the bump process without making any changes to disk.",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Project root directory (defaults to auto-detected repository root).",
    )
    args = parser.parse_args(argv)
    try:
        bump(level=args.level, dry_run=args.dry_run, root=args.root)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
