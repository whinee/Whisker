"""Tests for the whisker-git-sync runner (src/sync/git_sync.py)."""

from __future__ import annotations

import subprocess
from pathlib import Path

from whisker.sync.git_sync import main, run_git_sync
from whisker.sync.gitdetect import MANAGED_BEGIN


def _make_repo(path: Path) -> Path:
    (path / ".git").mkdir(parents=True)
    return path


class _FakeGit:
    """Records git calls and answers the few queries the runner makes."""

    def __init__(self, dirty: dict[str, bool] | None = None, push_rc: int = 0) -> None:
        self.dirty = dirty or {}
        self.push_rc = push_rc
        self.calls: list[tuple[str, tuple[str, ...]]] = []

    def __call__(self, args, cwd: Path) -> subprocess.CompletedProcess[str]:
        args = tuple(args)
        self.calls.append((cwd.name, args))
        if args[:2] == ("rev-parse", "--abbrev-ref"):
            out = "main"
        elif args[:1] == ("status",):
            out = " M file.md\n" if self.dirty.get(cwd.name) else ""
        else:
            out = ""
        rc = self.push_rc if args[:1] == ("push",) else 0
        return subprocess.CompletedProcess(
            args, rc, stdout=out, stderr="remote rejected"
        )


def test_dry_run_pushes_nothing_and_writes_no_stignore(tmp_path: Path) -> None:
    _make_repo(tmp_path / "alpha")
    fake = _FakeGit()

    report = run_git_sync(tmp_path, remote="gitea", apply=False, run=fake)

    assert report["stignore"] is None
    assert not (tmp_path / ".stignore").exists()
    assert not any(args[0] == "push" for _, args in fake.calls)
    assert report["git_trees"][0]["action"] == "would-push"  # type: ignore[index]


def test_apply_pushes_clean_repo_and_writes_stignore(tmp_path: Path) -> None:
    _make_repo(tmp_path / "alpha")
    fake = _FakeGit()

    report = run_git_sync(tmp_path, remote="gitea", apply=True, run=fake)

    push = [args for _, args in fake.calls if args[0] == "push"]
    assert push == [("push", "gitea", "HEAD:refs/heads/main")]
    text = (tmp_path / ".stignore").read_text(encoding="utf-8")
    assert MANAGED_BEGIN in text
    assert "/alpha" in text
    assert report["git_trees"][0]["ok"] is True  # type: ignore[index]


def test_apply_skips_dirty_repo_without_pushing(tmp_path: Path) -> None:
    _make_repo(tmp_path / "alpha")
    fake = _FakeGit(dirty={"alpha": True})

    report = run_git_sync(tmp_path, remote="gitea", apply=True, run=fake)

    assert not any(args[0] == "push" for _, args in fake.calls)
    entry = report["git_trees"][0]  # type: ignore[index]
    assert entry["action"] == "skipped-dirty"  # type: ignore[index]
    assert entry["ok"] is False  # type: ignore[index]


def test_push_failure_is_reported_not_raised(tmp_path: Path) -> None:
    _make_repo(tmp_path / "alpha")
    fake = _FakeGit(push_rc=1)

    report = run_git_sync(tmp_path, remote="gitea", apply=True, run=fake)

    entry = report["git_trees"][0]  # type: ignore[index]
    assert entry["action"] == "push-failed"  # type: ignore[index]
    assert "remote rejected" in entry["error"]  # type: ignore[index]


def test_non_git_trees_are_not_pushed(tmp_path: Path) -> None:
    (tmp_path / "plain").mkdir()
    (tmp_path / "plain" / "note.md").write_text("x", encoding="utf-8")
    fake = _FakeGit()

    report = run_git_sync(tmp_path, remote="gitea", apply=True, run=fake)

    assert report["git_trees"] == []
    assert not any(args[0] == "push" for _, args in fake.calls)


def test_main_dry_run_exits_zero(tmp_path: Path, capsys) -> None:
    _make_repo(tmp_path / "alpha")

    code = main([str(tmp_path), "--remote", "gitea"])

    assert code == 0
    assert "would-push alpha" in capsys.readouterr().out
    assert not (tmp_path / ".stignore").exists()
