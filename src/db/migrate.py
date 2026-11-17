"""Run the shared Alembic migration tree against a database URL.

Modules call ``upgrade_head`` on open instead of issuing their own DDL. The URL
uses SQLAlchemy syntax: ``postgresql+psycopg://...`` in production or
``sqlite:///path`` for a local file.
"""

from __future__ import annotations

from pathlib import Path

from alembic.config import Config

from alembic import command

ALEMBIC_DIR: Path = Path(__file__).resolve().parents[2] / "alembic"


def sqlite_url(path: str | Path) -> str:
    """Return a SQLAlchemy URL for a SQLite file path. ``:memory:`` is not supported."""
    text = str(path)
    if text == ":memory:":
        raise ValueError("sqlite_url needs a file path; ':memory:' has no shared state")
    return f"sqlite:///{text}"


def upgrade_head(url: str) -> None:
    """Upgrade the database at ``url`` to the latest revision. Safe to call repeatedly."""
    cfg = Config()
    cfg.set_main_option("script_location", str(ALEMBIC_DIR))
    cfg.attributes["url"] = url
    command.upgrade(cfg, "head")
