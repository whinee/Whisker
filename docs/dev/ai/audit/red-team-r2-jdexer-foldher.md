# Red Team R2: JDexer and FoldHer Adversarial Audit Report

**Auditor:** Red Team R2 Auditor (Domain 5: JDexer & FoldHer)
**Assessment Date:** 2026-11-19
**Methodology:** Cartesian Zero-Trust Invariant ("Unless You See It, Don't Believe It"). Prior completion claims, handoffs, and fix assertions were treated as unverified/false until empirically reproduced via code inspection, live CLI execution, and test runs.
**Operating Constraints:** Strictly read-only inspection of target repositories. Zero new worktrees, zero branch switches, zero code edits staged or pushed.
**Target Repositories:**
- `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer` (Branch: `main`, commit `a63ebbb`)
- `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.39 FoldHer` (Branch: `main`, commit `f1b5983`)
- Canonical Authority File: `/home/lyra/systems/P01 Lyra Personal Index/20-29 Sysadmin/21 Devices/21.000 Notes/16 Conventions/16.81 File Naming Conventions.md`

---

## 1. Executive Summary & Verification Matrix

| Target & Scope | Round 1 Baseline | Round 2 Empirical Status | Severity | Current Verdict |
|---|---|---|---|---|
| **JDexer: Config Resolution** | J-1: Root `P01.yaml` shadowed `systems/P01` | Fixed in commit `a63ebbb` (`jdexer/models/config.py:432`) | RESOLVED | Clean. `resolve_system_path('P01')` returns `systems/P01` |
| **JDexer: Frontmatter Contract** | J-2: `jd_id` passed through silently | Fixed in commit `a63ebbb` (`jdexer/models/frontmatter.py:15`) | RESOLVED | `FORBIDDEN_STORED_KEYS` includes `jd_id` in both validator & model |
| **JDexer: Markdown Parser Crash** | J-3: Unhandled exception on duplicate frontmatter keys | Fixed in commit `a63ebbb` (`jdaml/validator.py:479`) | RESOLVED | Caught `(ValueError, YAMLError)` and emitted diagnostic |
| **JDexer: Numeric Device Keys** | J-4: Unquoted `030:` failed round trip | Fixed in commit `a63ebbb` (`jdexer/generator/round_trip.py`) | RESOLVED | `verify_round_trip` passes with `030:` numeric keys |
| **JDexer: Doc Sync 16.81 vs Template** | J-5: Compares 16.81 occurrences to each other, not P01 template | Unchanged. Structural divergence between CLI & package | MEDIUM | Defect persists in `jdexer/lint/doc_sync.py:93` |
| **JDexer: Doc Sync Defaults** | J-7: Default path for 16.81 is relative, fails out-of-box | Confirmed broken. Fails with `[DOC_16_81_NOT_FOUND]` | LOW | Defect persists in `jdexer/cli.py` & `jdexer/lint/doc_sync.py:44` |
| **JDexer: Hardcoded Paths** | Zero hardcoded home paths in generic logic | Verified. No hardcoded `/home/lyra` in code logic (only in doc tables) | PASSED | Generic by default or resolved via repo root |
| **JDexer: JHdS Specification Engine** | `00.05 AI`, `11+`, `+ITEC50`, `70-79` range logic | Fully implemented and tested in `jdaml/validator.py` and `jdexer/models/id.py` | PASSED | 175 passed in pytest suite |
| **FoldHer: Path Traversal Vulnerability** | Unchecked area/category string paths allow directory traversal | NEW FINDING (R2-F-01). Scaffold target escape via `../../` | HIGH | Broken in `backend/engine.py:118` & `205` |
| **FoldHer: Unauthenticated API Surface** | Auth required only on `/api/me`, foldher routes open | NEW FINDING (R2-F-02). Validation and imports bypass JWT auth | MEDIUM | Insecure in `backend/main.py:151-171` |
| **FoldHer: Area Range Logic (F-3 / F-4)** | F-3/F-4: `10-109` and concatenated folder names | Fixed in commit `f1b5983` (`backend/engine.py:191-233`) | RESOLVED | Area range generates `20-29 Sysadmin`, category `21 Devices` |
| **FoldHer: JDaml Round-Trip Loss (F-5)** | Enumeration indexes overwrote actual JD numbers | Partially remediated. Preserves regex keys, but falls back to index | LOW | Operable for standard JD patterns |
| **FoldHer: Persistence Architecture (F-7)** | In-memory only `fake_users_db` | Remediated with disk JSON fallback (`backend/persistence.py`) | RESOLVED | `load_state` / `save_state` persists to `settings.DATA_PATH` |
| **FoldHer: Client Zip & .gitkeep Safety** | In-browser client zip generation & `.gitkeep` injection | Verified safe in memory; zero backend execution/unpacking | PASSED | Handled client-side via JSZip, `.gitkeep` pruned on export |

