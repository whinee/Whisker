"""Shared pytest fixtures for Whisker test suites."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from collections.abc import Iterator

import pytest

POSTGRES_IMAGE = "postgres:16-alpine"
PG_USER = "whisker"
PG_PASSWORD = "whisker-test"
PG_DB = "whisker"
ENV_URL = "WHISKER_TEST_POSTGRES_URL"


def docker_available() -> bool:
    """Return True if docker CLI is available and daemon is running."""
    if shutil.which("docker") is None:
        return False
    result = subprocess.run(
        ["docker", "info"], capture_output=True, text=True, check=False
    )
    return result.returncode == 0


def _run(argv: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, capture_output=True, text=True, check=False)


def start_ephemeral_postgres() -> tuple[str, str]:
    """Start a throwaway Postgres container. Returns (container_id, base_url_without_driver)."""
    started = _run(
        [
            "docker",
            "run",
            "-d",
            "--rm",
            "-e",
            f"POSTGRES_USER={PG_USER}",
            "-e",
            f"POSTGRES_PASSWORD={PG_PASSWORD}",
            "-e",
            f"POSTGRES_DB={PG_DB}",
            "-p",
            "127.0.0.1::5432",
            POSTGRES_IMAGE,
        ]
    )
    if started.returncode != 0:
        pytest.skip(
            f"could not start ephemeral Postgres container: {started.stderr.strip()}"
        )
    container_id = started.stdout.strip()
    port_line = (
        _run(["docker", "port", container_id, "5432/tcp"]).stdout.strip().splitlines()
    )
    port = port_line[0].rsplit(":", 1)[-1]

    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        ready = _run(
            [
                "docker",
                "exec",
                container_id,
                "pg_isready",
                "-h",
                "127.0.0.1",
                "-U",
                PG_USER,
                "-d",
                PG_DB,
            ]
        )
        if ready.returncode == 0:
            return container_id, f"{PG_USER}:{PG_PASSWORD}@127.0.0.1:{port}/{PG_DB}"
        time.sleep(1)
    _run(["docker", "rm", "-f", container_id])
    pytest.skip("ephemeral Postgres container did not become ready within 90 seconds")
    raise AssertionError("unreachable")


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    """Session-scoped PostgreSQL connection URL. Starts an ephemeral Docker container if needed."""
    configured = os.environ.get(ENV_URL, "").strip()
    if configured:
        yield configured
        return
    if not docker_available():
        pytest.skip(f"neither {ENV_URL} nor a running Docker daemon is available")
    container_id, netloc = start_ephemeral_postgres()
    try:
        yield f"postgresql://{netloc}"
    finally:
        _run(["docker", "rm", "-f", container_id])
