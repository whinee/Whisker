# Red Team Audit Report: Backend Services (R1)
**Auditor**: Red Team Agent RT-04 (Clinical, Finance, Life, Sync & WhiskerLedger)
**Date**: 2026-11-18
**Evaluation Standard**: Cartesian Zero-Trust Invariant ("Unless You See It, Don't Believe It")
**Repository Root**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker`
**Assigned Scope**: `src/clinical/`, `src/finance/`, `src/life/`, `src/sync/`, `src/whiskerledger/`, and corresponding `tests/`

---

## 1. Executive Summary & Zero-Trust Verdicts

A rigorous empirical audit was conducted across the five backend service domains under the Cartesian Zero-Trust Invariant. All architectural assertions, completion tables, and documentation claims were independently tested and verified against actual source code and runtime behavior.

| Domain | Feature / Claim Audited | Zero-Trust Verdict | Primary Vulnerability / Discrepancy |
|---|---|---|---|
| **Finance** (`src/finance/`) | `Cooldown Hours = round_up(Base(24h) + (Price_PHP / 250 * 12h) * (1.5 if 0 else 0.75 if >=2), day if >=12h else hour)` targeting 9d unresearched vs 5d audited at ₱0 | **REFUTED** | Formula in claim does not exist. Code implements flat 9d/5d for price <= ₱1000, scales with `1.0 + (price - 1000)/2000`, lacks alternatives count, and leaves `CoolingOffAuditLog` completely unwritten/orphaned. |
| **Sync** (`src/sync/`) | Deterministic WAL mutation sync (`POST /api/v1/sync/mutations`) and delta pull (`GET /api/v1/sync/pull`) mounted in `src/core/app.py` | **CONFIRMED MOUNTED / CRITICAL SECURITY RISK** | Mounted without `AuthDeps` (unauthenticated). Pydantic models bypassed via raw `request.json()`. Conflict triage deletes original file without promoting conflict copy. `merge_ai` is a silent no-op. `pull` runs blocking sync disk I/O with no pagination. |
| **Clinical** (`src/clinical/`) | Multi-user Authentik OIDC `user_id` FK isolation (Pebble Recall clean-room port) | **REFUTED (FK ISOLATION)** | `user_id` is an unconstrained string column, not a database Foreign Key. Queries default to `user_id=None` (fail-open across tenants). Single-column PKs cause tenant collisions. Header `X-Authentik-Sub` is trusted without signature or bearer token. Anti-guilt UX and XeLaTeX compilation confirmed working. |
| **WhiskerLedger** (`src/whiskerledger/`) | Hybrid search (RRF), query decomposition, CRAG grading, standalone async engine, Qdrant storage | **PARTIALLY CONFIRMED / REFUTED (CRAG & DECOMPOSITION)** | Reciprocal Rank Fusion (`k=60`), standalone `aiosqlite` with `NullPool`, and Qdrant storage are fully functional. Query decomposition and Corrective RAG (CRAG) grading are completely absent from the codebase. |
| **Life** (`src/life/`) | Routine tracking, groupmate reminders, and life data models | **PARTIALLY CONFIRMED / REFUTED (ROUTINE TRACKING)** | Routine tracking does not exist (only `HomeworkMode.ROUTINE_COURSEWORK`). Reminders (Discord webhook, Messenger clipboard) function correctly. Models are ephemeral in-memory Pydantic models with zero SQLModel/database persistence. |

---

## 2. Domain 1 Audit: Finance & Cooling-Off Vault (`src/finance/`)

### Finding F-01: Cooldown Formula Divergence and Missing Alternatives Parameter
- **Severity**: High (Specification Divergence / Formula Bug)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/finance/cooling_off.py` (lines 84-100)
- **Affected Function**: `calculate_cooldown_duration(price, researched, base_reference_price)`
- **Refutation Analysis**:
  The hypothesized formula:
  `Cooldown Hours = round_up(Base(24h) + (Price_PHP / 250 * 12h) * (1.5 if 0 alternatives else 0.75 if >=2 alternatives), day if >=12h else hour)`
  was evaluated against the codebase.
  1. **Mathematical Inconsistency at ₱0**: In the prompt formula, if `Price_PHP = 0`, the second term evaluates to zero: `(0 / 250 * 12h) * multiplier = 0`. The resulting cooldown would be `Base(24h) = 24 hours` (1 day), directly contradicting the required target of 9 days unresearched vs. 5 days audited at a ₱0 threshold.
  2. **Code Implementation Reality**: In `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/finance/cooling_off.py`:
     ```python
     def calculate_cooldown_duration(
         price: float,
         researched: bool = False,
         base_reference_price: float = 1000.0,
     ) -> timedelta:
         base_days = 5.0 if researched else 9.0
         effective_price = max(0.0, price)

         if effective_price > base_reference_price:
             scale = 1.0 + ((effective_price - base_reference_price) / (base_reference_price * 2.0))
             duration_days = base_days * scale
         else:
             duration_days = base_days

         return timedelta(days=duration_days)
     ```
  3. **Missing Alternatives Count**: Neither `CoolingOffItem` nor `calculate_cooldown_duration` accepts an alternatives count or list. The domain model only possesses a binary boolean flag (`researched: bool = False`).
  4. **Unrounded Cooldown Target**: `calculate_cooldown_duration` produces unrounded continuous float days (`timedelta(days=duration_days)`). For example, at `price=2000.0, researched=False`, `duration_days = 9.0 * 1.5 = 13.5 days` (324 hours). The duration is not rounded at creation time; rounding occurs only dynamically on remaining time via `round_remaining_cooldown()`.