---

## 2. Forensic Findings: 41.29 JDexer

### Finding R2-J-01: Doc Sync CLI default fails to locate 16.81 File Naming Conventions (Persistent Defect from J-7)
- **File & Line:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer/jdexer/lint/doc_sync.py:43-54` and `jdexer/cli.py:92-105`
- **Severity:** LOW
- **Status:** BROKEN / UNWIRED DEFAULT
- **Description:** When running `jdexer check-doc-sync` without explicit `--doc`, the tool fails with error:
  `[ERROR] [DOC_16_81_NOT_FOUND] Could not find '16.81 File Naming Conventions.md' on disk`.
  The function `find_16_81_path()` checks `specified_path`, then `os.environ.get("DOC_16_81_PATH")`, then `os.environ.get("JDEXER_16_81_PATH")`, and finally defaults to `Path("16.81 File Naming Conventions.md")` which resolves against current working directory instead of scanning well-known system index locations (`/home/lyra/systems/P01 Lyra Personal Index/...` or checking environment config).
- **Reproduction:**
  ```bash
  cd "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer"
  uv run jdexer check-doc-sync
  ```
  *Observed Output:*
  ```text
  P01 Config: .../systems/P01
  Occurrences In Sync: False
    [ERROR  ] [DOC_16_81_NOT_FOUND] Could not find '16.81 File Naming Conventions.md' on disk
  ```
- **Remediation:** In `find_16_81_path()`, add discovery of the canonical path using environment variable fallback or system index traversal when running in personal context environments, or emit an explicit actionable prompt rather than a failed validation status.

---

### Finding R2-J-02: `jdexer.lint.doc_sync` compares document duplicates rather than verifying against P01 Template (Persistent Defect from J-5)
- **File & Line:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer/jdexer/lint/doc_sync.py:93-145`
- **Severity:** MEDIUM
- **Status:** DEFECTIVE SYNCHRONIZATION LOGIC
- **Description:** `check_doc_sync()` parses two occurrences of the Backup Table in `16.81 File Naming Conventions.md` and evaluates:
  ```python
  in_sync = occ1_backup_row == occ2_backup_row
  ```
  It inspects the P01 config only to check whether a template named `backup_list_items` (or synonyms) is declared, but it never compares the table rows from 16.81 against the items defined inside the P01 template. If both occurrences in 16.81 diverge from P01, `in_sync` remains `True` and the drift is undetected.
  *Note:* A separate package `jdexer/doc_sync/checker.py` implements deep template checking, but the primary linter path (`jdexer.lint.doc_sync:check_doc_sync`) imported by the CLI (`jdexer/cli.py:95`) retains this shallow equality check.
- **Remediation:** Wire `jdexer.cli` directly to `jdexer.doc_sync.checker:DocSyncChecker` and deprecate `jdexer.lint.doc_sync`.

---

