# Green Team R2: Domain 4 (Backend Services)

**Worker**: GT-04
**Date**: 2026-11-19
**Branch**: main
**Source report**: `docs/dev/ai/audit/red-team-r2-backend-services.md`

Each finding below was reproduced against the working tree before any fix. Uncommitted edits from the failed earlier attempt were reviewed first. They were correct, and I kept them. One was incomplete: `src/whiskerledger/src/whiskerledger/storage.py` called `logger.warning` without defining `logger`, so any lexical query with more than 24 terms would have raised `NameError`. I added the module logger.

## Summary

| ID | Severity | Status |
|---|---|---|
| F1 | CRITICAL | Closed |
| F2 / B02 | HIGH | Closed |
| F3 / B11 | MEDIUM | Closed |
| S1 / B03 | HIGH | Closed |
| S2 / B04 | HIGH | Closed |
| S3 | MEDIUM | Closed |
| L1 / B05 | HIGH | Closed |
| L2 / B07 | HIGH | Closed |
| W1 / B06 | HIGH | Open (blocker, see below) |
| W2 / B10 | MEDIUM | Closed (warning logged, no test) |
| C1 / B12 | MEDIUM | Open (see below) |
| C2 / B08 | MEDIUM | Not reproduced |
| B09 | MEDIUM | Refuted |
| B13 | LOW | Open (see below) |

## Findings

### F1 (CRITICAL): Rejected item unlockable after cooldown
- **Before**: `attempt_unlock(item_id, now=...)` on a rejected item after the cooldown set `status="unlocked"`. Probe via `reject_item` then `attempt_unlock` returned an unlocked item, so the issue reproduced.
- **Fix**: `src/finance/cooling_off.py` `a_attempt_unlock` raises `PermissionError` when `item.status == "rejected"`.
- **After**: `rejected unlock blocked: Cannot unlock rejected candidate 'GPU'`. Test `test_rejected_item_cannot_be_unlocked_after_cooldown` passes.

### F2 / B02 (HIGH): No audit rows written
- **Before**: `cooling_off_audit_log` stayed empty for add, unlock, and reject. The model and migration existed, but no code wrote to them.
- **Fix**: `_audit()` helper in `src/finance/cooling_off.py`. `a_add_item`, `a_attempt_unlock`, and `a_reject_item` add an audit row in the same transaction. Reject stores the reason in `notes`.
- **After**: probe rows `[('add', 'system'), ('unlock', 'system')]`. Reject probe row `('reject', 'no')`. Test `test_lifecycle_actions_are_audited` passes.

### F3 / B11 (MEDIUM): NaN and inf price
- **Before**: `calculate_cooldown_duration(nan)` silently returned the base cooldown. `inf` overflowed `timedelta`.
- **Fix**: `math.isfinite` guard raises `ValueError` in `src/finance/cooling_off.py`.
- **After**: `cooldown nan ValueError: Price must be a finite number` and the same for `inf`. Test `test_cooldown_rejects_non_finite_price` passes.

### S1 / B03 (HIGH): Conflict alerts never sent
- **Before**: `handle_conflict` in `src/sync/routes.py` received no `ntfy_base_url`, so `send_ntfy` never ran.
- **Fix**: `src/sync/routes.py` passes `os.environ.get("WHISKER_NTFY_URL")` (stripped, or `None`). `conflicts.py` already validates http/https.
- **After**: test `test_conflict_alert_uses_ntfy_env` asserts the URL reaches `handle_conflict`. Passes.

### S2 / B04 (HIGH): Non-atomic writes
- **Before**: three `target_path.write_text` calls in `_apply_mutations`.
- **Fix**: `_atomic_write` writes a hidden sibling temp file and calls `os.replace`. All note writes use it. The incoming-conflict copy write is unchanged, since it is a separate temp file and not a note.
- **After**: `tests/test_sync_routes.py` and `tests/test_sync.py` pass. Atomicity under a real crash was not tested.

### S3 (MEDIUM): Mutations without timestamp
- **Before**: a missing or zero timestamp produced `incoming_ts = 0`, which led to a spurious conflict card or an unconditional overwrite path.
- **Fix**: the handler rejects an incoming mutation with no timestamp (`reason: "missing timestamp"`) before the comparison. Force-wins writes are unchanged.
- **After**: test `test_mutation_without_timestamp_is_rejected` passes. The file keeps its server content.

### L1 / B05 (HIGH): Unvalidated URL passed to browser launcher
- **Before**: `build_launch_command("file:///etc/passwd")` returned the command with the URL unchanged.
- **Fix**: `src/life/jobs.py` `build_launch_command` requires an absolute http or https URL with a netloc, using `urlsplit`. A value such as `--new-window` is rejected because it has no scheme.
- **After**: `launcher rejected: job_url must be an absolute http:// or https:// URL`. Test `test_launcher_rejects_non_http_urls` passes.