### Finding F-02: Orphaned / Dormant `CoolingOffAuditLog` Table
- **Severity**: Medium (Architectural Incompleteness / Missing Audit Trail)
- **Affected Files**:
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/finance/models.py` (lines 91-103)
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/alembic/versions/f2a71d89b03e_cooling_off_vault_tables.py` (lines 42-56)
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/finance/cooling_off.py`
- **Analysis**:
  Alembic migration `f2a71d89b03e` explicitly created the table `cooling_off_audit_log` with columns `id`, `item_id`, `action`, `timestamp`, `operator`, and `notes`. `CoolingOffAuditLog` is defined in `models.py` and exported in `__init__.py`.
  However, in `cooling_off.py`:
  - `a_add_item()` inserts into `cooling_off_items` only. No audit log row is created.
  - `a_attempt_unlock()` updates `status = "unlocked"`. No audit log row is created.
  - When bypass prevention triggers and raises `CoolingOffActiveError`, no security audit event is logged.
  - `a_reject_item()` updates `status = "rejected"`. No audit log row is created.
  The audit log table is completely orphaned from the application lifecycle.

---

## 3. Domain 2 Audit: Offline Sync (`src/sync/`)

### Finding S-01: Critical Security Exposure: Unauthenticated Sync Endpoints
- **Severity**: Critical (Authentication Bypass / Unauthorized Remote File Access & Overwrite)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/app.py` (line 881)
- **Analysis**:
  In `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/app.py`, all core application routers are guarded by API keys and system boundaries:
  ```python
  AuthDeps = [Depends(require_api_key), Depends(require_boundary)]
  chat_router = APIRouter(prefix="/api/v1/chat", tags=["chat"], dependencies=AuthDeps)
  work_router = APIRouter(prefix="/api/v1/work", tags=["work"], dependencies=AuthDeps)
  backup_router = APIRouter(prefix="/api/v1/backup", tags=["backup"], dependencies=AuthDeps)
  proposals_router = APIRouter(prefix="/api/v1/proposals", tags=["proposals"], dependencies=AuthDeps)
  music_router = APIRouter(prefix="/api/v1/music", tags=["music"], dependencies=AuthDeps)
  system_router = APIRouter(prefix="/api/v1/system", tags=["system"], dependencies=[Depends(require_api_key)])
  ```
  However, on line 881:
  ```python
  app_instance.include_router(sync_router)
  ```
  `sync_router` is included without `dependencies=AuthDeps`. Furthermore, `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/sync/routes.py` declares no route-level dependencies:
  ```python
  router = APIRouter(prefix="/api/v1/sync", tags=["sync"])
  ```
  **Consequence**: An unauthenticated attacker on the local network (or any origin passing CORS regex) can:
  1. Call `GET /api/v1/sync/pull?since=0` to extract all Markdown notes and sensitive knowledge files stored under `note_root`.
  2. Call `POST /api/v1/sync/mutations` with `forceWins: true` to overwrite arbitrary files inside `note_root`.

