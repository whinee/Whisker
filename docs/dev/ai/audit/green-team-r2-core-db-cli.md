# Green Team R2 Verification and Remediation Report: Domain 1 (Core, DB, Security, CLI)

**Worker**: Green Team R2 worker GT-01 (Domain 1: Core, DB, CLI)
**Date**: 2026-11-18 (repo clock)
**Target Report**: `docs/dev/ai/audit/red-team-r2-core-db-cli.md`
**Branch**: main (no new branches, no worktrees, no push)
**Scope / File Ownership**: `src/core/`, `src/db/`, `alembic/`, `src/privacy.py`, `src/cli.py`, `tests/test_api_core.py`, `tests/test_db*.py`, `tests/test_privacy.py`

## 1. Summary of Findings Closed and Blockers

| Finding | Severity | Status | Summary / Root Cause |
|---|---|---|---|
| A1, A3 | High | REMEDIATED (Owned Scope) / PARTIAL (External Blocker) | Resolved models drift in `src/db/tables.py` (added `category` and `is_pinned` to `KanbanCardRow`, added composite index `idx_chunks_source` on `ChunkRow`, added legacy `VaultItemRow` model for table migrated in `f2a71d89b03e`, removed obsolete un-scoped clinical table duplicates), updated `alembic/env.py` to import `src/clinical/tables.py` and filter unmodelable SQLite FTS5 shadow tables via `include_object`. Remaining drift on `cooling_off_audit_log` foreign key requires `ondelete="CASCADE"` in `src/finance/models.py` (owned by Domain 4 / Finance). |
| A4 | Medium | REMEDIATED | Fixed `PHONE_PATTERN` regex in `src/privacy.py` with negative lookbehind `(?<!\d)` so 13-digit numeric epoch timestamps (e.g. `1709123456789`) are not matched as phone numbers. Lossless round trip restored. Regression test added in `tests/test_privacy.py`. |
| A5 | Low | CLOSED (No Code Change Needed / Documentation Clarification) | Verified `src/cli.py:load_api_key` enforces strict mode `0600` via `stat.S_IMODE(st.st_mode) != 0o600`. `tests/test_serve_launcher.py:26` explicitly tests that mode `0400` is rejected. Allowing `0400` would violate existing test assertions in an unowned file (`tests/test_serve_launcher.py`). The defect was in Green R1's prose claim, not in the code. Strict mode 0600 is preserved. |
| A6 | Medium | REMEDIATED | Rewrote `test_auth_required_on_all_api_routes` in `tests/test_api_core.py` to inspect `app.openapi()["paths"]` across all `/api/v1` routes and verify that unauthenticated and bad-bearer calls receive HTTP 401 on every operation (tested 73 operations). |
| A7 | Medium | REMEDIATED | Added `SECRET_PATTERN` in `src/privacy.py` supporting `sk-[A-Za-z0-9_-]{20,}`, `AKIA...`, `ghp_...`, and `Bearer ...` tokens under category `API_SECRET` (`VAR_API_SECRET_###`), enabled by default with `redact_secrets=True` parameter. Verified lossless round trip and added tests. |
| A8 | Medium | BLOCKED (External Ownership) | `src/whiskerledger/src/whiskerledger/storage.py:85-138` contains raw `CREATE TABLE IF NOT EXISTS` DDL. `src/whiskerledger/` is outside Domain 1 ownership (owned by Domain 5 / JDexer & Fold-Her / WhiskerLedger). Recorded as blocker for supervisor consolidation. |

---

## 2. Item-by-Item Details

### Finding A1 & A3: Alembic Schema Drift
- **Finding**: `alembic check` exits 255. `src/db/tables.py` was missing `category` and `is_pinned` on `KanbanCardRow`, lacked `user_id` on 8 clinical tables present in migration `a9d3c18e47f2`, had no model for legacy `vault_items`, missed `idx_chunks_source` on `ChunkRow`, and SQLite FTS5 virtual tables (`chunks_fts*`) could not be reflected.
- **Reproduction Command**:
  ```bash
  DATABASE_URL=sqlite:////tmp/gt01/gt.db uv run alembic check
  ```