### L2 / B07 (HIGH): Unescaped resume template values
- **Before**: `render_latex` substituted raw strings.
- **Fix**: each substituted value goes through `escape_latex` (from `src/clinical/latex_packet.py`).
- **After**: `latex: 50\% \& \$x\$`. Test `test_resume_render_escapes_latex_specials` passes.

### W2 / B10 (MEDIUM): Silent truncation of lexical query terms
- **Before**: `terms[:24]` dropped terms with no notice.
- **Fix**: `logger.warning` fires when more than 24 terms arrive. The module logger was missing and is now defined.
- **After**: the existing 77 WhiskerLedger tests pass. No test asserts the warning fires, so this stays a code-inspection result.

### W1 / B06 (HIGH): Raw DDL at startup. Open
- **Reproduced**: `LexicalStore.a_initialise` runs `CREATE TABLE IF NOT EXISTS` for `file_state`, `chunks`, `chunks_fts`, `audit_log`, an index, and two triggers.
- **Why open**: the matching tables already exist in Alembic migration `f2a71d89b03e`. The Whisker lexical store, though, opens its own SQLite file (`data_dir/memory-index.sqlite3`), and the root `alembic/env.py` only targets `DATABASE_URL`. Removing the startup DDL would make `LexicalStore` fail on a fresh index file, and 77 WhiskerLedger tests create one with no migration step. A fix needs a decision on either a separate Alembic environment for WhiskerLedger, or a point where `LexicalStore` runs `alembic upgrade` on its own file. Neither belongs in a minimal root-cause fix. This needs the operator's choice.

### C1 / B12 (MEDIUM): f-string `query_description`. Open
- **Reproduced**: `src/clinical/database.py` lines 567, 677, 724 build citation text with date strings. The SQL is never executed. Date values come from `strftime` or fixed `N/A`, not from user input.
- **Why open**: no injectable path was found, so the risk is documentation hygiene, not an exploit. Left as-is to keep the diff small. Owned file, low priority.

### C2 / B08 (MEDIUM): Clinical user_id isolation. Not reproduced
- `list_card_edits` in `src/clinical/routes.py` calls `get_review_card(card_id, user_id=...)` first, and `list_review_card_edits` filters on `ReviewCardEditLogRow.user_id`. Alembic migration `a9d3c18e47f2` adds `user_id` to the clinical tables. `alembic check` on a freshly upgraded SQLite database exits 0.
- The "drift in `src/db/tables.py`" part is GT-01 territory (`src/db/`). It was not edited.

### B09 (MEDIUM): Backslash traversal. Refuted
- On Linux, `\` is an ordinary filename character. `_safe_resolve(root, "..\\..\\etc\\passwd")` resolves to `/tmp/gt04root/..\..\etc\passwd`, inside the root. `../../etc/passwd` is rejected with `Path traversal detected`.

### B13 (LOW): `merge_ai` stub. Open
- `src/sync/routes.py` returns `merge_ai is not implemented`. Not changed. Implementing AI merge is a feature, and the Red Team asked for a fallback, which is a product decision.

## Verified and held
Red Team B14 to B22 were not re-tested in depth. Owned tests covering them still pass in the gate runs below.

## Gates

| Gate | Command | Exit | Output |
|---|---|---|---|
| Domain tests | `uv run pytest -q -p no:cacheprovider` on finance, sync, life, clinical, privacy test files | 0 | 198 passed, 1 warning |
| Full suite | `uv run pytest -q -p no:cacheprovider` | 0 | 586 passed, 1 skipped, 5 warnings |
| WhiskerLedger | `cd src/whiskerledger && uv run pytest -q -p no:cacheprovider` | 0 | 77 passed, 3 warnings |
| Lint | `uv run ruff check .` | 0 | All checks passed |
| Owned-path lint | `uv run ruff check src/clinical src/finance src/life src/sync src/whiskerledger tests/test_finance_gaps.py tests/test_life_gaps.py tests/test_sync_routes.py` | 0 | All checks passed. Two F401 in `src/whiskerledger/tests/test_retrieval.py` were removed with `ruff --fix`. The root config excludes `src/whiskerledger`, so the root gate did not catch them. WhiskerLedger suite re-run: 77 passed. |
| Alembic | `DATABASE_URL=sqlite+aiosqlite:///<scratch> uv run alembic upgrade head` then `alembic check` | 0 | No new upgrade operations detected |
| Docs | `just docs` | 0 | Anti-Slop Scan CLEAN. Regenerated `site/` files restored with `git checkout`. |
| Secrets | `gitleaks dir . --no-banner` | 0 | No leaks found |

Pre-existing ruff errors in `tests/test_music.py` (F821) were left alone. That file belongs to the music worker.

## Commit
Owned files and this report are committed by explicit path. The commit hash is recorded in the final reply.
