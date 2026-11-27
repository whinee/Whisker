"""Engines for the Whisker database, selected by ``WHISKER_DATABASE_URL``.

``postgresql+psycopg://`` is the primary target. ``sqlite:///<file>`` is the offline
fallback. ``Database`` (core) uses the async engine built from the URL. The music and
finance stores still use the sync engine built from the same URL.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import dis
import os
import sys
import threading
from collections.abc import AsyncIterator, Coroutine, Iterator, Mapping, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from types import TracebackType
from typing import Any, Self

from sqlalchemy import Connection, Engine, Result, create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool
from sqlmodel.ext.asyncio.session import AsyncSession

from .migrate import upgrade_head

URL_ENV = "WHISKER_DATABASE_URL"
DEFAULT_SQLITE_PATH = "whisker.db"
POSTGRES_PREFIX = "postgresql+psycopg://"
SQLITE_PREFIX = "sqlite:///"
ASYNC_SQLITE_PREFIX = "sqlite+aiosqlite:///"


def normalize_url(url: str) -> str:
    """Return the canonical URL for engine construction.

    ``sqlite+aiosqlite:///`` is accepted and mapped to ``sqlite:///``. Standard
    ``postgresql://`` and ``postgres://`` prefixes default to ``postgresql+asyncpg://``.
    Explicit driver prefixes ``postgresql+asyncpg://``, ``postgresql+psycopg2://``,
    and ``postgresql+psycopg://`` are preserved.
    """
    if url.startswith(ASYNC_SQLITE_PREFIX):
        return SQLITE_PREFIX + url[len(ASYNC_SQLITE_PREFIX) :]
    if url.startswith("postgres://"):
        return "postgresql+asyncpg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+asyncpg://" + url[len("postgresql://") :]
    if url.startswith(
        ("postgresql+asyncpg://", "postgresql+psycopg2://", "postgresql+psycopg://")
    ):
        return url
    if url.startswith(SQLITE_PREFIX):
        return url
    raise ValueError(
        f"{URL_ENV} must start with 'postgresql...', 'postgres...', or '{SQLITE_PREFIX}'"
    )


def resolve_url(path: str | Path | None = None) -> str:
    """Return ``WHISKER_DATABASE_URL`` or ``DATABASE_URL`` when set, else a SQLite file for ``path``."""
    configured = (
        os.environ.get(URL_ENV, "").strip()
        or os.environ.get("DATABASE_URL", "").strip()
    )
    if configured:
        return normalize_url(configured)
    return SQLITE_PREFIX + (str(path) if path else DEFAULT_SQLITE_PATH)


def is_sqlite(url: str) -> bool:
    return normalize_url(url).startswith(SQLITE_PREFIX)


def _configure_sqlite_connection(dbapi_connection: Any, _record: Any) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode = WAL")
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.execute("PRAGMA busy_timeout = 5000")
    cursor.close()


def build_sync_engine(url: str) -> Engine:
    """Sync engine (psycopg2 or psycopg for PostgreSQL, sqlite3 for SQLite). Builds without connecting."""
    url = normalize_url(url)
    if not is_sqlite(url):
        sync_url = url
        if sync_url.startswith("postgresql+asyncpg://"):
            sync_url = (
                "postgresql+psycopg2://" + sync_url[len("postgresql+asyncpg://") :]
            )
        elif sync_url.startswith("postgresql://"):
            sync_url = "postgresql+psycopg2://" + sync_url[len("postgresql://") :]
        return create_engine(sync_url, pool_pre_ping=True)
    engine = create_engine(
        url, connect_args={"check_same_thread": False, "timeout": 30}
    )
    event.listen(engine, "connect", _configure_sqlite_connection)
    return engine


def build_async_engine(
    url: str,
    *,
    pool_size: int = 10,
    max_overflow: int = 20,
    pool_recycle: int = 3600,
    pool_pre_ping: bool = True,
) -> AsyncEngine:
    """Async engine (asyncpg for PostgreSQL or aiosqlite for SQLite). Builds without connecting.

    PostgreSQL connection pooling is configured via AsyncAdaptedQueuePool with pre-ping,
    pool_size, and max_overflow. SQLite files use ``NullPool``: each checkout opens its
    own connection, so a pooled aiosqlite connection never crosses into a different event loop.
    """
    url = normalize_url(url)
    if not is_sqlite(url):
        if url.startswith("postgresql+psycopg://"):
            return create_async_engine(url, pool_pre_ping=pool_pre_ping)
        try:
            parsed = make_url(url)
            if parsed.drivername.startswith("postgresql") or parsed.drivername == "postgres":
                async_url = parsed.set(drivername="postgresql+asyncpg").render_as_string(
                    hide_password=False
                )
            else:
                async_url = url
        except Exception:
            async_url = url
            if async_url.startswith("postgresql+psycopg2://"):
                async_url = (
                    "postgresql+asyncpg://" + async_url[len("postgresql+psycopg2://") :]
                )
            elif not async_url.startswith("postgresql+asyncpg://"):
                async_url = "postgresql+asyncpg://" + async_url.split("://", 1)[-1]
        return create_async_engine(
            async_url,
            pool_pre_ping=pool_pre_ping,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_recycle=pool_recycle,
        )
    async_url = ASYNC_SQLITE_PREFIX + url[len(SQLITE_PREFIX) :]
    engine = create_async_engine(
        async_url, poolclass=NullPool, connect_args={"timeout": 30}
    )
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


def _named(
    sql: str, params: Sequence[Any] | Mapping[str, Any]
) -> tuple[str, dict[str, Any]]:
    """Turn ``?`` placeholders into named binds so ``text()`` runs them on every driver.

    Leaves string literals, comments, and postgres operators (??, ?|, ?&) untouched.
    """
    if isinstance(params, Mapping):
        return sql, dict(params)
    out: list[str] = []
    binds: dict[str, Any] = {}
    param_idx = 0
    i = 0
    n = len(sql)
    in_single = False
    in_double = False
    in_line_comment = False
    in_block_comment = False

    while i < n:
        c = sql[i]
        c2 = sql[i : i + 2]

        if in_line_comment:
            out.append(c)
            if c == "\n":
                in_line_comment = False
            i += 1
            continue

        if in_block_comment:
            out.append(c)
            if c2 == "*/":
                out.append("/")
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue

        if in_single:
            out.append(c)
            if c == "'":
                if i + 1 < n and sql[i + 1] == "'":
                    out.append(sql[i + 1])
                    i += 2
                    continue
                in_single = False
            i += 1
            continue

        if in_double:
            out.append(c)
            if c == '"':
                if i + 1 < n and sql[i + 1] == '"':
                    out.append(sql[i + 1])
                    i += 2
                    continue
                in_double = False
            i += 1
            continue

        if c2 == "--":
            in_line_comment = True
            out.append(c2)
            i += 2
            continue
        if c2 == "/*":
            in_block_comment = True
            out.append(c2)
            i += 2
            continue

        if c == "'":
            in_single = True
            out.append(c)
            i += 1
            continue
        if c == '"':
            in_double = True
            out.append(c)
            i += 1
            continue

        if c == "?":
            if i + 1 < n and sql[i + 1] in ("?", "|", "&"):
                out.append(sql[i : i + 2])
                i += 2
                continue
            name = f"p{param_idx}"
            out.append(f":{name}")
            if param_idx < len(params):
                binds[name] = params[param_idx]
            param_idx += 1
            i += 1
            continue

        out.append(c)
        i += 1

    if param_idx != len(params):
        raise ValueError(f"expected {param_idx} parameters, got {len(params)}")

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

    def execute(
        self, sql: str, params: Sequence[Any] | Mapping[str, Any] = ()
    ) -> Cursor:
        statement, binds = _named(sql, params)
        return Cursor(self._connection.execute(text(statement), binds))

    def executemany(self, sql: str, seq: Sequence[Sequence[Any]]) -> None:
        for params in seq:
            self.execute(sql, params)


class AsyncTx:
    """Statement runner bound to one async transaction."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def execute(
        self, sql: str, params: Sequence[Any] | Mapping[str, Any] = ()
    ) -> Cursor:
        statement, binds = _named(sql, params)
        return Cursor(await self._connection.execute(text(statement), binds))

    async def executemany(self, sql: str, seq: Sequence[Sequence[Any]]) -> None:
        for params in seq:
            await self.execute(sql, params)


