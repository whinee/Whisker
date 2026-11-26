# Workstream: Core API & Database Engine

Target Domain File: `docs/dev/ai/tasks/01-core-api.md`
Total Tasks: 15

---

- [ ] **CORE-001** (`src/core/database.py`): Add pool recycle timeout of 3600s to PostgreSQL asyncpg engine to avoid stale dropped connections
  - *Verification:* `uv run pytest tests/test_db_engine.py`
- [ ] **CORE-002** (`src/core/database.py`): Implement async pool pre-ping connection liveness verification on checkout
  - *Verification:* `uv run pytest tests/test_db_engine.py`
- [ ] **CORE-003** (`src/core/database.py`): Ensure SQLite NullPool is preserved when database URL starts with sqlite
  - *Verification:* `uv run pytest tests/test_db_engine.py`
- [ ] **CORE-004** (`alembic/env.py`): Verify alembic uses psycopg2-binary for synchronous offline migrations
  - *Verification:* `uv run pytest tests/test_db_migrations.py`
- [ ] **CORE-005** (`alembic/env.py`): Add check enforcing that asyncpg driver prefix is stripped for migration runner
  - *Verification:* `uv run pytest tests/test_db_migrations.py`
- [ ] **CORE-006** (`src/core/auth.py`): Implement in-memory TTL token verification cache for WHISKER_API_KEY
  - *Verification:* `uv run pytest tests/test_api_core.py`
- [ ] **CORE-007** (`src/core/auth.py`): Enforce constant-time token comparison via hmac.compare_digest
  - *Verification:* `uv run pytest tests/test_api_core.py`
- [ ] **CORE-008** (`src/core/purge.py`): Implement POSIX shred command wrapper with 3-pass overwrite
  - *Verification:* `uv run pytest tests/test_api_core.py`
- [ ] **CORE-009** (`src/core/purge.py`): Add fallback zeroing implementation when shred binary is absent
  - *Verification:* `uv run pytest tests/test_api_core.py`
- [ ] **CORE-010** (`src/core/app.py`): Add strict CORS origin validation matching 127.0.0.1, localhost, and 100.86.*
  - *Verification:* `uv run pytest tests/test_api_core.py`
- [ ] **CORE-011** (`src/core/app.py`): Implement /api/v1/health probe returning database and qdrant status
  - *Verification:* `uv run pytest tests/test_api_core.py`
- [ ] **CORE-012** (`src/core/tasks.py`): Implement exponential backoff retry handler for failed background jobs
  - *Verification:* `uv run pytest tests/test_api_core.py`
- [ ] **CORE-013** (`src/core/models.py`): Add Pydantic schemas for healthcheck and system status telemetry
  - *Verification:* `uv run pytest tests/test_api_core.py`
- [ ] **CORE-014** (`src/core/database.py`): Add SQLite WAL pragma execution on connection hook
  - *Verification:* `uv run pytest tests/test_db_engine.py`
- [ ] **CORE-015** (`src/core/app.py`): Implement request ID injection middleware for structured log tracing
  - *Verification:* `uv run pytest tests/test_api_core.py`
