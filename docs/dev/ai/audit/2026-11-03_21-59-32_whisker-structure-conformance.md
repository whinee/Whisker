# Whisker Structure Conformance Audit

**Date:** 2026-11-03 21:59:32 UTC+8  
**Auditor:** `whisker-conformance-auditor`  
**Authority:** `docs/dev/ai/condom/layer-1/005/005.md` §5 and `docs/dev/ai/condom/layer-0/002.md`  
**Target Repository:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker`  
**Scope Mode:** Read-only inspection; proposals only; no worktree/index modifications.

---

## (1) Scope and Files Inspected

### Inspected Directories and Components
- Repository root: Dotfiles, config files, build specifications, package declarations, symlinks.
- `.agents/rules/`: 15 rule files inspecting path references and documentation rules.
- `.claude/agents/`: 19 agent prompt definitions inspected for scope presence (untouched per mandate).
- `.config/`: `license-report.json`.
- `dev/`: `scripts/` (`py/`, `sh/`), `templates/`, `tmp/`, `values/`.
- `docs/`: Root documentation (`CHANGELOG.md`, `GETTING-STARTED.md`, `LICENSE.md`, `README.md`, `TODO.md`), `.obsidian/`, `api/`, `dev/` (`ai/`, `codebase-configuration-files.md`, `translation-stats/`, `specifications/`).
- `docs/dev/ai/`: `audit/`, `condom/` (`layer-0/`, `layer-1/`, `layer-2/`), `handoff/`, `recovery/`, `specification-interviews/`, `suggestions/`, `tasks.md`, `TODO.md`, `prompt.md`.
- `src/`: Root `__init__.py`, `values/`, and `src/whiskerledger/` (untouched per mandate).
- `tests/`: Test suite layout.
- External reference workspace: `/home/lyra/systems/P01 Lyra Personal/00-09 System/01 Inbox/01.02 Downloads/Whisker-work/`.

---

## (2) Findings with Evidence

### A. Missing Canonical and Delta Files

1. **`LICENSE` (Root)**
   - *Status:* Missing.
   - *Evidence:* Root directory has `docs/LICENSE.md`, but canonical tree (`002.md`) and delta (§1) require root `LICENSE`.
   - *Classification:* `proposed fix`.

2. **`docker-compose.yaml` and `docker-compose.example.yaml` (Root)**
   - *Status:* Missing.
   - *Evidence:* Both files are defined in canonical tree and delta (§1). Neither exists at root.
   - *Classification:* `proposed fix`.

3. **`docs/NOTICE.md`**
   - *Status:* Missing.
   - *Evidence:* Required by tree delta in `005.md` §1. File does not exist on disk.
   - *Classification:* `proposed fix`.

4. **`docs/licenses/*.md`**
   - *Status:* Missing.
   - *Evidence:* Required by tree delta in `005.md` §1. Directory `docs/licenses/` does not exist.
   - *Classification:* `proposed fix`.

5. **`docs/dev/outputs/posts/thingiverse/{description.md,README.md}`**
   - *Status:* Missing.
   - *Evidence:* Canonical tree and delta (§1) require `docs/dev/outputs/posts/thingiverse/description.md` and `README.md`. Neither `outputs/` nor child directories exist under `docs/dev/`.
   - *Classification:* `proposed fix`.

6. **`docs/dev/specifications/components.md`**
   - *Status:* Missing.
   - *Evidence:* Canonical tree specifies `docs/dev/specifications/components.md`. Only `architecture.md` and `contracts/` exist.
   - *Classification:* `proposed fix`.

7. **`dev/tests/**/*.py`**
   - *Status:* Missing.
   - *Evidence:* Canonical tree specifies `dev/tests/**/*.py`. Directory `dev/tests/` does not exist.
   - *Classification:* `proposed fix`.

---

### B. Files and Directories Outside Canonical Tree

1. **`SKILL.md` (Root)**
   - *Status:* Present outside canonical tree (`SKILL.md` at root, size 2,201 bytes).
   - *Evidence:* `002.md` canonical tree does not place `SKILL.md` at root. `docs/dev/ai/suggestions/rules-and-skills.md` line 64 identifies root `SKILL.md` as outside tree.
   - *Classification:* `proposed fix` (move to `.agents/` or canonical skill store).

2. **`.claude/` (Root)**
   - *Status:* Present outside canonical tree (`.claude/agents/*.md`, 19 files).
   - *Evidence:* Not listed in `002.md` canonical tree.
   - *Classification:* `report-only` (Mandate explicitly forbids modifying `.claude/agents/`; requires Lyra's decision whether project-local agent prompts remain in `.claude/` or move).

3. **`docs/dev/ai/TODO.md`**
   - *Status:* Present outside canonical tree (untracked, 0 bytes).
   - *Evidence:* Canonical tree defines `docs/TODO.md`, not `docs/dev/ai/TODO.md`. Identified as extra in `005.md` §5 and `suggestions/rules-and-skills.md`.
   - *Classification:* `proposed fix` (delete).

4. **`docs/dev/ai/prompt.md`**
   - *Status:* Present outside canonical tree (tracked, 0 bytes).
   - *Evidence:* Empty file at `docs/dev/ai/prompt.md`, not in `002.md` canonical tree; explicitly flagged in `005.md` §5.
   - *Classification:* `proposed fix` (delete).

5. **`docs/dev/ai/suggestions/SKILL-graphify.md`**
   - *Status:* Present outside canonical tree.
   - *Evidence:* Canonical tree delta (§1) specifies only `docs/dev/ai/suggestions/rules-and-skills.md`.
   - *Classification:* `proposed fix` (relocate to personal context skills or register in `rules-and-skills.md`).

6. **`docs/dev/codebase-configuration-files.md`**
   - *Status:* Present outside canonical tree.
   - *Evidence:* Not present in `002.md` canonical tree.
   - *Classification:* `needs Lyra's decision` (Copier template artifact; evaluate retention or removal).

7. **`docs/dev/translation-stats/` (`cli/en.md`)**
   - *Status:* Present outside canonical tree.
   - *Evidence:* Not present in `002.md` canonical tree.
   - *Classification:* `needs Lyra's decision` (Copier template i18n tracking; evaluate retention or removal).

8. **`docs/.obsidian/`**
   - *Status:* Present outside canonical tree (configuration, core/community plugins, workspace settings).
   - *Evidence:* Obsidian vault settings not part of canonical tree block in `002.md`.
   - *Classification:* `needs Lyra's decision` (keep tracked for Obsidian usage, or ignore in `.gitignore`).

9. **`dev/values/` and `dev/tmp/`**
   - *Status:* Present outside canonical tree.
   - *Evidence:* `dev/values/` contains `config/`, `constants/`, `dependencies/`, `dependents/`, `others/`, `outputs/`, `programmatic_variables/`. `dev/tmp/` contains `.gitkeep`. Canonical tree in `002.md` only specifies `dev/scripts/`, `dev/templates/`, and `dev/tests/`.
   - *Classification:* `needs Lyra's decision` (Copier scaffold artifacts).

10. **`dev/templates/` non-jinja contents (`config/*.jsonnet`, `others/*.mustache`, `pdoc3/*.mako`)**
    - *Status:* Mismatch with canonical specification (`dev/templates/**/*.jinja`).
    - *Evidence:* 15 template files present, zero `.jinja` files.
    - *Classification:* `needs Lyra's decision`.

