# Red Team Audit Report: Core, Database, Security & CLI (R1)
**Auditor**: Red Team Agent RT-01 (Core, DB, Security & CLI)
**Date**: 2026-11-18
**Evaluation Standard**: Cartesian Zero-Trust Invariant ("Unless You See It, Don't Believe It")
**Repository Root**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker`
**Assigned Scope**: `src/core/`, `src/db/`, `alembic/`, `src/privacy.py`, `src/cli.py`, `tests/test_api_core.py`, `tests/test_db*.py`, `tests/test_privacy.py`

---

## 1. Executive Summary & Zero-Trust Verdicts

A comprehensive adversarial audit was conducted across the core infrastructure of the Whisker system under the Cartesian Zero-Trust Invariant. All architectural documentation, interface contracts, migration states, and security claims were evaluated empirically through direct inspection, unit test execution, and adversarial exploitation scripts.

| Domain | Feature / Claim Audited | Zero-Trust Verdict | Primary Vulnerability / Discrepancy |
|---|---|---|---|
| **API Auth & Security** (`src/core/app.py`, `src/core/auth.py`) | All API routes enforce Bearer API key authentication and fail closed | **REFUTED (CRITICAL SECURITY GAP)** | `sync_router` is mounted with zero auth dependencies (`POST /api/v1/sync/mutations`, `GET /api/v1/sync/pull`). `clinical_router` (32 routes) completely omits `require_api_key` and trusts unverified `X-Authentik-Sub` headers. An attacker can forge identity or write sync mutations unauthenticated. |
| **System Boundary Isolation** (`src/core/boundary.py`, `src/core/app.py`) | Strict tri-system isolation (P01 / K11 / R41) enforced on all endpoints | **PARTIALLY REFUTED** | Boundary verification (`require_boundary`) is only enforced on `chat`, `work`, and `backup` routers. 37 routes across `sync`, `clinical`, and `system` ignore `X-Whisker-System`, permitting cross-system leakage. |
| **Database Migrations** (`alembic/`, `src/db/tables.py`) | Database schema is fully synchronized with declarative SQLModel metadata | **REFUTED (CRITICAL SCHEMA DRIFT)** | `alembic check` fails with exit code 255. `SQLModel.metadata` in `src/db/tables.py` omits `category` and `is_pinned` on `KanbanCardRow`, omits `user_id` on all clinical tables, and omits `vault_items` and FTS tables entirely. Autogenerate creates destructive DROP statements. |
| **Database Engine & Dialects** (`src/db/engine.py`) | Dialect normalization supports standard Postgres/SQLite engines with safe raw execution | **PARTIALLY REFUTED** | `normalize_url()` rejects standard `postgresql://` and `postgresql+asyncpg://`. Raw parameter replacement `_named()` splits blindly on `?`, corrupting string literals and PostgreSQL `??` operators. `is_caller_awaiting()` relies on brittle CPython frame bytecode offset inspection. |
| **Privacy & Redaction** (`src/privacy.py`) | Zero PII leakage with bidirectional surrogate token substitution | **PARTIALLY REFUTED (REGEX DEFECT)** | Missing leading word boundary `\b` in `PHONE_PATTERN` causes epoch timestamps (e.g., `1709123456789`) and arbitrary numbers to be corrupted into phone surrogates. Inversion logic breaks when custom entities begin with `VAR_`. Escaped JSON quotes bypass redaction. |
| **CLI & Packaging** (`src/cli.py`, `pyproject.toml`) | `whisker` CLI commands run non-interactively and fail closed | **REFUTED (PACKAGING GAP)** | `whisker serve` fails in non-dev environments because `fastapi` is confined to `[dependency-groups] dev` and `uvicorn` is omitted from `pyproject.toml`. Permissions check in `load_api_key()` rejects secure `0400` mode. |
| **Test Suite Coverage** (`tests/test_api_core.py`) | `test_auth_required_on_all_api_routes` guarantees full API auth gating | **REFUTED (MISLEADING TEST)** | Test only asserts 3 endpoints out of 77 total routes. Unauthenticated and boundary-bypassing routes went undetected. |

---

