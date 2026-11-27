"""Engine creation and Alembic upgrade for the clinical tables.

Schema comes from the unified tree in ``alembic/``, shared with core, music and finance.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from alembic.config import Config
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.pool import StaticPool

from alembic import command
from src.db.migrate import ALEMBIC_DIR


def make_engine(db_path: str | Path | None) -> Engine:
    """Returns a SQLite engine. ``None`` or ``:memory:`` gives a shared in-memory database."""
    if db_path is None or str(db_path) == ":memory:":
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    else:
        clean_path = str(db_path).removeprefix("sqlite:///").removeprefix("sqlite://")
        if clean_path and clean_path != ":memory:":
            p = Path(clean_path)
            if p.parent and str(p.parent) != ".":
                p.parent.mkdir(parents=True, exist_ok=True)
            engine = create_engine(
                f"sqlite:///{p.resolve()}",
                connect_args={"check_same_thread": False},
            )
        else:
            engine = create_engine(
                "sqlite://",
                connect_args={"check_same_thread": False},
                poolclass=StaticPool,
            )

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection: Any, _record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON;")
        cursor.execute("PRAGMA journal_mode = WAL;")
        cursor.execute("PRAGMA busy_timeout = 5000;")
        cursor.close()

    return engine


def migrate(engine: Engine) -> None:
    """Upgrades the shared schema to head on the given engine."""
    cfg = Config()
    cfg.set_main_option("script_location", str(ALEMBIC_DIR))
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")


# Dynamic re-exports to avoid circular import with database.py
def __getattr__(name: str) -> Any:
    if name == "ClinicalDatabase":
        from .database import ClinicalDatabase

        return ClinicalDatabase
    if name == "ClinicalAppointmentRow":
        from .tables import ClinicalAppointmentRow

        return ClinicalAppointmentRow
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "ClinicalAppointmentRow",  # noqa: F822
    "ClinicalDatabase",  # noqa: F822
    "make_engine",
    "migrate",
]