11. **`src/values/`**
    - *Status:* Present outside canonical tree.
    - *Evidence:* `src/values/` contains `variables.json`, `constants.yaml`, `config_template.json`, `conditionals.json`. Canonical tree specifies `src/[project_name]/**/*.py`.
    - *Classification:* `needs Lyra's decision`.

12. **`src/whiskerledger/`**
    - *Status:* Subproject present under `src/`.
    - *Evidence:* Full subproject tree at `src/whiskerledger/`.
    - *Classification:* `report-only` (Mandate forbids touching; separate workstream tracked under Lane W).

---

### C. Naming Convention Violations under `docs/dev/ai/`

1. **Duplicate Symlink `docs/dev/ai/specification-interviews/001/followups/F1.md`**
   - *Status:* Violation of `<NNN>.md` convention and duplicate.
   - *Evidence:* Symlink `F1.md -> 001.md` inside `docs/dev/ai/specification-interviews/001/followups/`. Canonical convention is `followups/<NNN>.md`.
   - *Classification:* `proposed fix` (delete symlink `F1.md`).

2. **Invented Audit Timestamps (`18-50-00` ×5)**
   - *Status:* Timestamp policy violation (prohibition against invented, rounded, or reused timestamps per `handoff-protocol.md` line 17).
   - *Evidence:* Five audit files share exact timestamp `2026-10-30_18-50-00`:
     - `docs/dev/ai/audit/2026-10-30_18-50-00_desktop-reliability-diagnostic.md`
     - `docs/dev/ai/audit/2026-10-30_18-50-00_personal-context-cleanup-plan.md`
     - `docs/dev/ai/audit/2026-10-30_18-50-00_spec-reconciliation-and-copier-plan.md`
     - `docs/dev/ai/audit/2026-10-30_18-50-00_sysadmin-notes-audit.md`
     - `docs/dev/ai/audit/2026-10-30_18-50-00_whdaml-and-whiskerdex-design.md`
   - *Classification:* `needs Lyra's decision` (decide whether to keep historical names or rename to git commit timestamps).

