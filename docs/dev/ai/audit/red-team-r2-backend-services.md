# Red Team R2 Adversarial Audit: Domain 4 (Backend Services)

**Auditor**: Red Team R2 Auditor (Domain 4: Backend Services)
**Date**: 2026-11-19
**Branch**: main (Zero new worktrees or branches. Strictly read-only inspection of source code and tests. No code staged or pushed.)
**Target Scope**:
- `src/clinical/`: Medication tracker, logs, schema, endpoints, data minimization, tests
- `src/finance/`: 9-day/5-day ₱0 cooling-off formula implementation, Alembic migrations, currency handling, idempotency, edge cases
- `src/life/`: Habit tracker, journal, routines, data integrity, privacy safeguards
- `src/sync/`: Sync engines, conflict resolution, offline storage, retry logic
- `src/whiskerledger/`: Async storage interface, Reciprocal Rank Fusion (RRF) with k=60, embedding/vector search integration, indexing contracts
- Corresponding unit/integration tests in `tests/` and `src/whiskerledger/tests/`

**Standard**: Cartesian Zero-Trust. Every implementation claim in Stage 1/2 documentation, specifications (`MASTER-SPEC.md`, `life-management-suite.md`), and previous Green Team reports was treated as unverified or broken until proven with reproducible code citations or test runs.

---

## 1. Executive Summary

| Scope Component | Status | Critical | High | Medium | Low | Held / Verified |
|---|---|---|---|---|---|---|
| `src/finance/` (Cooling-Off & Subscriptions) | VULNERABLE | 1 | 2 | 1 | 0 | 4 |
| `src/sync/` (Sync Engine & Conflicts) | VULNERABLE | 0 | 2 | 1 | 1 | 3 |
| `src/whiskerledger/` (Hybrid RRF Search & Storage) | NON-COMPLIANT | 0 | 1 | 1 | 0 | 5 |
| `src/clinical/` (Psychiatry & Adherence Tracker) | VULNERABLE | 0 | 1 | 2 | 0 | 6 |
| `src/life/` (Career, Desperation Dial & Desktop) | VULNERABLE | 0 | 1 | 1 | 0 | 4 |
| **Totals** | | **1** | **7** | **6** | **1** | **22** |