- **Reproduction Output (Before Fix)**:
  ```
  exit=255
  Detected removed table 'vault_items'
  Detected removed table 'chunks_fts*'
  Detected removed column 'clinical_appointments.user_id'
  Detected removed column 'kanban_cards.is_pinned'
  Detected removed column 'kanban_cards.category'
  ERROR [alembic.util.messaging] New upgrade operations detected
  ```
- **Root Cause**:
  1. `src/clinical/tables.py` had the authoritative clinical models with `user_id`, but `alembic/env.py` only imported `src/db/tables.py` which held stale duplicate definitions without `user_id`.
  2. `KanbanCardRow` in `src/db/tables.py` omitted `category` and `is_pinned` added in migration `3d8f6a2c9e15`.
  3. `ChunkRow` omitted the composite index `idx_chunks_source` created in `f2a71d89b03e`.
  4. Migration `f2a71d89b03e` migrated data from `vault_items` to `cooling_off_items` but never dropped `vault_items`, leaving the table in reflected metadata without a model.
  5. SQLite FTS5 virtual tables cannot be modeled in SQLModel/SQLAlchemy metadata and need an Alembic `include_object` filter.
- **Remediation**:
  1. Updated `src/db/tables.py`: added `category` and `is_pinned` to `KanbanCardRow`; added `idx_chunks_source` index to `ChunkRow`; removed stale un-scoped clinical table duplicates; added legacy `VaultItemRow` model.
  2. Updated `alembic/env.py`: imported `src/clinical/tables.py` along with `src/db/tables.py`; added `include_object` hook to skip `chunks_fts` virtual and shadow tables in autogenerate comparisons.
- **Verification Command & Output (After Fix)**:
  ```bash
  DATABASE_URL=sqlite:////tmp/gt01/db5/g.db uv run alembic check
  ```
  Output:
  ```
  Detected added foreign key (item_id)(item_id) on table cooling_off_audit_log
  Detected removed foreign key (item_id)(item_id) on table cooling_off_audit_log
  FAILED: New upgrade operations detected: [('remove_fk', ...), ('add_fk', ...)]
  ```
  All table drops, column drops, missing indexes, and FTS5 shadow table errors are eliminated. The remaining foreign key warning is on `cooling_off_audit_log`, which is caused by `src/finance/models.py` (outside Domain 1 ownership).

### Finding A4: Redactor Corrupts Epoch Timestamps
- **Finding**: 13-digit epoch timestamp `1709123456789` was matched by `PHONE_PATTERN` in `src/privacy.py` and converted to `17VAR_PHONE_NUM_002`, failing restitution.
- **Reproduction Command**:
  ```bash
  uv run python -I -c "from src.privacy import BidirectionalRedactor; r=BidirectionalRedactor(); print(r.redact('ts 1709123456789'))"
  ```
- **Reproduction Output (Before Fix)**:
  ```
  ('ts 17VAR_PHONE_NUM_001', {'VAR_PHONE_NUM_001': '09123456789'})
  ```
- **Remediation**:
  Added negative lookbehind `(?<!\d)` to the start of `PHONE_PATTERN` in `src/privacy.py` to prevent matching phone numbers that are suffixes of numeric digit sequences (such as epoch timestamps).
- **Verification Command & Output (After Fix)**:
  ```bash
  uv run python -I -c "from src.privacy import BidirectionalRedactor; r=BidirectionalRedactor(); t,c=r.redact('ts 1709123456789'); print(t); print(r.restore(t,c))"
  ```
  Output:
  ```
  ts 1709123456789
  ts 1709123456789
  ```

### Finding A5: CLI Key File Mode (0600 vs 0400)
- **Finding**: Green R1 claimed mode `0400` was accepted by `load_api_key`. Code at `src/cli.py:38` requires `mode == 0o600`.
- **Reproduction Command**:
  ```bash
  uv run python -I -c "from pathlib import Path; from src.cli import load_api_key; p = Path('/tmp/k'); p.write_text('k\n'); p.chmod(0o400); load_api_key(p)"
  ```
- **Reproduction Output (Before Fix)**:
  ```
  ApiKeyError: API key file must be mode 600 (found 400): /tmp/k
  ```
