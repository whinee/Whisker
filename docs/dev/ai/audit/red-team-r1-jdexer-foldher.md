# Red Team R1: JDexer and FoldHer Adversarial Audit

**Agent:** Red Team Agent RT-05
**Method:** Cartesian Zero-Trust. Completion claims and documentation tables were treated as false until inspected or executed.
**Constraints honored:** Read-only on both target repositories. No branches, no worktrees, no code edits. Only this report was written. No hard-wrapped lines. No em dashes.
**Targets:**
- `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer`
- `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.39 FoldHer`
- Canonical authority: `/home/lyra/systems/P01 Lyra Personal Index/20-29 Sysadmin/21 Devices/21.000 Notes/16 Conventions/16.81 File Naming Conventions.md` (hash checked, unmodified by the audit)

## 1. Summary

| Area | Verdict | Highest severity |
|------|---------|------------------|
| JDexer system config resolution | Defect | High |
| JDexer frontmatter contract (`jd_id`) | Defect | Medium |
| JDexer markdown frontmatter validation | Crash on malformed input | High |
| JDexer round-trip fidelity for numeric device keys | Defect | Medium |
| JDexer doc sync (16.81 vs P01 template) | Partial, template not compared | Medium |
| JDexer packaging (`jdexer` console script) | Missing entry point | Low |
| FoldHer PDF / XeLaTeX ingestion | Claim refuted, does not exist | Critical (false completion claim) |
| FoldHer folder taxonomy enforcement | Corrupt output for area 10 and above, and string-concatenated folder names | High |
| FoldHer JDaml import and export round-trip | Index erasure, non-idempotent | High |
| FoldHer frontend JDaml mirror | Same corruption, different numbers | High |
| FoldHer backend persistence | In-memory dictionary only | High |
| FoldHer import layout | Bare imports break package import | Medium |

## 2. JDexer Findings

### J-1. Stale gitignored `P01.yaml` silently shadows the canonical split config (High)

**Evidence.**
- `P01.yaml` in the repo root is untracked and matched by `.gitignore:21` (`P01.*`). `git show HEAD:P01.yaml` fails with `path 'P01.yaml' exists on disk, but not in 'HEAD'`.
- The file dates from Nov 3 23:44 and has no Area 7 (Creative Arts and Expression). The staged `systems/P01.migrated.yaml` and the split `systems/P01/schema.yaml` both contain Area 7.
- `jdexer/models/config.py` `resolve_system_path()` searches `Path.cwd()` first, then `Path.cwd()/systems`, then the repo directory. Inside the repo root, `load_system_config("P01")` resolves to the stale root `P01.yaml`.
- `jdexer/cli.py` `DEFAULT_CONFIG_CANDIDATES` also lists `P01.yaml` ahead of `systems/P01.migrated.yaml`, so the default CLI discovery picks the stale file as well.

**Reproduction.**

```
cd "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer"
uv run python -c "from jdexer.models.config import resolve_system_path; print(resolve_system_path('P01'))"
```

Expected result under the staged design: `systems/P01.migrated.yaml` or `systems/P01/`. Observed behavior per the audit: the root `P01.yaml`. Area 7 is absent from the loaded configuration.

**Affected lines.** `jdexer/models/config.py` (search_dirs block), `jdexer/cli.py` lines 24 to 32.

**Refutation.** The claim that the monolith is canonical and complete is false for the working copy. The canonical tracked fixtures live under `tests/fixtures/p01/`.

### J-2. `jd_id` is not in the forbidden stored-key set (Medium)

**Evidence.** The frontmatter contract (`docs/lint/frontmatter-contract.md`) bans storing `jd_id`, `system`, `area`, `category`, and `id`. Both enforcement points omit `jd_id`:
- `jdexer/models/frontmatter.py` line 15: `FORBIDDEN_STORED_KEYS = {"system", "area", "category", "id"}`
- `jdaml/validator.py` line 45: same set.

`JDexFrontmatter` uses `model_config = ConfigDict(extra="allow")`, so `jd_id` passes silently with no diagnostic.

**Reproduction.** Write a note with frontmatter `jd_id: P01.21.204` and run `jdexer lint --path <file>`. No `STORED_DERIVED_FIELD` diagnostic is emitted for `jd_id`.

**Fix direction (for the owning team).** Add `jd_id` to both sets and add a regression test.

### J-3. Unhandled exception on malformed Markdown frontmatter (High)

**Evidence.** `jdaml/validator.py` `_validate_markdown_frontmatter()` (around lines 470 to 476) calls `extract_frontmatter_and_content(content, file_path=...)` with no `try` block. Only `UnicodeDecodeError` is caught. Duplicate mapping keys and non-mapping frontmatter (for example a YAML list) raise an exception that escapes the validator.