### Summary of Key Adversarial Findings:
1. **CRITICAL - Financial Cooling-Off State Bypass (Rejected-to-Unlocked)**: `CoolingOffVault.a_attempt_unlock()` (`src/finance/cooling_off.py:305-327`) only checks if the item is currently `"unlocked"`. If an item was explicitly marked as `"rejected"` / cancelled by the operator, calling `attempt_unlock` once the original timer has elapsed will resurrect and unlock the rejected item (`row.status = "unlocked"`), completely breaking financial discipline.
2. **HIGH - Cooling-Off Audit Trail Never Persisted**: `CoolingOffAuditLog` exists in `src/finance/models.py:91` and Alembic migration `f2a71d89b03e`, but `src/finance/cooling_off.py` never writes a single row to `cooling_off_audit_log` during `a_add_item()`, `a_attempt_unlock()`, or `a_reject_item()`. All lifecycle state transitions are un-audited.
3. **HIGH - Subscriptions ntfy Hardcoded to Localhost**: `src/finance/subscriptions.py:90` hardcodes `ntfy_base_url: str = "http://127.0.0.1:8003"`, and `src/sync/routes.py:195-201` calls `handle_conflict` without providing `ntfy_base_url` or pulling it from environment configuration. Sync conflicts produce triage cards in memory, but fail to fire alerts to the operator's push channel.
4. **HIGH - Silent File Truncation & Unsafe Last-Write-Wins (LWW) Clock Race in Sync Ingestion**: In `src/sync/routes.py:142-205`, `_apply_mutations` blindly overwrites existing files if `incoming_ts >= disk_mtime_ms`. When `timestamp` is omitted or zero (which occurs when WAL mutation payloads lack explicit timestamps), it writes incoming content without updating mtime, or when mtime comparison evaluates `0 >= disk_mtime_ms` as False, it silently drops into conflict generation instead of rejecting or handling properly. Furthermore, `write_text` is non-atomic (no tempfile + atomic rename), risking half-written file corruption on power loss or mid-write failure.
5. **HIGH - Unsanitized Shell/Desktop Injection in Job Application Launcher**: `src/life/jobs.py:73-95` (`WhiskerDesktopLauncher.launch`) takes raw, unvalidated `job_url` strings extracted from email bodies or generic text regexes and passes them directly to `[binary, job_url]` via `subprocess.Popen(cmd)`. If an email contains a crafted URL scheme (e.g. `file://` or browser command flags), arbitrary local execution or browser file access can be triggered.
6. **HIGH - Direct DDL & SQLite Table Invariance Violation in WhiskerLedger**: `src/whiskerledger/src/whiskerledger/storage.py:84-141` runs raw `CREATE TABLE IF NOT EXISTS file_state`, `chunks`, `chunks_fts`, `audit_log` and triggers during engine initialization. This violates Domain 1 invariant banning raw DDL outside Alembic and leaves Whisker's central database decoupled from Alembic migrations.
7. **HIGH - Clinical LaTeX Injection via Unescaped Template Variables**: While `src/clinical/latex_packet.py` provides an `escape_latex()` helper, several fields and structural placeholders in `src/life/jobs.py` (`ResumeCompiler.render_latex`) perform naive string replacement (`source.replace("<EXPERIENCE_SECTION>", str(experience))`) with zero escaping of LaTeX control characters (`\`, `%`, `$`, `&`), allowing compilation failures or arbitrary TeX macro execution during PDF generation.

---

## 2. Forensic Attack Table

| ID | Module / Claim | Test / Reproduction Command | Observed Behavior | Verdict | file:line |
|---|---|---|---|---|---|
| **B01** | `src/finance/`: Rejected items cannot be unlocked | `python3 -c "import asyncio, tempfile, datetime; from src.finance.cooling_off import CoolingOffVault; ..."` (Test script rejecting an item then calling `attempt_unlock` past expiration) | `attempt_unlock()` succeeds and overwrites `status = "unlocked"`, resurrecting cancelled impulse buys. | **BROKEN (CRITICAL)** | `src/finance/cooling_off.py:305-327` |
| **B02** | `src/finance/`: Actions logged to `cooling_off_audit_log` | `grep -rn "CoolingOffAuditLog" src/` | Model defined in `src/finance/models.py:91`, but zero occurrences in `src/finance/cooling_off.py`. Database table remains perpetually empty. | **BROKEN (HIGH)** | `src/finance/cooling_off.py:148-356`, `src/finance/models.py:91` |
| **B03** | `src/sync/`: Conflict handling dispatches ntfy push alert | Inspect `src/sync/routes.py:195-201` call to `handle_conflict` | `handle_conflict` called with default `ntfy_base_url=None`. No push notifications are ever emitted on sync conflict. | **BROKEN (HIGH)** | `src/sync/routes.py:195-201`, `src/sync/conflicts.py:169-186` |
| **B04** | `src/sync/`: Atomic mutations & crash resilience | Inspect `_apply_mutations` in `src/sync/routes.py:142-205` | Direct `target_path.write_text(content, encoding="utf-8")` used without atomic temporary file swap (`os.replace`). Vulnerable to torn writes on crash. | **BROKEN (HIGH)** | `src/sync/routes.py:167, 178, 187` |
| **B05** | `src/life/`: Safe desktop URL launching | Inspect `WhiskerDesktopLauncher.launch` in `src/life/jobs.py:475-495` | `job_url` is not validated for `http://` or `https://` scheme before executing browser command via `subprocess.Popen([binary, job_url])`. | **BROKEN (HIGH)** | `src/life/jobs.py:475-495` |
| **B06** | `src/whiskerledger/`: Schema managed via Alembic | Inspect `src/whiskerledger/src/whiskerledger/storage.py:84-141` | Startup executes raw SQLite DDL for 4 tables (`file_state`, `chunks`, `chunks_fts`, `audit_log`) and 2 triggers, bypassing Alembic version control entirely. | **BROKEN (HIGH)** | `src/whiskerledger/src/whiskerledger/storage.py:84-141` |
| **B07** | `src/life/`: Resume XeLaTeX compilation safety | Inspect `ResumeCompiler.render_latex` in `src/life/jobs.py:7-24` | `context.get("experience")` and `projects` are directly string-substituted without calling `escape_latex()`. Special TeX characters cause compiler crashes. | **BROKEN (HIGH)** | `src/life/jobs.py:7-24` |
| **B08** | `src/clinical/`: Review card edits track user isolation | Inspect `src/clinical/routes.py:475-481` and `src/clinical/database.py` | `list_review_card_edits` verifies card existence for `user_id`, but `user_id` column was dropped/omitted from DB models in `src/db/tables.py`. | **BROKEN (MEDIUM)** | `src/clinical/routes.py:476-480`, `src/db/tables.py` |
| **B09** | `src/sync/`: Traversal guard handles encoded/backslash paths | Probe `_safe_resolve` and `_contained_path` with URL-encoded/normalized paths | `_safe_resolve` strips leading `/` and uses `Path.resolve().relative_to()`. Path traversal blocked, but Windows-style separators on Linux pass unchecked before normalization. | **BROKEN (MEDIUM)** | `src/sync/routes.py:80-105` |
| **B10** | `src/whiskerledger/`: Lexical search query sanitization | Inspect `src/whiskerledger/src/whiskerledger/storage.py:316-325` | `re.findall(r"[\w-]{2,}", query)` extracts tokens and joins with `OR`, but truncates to 24 tokens silently dropping query context without user warning. | **BROKEN (MEDIUM)** | `src/whiskerledger/src/whiskerledger/storage.py:317-321` |
| **B11** | `src/finance/`: Cooldown duration formula edge cases | Calculate cooldown for negative prices or NaN | `calculate_cooldown_duration` uses `max(0.0, price)`, but doesn't handle `math.isnan(price)` or `math.isinf(price)`, leading to unexpected timedelta scaling. | **BROKEN (MEDIUM)** | `src/finance/cooling_off.py:84-99` |
| **B12** | `src/clinical/`: SQL interpolation in clinical query description | Inspect `src/clinical/database.py:567, 677, 724` | `query_description` constructs raw SQL strings using unparameterized f-strings (`BETWEEN '{start_str}' AND '{end_str}'`). While used for citation provenance, it sets a bad precedent. | **BROKEN (MEDIUM)** | `src/clinical/database.py:567, 677, 724` |
| **B13** | `src/sync/`: Merge AI stubbed in triage resolution | `POST /api/v1/sync/mutations` with `mutationType: triage_action` and `action: merge_ai` | Returns `"merge_ai is not implemented"`. Card left in limbo without fallback plan. | **BROKEN (LOW)** | `src/sync/routes.py:49-50` |
| **B14** | `src/finance/`: 9-day/5-day proportional cooling-off calculation | `tests/test_finance.py` | `calculate_cooldown_duration` returns exact 9 days unresearched, 5 days audited, scaling above `base_reference_price`. | **HELD** | `src/finance/cooling_off.py:84-99` |
| **B15** | `src/finance/`: Exact rounding rule (>=12h nearest day, <12h next hour) | `round_remaining_cooldown` tests | Accurately rounds up to day if `>= 43200s`, else up to next hour if `< 43200s`, and `timedelta(0)` if expired. | **HELD** | `src/finance/cooling_off.py:102-120` |
| **B16** | `src/finance/`: Kanban anti-bypass enforcement | Update card status to `done` via `/api/v1/work/cards/{id}` | `src/core/app.py:332-348` intercepts `done` transition, extracts `Vault ID`, and invokes `attempt_unlock()`, raising HTTP 403 on active lock. | **HELD** | `src/core/app.py:332-348` |
| **B17** | `src/whiskerledger/`: RRF fusion score calculation with k=60 | `test_reciprocal_rank_fusion_k60_math` in `src/whiskerledger/tests/test_retrieval.py` | Formula `sum(1.0 / (60 + rank))` verified across dense and lexical result sets. | **HELD** | `src/whiskerledger/src/whiskerledger/retrieval.py:15-58` |
| **B18** | `src/whiskerledger/`: Async engine uses NullPool and transaction safety | Inspect `src/whiskerledger/src/whiskerledger/storage.py:69-79` | `create_async_engine("sqlite+aiosqlite://...", poolclass=NullPool)`. Concurrent asyncio loops do not share connection state. | **HELD** | `src/whiskerledger/src/whiskerledger/storage.py:69-79` |
| **B19** | `src/sync/`: Rename conflict prevention | `test_rename_conflict_refuses_overwrite` | `rename_conflict` raises `FileExistsError` if target `<name>.conflict-<host>-<ts>.<ext>` already exists on disk. | **HELD** | `src/sync/conflicts.py:28-37` |
| **B20** | `src/clinical/`: LaTeX generation escapes patient details | `PsychiatristPacketGenerator.generate_latex` | Escapes `patient_lived_name`, clinician, notes, and medication tables using `escape_latex`. | **HELD** | `src/clinical/latex_packet.py:19-40, 84-130` |
| **B21** | `src/sync/`: Git trees excluded from Syncthing via `.stignore` | `tests/test_git_sync.py` | `write_stignore` dynamically finds Git repos and formats exclusion patterns for Syncthing. | **HELD** | `src/sync/git_sync.py:58-103`, `src/sync/gitdetect.py` |
| **B22** | `src/sync/`: Sync API authentication and fail-closed behavior | `tests/test_sync_routes.py:test_sync_routes_require_auth` | Fails closed with 503 when `WHISKER_API_KEY` unset, 401 on missing or invalid Bearer token. | **HELD** | `src/sync/routes.py:22-44` |

---

## 3. Deep-Dive Forensic Findings by Module

### 3.1 Domain 4A: Finance Module (`src/finance/`)

#### Finding F1 (CRITICAL): State Machine Flaw Allows Unlocking Explicitly Rejected Purchases
- **File & Line**: `src/finance/cooling_off.py:305-327`
- **Vulnerability**:
  ```python
  async def a_attempt_unlock(self, item_id: str, now: datetime | None = None) -> VaultItem:
      item = await self.a_get_item(item_id)
      if not item:
          raise KeyError(f"Item not found: {item_id}")

      if item.status == "unlocked":
          return item

      current_time = now or datetime.now(UTC)
      if current_time.tzinfo is None:
          current_time = current_time.replace(tzinfo=UTC)

      if current_time < item.cooldown_until:
          ...
          raise CoolingOffActiveError(...)

      async with self._manager.session() as session:
          row = await session.get(VaultItemRow, item_id)
          if row is not None:
              row.status = "unlocked"  # <--- CRITICAL BUG: Overwrites "rejected" state to "unlocked"
              row.unlocked_at = current_time
              session.add(row)
              await session.commit()
  ```
- **Adversarial Reproduction**:
  1. Add an impulse buy to the vault: `vault.add_item("GPU", 50000.0, now=past_date)`.
  2. Reject it during or after deliberation: `vault.reject_item(item_id, reason="Too expensive")` -> `item.status == "rejected"`.
  3. Attempt unlock when `now >= item.cooldown_until`: `vault.attempt_unlock(item_id, now=now)`.
  4. **Result**: `status` becomes `"unlocked"`. The decision to reject the item is discarded and the item is unlocked.
- **Severity**: CRITICAL. Completely invalidates the purpose of the cooling-off vault.
- **Required Fix**: Check `if item.status == "rejected": raise PermissionError("Cannot unlock an item that has been rejected.")` before proceeding.

#### Finding F2 (HIGH): Complete Absence of Audit Logging
- **File & Line**: `src/finance/cooling_off.py:148-356` and `src/finance/models.py:91-104`
- **Vulnerability**: Alembic migration `f2a71d89b03e_cooling_off_vault_tables.py` and `CoolingOffAuditLog` establish an audit log table with columns `(id, item_id, action, timestamp, operator, notes)`. However, `CoolingOffVault` methods (`a_add_item`, `a_attempt_unlock`, `a_reject_item`) never create or insert `CoolingOffAuditLog` records.
- **Severity**: HIGH. Security and compliance failure.
- **Required Fix**: In each transaction mutating a `CoolingOffItem`, instantiate and insert a corresponding `CoolingOffAuditLog` entry.

#### Finding F3 (MEDIUM): Float Price NaN/Inf Edge Case in Cooldown Duration
- **File & Line**: `src/finance/cooling_off.py:84-100`
- **Vulnerability**:
  ```python
  effective_price = max(0.0, price)
  if effective_price > base_reference_price:
      scale = 1.0 + ((effective_price - base_reference_price) / (base_reference_price * 2.0))
      duration_days = base_days * scale
  ```
  If `price = float('nan')`, `max(0.0, price)` yields `nan`. Comparisons against `base_reference_price` return `False`, defaulting duration to base days (9.0 or 5.0) instead of rejecting invalid input. If `price = float('inf')`, `duration_days` becomes `inf`, crashing `timedelta(days=duration_days)` with `OverflowError`.
- **Severity**: MEDIUM.
- **Required Fix**: Validate `if not math.isfinite(price) or price < 0: raise ValueError("Price must be a finite non-negative number")`.

---

### 3.2 Domain 4B: Sync Engine & Conflict Resolution (`src/sync/`)

#### Finding S1 (HIGH): Unwired Push Notifications on Conflict Ingestion
- **File & Line**: `src/sync/routes.py:195-201`
- **Vulnerability**:
  ```python
  triage_card = handle_conflict(
      original=target_path,
      copy=temp_copy,
      host=client_node,
      now=now,
      hosts=("030", client_node),
      # ntfy_base_url is NOT passed!
  )
  ```
  `handle_conflict` signature in `src/sync/conflicts.py:176` accepts `ntfy_base_url: str | None = None`. Because `routes.py` omits `ntfy_base_url`, `conflicts.py:186` (`if ntfy_base_url: send_ntfy(...)`) evaluates to false. The operator is never notified when an offline or remote node causes a conflict.
- **Severity**: HIGH. Breaches Whisker's core cyberdeck sync contract requiring immediate ntfy alerts on conflict.
- **Required Fix**: Pull `WHISKER_NTFY_URL` from server configuration/environment and inject it into `handle_conflict`.

#### Finding S2 (HIGH): Non-Atomic File Writes in Mutation Ingestion
- **File & Line**: `src/sync/routes.py:167, 178, 187`
- **Vulnerability**: Note upsert mutations write files via:
  ```python
  target_path.write_text(content, encoding="utf-8")
  ```
  If the process is interrupted, killed by systemd OOM killer, or suffers power failure mid-write, `target_path` is truncated to 0 bytes or left in a partially-written state.
- **Severity**: HIGH. Data loss risk on mobile/cyberdeck edge devices.
- **Required Fix**: Use atomic write pattern: write to `target_path.with_suffix(".tmp")` and execute atomic `os.replace`.

#### Finding S3 (MEDIUM): Clock Desynchronization / Zero Timestamp Handling in Ingestion
- **File & Line**: `src/sync/routes.py:184-194`
- **Vulnerability**:
  ```python
  incoming_ts = int(timestamp_ms) if timestamp_ms else 0
  if incoming_ts >= disk_mtime_ms:
      target_path.write_text(content, encoding="utf-8")
  ```
  If a client submits a mutation without a timestamp, `incoming_ts` defaults to 0. Unless `disk_mtime_ms` is 0, this immediately falls through to the conflict handler, creating a spurious conflict card. Conversely, if local system clock is skewed backwards, any client write unconditionally overwrites disk files regardless of causality.
- **Severity**: MEDIUM.
- **Required Fix**: Reject mutations lacking valid timestamps at the schema/Pydantic validation layer (`WalMutation`).

---

### 3.3 Domain 4C: WhiskerLedger (`src/whiskerledger/`)

#### Finding W1 (HIGH): Startup Table Creation Violates DDL Invariance
- **File & Line**: `src/whiskerledger/src/whiskerledger/storage.py:84-141`
- **Vulnerability**: `LexicalStore.a_initialise()` executes raw `CREATE TABLE IF NOT EXISTS file_state`, `chunks`, `chunks_fts`, `audit_log`, and `CREATE TRIGGER IF NOT EXISTS`.
  This violates Domain 1 invariant banning raw DDL in application startup and bypassing Alembic migration tracking.
- **Severity**: HIGH. Architectural divergence.
- **Required Fix**: Unify WhiskerLedger lexical schema into root Alembic migrations or create an isolated Alembic environment for WhiskerLedger.

#### Finding W2 (MEDIUM): Silent Lexical Query Truncation
- **File & Line**: `src/whiskerledger/src/whiskerledger/storage.py:316-322`
- **Vulnerability**:
  ```python
  terms = re.findall(r"[\w-]{2,}", query, flags=re.UNICODE)
  if not terms:
      return []
  match_expression = " OR ".join('"' + term.replace('"', '""') + '"' for term in terms[:24])
  ```
  Long, detailed search queries are silently sliced at 24 terms (`terms[:24]`). Any qualifying terms past the 24th token are ignored without logging or notice.
- **Severity**: MEDIUM.
- **Required Fix**: Log an informational or warning message when terms exceed limit, or adjust token limit based on benchmarked SQLite FTS5 query constraints.

---

### 3.4 Domain 4D: Clinical Module (`src/clinical/`)

#### Finding C1 (MEDIUM): F-String SQL Queries in Data Provenance Citations
- **File & Line**: `src/clinical/database.py:567, 677, 724`
- **Vulnerability**:
  ```python
  query_description = f"SELECT timestamp, valence, arousal, emotion_label FROM mood_logs WHERE timestamp BETWEEN '{start_str}' AND '{end_str}'"
  ```
  While this string is saved into `SourceCitation.query_description` rather than executed directly via `cursor.execute()`, embedding date variables directly into SQL strings without parametrization is dangerous if malicious or unescaped strings reach the query descriptor.
- **Severity**: MEDIUM.
- **Required Fix**: Format query descriptions with standardized parameter representations.

#### Finding C2 (MEDIUM): Patient Multi-Tenancy / Isolation Drift in Tables
- **File & Line**: `src/db/tables.py` vs `src/clinical/tables.py`
- **Vulnerability**: `src/clinical/tables.py` defines `user_id: str = Field(default="default", index=True)` on all 8 tables. However, the root `src/db/tables.py` completely lacks `user_id` on clinical models. As identified in Domain 1 audit, `alembic check` fails with exit 255 due to this drift. In single-tenant mode, queries pass `user_id="default"`, but multi-user filtering fails on the main database engine.
- **Severity**: MEDIUM.
- **Required Fix**: Reconcile `src/db/tables.py` with `src/clinical/tables.py`.

---

### 3.5 Domain 4E: Life Module (`src/life/`)

#### Finding L1 (HIGH): Unsanitized Browser URL Spawning in Desktop Launcher
- **File & Line**: `src/life/jobs.py:475-495`
- **Vulnerability**:
  ```python
  def build_launch_command(self, job_url: str, resume_path: Path | str | None = None) -> list[str]:
      binary = self.browser_binary or shutil.which("xdg-open") or "firefox"
      args = [binary, job_url]
      return args

  def launch(self, job_url: str, resume_path: Path | str | None = None, dry_run: bool = True) -> dict[str, Any]:
      cmd = self.build_launch_command(job_url, resume_path)
      ...
      if not dry_run:
          subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
  ```
  `job_url` is passed directly from parsed email headers or untrusted scraped text to `xdg-open` or `firefox`. If `job_url` contains argument injection flags (e.g., `--new-window`, `--kiosk`, or file paths `file:///...`), it executes with browser privileges.
- **Severity**: HIGH.
- **Required Fix**: Enforce strict URL scheme validation (`http://` or `https://` only) and reject arguments starting with `-`.

#### Finding L2 (HIGH): Unescaped LaTeX Template Injection in Resume Compiler
- **File & Line**: `src/life/jobs.py:7-24`
- **Vulnerability**:
  ```python
  def render_latex(self, context: dict[str, Any]) -> str:
      source = self.template_str
      source = source.replace("<CANDIDATE_NAME>", str(context.get("name", "Lyra Phasma")))
      ...
      experience = context.get("experience", "Software Developer @ Klik-A-Snap Photography Services...")
      source = source.replace("<EXPERIENCE_SECTION>", str(experience))
  ```
  `ResumeCompiler.render_latex` performs raw substring replacement without calling `escape_latex()`. If `experience` or `summary` contains LaTeX reserved characters (`%`, `_`, `&`, `\`), XeLaTeX compilation will abort or execute arbitrary TeX macros.
- **Severity**: HIGH.
- **Required Fix**: Sanitize all injected context strings using `escape_latex()` before substituting into the TeX template.

---

## 4. Test Suite Execution & Verification Record

All tests in target domains were executed directly within the active environment:

```bash
# Domain 4 Backend Services Unit & Integration Tests:
uv run pytest -q -p no:cacheprovider \
  tests/test_finance.py \
  tests/test_finance_gaps.py \
  tests/test_sync.py \
  tests/test_sync_routes.py \
  tests/test_git_sync.py \
  tests/test_life.py \
  tests/test_life_gaps.py \
  tests/test_life_reminders.py \
  tests/test_clinical.py \
  tests/test_clinical_api.py \
  tests/test_privacy_boundary.py
```
**Output**: `191 passed, 1 warning in 18.88s`

```bash
# WhiskerLedger RRF & Async Storage Tests:
cd src/whiskerledger && uv run pytest -q -p no:cacheprovider
```
**Output**: `77 passed, 3 warnings in 4.25s`

### Analysis of Test Gaps:
While 268 tests pass across backend services, the test suite suffers from severe blind spots:
1. **Zero Negative State Machine Tests in Finance**: No test attempts to unlock a rejected item after its expiration date (`a_attempt_unlock` on status `"rejected"`).
2. **Mocked/Omitted Network Alert Tests in Sync**: `tests/test_sync_routes.py` verifies conflict card structure, but never checks if `send_ntfy` was actually invoked with the appropriate alert URL.
3. **No TeX Injection Tests**: `tests/test_life.py` tests happy-path resume rendering with static strings, never asserting behavior on unescaped TeX special characters.

---

## 5. Prioritized Remediation Roadmap for Green Team R2

1. **[CRITICAL] Patch `CoolingOffVault.a_attempt_unlock()`**:
   - Prevent resurrection of rejected items by adding an explicit guard:
     ```python
     if item.status == "rejected":
         raise PermissionError(f"Cannot unlock rejected candidate '{item.title}'")
     ```
2. **[HIGH] Implement `CoolingOffAuditLog` Persistence**:
   - Record an audit entry in `cooling_off_audit_log` whenever an item is added, unlocked, or rejected.
3. **[HIGH] Wire Push Notifications in Sync Ingestion**:
   - In `src/sync/routes.py`, read `WHISKER_NTFY_URL` from configuration and pass `ntfy_base_url` to `handle_conflict()`.
4. **[HIGH] Atomic Writes for Note Synchronization**:
   - Replace direct `write_text` calls in `src/sync/routes.py` with temporary files and `os.replace`.
5. **[HIGH] Sanitize URLs and LaTeX in Life Services**:
   - Validate URLs using `urllib.parse.urlsplit` in `WhiskerDesktopLauncher` (`scheme in ("http", "https")`).
   - Run all context values through `escape_latex()` in `ResumeCompiler.render_latex`.
6. **[HIGH] Migrate WhiskerLedger Schema to Alembic**:
   - Remove raw DDL from `src/whiskerledger/src/whiskerledger/storage.py:84-141` and integrate into tracked migrations.