### Finding S-02: Schema Validation Bypass and Silent No-Op Handling
- **Severity**: Medium (Data Integrity / Lack of HTTP Schema Enforcement)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/sync/routes.py` (lines 20-32, 58-75, 148-150)
- **Analysis**:
  1. The module defines Pydantic models `WalMutation` and `BatchMutationsIn`, but `ingest_mutations()` declares `async def ingest_mutations(request: Request) -> dict[str, Any]:` and calls `await request.json()`. The Pydantic schema is completely ignored by FastAPI. No input validation occurs at the boundary, and OpenAPI documentation shows an empty schema.
  2. Lines 148-149 state:
     ```python
     else:
         applied_count += 1
     ```
     Any mutation with an invalid or unknown `mutationType` (e.g., `invalid_garbage`) increments `applied_count` and reports `"success": True`, masking dropped mutations from offline clients.

### Finding S-03: Data Loss Bug in Conflict Triage Resolution
- **Severity**: High (Data Loss / File Stranding)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/sync/routes.py` (lines 142-145)
- **Analysis**:
  When a triage card is resolved via `mut_type == "triage_action"`:
  ```python
  plan = resolve_triage(card_data, str(action_id))
  if plan.keep and plan.discard and plan.discard.exists():
      plan.discard.unlink()
  applied_count += 1
  ```
  In `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/sync/conflicts.py`:
  When user selects `keep:<client_node>` (the incoming conflict copy):
  - `plan.keep` is the conflict file (e.g., `note.conflict-205-20261118T120000Z.md`).
  - `plan.discard` is the original file (`note.md`).
  The router executes `plan.discard.unlink()`, deleting `note.md`. **It never renames `plan.keep` back to `note.md`!** The canonical note is permanently deleted from disk, while the chosen version remains stranded as a conflict artifact.
  Additionally, when `action_id == "merge_ai"`, `resolve_triage()` returns `TriagePlan(keep=None, discard=None, merge_inputs=(original, conflict))`. The router does nothing with `merge_inputs` and silently increments `applied_count`.

### Finding S-04: Blocking Synchronous Disk I/O and Missing Pagination on `GET /pull`
- **Severity**: Medium (Performance / DoS Risk)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/sync/routes.py` (lines 159-197)
- **Analysis**:
  `pull_deltas` is defined as a synchronous function `def pull_deltas(...)` without threadpool offloading. It iterates recursively over `note_root.rglob("*.md")`, reading every file and computing SHA-256 digests in memory. In a large Johnny Decimal knowledge base with thousands of notes, a single pull request blocks the event loop and loads all notes into one unpaginated JSON response.

---

## 4. Domain 3 Audit: Pebble Clinical Clean-Room Port (`src/clinical/`)

### Finding C-01: Claim of Multi-User Authentik OIDC `user_id` FK Isolation Refuted
- **Severity**: High (Multi-Tenant Isolation Weakness)
- **Affected Files**:
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/clinical/tables.py`
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/clinical/database.py`
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/alembic/versions/a9d3c18e47f2_clinical_user_id.py`
- **Analysis**:
  1. **No Foreign Key Constraint**: The prompt hypothesized "multi-user Authentik OIDC `user_id` FK isolation". Inspection reveals `user_id` is merely an unvalidated `sa.String()` column with `server_default="default"`. There is no `users` table and no Foreign Key constraint (`ForeignKey`).
  2. **Fail-Open Default on Database Layer**: In `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/clinical/database.py`, every single query method defines `user_id: str | None = None`. If `user_id` is omitted:
     ```python
     if user_id is not None:
         statement = statement.where(MoodLogRow.user_id == user_id)
     ```
     When `user_id is None`, the filter is bypassed, returning rows across all tenants. Any internal script, CLI, or service call that invokes `db.list_mood_logs()` or `db.compute_mood_statistics()` without explicitly passing `user_id` leaks multi-user clinical records.
  3. **Single-Column Primary Key Collisions**:
     Tables use single-column primary keys without tenant scoping:
     - `ReviewCardRow`: `card_id` PK
     - `ClinicalAppointmentRow`: `appointment_id` PK
     - `MedicationRow`: `medication_id` PK
     In `service.generate_pre_visit_review_card()`, `card_id` is generated as `f"review-{appointment_id}"`. In `database.py` line 438:
     ```python
     statement = select(ReviewCardRow).where(ReviewCardRow.card_id == card.card_id)
     if user_id is not None:
         statement = statement.where(ReviewCardRow.user_id == user_id)
     row = session.exec(statement).first()
     if row is None:
         row = ReviewCardRow(...)
     ```
     If User B attempts to save a review card with a colliding `card_id` already owned by User A, User B's scoped lookup returns `None`. The code attempts an `INSERT` with the duplicate `card_id`, crashing with an unhandled SQLAlchemy `IntegrityError` (PRIMARY KEY constraint failed).

