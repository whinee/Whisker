"""Alembic migration round trip and database verification.

Verifies:
1. SQLite upgrade/downgrade/upgrade round trip and idempotency.
2. PostgreSQL upgrade/downgrade/upgrade migration round trip using psycopg2-binary.
3. PostgreSQL connection pooling at runtime using asyncpg.
4. SQLite fallback operation when PostgreSQL is absent.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from pathlib import Path
import sys

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.pool import AsyncAdaptedQueuePool, NullPool

from alembic import command
from src.core.database import Database
from src.core.models import ChatMessage, ChatSession, KanbanCard
from src.db import ALEMBIC_DIR, sqlite_url, upgrade_head
from src.db.engine import build_async_engine, build_sync_engine, normalize_url, resolve_url


def _config(url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(ALEMBIC_DIR))
    cfg.attributes["url"] = url
    return cfg


def test_sqlite_upgrade_downgrade_upgrade_round_trip(tmp_path: Path) -> None:
    url = sqlite_url(tmp_path / "migrate.db")
    cfg = _config(url)

    command.upgrade(cfg, "head")
    tables = set(inspect(create_engine(url)).get_table_names())
    assert {
        "chat_sessions",
        "tracks",
        "medications",
        "maribank_account",
        "cooling_off_items",
        "cooling_off_audit_log",
    } <= tables

    command.downgrade(cfg, "base")
    remaining = set(inspect(create_engine(url)).get_table_names())
    assert "chat_sessions" not in remaining
    assert "tracks" not in remaining

    command.upgrade(cfg, "head")
    assert "chat_sessions" in set(inspect(create_engine(url)).get_table_names())


def test_upgrade_head_is_idempotent(tmp_path: Path) -> None:
    url = sqlite_url(tmp_path / "idem.db")
    upgrade_head(url)
    upgrade_head(url)


def test_env_reuses_already_imported_tables_module(tmp_path: Path) -> None:
    """Importing src.db.tables first, then running env.py, must not redefine tables."""
    from sqlmodel import SQLModel

    import src.db.tables as tables_module

    before = {name: id(table) for name, table in SQLModel.metadata.tables.items()}
    assert "chat_sessions" in before

    upgrade_head(sqlite_url(tmp_path / "shared.db"))

    after = {name: id(table) for name, table in SQLModel.metadata.tables.items()}
    assert after == before
    assert sys.modules["src.db.tables"] is tables_module


def test_postgres_upgrade_downgrade_upgrade_round_trip(postgres_url: str) -> None:
    """Test Alembic upgrade -> downgrade -> upgrade on PostgreSQL via psycopg2-binary."""
    # Ensure URL is migrated using psycopg2
    sync_url = postgres_url
    if sync_url.startswith("postgresql+asyncpg://"):
        sync_url = "postgresql+psycopg2://" + sync_url[len("postgresql+asyncpg://"):]
    elif sync_url.startswith("postgresql://"):
        sync_url = "postgresql+psycopg2://" + sync_url[len("postgresql://"):]

    cfg = _config(sync_url)
    command.upgrade(cfg, "head")

    inspector_engine = create_engine(sync_url)
    try:
        tables = set(inspect(inspector_engine).get_table_names())
        assert {
            "chat_sessions",
            "chat_messages",
            "kanban_cards",
            "task_nodes",
            "bubbled_queries",
            "tracks",
            "cooling_off_items",
            "client_review_cards",
        } <= tables

        command.downgrade(cfg, "base")
        remaining = set(inspect(inspector_engine).get_table_names())
        assert "chat_sessions" not in remaining
        assert "kanban_cards" not in remaining
        assert "tracks" not in remaining

        command.upgrade(cfg, "head")
        restored = set(inspect(inspector_engine).get_table_names())
        assert "chat_sessions" in restored
        assert "kanban_cards" in restored
    finally:
        inspector_engine.dispose()


@pytest.mark.anyio
async def test_postgres_runtime_connection_pooling_via_asyncpg(postgres_url: str) -> None:
    """Test PostgreSQL runtime connection pooling using asyncpg driver."""
    async_url = postgres_url
    if async_url.startswith("postgresql+psycopg2://"):
        async_url = "postgresql+asyncpg://" + async_url[len("postgresql+psycopg2://"):]
    elif async_url.startswith("postgresql://"):
        async_url = "postgresql+asyncpg://" + async_url[len("postgresql://"):]
    elif not async_url.startswith("postgresql+asyncpg://"):
        async_url = "postgresql+asyncpg://" + async_url.split("://", 1)[1]

    # Build engine with explicit pool configuration
    engine = build_async_engine(async_url, pool_size=5, max_overflow=10)
    try:
        assert engine.dialect.name == "postgresql"
        assert engine.driver == "asyncpg"
        assert isinstance(engine.pool, AsyncAdaptedQueuePool)
        assert engine.pool.size() == 5
        assert engine.pool._max_overflow == 10

        # Run concurrent database transactions to verify connection pool checkout/checkin
        async def worker(worker_id: int) -> None:
            async with engine.begin() as conn:
                res = await conn.execute(text("SELECT CAST(:worker_id AS integer) AS id, pg_backend_pid() AS pid"), {"worker_id": worker_id})
                row = res.mappings().fetchone()
                assert row is not None
                assert row["id"] == worker_id

        tasks = [worker(i) for i in range(15)]
        await asyncio.gather(*tasks)
    finally:
        await engine.dispose()


@pytest.mark.anyio
async def test_sqlite_fallback_when_postgresql_absent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure SQLite fallback remains fully operational when PostgreSQL is absent."""
    monkeypatch.delenv("WHISKER_DATABASE_URL", raising=False)
    fallback_db_file = tmp_path / "fallback_offline.db"

    # Initialize Database with local SQLite fallback
    db = Database(fallback_db_file)
    try:
        assert fallback_db_file.exists()
        assert db.url.startswith("sqlite:///")
        assert db.engine.dialect.name == "sqlite"
        assert db.engine.driver == "aiosqlite"
        assert isinstance(db.engine.sync_engine.pool, NullPool)

        # Verify CRUD operations work cleanly on the fallback SQLite database
        now = datetime.now(UTC)
        session = ChatSession(
            session_id="fallback-session-1",
            title="Offline Session",
            created_at=now,
            updated_at=now,
            model="local-model",
            metadata={"offline": True},
        )
        created = await db.create_session(session)
        assert created.session_id == "fallback-session-1"

        fetched = await db.get_session("fallback-session-1")
        assert fetched is not None
        assert fetched.title == "Offline Session"

        card = KanbanCard(
            card_id="card-fallback-1",
            title="Local Task",
            description="Created while offline",
            status="backlog",
            priority="normal",
            assigned_tier="local",
            category="offline",
            is_pinned=False,
            created_at=now,
            updated_at=now,
            dependencies=[],
        )
        await db.create_card(card)
        cards = await db.list_cards()
        assert any(c.card_id == "card-fallback-1" for c in cards)
    finally:
        await db.close()
