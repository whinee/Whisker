"""PostgreSQL round trip: Alembic upgrade and CRUD on a real server.

The live tests use ``WHISKER_TEST_POSTGRES_URL`` when it is set. Otherwise they start an
ephemeral ``postgres`` container through the Docker CLI. They skip when neither is available.
The compile test needs no server and always runs.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy.schema import CreateTable
from sqlmodel import SQLModel

from src.db import tables  # noqa: F401  registers every SQLModel table on metadata
from src.db.engine import EngineManager, build_async_engine, normalize_url, run_sync

POSTGRES_IMAGE = "postgres:16-alpine"
PG_USER = "whisker"
PG_PASSWORD = "whisker-test"
PG_DB = "whisker"
ENV_URL = "WHISKER_TEST_POSTGRES_URL"


def _docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    result = subprocess.run(["docker", "info"], capture_output=True, text=True, check=False)
    return result.returncode == 0


def _run(argv: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, capture_output=True, text=True, check=False)


def _start_container() -> tuple[str, str]:
    """Start a throwaway Postgres container. Returns (container_id, url)."""
    started = _run(
        [
            "docker", "run", "-d", "--rm",
            "-e", f"POSTGRES_USER={PG_USER}",
            "-e", f"POSTGRES_PASSWORD={PG_PASSWORD}",
            "-e", f"POSTGRES_DB={PG_DB}",
            "-p", "127.0.0.1::5432",
            POSTGRES_IMAGE,
        ]
    )
    if started.returncode != 0:
        pytest.skip(f"could not start ephemeral Postgres container: {started.stderr.strip()}")
    container_id = started.stdout.strip()
    port_line = _run(["docker", "port", container_id, "5432/tcp"]).stdout.strip().splitlines()
    port = port_line[0].rsplit(":", 1)[-1]

    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        # The image's init phase runs a temporary server on the unix socket only. TCP on
        # 127.0.0.1 inside the container answers only once the final server is up.
        ready = _run(
            ["docker", "exec", container_id, "pg_isready", "-h", "127.0.0.1", "-U", PG_USER, "-d", PG_DB]
        )
        if ready.returncode == 0:
            return container_id, f"postgresql+psycopg://{PG_USER}:{PG_PASSWORD}@127.0.0.1:{port}/{PG_DB}"
        time.sleep(1)
    _run(["docker", "rm", "-f", container_id])
    pytest.skip("ephemeral Postgres container did not become ready within 90 seconds")
    raise AssertionError("unreachable")


@pytest.fixture(scope="module")
def postgres_url() -> Iterator[str]:
    configured = os.environ.get(ENV_URL, "").strip()
    if configured:
        yield normalize_url(configured)
        return
    if not _docker_available():
        pytest.skip(f"neither {ENV_URL} nor a Docker daemon is available")
    container_id, url = _start_container()
    try:
        yield url
    finally:
        _run(["docker", "rm", "-f", container_id])


def test_postgres_schema_compiles_for_every_table_without_server() -> None:
    engine = build_async_engine("postgresql+psycopg://whisker:x@127.0.0.1:1/whisker")
    try:
        assert engine.dialect.name == "postgresql"
        assert engine.driver == "psycopg"
        assert SQLModel.metadata.tables, "no SQLModel tables registered"
        for table in SQLModel.metadata.sorted_tables:
            ddl = str(CreateTable(table).compile(dialect=engine.dialect))
            assert ddl.lstrip().upper().startswith("CREATE TABLE"), table.name
    finally:
        engine.sync_engine.dispose(close=False)


async def _check_tables(postgres_url: str) -> None:
    manager = EngineManager(url=postgres_url, migrate=True)
    try:
        expected = {"tracks", "listens", "sync_queue", "disliked_tracks", "kanban_cards"}
        async with manager.begin() as tx:
            rows = (
                await tx.execute(
                    "SELECT table_name FROM information_schema.tables"
                    " WHERE table_schema = current_schema()"
                )
            ).fetchall()
        present = {str(row["table_name"]) for row in rows}
        assert expected <= present, expected - present
    finally:
        await manager.dispose()


async def _crud_round_trip(postgres_url: str) -> None:
    manager = EngineManager(url=postgres_url, migrate=True)
    track_id = f"pg-test-{uuid.uuid4().hex}"
    try:
        async with manager.begin() as tx:
            await tx.execute(
                "INSERT INTO tracks (track_id, source, title, artist, duration_s)"
                " VALUES (?, ?, ?, ?, ?)",
                (track_id, "test", "Round Trip", "Whisker", 200.0),
            )
        async with manager.begin() as tx:
            row = (
                await tx.execute("SELECT title, duration_s FROM tracks WHERE track_id = ?", (track_id,))
            ).fetchone()
        assert row is not None
        assert row["title"] == "Round Trip"
        assert float(row["duration_s"]) == 200.0

        async with manager.begin() as tx:
            await tx.execute(
                "UPDATE tracks SET liked = ? WHERE track_id = ?", (1, track_id)
            )
        async with manager.begin() as tx:
            liked = (
                await tx.execute("SELECT liked FROM tracks WHERE track_id = ?", (track_id,))
            ).fetchone()
        assert liked is not None
        assert bool(liked["liked"]) is True

        async with manager.begin() as tx:
            await tx.execute("DELETE FROM tracks WHERE track_id = ?", (track_id,))
        async with manager.begin() as tx:
            gone = (
                await tx.execute("SELECT 1 FROM tracks WHERE track_id = ?", (track_id,))
            ).fetchone()
        assert gone is None
    finally:
        await manager.dispose()


def test_alembic_upgrade_head_creates_tables(postgres_url: str) -> None:
    run_sync(_check_tables(postgres_url))


def test_crud_round_trip_on_postgres(postgres_url: str) -> None:
    run_sync(_crud_round_trip(postgres_url))