### Verification: JDexer Invariants & JHdS Conformance
- **Path Portability:** `grep -rn "/home/lyra"` across `41.29 JDexer` confirmed zero hardcoded home paths in source logic. Paths are resolved generic via `Path.cwd()`, relative to `__file__`, or through `resolve_system_path()`. References in `docs/` are Markdown specification examples.
- **Johnny Decimal Hierarchy Spec (`JHdS`):**
  - *Unbounded Depth:* Tested `11.01.02.03.04.05.06.07.08.09.10`. Successfully parsed as `JDIDFormat.HYPER_DECIMAL`.
  - *Extend-the-End (`+`):* Container folders matching `+([A-Za-z0-9_-]+)` (e.g. `+ITEC50 Container`) are validated in `jdaml/validator.py:64` and exempted from `UNAUTHORIZED_DIR` diagnostics.
  - *`00.05 AI` Subfolder Law:* `jdaml/validator.py:245-257` actively enforces that subfolders inside `00.05 AI` must begin at `11+`. Probed with `/tmp/00.05 AI/05 Bad` and observed rejection: `AI_SUBFOLDER_BELOW_ELEVEN DiagnosticSeverity.ERROR`.
  - *Area 70-79 Range Logic:* `jdaml/validator.py:194-240` validates that categories 70-74 are active while categories 75-79 are reserved, and flags misplaced personal poetry.
- **Test Suite Execution:**
  ```text
  175 passed, 5 skipped in 4.45s (uv run pytest tests)
  ```
  The 5 skipped tests require the external `DOC_16_81_PATH` environment variable. When passed, all 180 tests pass.

---

## 3. Forensic Findings: 41.39 FoldHer

### Finding R2-F-01: Arbitrary Path Traversal in Declarative Hierarchy Engine Scaffold (Path Injection)
- **File & Line:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.39 FoldHer/backend/engine.py:118` and `205`
- **Severity:** HIGH
- **Status:** INSECURE PATH RESOLUTION
- **Description:** In `DeclarativeHierarchyEngine.import_jdaml()`, when an area key does not match numeric digits or a numeric range, it falls back to:
  ```python
  area_folder = f"{area_str} {area_name}"
  ```
  If a JDaml input contains keys with directory traversal components (e.g. `../../escape`), `area_folder` becomes `../../escape Evil`. When `DeclarativeHierarchyEngine.scaffold()` calls `_materialize_nodes()`, it executes:
  ```python
  node_name = cls._interpolate(node.name, eval_ctx)
  current_path = parent_dir / node_name
  ```
  `parent_dir / "../../escape Evil"` escapes `parent_dir` completely. When `current_path.mkdir(parents=True, exist_ok=True)` is called, files and directories are written outside the intended target directory.
- **Reproduction Evidence:**
  Executed in Python REPL:
  ```python
  from engine import DeclarativeHierarchyEngine as E
  from pathlib import Path
  t = E.import_jdaml('''areas:\n  "../../escape":\n    name: Evil\n''')
  target = Path("/tmp/foldher-target-probe")
  node_path = (target / t.tree[0].name).resolve()
  print(node_path)
  # Prints: /escape Evil  <-- Path completely escapes /tmp/foldher-target-probe
  ```
- **Remediation:** Sanitize all node names during ingestion and materialization. Validate that `(parent_dir / node_name).resolve().is_relative_to(parent_dir.resolve())`. Raise a `SecurityError` or `ValueError` if traversal characters (`..`, leading `/`, backslashes) are detected.

---

### Finding R2-F-02: Missing Authentication on FoldHer Core API Endpoints
- **File & Line:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.39 FoldHer/backend/main.py:151-171`
- **Severity:** MEDIUM
- **Status:** UNPROTECTED API ROUTE
- **Description:** While `/api/me` enforces JWT authentication via `Depends(get_current_user)`, the FoldHer operational endpoints:
  - `POST /api/foldher/validate` (line 151)
  - `POST /api/foldher/import-jdaml` (line 156)
  - `POST /api/foldher/export-jdaml` (line 165)
  do not include any `Depends(get_current_user)` or auth guards. Any unauthenticated caller can send arbitrarily nested JDaml or AST structures to the server for evaluation and parsing.
