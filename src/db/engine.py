"""Engines for the Whisker database, selected by ``WHISKER_DATABASE_URL``.

``postgresql+psycopg://`` is the primary target. ``sqlite:///<file>`` is the offline
fallback. ``Database`` (core) uses the async engine built from the URL. The music and
finance stores still use the sync engine built from the same URL.
"""

from __future__ import annotations

import os
import threading
from collections.abc import AsyncIterator, Iterator, Mapping, Sequence
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Any

from sqlalchemy import Connection, Engine, Result, create_engine, event, text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from .migrate import upgrade_head

URL_ENV = "WHISKER_DATABASE_URL"
DEFAULT_SQLITE_PATH = "whisker.db"
POSTGRES_PREFIX = "postgresql+psycopg://"
SQLITE_PREFIX = "sqlite:///"
ASYNC_SQLITE_PREFIX = "sqlite+aiosqlite:///"


def normalize_url(url: str) -> str:
    """Return the canonical URL: ``postgresql+psycopg://...`` or ``sqlite:///<file>``.

    ``sqlite+aiosqlite:///`` is accepted and mapped to ``sqlite:///``. The async engine
    adds the driver itself.
    """
    if url.startswith(ASYNC_SQLITE_PREFIX):
        url = SQLITE_PREFIX + url[len(ASYNC_SQLITE_PREFIX) :]
    if url.startswith((POSTGRES_PREFIX, SQLITE_PREFIX)):
        return url
    raise ValueError(f"{URL_ENV} must start with '{POSTGRES_PREFIX}' or '{SQLITE_PREFIX}'")


def resolve_url(path: str | Path | None = None) -> str:
    """Return ``WHISKER_DATABASE_URL`` when it is set, else a SQLite file for ``path``."""
    configured = os.environ.get(URL_ENV, "").strip()
    if configured:
        return normalize_url(configured)
    return SQLITE_PREFIX + (str(path) if path else DEFAULT_SQLITE_PATH)


def is_sqlite(url: str) -> bool:
    return normalize_url(url).startswith(SQLITE_PREFIX)


def _configure_sqlite_connection(dbapi_connection: Any, _record: Any) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.execute("PRAGMA busy_timeout = 5000")
    cursor.close()


def build_sync_engine(url: str) -> Engine:
    """Sync engine (psycopg v3 or sqlite3). Builds without connecting."""
    url = normalize_url(url)
    if not is_sqlite(url):
        return create_engine(url, pool_pre_ping=True)
    engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 30})
    event.listen(engine, "connect", _configure_sqlite_connection)
    return engine


def build_async_engine(url: str) -> AsyncEngine:
    """Async engine (psycopg async or aiosqlite). Builds without connecting.

    SQLite files use ``NullPool``: each checkout opens its own connection, so a pooled
    aiosqlite connection never crosses into a different event loop.
    """
    url = normalize_url(url)
    if not is_sqlite(url):
        return create_async_engine(url, pool_pre_ping=True)
    async_url = ASYNC_SQLITE_PREFIX + url[len(SQLITE_PREFIX) :]
    engine = create_async_engine(async_url, poolclass=NullPool, connect_args={"timeout": 30})
    event.listen(engine.sync_engine, "connect", _configure_sqlite_connection)
    return engine


_MIGRATED: set[str] = set()
_MIGRATE_LOCK = threading.Lock()


def ensure_schema(url: str) -> None:
    """Run ``alembic upgrade head`` once per URL in this process. SQLite files also get WAL."""
    url = normalize_url(url)
    with _MIGRATE_LOCK:
        if url in _MIGRATED:
            return
        upgrade_head(url)
        if is_sqlite(url):
            engine = create_engine(url)
            try:
                with engine.begin() as connection:
                    connection.exec_driver_sql("PRAGMA journal_mode = WAL")
            finally:
                engine.dispose()
        _MIGRATED.add(url)


def _named(sql: str, params: Sequence[Any] | Mapping[str, Any]) -> tuple[str, dict[str, Any]]:
    """Turn ``?`` placeholders into named binds so ``text()`` runs them on every driver."""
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
    """Statement runner bound to one sync transaction."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def execute(self, sql: str, params: Sequence[Any] | Mapping[str, Any] = ()) -> Cursor:
        statement, binds = _named(sql, params)
        return Cursor(self._connection.execute(text(statement), binds))

    def executemany(self, sql: str, seq: Sequence[Sequence[Any]]) -> None:
        for params in seq:
            self.execute(sql, params)


class AsyncTx:
    """Statement runner bound to one async transaction."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def execute(self, sql: str, params: Sequence[Any] | Mapping[str, Any] = ()) -> Cursor:
        statement, binds = _named(sql, params)
        return Cursor(await self._connection.execute(text(statement), binds))

    async def executemany(self, sql: str, seq: Sequence[Sequence[Any]]) -> None:
        for params in seq:
            await self.execute(sql, params)


class EngineManager:
    """Sync engine for the stores that are not async yet (music, cooling-off vault)."""

    def __init__(self, path: str | None = None, *, url: str | None = None) -> None:
        self.url = normalize_url(url) if url is not None else resolve_url(path)
        self.engine = build_sync_engine(self.url)
        ensure_schema(self.url)

    @contextmanager
    def begin(self) -> Iterator[Tx]:
        """Open one transaction. It commits on clean exit and rolls back on error."""
        with self.engine.begin() as connection:
            yield Tx(connection)

    def dispose(self) -> None:
        self.engine.dispose()


@asynccontextmanager
async def async_transaction(engine: AsyncEngine) -> AsyncIterator[AsyncTx]:
    """Open one async transaction on ``engine``. It commits on clean exit and rolls back on error."""
    async with engine.begin() as connection:
        yield AsyncTx(connection)


__all__ = [
    "URL_ENV",
    "AsyncTx",
    "Cursor",
    "EngineManager",
    "Tx",
    "async_transaction",
    "build_async_engine",
    "build_sync_engine",
    "ensure_schema",
    "is_sqlite",
    "normalize_url",
    "resolve_url",
]
