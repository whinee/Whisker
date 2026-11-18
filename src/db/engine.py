"""Shared database engine for Whisker.

``WHISKER_DATABASE_URL`` selects the database. ``postgresql+psycopg://`` is the primary
target. ``sqlite+aiosqlite:///`` is the offline fallback, used when the variable is unset
and a file path is given. ``EngineManager`` runs ``alembic upgrade head`` when it opens.
"""

from __future__ import annotations

import os
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from sqlalchemy import Connection, Engine, Result, create_engine, event, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import StaticPool

from .migrate import upgrade_engine, upgrade_head

URL_ENV = "WHISKER_DATABASE_URL"
DEFAULT_SQLITE_PATH = "whisker.db"
POSTGRES_PREFIX = "postgresql+psycopg://"
SQLITE_PREFIX = "sqlite+aiosqlite:///"
MEMORY_URL = SQLITE_PREFIX + ":memory:"


def resolve_url(path: str | Path | None = None) -> str:
    """Return the database URL from ``WHISKER_DATABASE_URL``, else a SQLite file for ``path``.

    The environment variable wins over ``path`` when both are set.
    """
    configured = os.environ.get(URL_ENV, "").strip()
    if configured:
        if not configured.startswith((POSTGRES_PREFIX, SQLITE_PREFIX)):
            raise ValueError(
                f"{URL_ENV} must start with '{POSTGRES_PREFIX}' or '{SQLITE_PREFIX}'"
            )
        return configured
    target = str(path) if path is not None else DEFAULT_SQLITE_PATH
    if target == ":memory:":
        return MEMORY_URL
    return SQLITE_PREFIX + target


def _named(sql: str, params: Sequence[Any] | Mapping[str, Any]) -> tuple[str, dict[str, Any]]:
    """Turn ``?`` placeholders into named binds so SQLAlchemy ``text()`` runs them on any driver."""
    if isinstance(params, Mapping):
        return sql, dict(params)
    parts = sql.split("?")
    if len(parts) - 1 != len(params):
        raise ValueError(f"expected {len(parts) - 1} parameters, got {len(params)}")
    out = [parts[0]]
    binds: dict[str, Any] = {}
    for index, part in enumerate(parts[1:]):
        name = f"p{index}"
        out.append(f":{name}{part}")
        binds[name] = params[index]
    return "".join(out), binds


class Cursor:
    """Eagerly fetched statement result with ``fetchone``, ``fetchall`` and ``rowcount``."""

    def __init__(self, result: Result[Any]) -> None:
        self.rowcount = result.rowcount
        self._rows: list[dict[str, Any]] = (
            [dict(row) for row in result.mappings()] if result.returns_rows else []
        )

    def fetchone(self) -> dict[str, Any] | None:
        return self._rows[0] if self._rows else None

    def fetchall(self) -> list[dict[str, Any]]:
        return list(self._rows)


class Tx:
    """sqlite3-style statement runner bound to one transaction."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def execute(self, sql: str, params: Sequence[Any] | Mapping[str, Any] = ()) -> Cursor:
        statement, binds = _named(sql, params)
        return Cursor(self._connection.execute(text(statement), binds))

    def executemany(self, sql: str, seq: Sequence[Sequence[Any]]) -> None:
        for params in seq:
            self.execute(sql, params)


def _sqlite_connect(memory: bool) -> Any:
    def configure(dbapi_connection: Any, _record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.execute("PRAGMA busy_timeout = 5000")
        if not memory:
            cursor.execute("PRAGMA journal_mode = WAL")
        cursor.close()

    return configure


class EngineManager:
    """Owns the sync engine for a Whisker database and migrates it to Alembic head on open."""

    def __init__(self, url: str | None = None, *, path: str | Path | None = None) -> None:
        self.url = url if url is not None else resolve_url(path)
        self.is_memory = self.url == MEMORY_URL
        self.engine = self._build_engine()
        self._async: AsyncEngine | None = None
        if self.is_memory:
            upgrade_engine(self.engine)
        else:
            upgrade_head(self.url)
            if self.url.startswith(SQLITE_PREFIX):
                # The WAL setting persists in the file, so one connection is enough.
                with self.engine.connect() as connection:
                    connection.exec_driver_sql("PRAGMA journal_mode = WAL")

    def _build_engine(self) -> Engine:
        if not self.url.startswith("sqlite"):
            return create_engine(self.url, pool_pre_ping=True)
        sync_url = self.url.replace("sqlite+aiosqlite", "sqlite", 1)
        kwargs: dict[str, Any] = {"connect_args": {"check_same_thread": False, "timeout": 30}}
        if self.is_memory:
            kwargs["poolclass"] = StaticPool
        engine = create_engine(sync_url, **kwargs)
        event.listen(engine, "connect", _sqlite_connect(self.is_memory))
        return engine

    @property
    def async_engine(self) -> AsyncEngine:
        """Async engine for the same URL, created on first use."""
        if self._async is None:
            self._async = create_async_engine(self.url)
        return self._async

    @contextmanager
    def begin(self) -> Iterator[Tx]:
        """Open one transaction. It commits on clean exit and rolls back on error."""
        with self.engine.begin() as connection:
            yield Tx(connection)

    def dispose(self) -> None:
        self.engine.dispose()


__all__ = ["URL_ENV", "Cursor", "EngineManager", "Tx", "resolve_url"]