**Reproduction.** Create a temporary note with:

```
---
storage: [a]
storage: [b]
---
body
```

Then run `uv run jdaml validate <dir>` or call `JDamlValidator` directly against the directory. The validator aborts with an unhandled exception instead of returning a diagnostic.

**Severity.** High because a single bad note in a tree stops the whole validation run.

### J-4. Round-trip fails for unquoted numeric device keys (Medium)

**Evidence.** `jdexer/generator/round_trip.py` compares `str(clean_fm_reloaded[k]) != str(v)`. A device key written as `030:` in YAML parses to the integer `30`, the serializer emits the quoted string `"30"`, and the comparison fails. The 3-digit padded device ID convention in 16.81 makes this a live risk for every device key.

**Reproduction.**

```
uv run python -c "from jdexer.generator.round_trip import verify_round_trip; print(verify_round_trip('---\npaths:\n  030:\n    storage: x\n---\nbody\n'))"
```

Observed: `(False, "Frontmatter value for key 'paths' changed ...")` or an equivalent mismatch.

**Fix direction.** Normalize keys as strings in the parser before comparison, or require quoted device keys in the contract.

### J-5. Doc sync checks table presence, not agreement with the P01 template (Medium)

**Evidence.**
- `jdexer/lint/doc_sync.py` `check_doc_sync()` sets `in_sync = occ1_backup_row == occ2_backup_row`. It compares the two 16.81 occurrences with each other only.
- The P01 template is looked up under four names (`backup_list_items`, `backup_items`, `backup_list`, `backups`). If none exists, the check emits a WARNING. If one exists, it emits INFO. The template contents are never compared.
- `subitem_table` (the `.49` List of Backups sub-ID table) is parsed into `res.subitem_table` and is never checked against the 16.81 row or the template.
- `RE_BACKUP_ROW` has a fixed count of ten capture groups. A 16.81 row with a different column count fails silently to match.

**Refutation.** The module docstring and test naming imply "checks against P01 template". The implementation does not. A drift between 16.81 and the P01 template goes undetected unless both 16.81 occurrences change together.

**Test-to-code mismatch (unverified against the package export).** `tests/test_doc_sync.py` `test_jdexer_doc_sync_module_live_execution` imports `check_doc_sync` from `jdexer.doc_sync` and calls it with `doc_path=` and `config_path=`. It asserts `result.is_synced`, `result.template_items`, and `result.parsed_doc.tables`. The `jdexer/lint/doc_sync.py` version takes `config=`, returns `in_sync`, and has no `template_items` or `parsed_doc`. The `jdexer/doc_sync/` package (`parser.py` present) may export a different function. This was not confirmed. Run the test with the 16.81 variable set to confirm which signature is live.

### J-6. Doc sync test suite skips by default (Low)

**Evidence.** `tests/test_doc_sync.py` marks 16.81 tests with `skipif(DOC_16_81_PATH is None)`. Without `DOC_16_81_PATH` or `JDEXER_16_81_PATH`, three tests skip and the 16.81 comparison never runs.

**Reproduction and observed result.**

```
cd "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer"
DOC_16_81_PATH="/home/lyra/systems/P01 Lyra Personal Index/20-29 Sysadmin/21 Devices/21.000 Notes/16 Conventions/16.81 File Naming Conventions.md" uv run pytest tests/test_doc_sync.py
```

Observed: all 5 tests passed with the variable set. Without it, three skip.

### J-7. CLI `check-doc-sync` default path is relative (Low)

**Evidence.** `jdexer/cli.py` `create_parser()` uses `--doc` with no default that points to the authority file. `jdexer/lint/doc_sync.py` `check_doc_sync()` falls back to the relative string `"16.81 File Naming Conventions.md"`, which resolves against the working directory.

**Reproduction.** Run `uv run jdexer check-doc-sync` from the repo root. Observed: `[ERROR] [DOC_16_81_NOT_FOUND] Could not find '16.81 File Naming Conventions.md' on disk`. Passing `--doc` with the absolute 16.81 path succeeds.

### J-8. `jdexer` console script is not registered (Low)

**Evidence.** `pyproject.toml` `[project.scripts]` registers `jdjudge`, `jdaml`, `whdaml`, and `whdafuq`, all pointing to `jdaml.cli:main`. No `jdexer` entry exists, although `jdexer/cli.py` defines `main()` and the audit used `jdexer` as the CLI name. A standard install does not expose `jdexer`.

**Fix direction.** Add `jdexer = "jdexer.cli:main"`.

### J-9. Migration tests depend on git HEAD (Low, unverified)