3. **Audit Missing `H-m-s` (`2026-11-03_whiskerledger-public-refactor.md`)**
   - *Status:* Naming format violation; file missing from Whisker worktree.
   - *Evidence:* Exists in `Whisker-work/docs/dev/ai/audit/2026-11-03_whiskerledger-public-refactor.md` (lacks `_H-m-s`). Missing from Whisker repo. Referenced in historical handoffs.
   - *Classification:* `needs Lyra's decision` (decide whether to import into Whisker under formatted timestamp or leave in archive).

4. **HTML Entity `&amp;` in Follow-up Headings**
   - *Status:* Unescaped/raw HTML entity artifact in markdown headings.
   - *Evidence:* `docs/dev/ai/specification-interviews/001/followups/001.md`:
     - Line 8: `### F1. Whisker Repository Location &amp; Identity`
     - Line 17: `### F2. Copier Template Project Repository Location &amp; ID`
     - Line 44: `### F5. WhDaml Base &amp; Johnny Decimal Engine Reuse (Lane C / C0.1)`
   - *Classification:* `proposed fix` (replace `&amp;` with `&` or `and`).

5. **Layer 1 Slug Status**
   - *Status:* Compliant on disk in Whisker (`layer-1/001/`, `layer-1/003/`, `layer-1/005/` all use plain `NNN.md`).
   - *Evidence:* Slugged filenames (`000-orchestrator.md`, etc.) existed only in `Whisker-work` archive and were already converted in this worktree.
   - *Classification:* `report-only`.

---

### D. Stale References to Retired Paths

1. **`docs/dev/ai-decisions.md` (Retired Path)**
   - *Evidence of stale references:*
     - `.agents/rules/document-architecture-sync.md`: Line 16 (`1. **docs/dev/ai-decisions.md — WHY (rationale).**`), Line 38 (`Reasoning belongs only in ai-decisions.md`), Line 45 (`ai-decisions.md history`), Line 48 (`ai-decisions.md is clinical`).
     - `.agents/rules/orchestrator.md`: Line 80 (`1. docs/dev/ai-decisions.md — Rationale and architectural tradeoffs (DEC-Wn)`).
   - *Classification:* `proposed fix` (update documentation rules to point to `docs/dev/specifications/architecture.md` and `contracts/`).