- **Reproduction Evidence:**
  Inspected endpoint signatures in `backend/main.py`:
  ```python
  @app.post("/api/foldher/validate")
  async def validate_template(template: FoldHerProjectTemplate) -> dict[str, Any]:
      return {"status": "valid", "slug": template.metadata.slug, "nodes": len(template.tree)}
  @app.post("/api/foldher/import-jdaml")
  async def import_jdaml_endpoint(payload: JDamlPayload) -> dict[str, Any]:
      ...
  @app.post("/api/foldher/export-jdaml")
  async def export_jdaml_endpoint(template: FoldHerProjectTemplate) -> dict[str, Any]:
      ...
  ```
  None of the three routes declares an authentication dependency. Only `/api/me` (`backend/main.py:138-139`) uses `Depends(get_current_user)`.
- **Remediation:** Add `current_user: dict[str, Any] = Depends(get_current_user)` to all mutation and processing endpoints under `/api/foldher/`.

---

### Finding R2-F-03: Inconsistent JDaml Export Item Key Sanitization
- **File & Line:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.39 FoldHer/backend/engine.py:300-313`
- **Severity:** LOW
- **Status:** FRAGILE REGEX MATCHING
- **Description:** During `export_jdaml()`, item keys are extracted using regex:
  ```python
  m_item = re.match(r"^(?:[\w\d]+)\.([\w\d]+)\s+(.+)$", item_node.name)
  ```
  If an item folder has a multi-tier subitem format (e.g. `41.29.01 Subitem Name`), `m_item.group(1)` extracts only `29` and drops `.01`. If the item folder does not match either regex, it falls back to synthetic index strings `str(10 + i_idx + 1)`. While improved over Round 1's pure index replacement, round-trip fidelity remains fragile for hyper-decimal items.
- **Remediation:** Leverage JDexer's canonical `parse_jd_id()` logic or a dedicated splitter to parse the item key cleanly.

---

### Verification: FoldHer Zip Generation, Unpacking, and `.gitkeep` Lifecycle
- **Archive Generation & Unpacking Safety:**
  - Audit verified that FoldHer does not perform server-side extraction or file decompression of untrusted zip archives.
  - Zip generation is performed entirely client-side in the browser via `jszip` (`frontend/src/lib/foldher/generator.ts:107-138`).
  - No `zipfile.extractall()` or server-side shell calls exist in `backend/`.
- **`.gitkeep` Retention vs Stripping:**
  - Evaluated in `backend/engine.py:60-70` and `frontend/src/lib/foldher/generator.ts:74-85`:
    * Rule 3 (Git Hygiene Automation) automatically injects `.gitkeep` into empty leaf directories during scaffold/preview if `node.git_keep` is `True` or if no files exist.
    * When exporting back to JDaml (`backend/engine.py:298`), `.gitkeep` nodes are explicitly skipped (`if item_node.name == ".gitkeep": continue`) so template markers do not pollute Johnny Decimal category trees.
- **Backend Test Suite Execution:**
  ```text
  29 passed, 5 warnings in 2.96s (PYTHONPATH=backend uv run pytest backend/tests)
  ```
  All 29 tests passed cleanly under Python 3.13.

---

## 4. Prior Audit Findings Reconciliation (R1 vs R2)

| Issue ID | Prior Status | R2 Finding / Verification Details | R2 Status |
|---|---|---|---|
| **J-1** | High | Root `P01.yaml` shadowing `systems/P01`. Verified fixed: search order in `jdexer/models/config.py:432` searches `systems/` first. | CLOSED |
| **J-2** | Medium | `jd_id` missing from forbidden stored keys. Verified fixed: added to `FORBIDDEN_STORED_KEYS` in `jdexer/models/frontmatter.py` and `jdaml/validator.py`. | CLOSED |
| **J-3** | High | Unhandled YAML parser exception on duplicate keys. Verified fixed: wrapped in `try/except (ValueError, YAMLError)` in `jdaml/validator.py:479`. | CLOSED |
| **J-4** | Medium | Round trip fails on unquoted numeric device keys (e.g. `030:`). Verified fixed: `verify_round_trip` returns `(True, None)`. | CLOSED |
| **J-5** | Medium | Doc sync compares 16.81 against itself, not template. Verified: defect remains in `jdexer/lint/doc_sync.py:93`. | OPEN (R2-J-02) |
| **J-6** | Low | Doc sync skips tests if 16.81 path unset. Verified: tests skip by default unless `DOC_16_81_PATH` is passed. | OPEN / BY DESIGN |
| **J-7** | Low | CLI `check-doc-sync` default path is relative. Verified: fails unless explicit path passed. | OPEN (R2-J-01) |
| **J-8** | Low | `jdexer` console script not registered. Verified fixed: registered in `pyproject.toml:33`. | CLOSED |
| **F-1** | Critical | False claim of PDF / XeLaTeX document pipeline. Verified: codebase is strictly folder hierarchy & template generator. | CLOSED (Acknowledged) |
| **F-2** | Medium | Bare imports break package-level import. Verified fixed: `try/except` relative fallback added in `backend/engine.py` and `backend/main.py`. | CLOSED |
| **F-3** | High | Area folder ranges invalid for area 10+ (`10-109`). Verified fixed: `re.match(r"^(\d+)-(\d+)$")` correctly preserves ranges. | CLOSED |
| **F-4** | High | Category prefixes string-concatenated (`20-2921 Devices`). Verified fixed: calculates `(area_base * 10) + c_int` cleanly. | CLOSED |
| **F-5** | High | JDaml export erases original keys. Remediated: regex extraction preserves numeric keys. | PARTIALLY MITIGATED |
| **F-6** | High | Frontend JDaml mirror repeats corruption. Verified fixed: matches backend logic in `frontend/src/lib/foldher/jdaml.ts:43-85`. | CLOSED |
| **F-7** | High | In-memory only persistence. Verified fixed: atomic JSON file persistence implemented in `backend/persistence.py`. | CLOSED |
| **F-8** | Medium | Backend test coverage narrow. Verified: test suite expanded from 24 to 29 tests covering engine and persistence. | CLOSED |

---

## 5. Prioritized Remediation Roadmap

1. **Fix Path Traversal in FoldHer Engine (`backend/engine.py:118`)**
   - *Action:* Enforce strict validation that target paths remain within the destination root (`path.resolve().is_relative_to(target.resolve())`). Reject or sanitize paths containing `..` or leading slashes.
   - *Severity:* HIGH.
2. **Authenticate FoldHer API Routes (`backend/main.py:151-171`)**
   - *Action:* Add `Depends(get_current_user)` to `/api/foldher/validate`, `/api/foldher/import-jdaml`, and `/api/foldher/export-jdaml`.
   - *Severity:* MEDIUM.
3. **Wire Canonical Doc Sync Checker to JDexer CLI (`jdexer/cli.py:95`)**
   - *Action:* Route `jdexer check-doc-sync` through `jdexer.doc_sync.checker.DocSyncChecker` to verify P01 template contents rather than shallow occurrence matching.
   - *Severity:* MEDIUM.
4. **Make 16.81 Path Resolution Resilient in CLI (`jdexer/lint/doc_sync.py:44`)**
   - *Action:* Provide a fallback discovery mechanism for `16.81 File Naming Conventions.md` across standard Lyra systems index paths if the relative file is absent.
   - *Severity:* LOW.