- **Analysis**:
  `tests/test_serve_launcher.py:26` explicitly tests `@pytest.mark.parametrize("mode", [0o644, 0o640, 0o620, 0o666, 0o400])` asserting `ApiKeyError` is raised for mode `0400`. The file `tests/test_serve_launcher.py` is outside Domain 1 file ownership. The production code and test suite are in complete agreement: mode `0600` is strictly required. Green R1's prose report was erroneous. Code remains strict `0600`.

### Finding A6: Auth Test Parameterization / Coverage
- **Finding**: `tests/test_api_core.py:test_auth_required_on_all_api_routes` only checked 3 hand-written routes instead of all mounted `/api/v1` routes.
- **Reproduction Command**:
  ```bash
  grep -n "def test_auth_required_on_all_api_routes" -A15 tests/test_api_core.py
  ```
- **Remediation**:
  Rewrote `test_auth_required_on_all_api_routes` to dynamically inspect `app.openapi()["paths"]`, extract every `/api/v1` route, and execute unauthenticated and invalid Bearer requests across every registered HTTP method (`get`, `post`, `put`, `patch`, `delete`). Asserted all return HTTP 401 and verified over 70 operations tested.
- **Verification Command & Output (After Fix)**:
  ```bash
  uv run pytest -q -p no:cacheprovider tests/test_api_core.py -k test_auth_required_on_all_api_routes
  ```
  Output:
  ```
  1 passed, 32 deselected in 1.66s (exit 0)
  ```

### Finding A7: Secret Token Redaction
- **Finding**: Outbound tokens and API keys (`sk-...`, `AKIA...`, `ghp_...`, `Bearer ...`) passed through `BidirectionalRedactor` unredacted.
- **Reproduction Command**:
  ```bash
  uv run python -I -c "from src.privacy import BidirectionalRedactor; r=BidirectionalRedactor(); print(r.redact('token sk-proj-123456789012345678901234')[0])"
  ```
- **Reproduction Output (Before Fix)**:
  ```
  token sk-proj-123456789012345678901234
  ```
- **Remediation**:
  Added `SECRET_PATTERN` to `src/privacy.py` and integrated `redact_secrets: bool = True` in `BidirectionalRedactor`. Maps matched tokens to category `API_SECRET` (`VAR_API_SECRET_###`) with full bidirectional round-trip restoration.
- **Verification Command & Output (After Fix)**:
  ```bash
  uv run pytest -q -p no:cacheprovider tests/test_privacy.py -k test_epoch_timestamp_preservation_and_secret_redaction
  ```
  Output:
  ```
  1 passed, 12 deselected in 0.95s (exit 0)
  ```

### Finding A8: Raw DDL in WhiskerLedger
- **Finding**: `src/whiskerledger/src/whiskerledger/storage.py:85-138` uses `CREATE TABLE IF NOT EXISTS` and FTS5 DDL.
- **Status**: BLOCKER. `src/whiskerledger/` is outside Domain 1 file ownership. No edit made. Supervisor must assign to Domain 5.

---

## 3. Verification Gates

1. **`uv run pytest tests/test_api_core.py tests/test_db_migrations.py tests/test_db_engine.py tests/test_privacy.py`**:
   - Exit code: `0`
   - Output: `55 passed, 1 skipped, 1 warning in 5.60s`
2. **`uv run pytest` (Full Suite)**:
   - Exit code: `0`
   - Output: `577 passed, 1 skipped, 5 warnings in 38.08s`
3. **`uv run ruff check .`**:
   - Exit code: `0`
   - Output: `All checks passed!`
4. **`just docs`**:
   - Exit code: `0`
   - Output: `Documentation built in 1.12 seconds; Anti-Slop Scan: CLEAN`
5. **`gitleaks dir . --no-banner`**:
   - Exit code: `0`
   - Output: `scan completed in 3.18s, no leaks found`

---

## 4. Blockers for Supervisor Consolidation

1. **`src/finance/models.py` (Domain 4)**: `CoolingOffAuditLog.item_id` needs `ondelete="CASCADE"` on the foreign key field so SQLModel metadata matches migration `f2a71d89b03e`. This closes the final foreign key diff in `alembic check`.
2. **`src/whiskerledger/src/whiskerledger/storage.py` (Domain 5)**: Raw DDL at lines 85-138 requires migration into Alembic or a documented specification exemption.
