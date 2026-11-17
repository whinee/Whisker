"""Engine creation and Alembic upgrade for the finance SQLModel tables."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine
from sqlalchemy.pool import StaticPool

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def make_engine(db_path: str | Path | None) -> Engine:
    """Returns a SQLite engine. ``None`` or ``:memory:`` gives a shared in-memory database."""
    if db_path is None or str(db_path) == ":memory:":
        return create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    return create_engine(
        f"sqlite:///{Path(db_path)}",
        connect_args={"check_same_thread": False},
    )


def migrate(engine: Engine) -> None:
    """Upgrades the finance schema to head on the given engine."""
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS_DIR))
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