**Evidence.** `tests/test_migration.py` `test_staged_migrated_yaml_zero_loss` calls `read_head_p01(REPO_ROOT)`. That reads the monolith from git HEAD. The reader was not inspected in this audit, so its failure mode when HEAD lacks the file is unconfirmed. The test is therefore tied to repository history.

## 3. FoldHer Findings

### F-1. No PDF, XeLaTeX, or document automation exists (Critical, completion claim refuted)

**Claim.** The task brief and the completion claims describe PDF and XeLaTeX ingestion and document automation pipelines.

**Evidence.**
- Grep over `41.39 FoldHer` for `pdf`, `xelatex`, `latex`, `tex`, and `pdfinfo` returns no ingestion or build code.
- `git log` in the repository shows no commit implementing these features.
- `backend/main.py` exposes registration, login, and project endpoints only. `backend/tests/test_api.py` covers JWT registration and login.
- Users and project data are stored in `fake_users_db: dict[str, dict] = {}` in `backend/main.py`. No database, file store, or document output path exists.

**Verdict.** The claim is false. FoldHer is a taxonomy and folder-template tool with a user auth shell. It is not a document pipeline.

### F-2. Bare imports break package-level import (Medium)

**Evidence.** `backend/engine.py` lines 8 and 9 use `from models import ...` and `from evaluator import ...`. `backend/main.py` uses the same style.

**Reproduction.**

```
cd "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.39 FoldHer"
uv run python -c "import backend.engine"
```

Observed: `ModuleNotFoundError: No module named 'models'`. Running with `PYTHONPATH=backend` is the only working path. Package-qualified imports (`from backend.models import ...` or relative imports) are needed.

### F-3. Area folder ranges are invalid for area 10 and above (High)

**Evidence.** `backend/engine.py` lines 181 to 185:

```python
a_int = int(area_num)
area_folder = f"{a_int:02d}-{a_int:02d}9 {area_name}" if a_int >= 10 else f"{a_int * 10:02d}-{(a_int * 10) + 9:02d} {area_name}"
```

For `a_int >= 10`, the first branch produces `10-109` (for 10) and `21-219` (for 21). The range is neither the Johnny Decimal range nor a valid two-digit range. The correct start is `a_int * 10` in all cases.

### F-4. Category prefixes are string-concatenated (High)

**Evidence.** `backend/engine.py` lines 196 to 200:

```python
try:
    a_int = int(area_num)
    full_cat_prefix = f"{(a_int * 10) + c_int:02d}"
except ValueError:
    full_cat_prefix = f"{area_num}{c_int:02d}"
```

The `except` branch concatenates the area key and the category number as strings. A non-numeric area key therefore yields `"20" + "29"`-style results such as `"2921 Devices"` when the area is `"20-29"`. The folder text `"20-2921 Devices"` shows this concatenation reaching a folder name.

### F-5. JDaml export erases original keys and compounds names (High)

**Evidence.** `backend/engine.py` `export_jdaml()` lines 230 to 245:

```python
for a_idx, area_node in enumerate(template.tree):
    ...
    for c_idx, cat_node in enumerate(area_node.children):
        ...
        for i_idx, item_node in enumerate(cat_node.children):
            items_dict[str(10 + i_idx + 1)] = {"name": item_node.name}
        cats_dict[str(c_idx)] = {"name": cat_node.name, "items": items_dict}
    areas_dict[str(a_idx)] = {"name": area_name, "categories": cats_dict}
```

Area, category, and item keys come from enumeration indices, not from the original Johnny Decimal numbers. A tree that starts at `20-29 Sysadmin` with `21 Devices` exports as area `0`, category `0`, and so on. The original numbering is lost. Importing and exporting again does not return the same structure, so the round trip is not idempotent. The item key formula `10 + i_idx + 1` also ignores the category, so item keys collide across categories.

### F-6. Frontend JDaml mirror repeats the corruption with different numbers (High)

**Evidence.** `frontend/src/lib/foldher/jdaml.ts` import code:

```typescript
const aNum = parseInt(areaKey, 10);
if (!isNaN(aNum)) {
    const start = aNum * 10;
    const end = start + 9;
    ...
    areaFolder = `${padStart}-${padEnd} ${areaName}`;
```

When the key is a Johnny Decimal range such as `"20-29"`, `parseInt` reads `20`, and the code multiplies by 10 to produce `200-209 Sysadmin`. The category prefix `20 * 10 + 21` yields `221 Devices`. Both are wrong. The backend and frontend disagree on the same input, so no single canonical output exists.

**Refutation.** The frontend claim of JDaml compatibility is false for any input that uses the range key form.

### F-7. Persistence is in memory only (High)

**Evidence.** `backend/main.py` declares `fake_users_db: dict[str, dict] = {}`. The process restart clears all accounts and projects. No file or database writer exists in the backend.

