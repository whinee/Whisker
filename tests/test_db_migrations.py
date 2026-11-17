"""Alembic migration round trip: upgrade head, downgrade base, upgrade head again."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from alembic import command
from src.db import ALEMBIC_DIR, sqlite_url, upgrade_head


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
    assert {"chat_sessions", "tracks", "medications", "maribank_account"} <= tables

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


@pytest.mark.skipif(
    not os.environ.get("WHISKER_TEST_POSTGRES_URL"),
    reason="set WHISKER_TEST_POSTGRES_URL to a postgresql+psycopg:// URL to run",
)
def test_postgres_upgrade_downgrade_upgrade_round_trip() -> None:
    url = os.environ["WHISKER_TEST_POSTGRES_URL"]
    cfg = _config(url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
