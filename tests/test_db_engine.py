"""Engine construction for WHISKER_DATABASE_URL. None of these tests open a connection."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.pool import NullPool

from whisker.db.engine import (
    build_async_engine,
    build_sync_engine,
    normalize_url,
    resolve_url,
)

POSTGRES_URL = "postgresql+psycopg://whisker:secret@127.0.0.1:1/whisker"


def test_postgres_url_builds_async_engine_without_connecting() -> None:
    engine = build_async_engine(POSTGRES_URL)
    try:
        assert isinstance(engine, AsyncEngine)
        assert engine.dialect.name == "postgresql"
        assert engine.driver == "psycopg"
    finally:
        engine.sync_engine.dispose(close=False)


def test_postgres_url_builds_sync_engine_without_connecting() -> None:
    engine = build_sync_engine(POSTGRES_URL)
    try:
        assert engine.dialect.name == "postgresql"
        assert engine.driver == "psycopg"
    finally:
        engine.dispose(close=False)


def test_sqlite_file_async_engine_uses_null_pool(tmp_path: Path) -> None:
    engine = build_async_engine(f"sqlite:///{tmp_path}/x.db")
    try:
        assert engine.driver == "aiosqlite"
        assert isinstance(engine.sync_engine.pool, NullPool)
    finally:
        engine.sync_engine.dispose(close=False)


def test_aiosqlite_scheme_is_accepted_and_normalized() -> None:
    assert normalize_url("sqlite+aiosqlite:///var/whisker.db") == "sqlite:///var/whisker.db"


def test_unknown_scheme_is_rejected() -> None:
    with pytest.raises(ValueError, match="WHISKER_DATABASE_URL must start with"):
        normalize_url("mysql://example/whisker")


def test_env_var_wins_over_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WHISKER_DATABASE_URL", POSTGRES_URL)
    assert resolve_url("ignored.db") == POSTGRES_URL