### Finding C-02: Header-Only OIDC Identity Spoofing Risk
- **Severity**: High (Authentication / Authorization Spoofing)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/clinical/routes.py` (lines 45-55)
- **Analysis**:
  ```python
  def get_current_user(
      x_authentik_sub: Annotated[str | None, Header(alias="X-Authentik-Sub")] = None,
  ) -> str:
      user_id = (x_authentik_sub or "").strip()
      if not user_id:
          raise HTTPException(status_code=401, detail="Missing Authentik user identity (X-Authentik-Sub)")
      return user_id
  ```
  The clinical router does not verify JWT signatures, shared proxy secrets, or the global `WHISKER_API_KEY`. If the Whisker backend port (e.g., 8000) is accessed directly without passing through an Authentik reverse proxy, any client can supply an arbitrary `X-Authentik-Sub: victim_user_id` to read and edit the victim's psychiatric history.

### Finding C-03: Timezone Lexicographical Comparison Defect in SQLite
- **Severity**: Low (Query Accuracy / Edge Case Data Filtering)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/clinical/database.py` (lines 47-50, 63-71)
- **Analysis**:
  `_format_iso(dt)` calls `dt.isoformat()` directly. When `dt` contains a non-UTC offset (e.g., `+08:00`), `_format_iso` outputs `2026-11-18T08:00:00+08:00`. Stored timestamps in UTC are formatted as `2026-11-18T00:00:00+00:00`.
  In SQLite, dates are filtered with string comparison operators: `column >= _format_iso(start_date)`.
  Comparing strings with differing timezone offsets lexicographically produces incorrect ordering (e.g., `+08:00` sorts after `+00:00`), causing valid clinical entries to be excluded from date-range statistics.

### Verified Compliant: Anti-Guilt UX & XeLaTeX PDF Compilation
- **Anti-Guilt UX**: Verified. `assert_anti_guilt` rigorously intercepts `PROHIBITED_GUILT_TERMS` ("streak", "consecutive", "missed days", etc.), returning HTTP 422. Empty states return empty lists or `None` without shaming language. Backdating is fully permitted without penalty.
- **XeLaTeX Generation**: Verified. `PsychiatristPacketGenerator` compiles packets via `latexmk -xelatex -interaction=nonstopmode -halt-on-error`. LaTeX special characters are systematically escaped via `escape_latex()`. Source citations explicitly accompany all aggregations.

---

## 5. Domain 4 Audit: WhiskerLedger (`src/whiskerledger/`)

### Finding W-01: Query Decomposition and CRAG Grading Completely Missing
- **Severity**: High (Specification Non-Conformance)
- **Affected Package**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/whiskerledger/`
- **Analysis**:
  Specification interviews (e.g. `docs/dev/ai/specification-interviews/005-complete-archive.md:137`) claimed:
  "Implement Query Decomposition and Corrective RAG (CRAG) grading in pure Python directly on top of WhiskerLedger Reciprocal Rank Fusion (RRF). No external `langchain` dependency."
  **Empirical Inspection**:
  - Grepping for `crag`, `grading`, `decompose`, or `decomposition` across `src/whiskerledger/` yielded zero occurrences.
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/whiskerledger/src/whiskerledger/retrieval.py` contains only 83 lines, implementing raw `reciprocal_rank_fusion` and `hybrid_search`.
  - There is no query decomposition logic to split complex questions into sub-queries.
  - There is no CRAG grading model or heuristic to evaluate retrieval relevance or trigger fallback actions.

### Verified Compliant: Hybrid Search (RRF), Standalone Async Engine, and Qdrant Store
- **Reciprocal Rank Fusion**: Verified. Implements standard RRF with `score = sum(1.0 / (k + rank))` at default `k=60`. Handles multi-corpus deduplication and merges retrieval tags.
- **Standalone Async Engine**: Verified. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/whiskerledger/src/whiskerledger/storage.py` operates on a dedicated `sqlite+aiosqlite:///{path}` engine with `poolclass=NullPool`. Thread-safe sync bridge `_run()` uses a worker thread pool when called inside a running event loop. Append-only triggers (`audit_log_no_update`, `audit_log_no_delete`) prevent mutation of audit history.
- **Qdrant Storage**: Verified. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/whiskerledger/src/whiskerledger/qdrant_store.py` manages collections `personal_memory` and `jdex_knowledge` with cosine distance and payload indexing on `source_path` and `corpus`.

---

## 6. Domain 5 Audit: Life Suite (`src/life/`)

### Finding L-01: Routine Tracking is Non-Existent
- **Severity**: Medium (Feature Absence)
- **Affected Package**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/life/`
- **Analysis**:
  The audit task requested inspection of "routine tracking, reminders, and data models".
  Grep search for `routine` across `src/life/` matches only `HomeworkMode.ROUTINE_COURSEWORK` in `homework.py` (which toggles between essay scaffolding vs. complete solution generation).
  There are zero modules, classes, or database tables for daily routine tracking, habit schedules, or recurring task management.

