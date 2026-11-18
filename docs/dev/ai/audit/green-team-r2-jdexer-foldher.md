# Green Team R2: JDexer and FoldHer Remediation Report

**Worker:** GT-05 (Domain 5: JDexer and FoldHer)
**Input:** `red-team-r2-jdexer-foldher.md`
**Repos:** JDexer `41.29` (main, base `a63ebbb`), FoldHer `41.39` (main, base `f1b5983`)

Every finding was reproduced before any edit. Reproduction output below is from the base commits.

---

## Summary

| ID | Severity | Reproduced | Result |
|---|---|---|---|
| R2-F-01 | HIGH | Yes, files written outside target | Closed |
| R2-F-02 | MEDIUM | Yes, unauthenticated 200 on import and validate | Closed |
| R2-F-03 | LOW | Yes, `21.01.02` exported as key `11` | Closed |
| R2-J-02 | MEDIUM | Yes, CLI says in sync while canonical checker says mismatch | Closed (CLI routed to canonical checker) |
| R2-J-01 | LOW | Yes, exit 1 with `DOC_FILE_NOT_FOUND` on default run | Partly closed, see open items |

Red Team's verification matrix claims that `J-1`, `J-2`, `J-3`, `J-4`, `J-8`, `F-2`, `F-3`, `F-4`, `F-6`, `F-7`, and `F-8` are resolved. I did not re-verify those claims in depth. Only the items listed above were reproduced.

---

## R2-F-01: FoldHer path traversal (HIGH)

### Before reproduction

Base commit `f1b5983`, `backend/engine.py`:

```text
$ PYTHONPATH=backend uv run python -c '... import_jdaml(areas "../../escape": name Evil) ... scaffold(t, "/tmp/gt05-fh/target/sub")'
node name: '../../escape Evil'
scaffold ok [PosixPath('/tmp/gt05-fh/target/sub/../../escape Evil'), ...]
exit=0
$ find /tmp/gt05-fh
/tmp/gt05-fh/escape Evil
/tmp/gt05-fh/escape Evil/.gitkeep
/tmp/gt05-fh/target/sub
```

The scaffold wrote outside `target/sub`, into `/tmp/gt05-fh/`.

### Fix