2. **`docs/api/unreleased/ai-decisions.md` (Retired Path)**
   - *Evidence of stale references:*
     - `.agents/rules/delete-temp-files.md`: Line 21 (`- docs/api/unreleased/ai-decisions.md`).
     - `.agents/rules/reproducible-build.md`: Line 35 (`- Keep docs/CHANGELOG.md and docs/api/unreleased/ai-decisions.md current`).
   - *Classification:* `proposed fix` (remove references from rule files).

3. **`docs/dev/ai-agent-handoff.md` (Legacy Handoff Journal)**
   - *Evidence:*
     - Missing from disk in Whisker worktree.
     - Referenced in `.agents/rules/handoff-protocol.md` (Line 17), `.agents/rules/orchestrator.md` (Line 86), `.agents/rules/document-architecture-sync.md` (Line 57), and `docs/dev/ai/suggestions/rules-and-skills.md` (Line 49).
   - *Classification:* `needs Lyra's decision` (Rules correctly designate it historical, but timestamp for migrating historical entries to `docs/dev/ai/handoff/y-MM-dd_H-m-s.md` is unknown).

---

### E. Gitignore Deviations

1. **Erronenous Ignore of Canonical Condom Directory**
   - *Evidence:* `.gitignore` line 41 contains `docs/dev/ai/condom`. This causes Git to ignore canonical specification documents (`layer-0/002.md`, `layer-1/005/`, etc.).
   - *Classification:* `proposed fix` (remove line 41 from `.gitignore`).

2. **`docker-compose.yml` vs `docker-compose.yaml` Extension Mismatch**
   - *Evidence:* `.gitignore` line 28 ignores `docker-compose.yml`. Canonical tree specifies `.yaml`.
   - *Classification:* `proposed fix` (change to `docker-compose.yaml`).

3. **Missing Unignore Rule for Example Compose**
   - *Evidence:* `.gitignore` lacks `!docker-compose.example.yaml` under `# Template Unignored Files` (mirroring `.env` / `!.env.example`).
   - *Classification:* `proposed fix` (add `!docker-compose.example.yaml`).

---

### F. Source Root and Symlink Structure

1. **`whisker -> src` Root Symlink**
   - *Evidence:* Root symlink is `whisker -> src`. Canonical block in `002.md` originally displayed `[project_name] -> src/[project_name]`.
   - *Note:* `005.md` §1 confirms: "`[project_name]` is the `[project_name_slug]` symlink to `src` (Lyra's F3 answer, already done in Whisker)."
   - *Classification:* `report-only` (approved decision F3).

2. **Package Structure inside `src/`**
   - *Evidence:* Code lives flat under `src/` (`src/__init__.py`), with subdirectories `values/` and `src/whiskerledger/`. There is no nested `src/whisker/` directory.
   - *Classification:* `needs Lyra's decision` (confirm flat `src/` layout permanently).

---

## (3) Changes Made

`None — read-only`

In strict adherence to the auditor mandate:
- No files were deleted, moved, renamed, or edited.
- Zero Git commands modifying index, refs, worktree, or configuration were run.
- Zero modifications were made to `src/whiskerledger/`, `.claude/agents/`, or `layer-1/003/`.
- Only this audit report was authored (`docs/dev/ai/audit/2026-11-03_21-59-32_whisker-structure-conformance.md`).

---

## (4) Verification Run

1. **Git Status & Working Tree Integrity:**
   - Evaluated via `git status --porcelain -uall` and `git status --ignored -s`.
   - Confirmed untracked files: `.claude/`, `docs/TODO.md`, `docs/dev/ai/TODO.md`, `docs/dev/ai/audit/2026-11-03_21-47-04_*`, `docs/dev/ai/suggestions/`, `docs/dev/specifications/contracts/whiskerdex-p01-frontmatter-v1.md`, `src/whiskerledger/`.
   - Verified that no tracked or untracked file was altered during this audit session.

