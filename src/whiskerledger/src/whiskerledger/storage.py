from __future__ import annotations

import asyncio
import concurrent.futures
import hashlib
import json
import logging
import re
from collections.abc import AsyncIterator, Coroutine, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

from .policy import anonymize_for_research, record_audit_log_entry

logger = logging.getLogger(__name__)


class VectorDeleter(Protocol):
    """Only the vector deletion needed for tombstones; tests pass a fake."""

    def delete_source(self, collection: str, corpus: str, source_path: str) -> None: ...


class _AsyncTransaction:
    """Statement runner over one async SQLAlchemy connection. Rows come back as dicts."""

    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def execute(self, sql: str, params: Sequence[Any] = ()) -> _Cursor:
        return _Cursor(await self._connection.exec_driver_sql(sql, tuple(params)))

    async def executemany(self, sql: str, seq: Sequence[Sequence[Any]]) -> None:
        for params in seq:
            await self.execute(sql, params)


class _Cursor:
    def __init__(self, result: Any) -> None:
        self._rows = (
            [dict(row) for row in result.mappings()] if result.returns_rows else []
        )

    def fetchone(self) -> dict[str, Any] | None:
        return self._rows[0] if self._rows else None

    def fetchall(self) -> list[dict[str, Any]]:
        return list(self._rows)


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    """Run ``coro`` from sync code. Works inside a running event loop by using a worker thread."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


class LexicalStore:
    """Small local SQLite FTS5 index, used alongside Qdrant dense retrieval.

    The ``a_*`` methods are the async implementation. The sync methods without the prefix
    wrap them for callers that are not async. The engine uses ``NullPool``, so each
    operation opens its own aiosqlite connection and works from any event loop.
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._engine: AsyncEngine = create_async_engine(
            f"sqlite+aiosqlite:///{path}",
            poolclass=NullPool,
            connect_args={"timeout": 30},
        )
        _run(self.a_initialise())

    async def a_close(self) -> None:
        """Dispose of the underlying SQLAlchemy async engine and release resources."""
        await self._engine.dispose()

    def close(self) -> None:
        """Synchronously dispose of the engine."""
        _run(self.a_close())

    @asynccontextmanager
    async def _connect(self) -> AsyncIterator[_AsyncTransaction]:
        """One transaction: commits on clean exit, rolls back on error."""
        async with self._engine.begin() as connection:
            yield _AsyncTransaction(connection)

    async def a_initialise(self) -> None:
        async with self._connect() as db:
            await db.execute("PRAGMA journal_mode=WAL")
            await db.execute("PRAGMA synchronous=NORMAL")
            await db.execute("""
                CREATE TABLE IF NOT EXISTS file_state (
                    corpus TEXT NOT NULL,
                    source_path TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    chunk_count INTEGER NOT NULL,
                    indexed_at TEXT NOT NULL,
                    PRIMARY KEY (corpus, source_path)
                )
                """)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS chunks (
                    point_id TEXT PRIMARY KEY,
                    corpus TEXT NOT NULL,
                    source_path TEXT NOT NULL,
                    title TEXT NOT NULL,
                    heading TEXT NOT NULL,
                    text TEXT NOT NULL,
                    tags_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """)
            await db.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
                    point_id UNINDEXED,
                    corpus UNINDEXED,
                    source_path UNINDEXED,
                    title,
                    heading,
                    text,
                    tokenize='porter unicode61'
                )
                """)
            await db.execute(
                "CREATE INDEX IF NOT EXISTS idx_chunks_source ON chunks(corpus, source_path)"
            )
            await db.execute("""
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    occurred_at TEXT NOT NULL,
                    action TEXT NOT NULL,
                    corpus TEXT NOT NULL,
                    source_path TEXT NOT NULL,
                    point_ids_json TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    actor TEXT NOT NULL
                )
                """)
            await db.execute("""
                CREATE TRIGGER IF NOT EXISTS audit_log_no_update
                BEFORE UPDATE ON audit_log
                BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END
                """)
            await db.execute("""
                CREATE TRIGGER IF NOT EXISTS audit_log_no_delete
                BEFORE DELETE ON audit_log
                BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END
                """)

    # Sync wrappers: same names and signatures as before the async conversion.

    def get_file_hash(self, corpus: str, source_path: str) -> str | None:
        return _run(self.a_get_file_hash(corpus, source_path))

    def replace_source(
        self,
        *,
        corpus: str,
        source_path: str,
        sha256: str,
        indexed_at: str,
        chunks: list[dict[str, Any]],
    ) -> None:
        _run(
            self.a_replace_source(
                corpus=corpus,
                source_path=source_path,
                sha256=sha256,
                indexed_at=indexed_at,
                chunks=chunks,
            )
        )

    def remove_source(self, corpus: str, source_path: str) -> None:
        _run(self.a_remove_source(corpus, source_path))

    def purge_source(
        self, *, corpus: str, source_path: str, reason: str, actor: str
    ) -> list[str]:
        return _run(
            self.a_purge_source(
                corpus=corpus, source_path=source_path, reason=reason, actor=actor
            )
        )

    def audit_rows(self) -> list[dict[str, Any]]:
        return _run(self.a_audit_rows())

    def file_states(self, corpus: str) -> dict[str, str]:
        return _run(self.a_file_states(corpus))

    def search(
        self, query: str, corpora: list[str], limit: int
    ) -> list[dict[str, Any]]:
        return _run(self.a_search(query, corpora, limit))

    def stats(self) -> dict[str, Any]:
        return _run(self.a_stats())

    # Async implementation.

    async def a_get_file_hash(self, corpus: str, source_path: str) -> str | None:
        async with self._connect() as db:
            row = (
                await db.execute(
                    "SELECT sha256 FROM file_state WHERE corpus=? AND source_path=?",
                    (corpus, source_path),
                )
            ).fetchone()
            return str(row["sha256"]) if row else None

    async def _delete_source_rows(
        self, db: _AsyncTransaction, corpus: str, source_path: str
    ) -> None:
        rows = (
            await db.execute(
                "SELECT point_id FROM chunks WHERE corpus=? AND source_path=?",
                (corpus, source_path),
            )
        ).fetchall()
        point_ids = [(row["point_id"],) for row in rows]
        if point_ids:
            await db.executemany("DELETE FROM chunks_fts WHERE point_id=?", point_ids)
        await db.execute(
            "DELETE FROM chunks WHERE corpus=? AND source_path=?",
            (corpus, source_path),
        )
        await db.execute(
            "DELETE FROM file_state WHERE corpus=? AND source_path=?",
            (corpus, source_path),
        )

    async def a_replace_source(
        self,
        *,
        corpus: str,
        source_path: str,
        sha256: str,
        indexed_at: str,
        chunks: list[dict[str, Any]],
    ) -> None:
        async with self._connect() as db:
            await self._delete_source_rows(db, corpus, source_path)
            for chunk in chunks:
                await db.execute(
                    """INSERT INTO chunks
                    (point_id, corpus, source_path, title, heading, text, tags_json, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        chunk["point_id"],
                        corpus,
                        source_path,
                        chunk["title"],
                        chunk["heading"],
                        chunk["text"],
                        json.dumps(chunk["tags"]),
                        indexed_at,
                    ),
                )
                await db.execute(
                    """INSERT INTO chunks_fts
                    (point_id, corpus, source_path, title, heading, text)
                    VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        chunk["point_id"],
                        corpus,
                        source_path,
                        chunk["title"],
                        chunk["heading"],
                        chunk["text"],
                    ),
                )
            await db.execute(
                """INSERT INTO file_state
                (corpus, source_path, sha256, chunk_count, indexed_at)
                VALUES (?, ?, ?, ?, ?)""",
                (corpus, source_path, sha256, len(chunks), indexed_at),
            )

    async def a_remove_source(self, corpus: str, source_path: str) -> None:
        async with self._connect() as db:
            await self._delete_source_rows(db, corpus, source_path)

    async def a_purge_source(
        self, *, corpus: str, source_path: str, reason: str, actor: str
    ) -> list[str]:
        """Delete FTS rows, chunk rows and file state for one source, then append an audit row.

        Runs in one transaction, so the audit row exists only when the purge committed.
        Returns the point ids that were removed.
        """
        async with self._connect() as db:
            rows = (
                await db.execute(
                    "SELECT point_id FROM chunks WHERE corpus=? AND source_path=?",
                    (corpus, source_path),
                )
            ).fetchall()
            point_ids = [str(row["point_id"]) for row in rows]
            await self._delete_source_rows(db, corpus, source_path)
            await db.execute(
                """INSERT INTO audit_log
                (occurred_at, action, corpus, source_path, point_ids_json, reason, actor)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    datetime.now(UTC).isoformat(),
                    "tombstone_purge",
                    corpus,
                    source_path,
                    json.dumps(point_ids),
                    reason,
                    actor,
                ),
            )
        return point_ids

    async def a_audit_rows(self) -> list[dict[str, Any]]:
        async with self._connect() as db:
            rows = (await db.execute("SELECT * FROM audit_log ORDER BY id")).fetchall()
            return [dict(row) for row in rows]

    async def a_file_states(self, corpus: str) -> dict[str, str]:
        async with self._connect() as db:
            rows = (
                await db.execute(
                    "SELECT source_path, sha256 FROM file_state WHERE corpus=?",
                    (corpus,),
                )
            ).fetchall()
            return {str(row["source_path"]): str(row["sha256"]) for row in rows}

    async def a_search(
        self, query: str, corpora: list[str], limit: int
    ) -> list[dict[str, Any]]:
        terms = re.findall(r"[\w-]{2,}", query, flags=re.UNICODE)
        if not terms:
            return []
        # Quote every term so user punctuation cannot turn into arbitrary FTS syntax.
        if len(terms) > 24:
            logger.warning(
                "lexical query has %d terms; only the first 24 are searched", len(terms)
            )
        match_expression = " OR ".join(
            '"' + term.replace('"', '""') + '"' for term in terms[:24]
        )
        placeholders = ",".join("?" for _ in corpora)
        sql = f"""SELECT point_id, corpus, source_path, title, heading, text,
                         bm25(chunks_fts, 0.0, 0.0, 0.0, 5.0, 2.5, 1.0) AS rank
                  FROM chunks_fts
                  WHERE chunks_fts MATCH ? AND corpus IN ({placeholders})
                  ORDER BY rank ASC LIMIT ?"""
        async with self._connect() as db:
            rows = (
                await db.execute(sql, (match_expression, *corpora, limit))
            ).fetchall()
            return [dict(row) for row in rows]

    async def a_stats(self) -> dict[str, Any]:
        async with self._connect() as db:
            file_rows = (
                await db.execute(
                    "SELECT corpus, COUNT(*) AS files, SUM(chunk_count) AS chunks"
                    " FROM file_state GROUP BY corpus"
                )
            ).fetchall()
            chunk_rows = (
                await db.execute(
                    "SELECT corpus, COUNT(*) AS chunks FROM chunks GROUP BY corpus"
                )
            ).fetchall()
        return {
            "files": {row["corpus"]: row["files"] for row in file_rows},
            "chunks": {row["corpus"]: row["chunks"] for row in chunk_rows},
        }


def purge_tombstone(
    *,
    vectors: VectorDeleter,
    lexical: LexicalStore,
    collection: str,
    corpus: str,
    source_path: str,
    reason: str = "status: tombstone",
    actor: str = "whiskerledger",
    content: str | None = None,
    metadata: dict[str, Any] | None = None,
    consented_research: bool = False,
    audit_log_path: Path | None = None,
    research_archive_dir: Path | None = None,
) -> list[str]:
    """Erase a tombstoned source from Qdrant and FTS5, then record it in the audit log under RA 10173 Section 16.

    Vectors go first. If Qdrant fails, the exception propagates before any SQLite change
    or audit row, so the next index run can retry the whole purge.
    If marked for consented research retention, an anonymization filter strips direct identifiers before archival.
    """
    anonymized_hash: str | None = None
    if consented_research and content:
        anon_text, anon_meta = anonymize_for_research(content, metadata)
        anonymized_hash = hashlib.sha256(anon_text.encode("utf-8")).hexdigest()
        if research_archive_dir is not None:
            research_archive_dir.mkdir(parents=True, exist_ok=True)
            safe_name = source_path.replace("/", "_").replace("\\", "_")
            archive_file = research_archive_dir / f"anon-{safe_name}"
            archive_file.write_text(anon_text, encoding="utf-8")

    vectors.delete_source(collection, corpus, source_path)
    removed_point_ids = lexical.purge_source(
        corpus=corpus, source_path=source_path, reason=reason, actor=actor
    )

    content_hash = hashlib.sha256((content or source_path).encode("utf-8")).hexdigest()
    audit_entry = {
        "timestamp": datetime.now(UTC).isoformat(),
        "event": "atomic_tombstone_purge",
        "statutory_basis": "RA 10173 Section 16 Right to Erasure",
        "corpus": corpus,
        "source_path": source_path,
        "purged_point_ids": removed_point_ids,
        "cryptographic_hash": content_hash,
        "consented_research_retained": consented_research,
        "anonymized_hash": anonymized_hash,
        "actor": actor,
        "reason": reason,
    }
    record_audit_log_entry(audit_entry, audit_log_path)

    return removed_point_ids