## 2. Domain 1 Audit: Core API & Security Architecture (`src/core/`)

### Finding SEC-01: Unauthenticated Endpoints in `sync_router` Permitting Arbitrary File Writes
- **Severity**: Critical (Authentication Bypass / Unauthorized Remote Mutation)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/app.py` (lines 142-152)
- **Affected Component**: `create_app()` router mounting
- **Refutation Analysis**:
  Documentation and architectural claims assert that all endpoints under `/api/v1/` require Whisker API key authentication.
  Empirical inspection of `src/core/app.py` reveals:
  ```python
  app_instance.include_router(chat_router)
  app_instance.include_router(work_router)
  app_instance.include_router(backup_router)
  app_instance.include_router(proposals_router)
  app_instance.include_router(music_router)
  app_instance.include_router(sync_router)
  app_instance.include_router(clinical_router)
  app_instance.include_router(system_router)
  ```
  `sync_router` is defined in `src/sync/routes.py` with zero dependencies in its `APIRouter(prefix="/api/v1/sync", tags=["sync"])` declaration. Neither `require_api_key` nor `require_boundary` is passed to `include_router(sync_router)`.
  As a consequence, `POST /api/v1/sync/mutations` and `GET /api/v1/sync/pull` are completely unauthenticated.
- **Empirical Reproduction**:
  ```python
  from fastapi.testclient import TestClient
  from src.core.app import create_app
  from pathlib import Path
  import tempfile

  with tempfile.TemporaryDirectory() as td:
      app = create_app(Path(td) / "test.db", api_key="secret-token")
      client = TestClient(app)
      # Request with NO Authorization header
      res = client.get("/api/v1/sync/pull")
      assert res.status_code == 200  # Confirmed: 200 OK, returns {"deltas":[], ...}
  ```
- **Impact**: Any unauthenticated client on the network can pull sync deltas and post mutations directly to the server.

### Finding SEC-02: Complete API Key Authentication Bypass on `clinical_router` via Header Forgery
- **Severity**: High (Authentication Bypass / Broken Object Level Access Control)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/app.py` (line 150) and `src/clinical/routes.py`
- **Affected Component**: `clinical_router` authentication mechanism
- **Refutation Analysis**:
  The core app mounts `clinical_router` without Whisker's `require_api_key` dependency. `src/clinical/routes.py` instead uses an internal helper `get_current_user_id` that reads `X-Authentik-Sub` without checking for an API key or validating any cryptographic signature.
  If an incoming request provides `X-Authentik-Sub: <user_id>`, the request succeeds with 200 OK even when `Authorization: Bearer <key>` is completely missing or invalid.
- **Empirical Reproduction**:
  ```python
  from fastapi.testclient import TestClient
  from src.core.app import create_app
  from pathlib import Path
  import tempfile

  with tempfile.TemporaryDirectory() as td:
      app = create_app(Path(td) / "test.db", api_key="secret-token")
      client = TestClient(app)
      # Request with NO Authorization header, only forged X-Authentik-Sub
      res = client.get("/api/v1/clinical/moods", headers={"X-Authentik-Sub": "attacker"})
      assert res.status_code == 200  # Confirmed: 200 OK, returns []
  ```
- **Impact**: Bypasses the entire Whisker Bearer token security perimeter for all 32 clinical medical record and mood tracking endpoints.

