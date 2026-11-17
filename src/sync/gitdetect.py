"""Detect Git repositories under a sync root and build Syncthing ignore rules."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

MANAGED_BEGIN = "# BEGIN whisker-sync managed"
MANAGED_END = "# END whisker-sync managed"
STIGNORE_NAME = ".stignore"

# Build and cache trees that never sync, regardless of Git layout.
EXCLUDED_DIR_NAMES: tuple[str, ...] = (
    ".venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
)


def find_git_repos(root: Path) -> list[Path]:
    """Return every directory under root that holds a `.git` entry.

    The walk stops at each repository it finds, so nested repositories are
    covered by their outermost repository. Symlinks are not followed.
    """
    root = root.resolve()
    repos: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        if ".git" in dirnames or ".git" in filenames:
            repos.append(Path(dirpath))
            dirnames.clear()
            continue
        dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIR_NAMES]
    return sorted(repos)


def build_stignore_rules(root: Path) -> list[str]:
    """Build Syncthing ignore patterns that exclude every Git repository under root."""
    root = root.resolve()
    rules: list[str] = []
    for repo in find_git_repos(root):
        rel = repo.relative_to(root).as_posix()
        rules.append("*" if rel == "." else f"/{rel}")
    rules.extend(f"**/{name}" for name in EXCLUDED_DIR_NAMES)
    return rules


def merge_managed_block(existing: str, rules: Sequence[str]) -> str:
    """Replace the managed block in existing text, or append one.

    Lines outside the managed markers stay untouched, so hand-written rules
    survive regeneration.
    """
    block = "\n".join([MANAGED_BEGIN, *rules, MANAGED_END]) + "\n"
    if MANAGED_BEGIN in existing and MANAGED_END in existing:
        head, _, rest = existing.partition(MANAGED_BEGIN)
        _, _, tail = rest.partition(MANAGED_END)
        tail = tail.removeprefix("\n")
        return head + block + tail
    if not existing:
        return block
    if existing.endswith("\n\n"):
        sep = ""
    elif existing.endswith("\n"):
        sep = "\n"
    else:
        sep = "\n\n"
    return existing + sep + block


def write_stignore(root: Path) -> Path:
    """Regenerate the managed `.stignore` block for root and write it atomically."""
    root = root.resolve()
    target = root / STIGNORE_NAME
    existing = target.read_text(encoding="utf-8") if target.exists() else ""
    content = merge_managed_block(existing, build_stignore_rules(root))
    tmp = target.with_name(STIGNORE_NAME + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, target)
    return target