2. **Git Check-Ignore Verification:**
   - Ran `git check-ignore -v docs/dev/ai/condom/layer-0/002.md`.
   - Confirmed `.gitignore:41:docs/dev/ai/condom` actively hides canonical condom documents.

3. **Path Reference Search:**
   - Ran grep across `.agents/rules/`, `docs/`, `src/` for retired identifiers: `ai-decisions`, `ai-agent-handoff`, `ai-recovery`, `whiskerledger-public-refactor`.
   - Located and cited exact file lines for each occurrence.

4. **Checksum & Duplicate Analysis:**
   - Scanned all repository markdown, python, and template files with md5sum.
   - Identified zero-byte empty files (`docs/dev/ai/prompt.md`, `docs/dev/ai/TODO.md`).
   - Verified symlink target for `docs/dev/ai/specification-interviews/001/followups/F1.md -> 001.md`.

---

## (5) Unresolved Questions / Blockers

1. **Legacy Handoff Migration Timestamp:**
   - `docs/dev/ai-agent-handoff.md` exists in `Whisker-work` with 17 historical entries, but its session completion timestamps are not all parseable from clock metadata.
   - *Question for Lyra:* Should these entries be migrated to timestamped files under `docs/dev/ai/handoff/y-MM-dd_H-m-s.md` using their commit timestamp, or kept in an archive file?

2. **Disposition of Template Metadata Directories:**
   - Should `dev/values/`, `dev/tmp/`, and `src/values/` be stripped from Whisker to match the lean canonical tree, or should the canonical tree specification in `002.md` be updated to incorporate them?

3. **Handling of 2026-10-30 `18-50-00` Audits:**
   - Do the 5 audit files keep their existing filenames for permalink stability, or should they be renamed to their actual git commit timestamps?

---

## (6) Risks and Rollback

1. **Risk of Silent Deletions:**
   - Removing files outside the tree (e.g. `docs/dev/codebase-configuration-files.md`, `dev/values/`, `SKILL.md`) without confirmation could break active build hooks or template synchronization.
   - *Mitigation:* Zero removals were executed. Every change is presented as a proposal for human review.

2. **Risk of Gitignore Inadvertent Tracking:**
   - Unignoring `docs/dev/ai/condom` will surface `layer-0` and `layer-1` files as untracked.
   - *Mitigation:* Ensure safe commit cadence; stage only verified canonical files using explicit paths per safe autocommit policy.

3. **Rollback Plan:**
   - If this audit report file needs removal: `rm docs/dev/ai/audit/2026-11-03_21-59-32_whisker-structure-conformance.md`.

---

## (7) Status per Acceptance Criterion

| Acceptance Criterion | Status | Evidence |
| :--- | :---: | :--- |
| **Criterion 1: Template repo deltas and gitignore fix** | `FAIL` | Whisker repo misses root `LICENSE`, `docker-compose.yaml`, `docker-compose.example.yaml`, `docs/NOTICE.md`, `docs/licenses/*.md`, `docs/dev/outputs/posts/thingiverse/`. `.gitignore` has line 41 bug (`docs/dev/ai/condom`) and `.yml` mismatch. |
| **Criterion 2: Exact tree comparison against canonical specification** | `FAIL` | 7 paths missing from canonical tree; 12 directories/files present outside canonical tree (`SKILL.md`, `prompt.md`, `dev/values/`, `dev/tmp/`, etc.). |
| **Criterion 3: Whisker skeleton patch clean dry-run** | `BLOCKED` | Dependent on Lane A template engineer generating clean patch and resolving gitignore collision. |
| **Criterion 4: Conformance report written; all changes proposals only** | `PASS` | Report written to `docs/dev/ai/audit/2026-11-03_21-59-32_whisker-structure-conformance.md`. Zero files deleted or moved. All classifications explicit. |
| **Criterion 5: `check-tree` CLI passes on cleanly-generated repo** | `BLOCKED` | Awaiting clean template generation and verification harness. |