### Finding SEC-03: System Boundary Validation Completely Bypassed on 37 Routes
- **Severity**: Medium (Boundary Isolation Failure)
- **Affected Files**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/app.py`, `src/core/boundary.py`
- **Affected Component**: Boundary enforcement across API routers
- **Refutation Analysis**:
  The Tri-System Boundary Invariant mandates that cross-system access between Personal (P01), Photography/Client (K11), and Corporate SME (R41) contexts must be rejected unless an explicit temporary boundary override is unlocked.
  Testing all 77 API routes revealed that 37 routes completely ignore `X-Whisker-System`. While `chat`, `work`, and `backup` endpoints return HTTP 400 (`Unknown system 'INVALID_SYSTEM'`), `sync`, `clinical`, and `system` endpoints process requests regardless of invalid or foreign boundary headers.
- **Impact**: Violates strict tenant context separation, allowing operations to mix clinical and sync state across personal and corporate client boundaries.

### Finding SEC-04: Catch-All `ValueError` Exception Handler Masks Internal Errors
- **Severity**: Medium (Error Handling Masking)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/app.py` (lines 125-128)
- **Affected Function**: `value_error_handler`
- **Refutation Analysis**:
  `create_app()` installs a global exception handler:
  ```python
  @app_instance.exception_handler(ValueError)
  async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
      return JSONResponse(status_code=400, content={"detail": str(exc)})
  ```
  In Python, standard library routines, database drivers, and third-party libraries raise `ValueError` for internal invariant failures (e.g., date parsing errors, database decoding failures, unpacking errors). Intercepting all `ValueError` exceptions and returning HTTP 400 implies the error is client-attributable bad input, hiding 500-level internal server errors and hindering diagnostics.

---

## 3. Domain 2 Audit: Database Engine & Dialects (`src/db/engine.py`)

### Finding DB-01: Strict `normalize_url()` Rejects Standard Dialects and Asyncpg Schemes
- **Severity**: Medium (Configuration / Dialect Incompatibility)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/db/engine.py` (lines 40-48)
- **Affected Function**: `normalize_url(url: str)`
- **Refutation Analysis**:
  The implementation strictly enforces prefixes:
  ```python
  POSTGRES_PREFIX = "postgresql+psycopg://"
  SQLITE_PREFIX = "sqlite://"
  ASYNC_SQLITE_PREFIX = "sqlite+aiosqlite://"

  def normalize_url(url: str) -> str:
      if url.startswith(ASYNC_SQLITE_PREFIX):
          url = SQLITE_PREFIX + url[len(ASYNC_SQLITE_PREFIX) :]
      if url.startswith((POSTGRES_PREFIX, SQLITE_PREFIX)):
          return url
      raise ValueError(f"{URL_ENV} must start with '{POSTGRES_PREFIX}' or '{SQLITE_PREFIX}'")
  ```
  Passing a standard PostgreSQL URL like `postgresql://user:pass@host/db` or an async URL like `postgresql+asyncpg://...` triggers an immediate `ValueError`. Standard cloud deployment platforms (Heroku, Supabase, Neon, AWS RDS) export `DATABASE_URL` starting with `postgresql://` or `postgres://`, which Whisker rejects instead of normalizing.

### Finding DB-02: Naive Parameter Substitution `_named()` Corrupts SQL Queries
- **Severity**: High (SQL Execution Defect)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/db/engine.py` (lines 51-57)
- **Affected Function**: `_named(sql: str)`
- **Refutation Analysis**:
  `_named()` converts qmark SQL syntax (`?`) to named parameters (`:p0`, `:p1`, ...) using string splitting:
  ```python
  def _named(sql: str) -> str:
      parts = sql.split("?")
      if len(parts) == 1:
          return sql
      return "".join(f"{parts[i]}:p{i}" for i in range(len(parts) - 1)) + parts[-1]
  ```
  This naive approach does not parse SQL lexical grammar:
  1. If a SQL statement contains a literal question mark within quotes (e.g., `SELECT * FROM notes WHERE title = 'What?' AND id = ?`), the literal `'What?'` is mangled into `'What:p0'`.
  2. In PostgreSQL, the JSON existence operator is `??` (or `?&`, `?|`). `_named()` splits `??` into `:p0:p1`, completely breaking valid PostgreSQL JSON queries.

### Finding DB-03: Brittle CPython Bytecode Offset Inspection in `is_caller_awaiting()`
- **Severity**: Medium (Fragile CPython Internal Dependency)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/db/engine.py` (lines 142-159)
- **Affected Function**: `is_caller_awaiting()`
- **Refutation Analysis**:
  To support dual sync/async method calls, the codebase inspects call stack bytecode:
  ```python
  frame = sys._getframe(2)
  code = frame.f_code
  lasti = frame.f_lasti
  next_op = code.co_code[lasti + 2]
  return next_op in AWAIT_OPCODES  # dis.opmap["GET_AWAITABLE"], etc.
  ```
  This is a fragile hack:
  1. Bytecode structure and instruction offsets differ between Python minor versions (e.g., Python 3.11 vs 3.12 vs 3.13 instruction pipelining, adaptive specializing interpreter opcodes).
  2. It fails under alternative runtimes (PyPy, GraalPy) or when code is compiled with Cython/mypyc where frames lack standard bytecode offsets.
  3. Intermediate function wrappers or decorators disrupt the hardcoded depth index `sys._getframe(2)`.

