"""whisker-git-sync: push Git trees to Gitea and keep Syncthing away from them.

Git trees under the sync root sync through Gitea. Syncthing gets an
auto-generated `.stignore` that excludes every repository and cache directory.
Non-Git trees are left to Syncthing and are only reported here.

The runner is a dry run unless `--apply` is passed. A dry run changes nothing,
including `.stignore`.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from .gitdetect import find_git_repos, write_stignore

Runner = Callable[[Sequence[str], Path], subprocess.CompletedProcess[str]]


def _run_git(args: Sequence[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )


@dataclass(frozen=True)
class RepoStatus:
    path: Path
    branch: str
    dirty: bool


def repo_status(repo: Path, run: Runner = _run_git) -> RepoStatus:
    """Read the current branch and whether the working tree has changes."""
    branch = run(["rev-parse", "--abbrev-ref", "HEAD"], repo).stdout.strip()
    dirty = bool(run(["status", "--porcelain"], repo).stdout.strip())
    return RepoStatus(path=repo, branch=branch, dirty=dirty)


def push_to_gitea(
    repo: Path, remote: str, run: Runner = _run_git
) -> subprocess.CompletedProcess[str]:
    """Push the current branch to the Gitea remote. Never force-pushes."""
    branch = run(["rev-parse", "--abbrev-ref", "HEAD"], repo).stdout.strip()
    return run(["push", remote, f"HEAD:refs/heads/{branch}"], repo)


def run_git_sync(
    root: Path,
    *,
    remote: str,
    apply: bool = False,
    run: Runner = _run_git,
) -> dict[str, object]:
    """Sync every Git tree under root to Gitea and regenerate `.stignore`.

    With apply=False, the function only reports what it would push. It does not
    write `.stignore` and does not run `git push`.
    """
    root = root.resolve()
    repos = find_git_repos(root)
    report: list[dict[str, object]] = []
    for repo in repos:
        status = repo_status(repo, run)
        entry: dict[str, object] = {
            "repo": repo.relative_to(root).as_posix() if repo != root else ".",
            "branch": status.branch,
            "dirty": status.dirty,
            "action": "would-push" if not apply else "pushed",
            "ok": True,
        }
        if apply:
            if status.dirty:
                entry["action"] = "skipped-dirty"
                entry["ok"] = False
            else:
                result = push_to_gitea(repo, remote, run)
                entry["ok"] = result.returncode == 0
                if result.returncode != 0:
                    entry["action"] = "push-failed"
                    entry["error"] = result.stderr.strip()[:500]
        report.append(entry)

    stignore: str | None = None
    if apply:
        stignore = str(write_stignore(root))
    return {
        "root": str(root),
        "apply": apply,
        "git_trees": report,
        "stignore": stignore,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="whisker-git-sync",
        description="Sync Git trees to Gitea and generate the Syncthing .stignore.",
    )
    parser.add_argument("root", type=Path, help="Sync root that holds the Git trees")
    parser.add_argument(
        "--remote",
        required=True,
        help="Gitea remote name or URL to push to (for example, a remote configured in each repo)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Push clean repos and write .stignore. Without this flag, nothing changes.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = run_git_sync(args.root, remote=args.remote, apply=args.apply)
    for entry in report["git_trees"]:  # type: ignore[union-attr]
        print(
            f"[whisker-git-sync] {entry['action']} {entry['repo']} "  # type: ignore[index]
            f"branch={entry['branch']} dirty={entry['dirty']}"  # type: ignore[index]
        )
    if report["stignore"]:
        print(f"[whisker-git-sync] wrote {report['stignore']}")
    failed = any(not e["ok"] for e in report["git_trees"])  # type: ignore[union-attr]
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
