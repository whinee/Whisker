from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any


class LexicalStore:
    """Small local SQLite FTS5 index, used alongside Qdrant dense retrieval."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialise()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialise(self) -> None:
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=NORMAL")
            db.execute("""
                CREATE TABLE IF NOT EXISTS file_state (
                    corpus TEXT NOT NULL,
                    source_path TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    chunk_count INTEGER NOT NULL,
                    indexed_at TEXT NOT NULL,
                    PRIMARY KEY (corpus, source_path)
                )
                """)
            db.execute("""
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
            db.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
                    point_id UNINDEXED,
                    corpus UNINDEXED,
                    source_path UNINDEXED,
                    title,
                    heading,
                    text,
                    tokenize='unicode61'
                )
                """)
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_chunks_source ON chunks(corpus, source_path)"
            )

    def get_file_hash(self, corpus: str, source_path: str) -> str | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT sha256 FROM file_state WHERE corpus=? AND source_path=?",
                (corpus, source_path),
            ).fetchone()
            return str(row["sha256"]) if row else None

    def replace_source(
        self,
        *,
        corpus: str,
        source_path: str,
        sha256: str,
        indexed_at: str,
        chunks: list[dict[str, Any]],
    ) -> None:
        with self._connect() as db:
            old_ids = [
                row["point_id"]
                for row in db.execute(
                    "SELECT point_id FROM chunks WHERE corpus=? AND source_path=?",
                    (corpus, source_path),
                ).fetchall()
            ]
            if old_ids:
                db.executemany(
                    "DELETE FROM chunks_fts WHERE point_id=?",
                    [(point_id,) for point_id in old_ids],
                )
            db.execute(
                "DELETE FROM chunks WHERE corpus=? AND source_path=?",
                (corpus, source_path),
            )
            db.execute(
                "DELETE FROM file_state WHERE corpus=? AND source_path=?",
                (corpus, source_path),
            )

            for chunk in chunks:
                db.execute(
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
                db.execute(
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

            db.execute(
                """INSERT INTO file_state
                (corpus, source_path, sha256, chunk_count, indexed_at)
                VALUES (?, ?, ?, ?, ?)""",
                (corpus, source_path, sha256, len(chunks), indexed_at),
            )

    def remove_source(self, corpus: str, source_path: str) -> None:
        with self._connect() as db:
            old_ids = [
                row["point_id"]
                for row in db.execute(
                    "SELECT point_id FROM chunks WHERE corpus=? AND source_path=?",
                    (corpus, source_path),
                ).fetchall()
            ]
            if old_ids:
                db.executemany(
                    "DELETE FROM chunks_fts WHERE point_id=?",
                    [(point_id,) for point_id in old_ids],
                )
            db.execute(
                "DELETE FROM chunks WHERE corpus=? AND source_path=?",
                (corpus, source_path),
            )
            db.execute(
                "DELETE FROM file_state WHERE corpus=? AND source_path=?",
                (corpus, source_path),
            )

    def file_states(self, corpus: str) -> dict[str, str]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT source_path, sha256 FROM file_state WHERE corpus=?", (corpus,)
            ).fetchall()
            return {str(row["source_path"]): str(row["sha256"]) for row in rows}

    def search(
        self, query: str, corpora: list[str], limit: int
    ) -> list[dict[str, Any]]:
        terms = re.findall(r"[\w-]{2,}", query, flags=re.UNICODE)
        if not terms:
            return []
        # Quote every term so user punctuation cannot turn into arbitrary FTS syntax.
        match_expression = " OR ".join(
            '"' + term.replace('"', '""') + '"' for term in terms[:24]
        )
        placeholders = ",".join("?" for _ in corpora)
        sql = f"""SELECT point_id, corpus, source_path, title, heading, text,
                         bm25(chunks_fts) AS rank
                  FROM chunks_fts
                  WHERE chunks_fts MATCH ? AND corpus IN ({placeholders})
                  ORDER BY rank ASC LIMIT ?"""
        with self._connect() as db:
            rows = db.execute(sql, (match_expression, *corpora, limit)).fetchall()
            return [dict(row) for row in rows]

    def stats(self) -> dict[str, Any]:
        with self._connect() as db:
            file_rows = db.execute(
                "SELECT corpus, COUNT(*) AS files, SUM(chunk_count) AS chunks FROM file_state GROUP BY corpus"
            ).fetchall()
            chunk_rows = db.execute(
                "SELECT corpus, COUNT(*) AS chunks FROM chunks GROUP BY corpus"
            ).fetchall()
        return {
            "files": {row["corpus"]: row["files"] for row in file_rows},
            "chunks": {row["corpus"]: row["chunks"] for row in chunk_rows},
        }