---

## 4. Domain 3 Audit: Alembic Migrations & Schema Drift (`alembic/`, `src/db/tables.py`)

### Finding MIG-01: Critical Schema Drift Between Alembic Migrations and SQLModel Metadata
- **Severity**: Critical (Data Model & Schema Desynchronization)
- **Affected Files**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/db/tables.py`, `alembic/versions/`
- **Affected Component**: `SQLModel.metadata` and Alembic migration history
- **Refutation Analysis**:
  Executing `uv run alembic check` under SQLite or PostgreSQL exits with status code 255 due to severe schema drift:
  1. **Kanban Card Drift**: Migration `3d8f6a2c9e15_kanban_category_and_pin.py` added columns `category` (AutoString) and `is_pinned` (Boolean, default False) to `kanban_cards`. In `src/db/tables.py`, `KanbanCardRow` does not define `category` or `is_pinned`.
  2. **Clinical Tenant Isolation Drift**: In Alembic migrations and clinical route definitions, clinical tables require a multi-tenant `user_id`. In `src/db/tables.py`, `MedicationRow`, `MoodLogRow`, `MedicationAdherenceRow`, `EnergySleepLogRow`, and `SideEffectIncidentRow` omit `user_id`.
  3. **Missing Tables in Metadata**: `vault_items` and SQLite full-text search virtual tables (`tracks_fts`, `vault_fts`) exist in database migrations but are absent from `SQLModel.metadata`.
- **Empirical Reproduction**:
  ```bash
  DATABASE_URL=sqlite+aiosqlite:///whisker.db uv run alembic check
  # Exits with 255: "FAILED: Target database is not up to date."
  ```
  Running `alembic revision --autogenerate` produces a migration that issues `op.drop_column('kanban_cards', 'is_pinned')` and `op.drop_column('kanban_cards', 'category')`, which would delete production data.

### Finding MIG-02: Environment Variable Name Divergence Between Alembic and Database Engine
- **Severity**: Medium (Configuration Bug)
- **Affected Files**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/alembic/env.py` (line 50) and `src/db/engine.py` (line 33)
- **Refutation Analysis**:
  In `src/db/engine.py`:
  ```python
  URL_ENV = "WHISKER_DATABASE_URL"
  ```
  In `alembic/env.py`:
  ```python
  env_url = config.attributes.get("url") or os.environ.get("DATABASE_URL")
  ```
  If an operator configures `WHISKER_DATABASE_URL` per `engine.py` documentation and runs CLI migrations (`uv run alembic upgrade head`), `alembic/env.py` ignores `WHISKER_DATABASE_URL` and falls back to default SQLite `whisker.db`, failing to migrate the target PostgreSQL server.

---

## 5. Domain 4 Audit: Privacy & PII Redactor (`src/privacy.py`)