### Finding L-02: Ephemeral Data Models Without Database Persistence
- **Severity**: Low (Design Limitation / Ephemeral Scope)
- **Affected Files**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/life/*.py`
- **Analysis**:
  Unlike `clinical`, `finance`, and `whiskerledger`, `src/life/` contains no SQLModel table definitions and no Alembic migrations:
  - `calendar_sync.py`: `CalendarEvent`, `CalendarSyncResult` (in-memory dataclasses).
  - `homework.py`: `CourseworkSubmission` (in-memory Pydantic model). Deliverables compile directly to `.pdf` via `latexmk -xelatex`.
  - `jobs.py`: `JobListing` (in-memory dataclass).
  - `voice_inbox.py`: `TranscriptionResult`, `VoiceMemoProposal` (Pydantic models written to Markdown proposal files on disk).
  Persistence in the Life suite is achieved through filesystem files (PDF, Markdown, `.ics`) or external APIs, not relational database tables.

### Verified Compliant: Groupmate Reminders Safe Execution
- **Discord Webhook**: Verified. Hostname allowlist strictly enforces `discord.com` and `discordapp.com` over HTTPS. Checks HTTP 204.
- **Messenger Clipboard**: Verified. Adheres to anti-bot safety requirements by strictly copying drafted text to clipboard (`wl-copy`, `xclip`, or `xsel`) and opening the thread URL in the browser, never automating keystrokes or DOM elements.

---

## 7. Empirical Test Suite Verification

Pytest was executed against the assigned service domains:
```bash
uv run pytest tests/test_clinical*.py tests/test_finance*.py tests/test_life*.py tests/test_sync*.py src/whiskerledger/tests/
```

### Execution Results
- **Status**: PASSED
- **Total Tests**: 245
- **Passed**: 245
- **Failed**: 0
- **Duration**: 16.98 seconds
- **Warnings**: 3 (Starlette `TestClient` deprecation, Qdrant local payload index warning, and server version check warning)

### Test Breakdown by Domain
1. `tests/test_clinical_api.py`: 23 passed
2. `tests/test_clinical.py`: 18 passed
3. `tests/test_finance_gaps.py`: 21 passed
4. `tests/test_finance.py`: 26 passed
5. `tests/test_life_gaps.py`: 9 passed
6. `tests/test_life.py`: 17 passed
7. `tests/test_life_reminders.py`: 9 passed
8. `tests/test_sync.py`: 35 passed
9. `tests/test_sync_routes.py`: 10 passed
10. `src/whiskerledger/tests/` (11 test modules): 77 passed

### Test Blindspots & False Confidence Gap Analysis
While all 245 tests pass, the test suite exhibits significant blindspots that masked the red team findings:
1. **Sync Auth Bypass**: `tests/test_sync_routes.py` spins up an isolated `FastAPI()` fixture that only mounts `sync_router`. It never runs through `whisker.core.create_app()` or tests with `require_api_key` enabled, failing to detect that `/api/v1/sync` is unauthenticated in production.
2. **Conflict Stranding**: `test_stale_incoming_mutation_produces_triage_card` tests the conflict generation path, but no test exercises `triage_action` with `keep: host`, leaving the file stranding bug undetected.
3. **Cooling-Off Formula**: Tests in `test_finance.py` only assert the actual code's logic (`calculate_cooldown_duration(price=0.0)` returning 9 days and 5 days). No test validated the original specification formula.
4. **Clinical Multi-Tenant Isolation**: `test_user_a_cannot_read_user_b_rows` tests standard happy-path isolation via `routes.py`, but never tests primary key collisions, direct database calls with `user_id=None`, or unauthenticated header spoofing.
5. **Dormant Audit Logs**: Zero tests verify that `cooling_off_audit_log` records actions, allowing the completely dead table to go unnoticed.
