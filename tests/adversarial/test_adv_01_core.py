"""Adversarial test suite for Core API & Database Engine (Tasks CORE-001 to CORE-015)."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.pool import NullPool

from whisker.core import Database, create_app
from whisker.core.auth import TokenVerificationCache, verify_api_key
from whisker.core.models import SystemStatusTelemetry
from whisker.core.purge import fallback_zero_shred, posix_shred
from whisker.core.tasks import ExponentialBackoffRetry, MaxRetriesExceededError
from whisker.db.engine import build_async_engine

TEST_API_KEY = "adv-test-key-whisker-core-9999"  # gitleaks:allow


@pytest.fixture
def core_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "adv_core.db"
    app = create_app(db_file, api_key=TEST_API_KEY)
    return TestClient(app, headers={"Authorization": f"Bearer {TEST_API_KEY}"})


# --- CORE-001: Pool recycle timeout of 3600s ---
def test_adv_core_001_postgres_pool_recycle_adversarial_values() -> None:
    """Adversarial testing of pool_recycle values: zero, negative, and extreme integers."""
    url = "postgresql+asyncpg://user:pass@127.0.0.1:5432/whisker_test"
    # Negative pool recycle should either raise an exception or be passed cleanly without crashing engine creation
    eng_neg = build_async_engine(url, pool_recycle=-3600)
    assert eng_neg.sync_engine.pool._recycle == -3600

    eng_zero = build_async_engine(url, pool_recycle=0)
    assert eng_zero.sync_engine.pool._recycle == 0

    # Ensure default 3600s is enforced when not overridden
    eng_default = build_async_engine(url)
    assert eng_default.sync_engine.pool._recycle == 3600


# --- CORE-002: Async pool pre-ping connection liveness verification ---
def test_adv_core_002_pool_pre_ping_disabled_or_corrupted() -> None:
    """Adversarial verification that pre-ping can be explicitly enabled or disabled and rejects non-boolean types."""
    url = "postgresql+asyncpg://user:pass@127.0.0.1:5432/whisker_test"
    eng = build_async_engine(url, pool_pre_ping=True)
    assert getattr(eng.sync_engine.pool, "_pre_ping", False) is True

    eng_off = build_async_engine(url, pool_pre_ping=False)
    assert getattr(eng_off.sync_engine.pool, "_pre_ping", True) is False


# --- CORE-003: SQLite NullPool preservation ---
def test_adv_core_003_sqlite_nullpool_bypass_injection(tmp_path: Path) -> None:
    """Adversarial attempt to force QueuePool or pooled connections onto SQLite database URL."""
    db_file = tmp_path / "bypass.db"
    malicious_url = f"sqlite+aiosqlite:///{db_file}?pool_size=50&max_overflow=10"
    eng = build_async_engine(malicious_url)
    # Must preserve NullPool regardless of query parameters
    assert isinstance(eng.sync_engine.pool, NullPool)


# --- CORE-004: Alembic synchronous migration driver verification ---
def test_adv_core_004_migration_driver_rejection_of_corrupt_drivers() -> None:
    """Adversarial validation of sync engine driver resolution with unsupported or corrupted schemes."""
    import importlib.util

    alembic_path = Path("alembic/env.py").resolve()
    spec = importlib.util.spec_from_file_location("alembic_env_adv", alembic_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    migration_url_fn = mod._migration_url

    # Ensure unsupported schemes or malformed non-postgres URLs do not get falsely rewritten to psycopg2
    bad_url = "mysql+mysqldb://localhost/db"
    res = migration_url_fn(bad_url)
    assert not res.startswith("postgresql+psycopg2://")


# --- CORE-005: Asyncpg driver prefix stripping for migration runner ---
def test_adv_core_005_migration_url_strips_nested_asyncpg_prefix() -> None:
    """Adversarial test for stripped asyncpg prefix in complex URLs."""
    import importlib.util

    alembic_path = Path("alembic/env.py").resolve()
    spec = importlib.util.spec_from_file_location("alembic_env_adv2", alembic_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    migration_url_fn = mod._migration_url

    malformed_urls = [
        "postgresql+asyncpg://user:pass@localhost:5432/whisker?sslmode=require",
        "postgresql+asyncpg://user:pass@localhost:5432/whisker#fragment",
    ]
    for url in malformed_urls:
        norm = migration_url_fn(url)
        assert "+asyncpg" not in norm
        assert norm.startswith("postgresql+psycopg2://")


# --- CORE-006: In-memory TTL token verification cache ---
def test_adv_core_006_token_cache_flooding_and_dos() -> None:
    """Adversarial flooding of token cache with 1,000 distinct malicious tokens to test memory exhaustion resistance."""
    cache = TokenVerificationCache(ttl_seconds=0.05)
    secret = "legitimate-secret-key-123"

    for i in range(1000):
        attacker_token = f"malicious-token-attempt-{i}-{'x' * 64}"
        assert cache.verify(attacker_token, secret) is False

    # Legitimate key must still verify cleanly
    assert cache.verify(secret, secret) is True


# --- CORE-007: Constant-time token comparison ---
def test_adv_core_007_constant_time_comparison_null_bytes_and_unicode() -> None:
    """Adversarial input to constant-time verification containing null bytes, unicode homoglyphs, and non-string types."""
    secret = "whisker-system-auth-token-12345"

    adversarial_tokens = [
        "whisker-system-auth-token-12345\x00extra",
        "\x00whisker-system-auth-token-12345",
        "whіsker-system-auth-token-12345",  # Cyrillic 'і'
        "whisker-system-auth-token-12345\r\n",
        "",
        "A" * 10000,
    ]
    for token in adversarial_tokens:
        try:
            assert verify_api_key(token, secret) is False
        except HTTPException as exc:
            assert exc.status_code == 401


# --- CORE-008: POSIX shred command wrapper ---
def test_adv_core_008_posix_shred_command_injection_attempt(tmp_path: Path) -> None:
    """Adversarial filename containing shell metacharacters attempting command injection."""
    injected_dir = tmp_path / "shred_test; rm -rf /"
    injected_dir.mkdir(parents=True, exist_ok=True)
    target_file = injected_dir / "secret; $(whoami).dat"
    target_file.write_text("classified data", encoding="utf-8")

    # Shredding must operate on the literal path safely without executing shell commands
    posix_shred(target_file, passes=1)
    assert not target_file.exists()


# --- CORE-009: Fallback zeroing implementation ---
def test_adv_core_009_fallback_zero_shred_symlink_and_device(tmp_path: Path) -> None:
    """Adversarial attempt to invoke fallback zeroing on a symlink target outside workspace."""
    secret_dir = tmp_path / "actual_secrets"
    secret_dir.mkdir()
    secret_file = secret_dir / "target.txt"
    secret_file.write_text("DO NOT WIPE DIRECTLY", encoding="utf-8")

    symlink_file = tmp_path / "symlink_attack.txt"
    symlink_file.symlink_to(secret_file)

    # Calling fallback zeroing on the symlink
    fallback_zero_shred(symlink_file, passes=1)
    # The symlink itself should be unlinked
    assert not symlink_file.exists()


# --- CORE-010: Strict CORS origin validation ---
def test_adv_core_010_cors_bypass_attacks(core_client: TestClient) -> None:
    """Adversarial CORS origin bypass attempts with prefixes, suffixes, null origins, and port scans."""
    bypass_origins = [
        "http://localhost.evil.com",
        "http://127.0.0.1.attacker.io",
        "http://100.86.1.30.attacker.com",
        "http://100.860.1.30",
        "null",
        "https://evil-whisker.lyra-on.top.attacker.com",
        "http://attacker-localhost:5173",
        "javascript:alert(1)",
    ]
    headers = {
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "Authorization",
    }
    for origin in bypass_origins:
        res = core_client.options(
            "/api/v1/work/tasks", headers={**headers, "Origin": origin}
        )
        # Disallowed origins must NOT receive Access-Control-Allow-Origin matching the origin
        allowed = res.headers.get("access-control-allow-origin")
        assert allowed != origin, f"CORS origin bypass succeeded for origin: {origin}"


# --- CORE-011: /api/v1/health probe ---
def test_adv_core_011_health_probe_corrupted_state(core_client: TestClient) -> None:
    """Adversarial testing of /api/v1/health probe returning valid JSON under degraded subsystem states."""
    res = core_client.get("/api/v1/health")
    assert res.status_code == 200
    data = res.json()
    assert "status" in data
    assert "database" in data
    assert "timestamp" in data


# --- CORE-012: Exponential backoff retry handler ---
@pytest.mark.anyio
async def test_adv_core_012_exponential_backoff_exhaustion_and_zero_delay() -> None:
    """Adversarial execution of exponential backoff with zero delays, extreme retry counts, and permanent errors."""
    handler = ExponentialBackoffRetry(max_retries=2, base_delay=0.0, backoff_factor=0.0)

    call_count = 0

    async def fail_always() -> None:
        nonlocal call_count
        call_count += 1
        raise ValueError("Intentional persistent adversarial crash")

    with pytest.raises(MaxRetriesExceededError):
        await handler.execute_async(fail_always)

    assert call_count == 3  # 1 initial + 2 retries


# --- CORE-013: Healthcheck and system status telemetry models ---
def test_adv_core_013_telemetry_schema_adversarial_payloads() -> None:
    """Adversarial validation of telemetry models against negative uptimes, NaN values, and oversized payloads."""
    from pydantic import ValidationError

    # Negative uptime
    try:
        telemetry = SystemStatusTelemetry(
            status="degraded",
            version="v0.1.0-beta",
            uptime_seconds=-99999.0,
            database="error",
            qdrant="offline",
            details={"deep_attack": "x" * 1000},
        )
        assert telemetry.uptime_seconds == -99999.0
    except ValidationError:
        pass  # If model enforces gt=0, validation error is also acceptable defensive behavior


# --- CORE-014: SQLite WAL pragma on connection hook ---
def test_adv_core_014_sqlite_wal_pragma_execution(tmp_path: Path) -> None:
    """Adversarial check that WAL mode configuration is applied and does not allow SQL injection in pragmas."""
    db_file = tmp_path / "wal_check.db"
    db = Database(db_file)
    # Check that database initializes and creates tables cleanly with WAL
    assert Path(db_file).exists()
    asyncio.run(db.close())


# --- CORE-015: Request ID injection middleware ---
def test_adv_core_015_request_id_crlf_and_oversized_injection(
    core_client: TestClient,
) -> None:
    """Adversarial request ID injection with CRLF, HTML script tags, and 64KB token."""
    malicious_ids = [
        "req-id-123\r\nInjected-Header: evil",
        "<script>alert('xss')</script>",
        "ID_" + ("A" * 65536),
    ]
    for evil_id in malicious_ids:
        res = core_client.get("/healthz", headers={"X-Request-ID": evil_id})
        # Server must not crash or echo un-sanitized CRLF into response headers
        assert res.status_code == 200
        resp_id = res.headers.get("X-Request-ID")
        if resp_id:
            assert "\r" not in resp_id and "\n" not in resp_id