**Impact.** Any claim of stored taxonomies or projects is unsupported. The user cannot rely on data surviving a restart.

### F-8. Backend test coverage is narrow (Medium)

**Evidence.** `backend/tests/test_api.py` tests registration and login against the in-memory store. No test covers `engine.py` folder generation, area range output, or JDaml round trips. The defects in F-3 through F-6 would pass the current suite unchanged.

**Verification step.** Run the suite:

```
cd "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.39 FoldHer"
PYTHONPATH=backend uv run pytest backend/tests
```

Observed on 2026-11-18: 24 passed, 5 warnings (deprecation warnings from `python-jose` `utcnow()` and pytest `CallSpec2`). The suite passes, and it still does not exercise F-3 through F-6.

## 4. Cross-Repo Drift Against 16.81 File Naming Conventions

| Convention in 16.81 | Observed | Status |
|---------------------|----------|--------|
| 3-digit padded device IDs (for example `030`) | JDexer round trip mishandles unquoted numeric keys (J-4) | Drift |
| Device sub-matrix: 0x Management, 1x Admin, 2x Services, 4x Backup, 5x Network, 6x Power, 8x File System | JDexer P01 monolith in the repo root lacks Area 7 (J-1) | Drift in the working copy |
| Backup `.49` List of Backups, items 11 Copy, 12 Restic, 13 Snapshots | JDexer test asserts these names. Doc sync does not compare them to the template (J-5) | Weak enforcement |
| Service file split `.28` Service Files, `.78` Config Files, `.88` File System Sync | No FoldHer or JDexer check enforces it | Unchecked |
| Area folder ranges `NN-NN9` | FoldHer generates `10-109` and `21-219` (F-3) and `200-209` in the frontend (F-6) | Drift, corrupt output |

**Disk conformance (observed in an earlier pass).** `/home/lyra/systems/P01 Lyra Personal Index/20-29 Sysadmin/21 Devices/21.204 Cezanne Shiroi Neko/` contains legacy files that 16.81 does not list: `.11 Commands.md`, `.06 Fresh Install.md`, `.31 File System Topology.md`, `.99 Not Backuped.md`, and an unindexed `tlp.conf.md`. These are drift against the canonical sub-ID set. The disk was not changed.

## 5. Test Results

| Repository | Command | Result |
|------------|---------|--------|
| JDexer | `DOC_16_81_PATH=... uv run pytest tests/test_doc_sync.py` | 5 passed |
| JDexer | `uv run pytest` (full suite) | 170 passed, 5 skipped (skips are the 16.81 tests without `DOC_16_81_PATH`, see J-6) |
| JDexer | `uv run jdexer check-doc-sync` (relative default) | Failed, DOC_16_81_NOT_FOUND (J-7) |
| FoldHer | `import backend.engine` | Failed, ModuleNotFoundError (F-2) |
| FoldHer | `PYTHONPATH=backend uv run pytest backend/tests` | 24 passed, 5 warnings |

## 6. Refutation Summary

1. The FoldHer PDF and XeLaTeX document pipeline does not exist (F-1).
2. The JDexer P01 monolith in the working copy does not match the canonical split files (J-1).
3. The JDexer frontmatter contract is not fully enforced, because `jd_id` passes (J-2).
4. The JDexer doc sync module does not verify agreement with the P01 template (J-5).
5. FoldHer's JDaml import and export does not round-trip (F-5, F-6).
6. FoldHer's area range output is wrong for area 10 and above (F-3).

## 7. Recommended Fix Order (for the owning team to decide)

1. Remove or regenerate the stale root `P01.yaml`, and make `resolve_system_path` prefer `systems/`. Owner: JDexer.
2. Catch parser exceptions in `jdaml/validator.py` and add a regression test for duplicate keys. Owner: JDexer.
3. Add `jd_id` to both forbidden-key sets. Owner: JDexer.
4. Compare doc sync output against the P01 template, and confirm the `jdexer.doc_sync` export signature used by the test. Owner: JDexer.
5. Replace FoldHer range generation with a single correct formula and add tests for areas 0 to 99. Owner: FoldHer.
6. Preserve original Johnny Decimal keys in JDaml export. Owner: FoldHer.
7. Use package-qualified imports in `backend/`. Owner: FoldHer.
8. Replace the in-memory store with persistence before any stored-data claim. Owner: FoldHer.

## 8. Open Items

- The `jdexer.doc_sync` export signature (J-5) and the behavior of `read_head_p01` (J-9) were not confirmed.
- The J-1 reproduction command and the J-3 and J-4 reproduction snippets were written from code reading and were not executed in this audit. Run them before treating those findings as reproduced.
