"""Run the shared Alembic migration tree against a database URL or engine.

Modules call ``upgrade_head`` or ``upgrade_engine`` on open instead of issuing their
own DDL. The URL uses SQLAlchemy syntax: ``postgresql+psycopg://...`` in production
or ``sqlite+aiosqlite:///path`` for the offline fallback.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from alembic.config import Config
from sqlalchemy import Engine

from alembic import command

ALEMBIC_DIR: Path = Path(__file__).resolve().parents[2] / "alembic"


def sqlite_url(path: str | Path) -> str:
    """Return a synchronous SQLAlchemy URL for a SQLite file path. ``:memory:`` is not supported."""
    text = str(path)
    if text == ":memory:":
        raise ValueError("sqlite_url needs a file path; ':memory:' has no shared state")
    return f"sqlite:///{text}"


def _config() -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(ALEMBIC_DIR))
    return cfg


def upgrade_head(url: str) -> None:
    """Upgrade the database at ``url`` to the latest revision. Safe to call repeatedly.

    Alembic's env.py runs ``aiosqlite`` URLs through ``asyncio.run``, which fails inside a
    running event loop. In that case the upgrade runs on a worker thread instead.
    """
    cfg = _config()
    cfg.attributes["url"] = url
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        command.upgrade(cfg, "head")
        return
    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(command.upgrade, cfg, "head").result()


def upgrade_engine(engine: Engine) -> None:
    """Upgrade the database behind an existing engine. Needed for in-memory SQLite."""
    cfg = _config()
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