Root cause is `_materialize_nodes` joining an unchecked node name onto `parent_dir`. Added `DeclarativeHierarchyEngine._safe_child(parent_dir, name)`, which is the single sink used by every node type. It rejects empty names, `.` and `..`, names containing `/` or `\`, and absolute names. It then checks `resolve().is_relative_to(parent_dir.resolve())`.

Files: `backend/engine.py`.

### Test

`backend/tests/test_engine.py`:
- `test_r2_f01_traversal_area_key_cannot_write_outside_target`: imports `"../../escape"`, scaffolds into `root/target`, expects `ValueError`, and asserts that `root/` contains only `target` and no path starts with `escape`.
- `test_r2_f01_rejects_separator_and_dot_names`: covers `a/b`, `..`, `.`, `/abs`, `a\b`, and empty.

### After verification

```text
backend pytest: 33 passed, 8 warnings (exit 0)
```

---

## R2-F-02: Unauthenticated FoldHer routes (MEDIUM)

### Before reproduction

Base commit, using FastAPI `TestClient` with no `Authorization` header:

```text
import 200 {"schema_version":"1.0.0","metadata":{"name":"Imported JHdS Structure",...
validate 200 {"status":"valid","slug":"x","nodes":0}
```

### Fix

Added `_user: dict[str, Any] = Depends(get_current_user)` to `/api/foldher/validate`, `/api/foldher/import-jdaml`, and `/api/foldher/export-jdaml`. The frontend does not call these routes (grep of `frontend/src` for `api/foldher` returned nothing), so the change breaks no client.

Files: `backend/main.py`, `backend/tests/test_api.py` (existing three tests now send `auth_headers`).

### Test

`test_foldher_endpoints_require_auth` asserts 401 on all three routes without a token.

### After verification

Covered by the backend pytest run above (33 passed).

---

## R2-F-03: Hyper-decimal item key on export (LOW)

### Before reproduction

Base commit, export of an item folder `21.01.02 Subitem`:

```text
{'areas': {'2': {'name': 'Sysadmin', 'categories': {'1': {'name': 'Devices', 'items': {'11': {'name': '21.01.02 Subitem'}}}}}}}
roundtrip names: ['21.11 21.01.02 Subitem']
```

The regex `\.([\w\d]+)` stopped at the first dot, and the fallback index replaced the real key.

### Fix

Changed the item regex in `export_jdaml` from `\.([\w\d]+)\s+` to `\.(\S+)\s+`, so the whole key after the category prefix is kept.

Files: `backend/engine.py`.

### Test

`test_r2_f03_hyper_decimal_item_key_preserved_on_export` asserts `items == {"01.02": {"name": "Subitem"}}`.

### After verification

Covered by the backend pytest run above (33 passed).

---

## R2-J-02: CLI doc-sync checks occurrences, not the P01 template (MEDIUM)

### Before reproduction

Copied the real 16.81 attachment from Personal Context to `/tmp/gt05-doc/16.81.md`, then renamed `List of Backups` to `Backup Catalog` in all three places (both occurrences and the sub-ID table). Both occurrences now agree with each other.

```text
--- lint path (CLI, jdexer.lint.doc_sync):
Occurrences In Sync: True
--- canonical checker (jdexer.doc_sync.checker):
is_synced False
MATRIX_CELL_MISMATCH Device matrix row 4 col 9 value is 'Backup Catalog', expected 'List of Backups'
MATRIX_CELL_MISMATCH Service matrix row 4 col 9 value is 'Backup Catalog', expected 'List of Backups'
```

The CLI reported in sync while the canonical checker found the drift.

### Fix

Root cause: `jdexer/cli.py` imported the shallow `jdexer.lint.doc_sync.check_doc_sync`. Switched the import to `jdexer.doc_sync.checker.check_doc_sync`. `cmd_check_doc_sync` now prints `res.is_synced`, `res.parsed_doc.source_path`, and all diagnostics, and returns 1 when `res.errors` is non-empty.

The legacy `jdexer/lint/doc_sync.py` module still exists and is still exported. Nothing in the CLI calls it now. See open items.

Files: `jdexer/cli.py` (import, handler body, and an import reorder that ruff requested).

### Test

`tests/test_doc_sync.py::test_r2_j02_cli_flags_identical_drift_from_canonical_template` renames `List of Backups` in the real 16.81 copy, runs `main(["check-doc-sync", "--doc", ..., "--config", "systems/P01.migrated.yaml"])`, and asserts exit 1 with `Occurrences In Sync: False` and `MATRIX_CELL_MISMATCH`. Skipped unless `DOC_16_81_PATH` is set.

### After verification

```text
$ DOC_16_81_PATH=<real 16.81> uv run pytest tests -q
175 passed, 2 skipped (exit 0)

$ uv run jdexer check-doc-sync --doc <real 16.81> --config systems/P01
  [WARNING] [SCHEMA_TEMPLATE_MISSING] Named template 'backup_list_items' not defined ...
exit=0
```

The real 16.81 passes against the canonical template. The new test confirms that identical drift now fails. The one remaining warning is pre-existing and describes a schema gap, not a sync failure.

---

## R2-J-01: Default 16.81 path not discovered (LOW)

### Before reproduction

```text
$ uv run jdexer check-doc-sync
Occurrences In Sync: False
  [ERROR  ] [DOC_16_81_NOT_FOUND] Could not find '16.81 File Naming Conventions.md' on disk
exit=1
```

The Red Team report states the failing message is `DOC_16_81_NOT_FOUND`. That is correct for the base commit. The Red Team report also states that the default resolves relative to the current directory. That is also correct, because `DEFAULT_1681_PATH` is `"16.81 File Naming Conventions.md"` when `DOC_16_81_PATH` and `JDEXER_16_81_PATH` are unset.

### Fix

Did not add a discovery fallback to the Lyra index path. JDexer already removed hardcoded home paths in commit `3415222`, and adding one back would reintroduce the portability defect. Changed the error message in `jdexer/doc_sync/parser.py` so it tells the user how to fix it:

```text
Conventions document not found at <path>. Pass --doc <path> or set DOC_16_81_PATH.
```

Files: `jdexer/doc_sync/parser.py`.

### After verification

```text
$ uv run jdexer check-doc-sync
  [ERROR  ] [DOC_FILE_NOT_FOUND] Conventions document not found at 16.81 File Naming Conventions.md. Pass --doc <path> or set DOC_16_81_PATH.
exit=1
```

Default run still fails because no path is configured in this shell. The message now says what to do.

---

## Items the report listed that I did not change

- **Red Team matrix claim "J-6 skips tests" (OPEN / BY DESIGN):** unchanged. Tests remain skipped without `DOC_16_81_PATH`, as designed.
- **R2-F-03 fallback for non-matching item names:** the fallback `str(10 + i_idx + 1)` is still present for item folders that match neither regex. Not reachable from the reproduced case.
- **Red Team's "J-3 duplicate frontmatter" and other RESOLVED items:** not re-run.

---

## Gates

Repo state: both on `main`. No branches or worktrees created. No push.

### JDexer (41.29)

| Gate | Before | After |
|---|---|---|
| `uv run pytest tests -q` | 171 passed, 5 skipped (exit 0) | 171 passed, 6 skipped (exit 0). With `DOC_16_81_PATH` set: 175 passed, 2 skipped (exit 0) |
| `uv run ruff check .` | All checks passed (exit 0) | All checks passed (exit 0) |
| `uv run jdexer check-doc-sync` | exit 1 (`DOC_16_81_NOT_FOUND`) | exit 1 (`DOC_FILE_NOT_FOUND`, improved message) |
| `gitleaks dir . --no-banner` | no leaks found (exit 0) | no leaks found (exit 0) |

### FoldHer (41.39)

| Gate | Before | After |
|---|---|---|
| `PYTHONPATH=backend uv run pytest backend/tests -q` | 29 passed (exit 0) | 33 passed (exit 0) |
| `uv run ruff check .` | All checks passed (exit 0) | All checks passed (exit 0) |
| `gitleaks dir . --no-banner` | no leaks found (exit 0) | no leaks found (exit 0) |

---

## Open items

1. **Legacy `jdexer/lint/doc_sync.py` still present.** The shallow occurrence check is no longer on the CLI path, but the module and its `check_doc_sync` export remain. Removing it changes the public API of `jdexer.lint`, so I left it for a separate decision.
2. **No default discovery for 16.81 (R2-J-01).** Discovery would need a configured path. A hardcoded one would undo the path-portability fix. Recommend setting `DOC_16_81_PATH` in the environment, or adding a `doc_16_81` entry to the P01 config.
3. **Frontend F-03 mirror: closed.** `frontend/src/lib/foldher/jdaml.ts:195` carried the same item regex. Changed it to `\.(\S+)\s+`, matching the backend. Verified with `npm run check` (svelte-check: 160 files, 0 errors, 0 warnings, exit 0). No frontend unit test covers this path, so the check is type-only, not behavioral.
