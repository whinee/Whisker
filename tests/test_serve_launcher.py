"""Tests for the ``whisker serve`` API key launcher. Uses temp key files only."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from whisker import cli
from whisker.cli import ApiKeyError, load_api_key, main


def _key_file(tmp_path: Path, mode: int, content: str = "test-key-value\n") -> Path:
    path = tmp_path / "api-key"
    path.write_text(content, encoding="utf-8")
    path.chmod(mode)
    return path


def test_load_api_key_accepts_mode_600(tmp_path: Path) -> None:
    path = _key_file(tmp_path, 0o600)
    assert load_api_key(path) == "test-key-value"


@pytest.mark.parametrize("mode", [0o644, 0o640, 0o620, 0o666, 0o400])
def test_load_api_key_rejects_other_modes(tmp_path: Path, mode: int) -> None:
    path = _key_file(tmp_path, mode)
    with pytest.raises(ApiKeyError, match="mode 600") as exc:
        load_api_key(path)
    assert "test-key-value" not in str(exc.value)


def test_load_api_key_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ApiKeyError, match="not found"):
        load_api_key(tmp_path / "absent")


def test_load_api_key_rejects_empty_file(tmp_path: Path) -> None:
    path = _key_file(tmp_path, 0o600, content="  \n")
    with pytest.raises(ApiKeyError, match="empty"):
        load_api_key(path)


def test_load_api_key_rejects_symlink(tmp_path: Path) -> None:
    target = _key_file(tmp_path, 0o600)
    link = tmp_path / "link"
    link.symlink_to(target)
    with pytest.raises(ApiKeyError, match="not a regular file"):
        load_api_key(link)


def test_serve_refuses_to_start_without_key_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    started: list[object] = []
    monkeypatch.setattr(cli, "API_KEY_PATH", tmp_path / "absent")
    monkeypatch.setitem(__import__("sys").modules, "uvicorn", _FakeUvicorn(started))
    monkeypatch.delenv("WHISKER_API_KEY", raising=False)

    assert main(["serve"]) == 1
    assert started == []
    assert "Refusing to start" in capsys.readouterr().err
    assert "WHISKER_API_KEY" not in os.environ


def test_serve_refuses_to_start_on_bad_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    started: list[object] = []
    path = _key_file(tmp_path, 0o644)
    monkeypatch.setattr(cli, "API_KEY_PATH", path)
    monkeypatch.setitem(__import__("sys").modules, "uvicorn", _FakeUvicorn(started))
    monkeypatch.delenv("WHISKER_API_KEY", raising=False)

    assert main(["serve"]) == 1
    assert started == []
    captured = capsys.readouterr()
    assert "Refusing to start" in captured.err
    assert "test-key-value" not in captured.out + captured.err


def test_serve_starts_loopback_with_key_in_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    started: list[object] = []
    monkeypatch.setattr(cli, "API_KEY_PATH", _key_file(tmp_path, 0o600))
    monkeypatch.setitem(__import__("sys").modules, "uvicorn", _FakeUvicorn(started))
    monkeypatch.delenv("WHISKER_API_KEY", raising=False)

    assert main(["serve"]) == 0
    assert started == [("whisker.core.app:app", "127.0.0.1", 8000)]
    assert os.environ["WHISKER_API_KEY"] == "test-key-value"
    monkeypatch.delenv("WHISKER_API_KEY", raising=False)


class _FakeUvicorn:
    """Stand-in for the uvicorn module that records the run call instead of serving."""

    def __init__(self, calls: list[object]) -> None:
        self._calls = calls

    def run(self, app: str, host: str, port: int) -> None:
        self._calls.append((app, host, port))