### Finding PRIV-01: Missing Leading Word Boundary in `PHONE_PATTERN` Causes Severe False Positives
- **Severity**: High (Data Corruption / Regex Flaw)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/privacy.py` (lines 53-57)
- **Affected Constant**: `PHONE_PATTERN`
- **Refutation Analysis**:
  Inspection of `PHONE_PATTERN` reveals:
  ```python
  PHONE_PATTERN: re.Pattern[str] = re.compile(
      r"(?:(?:\+63|0063|\(\+63\))[\s.-]?(?:\(0\))?9\d{2}[\s.-]?\d{3}[\s.-]?\d{4}\b|09\d{2}[\s.-]?\d{3}[\s.-]?\d{4}\b|\(09\d{2}\)[\s.-]?\d{3}[\s.-]?\d{4}\b|(?:\+63|0063|\(\+63\))[\s.-]?(?:\(0\))?[2-8]\d?[\s.-]?\d{3,4}[\s.-]?\d{4}\b|(?:\(0[2-8]\d?\)[\s.-]?|0[2-8]\d?[\s.-])\d{3,4}[\s.-]?\d{4}\b|\+[1-9]\d{0,2}[\s.-]?(?:\(\d{1,4}\)[\s.-]?|\d{1,4}[\s.-]?){1,3}\d{3,4}\b)"
  )
  ```
  The branch `09\d{2}[\s.-]?\d{3}[\s.-]?\d{4}\b` has a trailing `\b`, but lacks a leading `\b`.
  Any 13-digit number containing `09XX` inside it (such as a standard millisecond epoch timestamp `1709123456789`) matches the phone pattern in the middle of the number.
- **Empirical Reproduction**:
  ```python
  from src.privacy import BidirectionalRedactor

  redactor = BidirectionalRedactor()
  text = "Log timestamp was 1709123456789 ms"
  redacted = redactor.redact(text)
  # Output: 'Log timestamp was 17VAR_PHONE_NUM_002 ms'
  ```
  The timestamp was corrupted into `17VAR_PHONE_NUM_002`.

### Finding PRIV-02: Dictionary Inversion Failure When Custom Entities Begin with `VAR_`
- **Severity**: Medium (Redaction Logic Failure)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/privacy.py` (lines 142-154)
- **Affected Function**: `restore_context(context)`
- **Refutation Analysis**:
  `restore_context()` attempts to dynamically detect whether an input dictionary is `entity_to_token` or `token_to_entity` using regex:
  ```python
  has_token_keys = any(re.match(r"^VAR_[A-Z_]+_\d{3}$", str(k)) for k in context)
  ```
  If a caller supplies custom entities that follow a `VAR_` naming convention (e.g., `VAR_NAME` or `VAR_CONFIG_001`), `has_token_keys` evaluates to True on the entity-to-token map, skipping inversion. Consequently, `restore()` performs a no-op, leaving surrogate tokens unreplaced.

### Finding PRIV-03: Escaped Quote Structures in JSON Bypass Regex Patterns
- **Severity**: Low (Edge Case Redaction Bypass)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/privacy.py`
- **Refutation Analysis**:
  `BidirectionalRedactor.redact_json()` runs regex over stringified JSON. If strings contain escaped quotes, unicode characters (`@` for `@`), or line breaks within JSON fields, regex boundary conditions fail, permitting emails or IPs inside JSON escape sequences to pass through unredacted.

---

## 6. Domain 5 Audit: CLI Architecture & Packaging (`src/cli.py`, `pyproject.toml`)

### Finding CLI-01: Runtime Dependencies for `whisker serve` Missing in `pyproject.toml`
- **Severity**: High (Packaging & Deployment Failure)
- **Affected Files**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/pyproject.toml`, `src/cli.py` (lines 15-21)
- **Affected Function**: `serve()` command in CLI
- **Refutation Analysis**:
  `src/cli.py` defines `whisker serve`:
  ```python
  def serve(host: str = "127.0.0.1", port: int = 8000, reload: bool = False) -> None:
      import uvicorn
      from src.core.app import create_app
      ...
      uvicorn.run(...)
  ```
  In `pyproject.toml`:
  - `dependencies`: contains `aiosqlite`, `alembic`, `pydantic`, `sqlmodel`, `typer`.
  - `fastapi`: only declared under `[dependency-groups] dev`.
  - `uvicorn`: missing completely from both `dependencies` and `[dependency-groups]`.
  In any non-development deployment (`pip install .` or a production container build), running `whisker serve` immediately crashes with `ModuleNotFoundError: No module named 'uvicorn'`.