class EngineManager:
    """Async engine manager for Whisker stores."""

    def __init__(
        self,
        path: str | Path | None = None,
        *,
        url: str | None = None,
        migrate: bool = True,
    ) -> None:
        self.url = normalize_url(url) if url is not None else resolve_url(path)
        self.engine: AsyncEngine = build_async_engine(self.url)
        if migrate:
            ensure_schema(self.url)

    @asynccontextmanager
    async def begin(self) -> AsyncIterator[AsyncTx]:
        """Open one async transaction. It commits on clean exit and rolls back on error."""
        async with async_transaction(self.engine) as tx:
            yield tx

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        """Open one async SQLModel session."""
        async with AsyncSession(self.engine, expire_on_commit=False) as session:
            yield session

    async def dispose(self) -> None:
        await self.engine.dispose()

    def close(self) -> None:
        self.engine.sync_engine.dispose(close=False)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        await self.dispose()


@asynccontextmanager
async def async_transaction(engine: AsyncEngine) -> AsyncIterator[AsyncTx]:
    """Open one async transaction on ``engine``. It commits on clean exit and rolls back on error."""
    async with engine.begin() as connection:
        yield AsyncTx(connection)


def run_sync[T](coro: Coroutine[Any, Any, T]) -> T:
    """Run an async coroutine synchronously, safe even when an event loop is already running."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop is None:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def is_caller_awaiting() -> bool:
    """Return True when the caller of the method that calls this helper uses ``await``.

    The helper must be called directly from a method, so frame 2 is that method's caller.
    The check reads the bytecode after the call instruction: ``GET_AWAITABLE`` or
    ``BEFORE_ASYNC_WITH`` means the result is awaited.
    """
    try:
        if not hasattr(sys, "_getframe"):
            return False
        frame = sys._getframe(2)
        instructions = list(dis.get_instructions(frame.f_code))
        for index, instr in enumerate(instructions):
            if instr.offset == frame.f_lasti:
                if index + 1 < len(instructions):
                    return instructions[index + 1].opname in (
                        "GET_AWAITABLE",
                        "BEFORE_ASYNC_WITH",
                    )
                break
    except (AttributeError, IndexError, TypeError, ValueError):
        return False
    return False


class AwaitableResult[T]:
    """Wraps an eagerly-resolved value so it can be accessed directly or awaited."""

    def __init__(self, value: T) -> None:
        self._value = value

    def __await__(self) -> Any:
        async def _resolve() -> T:
            return self._value

        return _resolve().__await__()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._value, name)

    def __getitem__(self, item: Any) -> Any:
        return self._value[item]  # type: ignore[index]

    def __bool__(self) -> bool:
        return bool(self._value)

    def __len__(self) -> int:
        return len(self._value)  # type: ignore[arg-type]

    def __iter__(self) -> Iterator[Any]:
        return iter(self._value)  # type: ignore[call-overload]

    def __eq__(self, other: object) -> bool:
        if isinstance(other, AwaitableResult):
            return self._value == other._value
        return self._value == other

    def __repr__(self) -> str:
        return repr(self._value)


__all__ = [
    "URL_ENV",
    "AsyncTx",
    "AwaitableResult",
    "Cursor",
    "EngineManager",
    "Tx",
    "async_transaction",
    "build_async_engine",
    "build_sync_engine",
    "ensure_schema",
    "is_caller_awaiting",
    "is_sqlite",
    "normalize_url",
    "resolve_url",
    "run_sync",
]
