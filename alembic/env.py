"""Alembic environment for Whisker.

Database URL comes from the ``DATABASE_URL`` environment variable, or from
``sqlalchemy.url`` in ``alembic.ini`` when the variable is unset. Two drivers are
supported:

- ``postgresql+psycopg://...`` (primary, sync engine via psycopg v3)
- ``sqlite+aiosqlite:///...`` (offline fallback, run through an async engine)

A caller that already holds a connection can pass it through
``config.attributes["connection"]``. The in-memory SQLite stores use this.
"""

from __future__ import annotations

import asyncio
import importlib.util
import os
import sys
from logging.config import fileConfig
from pathlib import Path

from sqlalchemy import Connection, create_engine, pool
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.engine import make_url
from sqlmodel import SQLModel

from alembic import context

try:
    config = context.config
except AttributeError:
    from alembic.config import Config

    config = Config()

# Register the table modules on ``SQLModel.metadata`` exactly once. Reuse the module
# under its normal dotted name when it is already imported, so that src.clinical and
# this env.py share one definition. Load by path only when it is missing. Importing
# the package instead would run ``src/__init__.py`` -> ``core/app.py`` -> ``create_app()``,
# which re-enters this migration.
_REPO_ROOT = Path(__file__).resolve().parents[1]
for _rel in ("src/db/tables.py", "src/clinical/tables.py", "src/finance/models.py"):
    _name = _rel.removesuffix(".py").replace("/", ".")
    if _name in sys.modules:
        continue
    _spec = importlib.util.spec_from_file_location(_name, _REPO_ROOT / _rel)
    assert _spec is not None and _spec.loader is not None
    _module = importlib.util.module_from_spec(_spec)
    sys.modules[_name] = _module
    _spec.loader.exec_module(_module)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

env_url = config.attributes.get("url") or os.environ.get("DATABASE_URL")
if env_url:
    # Escape "%" for configparser interpolation, so percent-encoded passwords survive.
    config.set_main_option("sqlalchemy.url", str(env_url).replace("%", "%%"))

target_metadata = SQLModel.metadata


def _database_url() -> str:
    url = config.get_main_option("sqlalchemy.url") or ""
    if not url or url.startswith("driver://"):
        raise RuntimeError(
            "No database URL. Set DATABASE_URL to postgresql+psycopg2://... "
            "(or postgresql+asyncpg://...) or sqlite+aiosqlite:///..."
        )
    return url


def _migration_url(url: str) -> str:
    """Return synchronous migration URL, ensuring PostgreSQL migrations use psycopg2 and strip asyncpg."""
    try:
        parsed = make_url(url)
        if parsed.drivername.startswith("postgresql") or parsed.drivername == "postgres":
            parsed = parsed.set(drivername="postgresql+psycopg2")
            return parsed.render_as_string(hide_password=False)
    except Exception:
        pass
    if "+asyncpg" in url:
        url = url.replace("+asyncpg", "+psycopg2")
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://") :]
    elif url.startswith("postgres://"):
        url = "postgresql+psycopg2://" + url[len("postgres://") :]
    if url.startswith("postgresql") and "+asyncpg" in url:
        raise ValueError("asyncpg driver prefix must be stripped for migration runner")
    return url


def include_object(obj, name, type_, reflected, compare_to):  # type: ignore[no-untyped-def]
    """Skip SQLite FTS5 virtual tables and their shadow tables, which SQLAlchemy cannot model."""
    return not (type_ == "table" and name and (name == "chunks_fts" or name.startswith("chunks_fts_")))


def run_migrations_offline() -> None:
    """Emit SQL for the migration chain without connecting."""
    raw_url = _database_url()
    url = _migration_url(raw_url)
    if url.startswith("postgresql"):
        if "+asyncpg" in url:
            raise ValueError("asyncpg driver prefix must be stripped for migration runner")
        if not url.startswith("postgresql+psycopg2://"):
            raise ValueError("offline migrations must use psycopg2-binary driver (postgresql+psycopg2://)")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        include_object=include_object,
        literal_binds=True,
        render_as_batch=url.startswith("sqlite"),
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def _do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        include_object=include_object,
        render_as_batch=connection.dialect.name == "sqlite",
    )
    with context.begin_transaction():
        context.run_migrations()


async def _run_async_migrations() -> None:
    engine = create_async_engine(_database_url(), poolclass=pool.NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(_do_run_migrations)
    await engine.dispose()


def run_migrations_online() -> None:
    """Apply migrations to a live database."""
    existing = config.attributes.get("connection")
    if existing is not None:
        _do_run_migrations(existing)
        return

    raw_url = _database_url()
    if raw_url.startswith("sqlite+aiosqlite"):
        asyncio.run(_run_async_migrations())
        return

    mig_url = _migration_url(raw_url)
    if mig_url.startswith("postgresql"):
        if "+asyncpg" in mig_url:
            raise ValueError("asyncpg driver prefix must be stripped for migration runner")
        if not mig_url.startswith("postgresql+psycopg2://"):
            raise ValueError("online migrations must use psycopg2-binary driver (postgresql+psycopg2://)")
    engine = create_engine(mig_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        _do_run_migrations(connection)
    engine.dispose()


try:
    _is_offline = context.is_offline_mode()
except (AttributeError, RuntimeError):
    _is_offline = None

if _is_offline is True:
    run_migrations_offline()
elif _is_offline is False:
    run_migrations_online()