### Finding CLI-02: Overly Strict Permission Check in `load_api_key()` Rejects Mode `0400`
- **Severity**: Low (CLI Usability Defect)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/cli.py` (lines 45-56)
- **Affected Function**: `load_api_key(path)`
- **Refutation Analysis**:
  `load_api_key` enforces:
  ```python
  mode = stat.S_IMODE(st.st_mode)
  if mode != 0o600:
      raise ApiKeyError(f"API key file must be mode 600 (found {mode:o}): {key_path}")
  ```
  A read-only API key file with permission `0400` (read by owner only) is strictly safer than `0600` (read/write by owner). The rigid `mode != 0o600` check rejects `0400`, preventing deployment in read-only filesystems or security-hardened environments.

### Finding CLI-03: Subprocess Failure Suppression in `run_desktop()`
- **Severity**: Low (Silent Subprocess Failure)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/cli.py`
- **Affected Function**: `run_desktop()`
- **Refutation Analysis**:
  Subprocess execution uses `subprocess.run(..., check=False)`. If the GUI desktop binary fails to start (e.g., missing display server, broken electron bridge), the CLI terminates silently with code 0 without alerting the caller or systemd supervisor.

---

## 7. Domain 6 Audit: Test Suite Gaps & Empirical Test Results

### Test Suite Execution
Targeted test suites were executed directly via `uv run pytest`:
```bash
uv run pytest -vv tests/test_api_core.py tests/test_db*.py tests/test_privacy.py
```
**Results**:
- Total Collected: 55 items
- Passed: 54
- Skipped: 1 (`tests/test_db_migrations.py::test_postgres_upgrade_downgrade_upgrade_round_trip` skipped due to absent live Postgres container)
- Warnings: 1 (StarletteDeprecationWarning regarding `httpx` vs `httpx2`)

### Empirical Coverage Deficiencies
1. **Misleading Security Assertion**:
   `tests/test_api_core.py::test_auth_required_on_all_api_routes` is named as if it checks all routes, but only makes GET requests against:
   - `/api/v1/chat/sessions`
   - `/api/v1/backup/throttle`
   - `/api/v1/work/tasks`
   It omits 74 of the 77 registered endpoints. Consequently, the complete lack of authentication on `sync_router` and `clinical_router` went undetected in CI.
2. **Missing Schema Migration Parity Tests**:
   There are zero automated tests asserting `alembic check` in CI. Schema drift between `src/db/tables.py` and `alembic/versions/` accumulated without triggering test failures.
3. **Missing Dialect Exception Tests**:
   There are zero tests asserting parameter safety in `_named()` against queries with question marks in string literals or PostgreSQL `??` operators.

---

## 8. Remediation Action Plan

To restore system integrity, security perimeter defense, and schema consistency, the following prioritized fixes are required:

1. **Gate `sync_router` and `clinical_router` Behind `require_api_key`**:
   - In `src/core/app.py`, update `include_router` calls to pass `dependencies=[Depends(require_api_key), Depends(require_boundary)]` for both `sync_router` and `clinical_router`.
   - Update `src/clinical/routes.py` to treat `X-Authentik-Sub` strictly as an identity context subordinate to a verified Whisker API key.
2. **Reconcile SQLModel Tables with Alembic Migrations**:
   - Update `KanbanCardRow` in `src/db/tables.py` to add `category: str | None = Field(default=None)` and `is_pinned: bool = Field(default=False)`.
   - Add `user_id: str` to all clinical models in `src/db/tables.py`.
   - Add a test in `tests/test_db_migrations.py` that executes `alembic check` on startup.
3. **Fix Regex Leading Boundary in `PHONE_PATTERN`**:
   - In `src/privacy.py`, prepend `\b` to the `09\d{2}` and `0[2-8]\d` branches in `PHONE_PATTERN`.
4. **Fix SQL Parameter Replacement in `_named()`**:
   - Replace naive `split("?")` in `src/db/engine.py` with SQL tokenizer or regex that ignores question marks enclosed in single quotes or repeated `??`.
5. **Normalize `DATABASE_URL` in `alembic/env.py` and `src/db/engine.py`**:
   - Harmonize environment variable lookups to check both `WHISKER_DATABASE_URL` and `DATABASE_URL`.
   - Accept standard `postgresql://` and `postgresql+asyncpg://` prefixes and normalize them to `postgresql+psycopg://`.
6. **Add Missing Dependencies to `pyproject.toml`**:
   - Move `fastapi` to main `dependencies` and add `uvicorn>=0.30.0`.
   - Update `load_api_key` in `src/cli.py` to accept permissions `mode in (0o600, 0o400)`.
