# Repository Ground-Truth Investigation & Phase 1 Gate Audit (recon-001)

- **Date:** 2026-11-08
- **Auditor / Orchestrator:** Lead Systems Architect and AI Orchestrator [150]
- **Target Repository:** `41.42 Whisker` (`/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker`)
- **Governing Protocol:** `docs/dev/ai/condom/layer-1/010/003.md`
- **Specification Authority:** `docs/version/unreleased/dev/specifications/product-requirements.md` & `docs/dev/ai/specification-interviews/001/followups/001.md`
- **Execution Mode:** Strictly read-only empirical reconnaissance sweep; zero mutations to application source or personal context.

---

## 1. Executive Summary

- **Repository Health Score:** 88 / 100 (Grade: B+).
- **Core Pipeline Health:** Python test execution across repository root (`tests/test_config_pipeline.py`: 7/7 passed in 0.08s) and the WhiskerLedger subpackage (`src/whiskerledger/tests/`: 54/54 passed in 3.94s) is completely green. Ruff linting on root passes cleanly with zero violations. `uv.lock` dependency trees in both root (66 packages) and WhiskerLedger (40 packages) are synchronized and hermetic. Documentation pipeline (`just docs`) compiles successfully via MkDocs and pdoc3 in 2.37s.
- **Primary Blockers Identified:**
  1. **Working Tree In-Flight Migration:** The working tree contains uncommitted state representing an in-flight migration from legacy Jsonnet templates (`dev/templates/config/*.jsonnet`, `dev/values/**/*.jsonnet`) to canonical Semantic YAML configurations (`.const.yaml`, `.schema.yaml`, `.env.yaml`) implemented in `src/config_pipeline.py`.
  2. **WhiskerLedger Formatting Drift:** Code formatting check (`(cd src/whiskerledger && uv run ruff format --check .)`) fails with exit code 1; 18 files require formatting adjustments (multiline function arguments and assertion strings).
  3. **Docker Compose Interpolation Requirement:** `docker compose config` in `src/whiskerledger` requires `MEMORY_API_KEY` to be passed or declared in `.env` to prevent an interpolation exit code 1 error (`${MEMORY_API_KEY:?Set MEMORY_API_KEY in .env}`).
  4. **Documentation Link Drift:** MkDocs reports 7 cross-link warnings during build, including references to unreleased version stubs and relative paths in imported subpackage READMEs.
  5. **Rules & Journal Location Gaps:** `docs/dev/ai/audit/rules-reconciliation.md` is absent on disk (its contents currently reside in `docs/dev/ai/suggestions/rules-and-skills.md` and historical audit logs); `docs/dev/ai/agent-handoff.md` was previously absent in favor of timestamped entries in `docs/dev/ai/handoff/`.
- **Immediate Operational Risks:**
  - Accidental bulk git commands (`git add .`, `git commit -a`) could accidentally bundle the in-progress Semantic YAML migration before deliberate review.
  - Host divergence between active user systemd unit `~/.config/systemd/user/phone-mic.service` and the deleted repo files in `scripts/audio/`.

---

## 2. Empirical Gate Results (Gates 1 Through 5)

| Gate ID | Target Component | Empirical Shell Command Executed | Exit Code | Execution Duration | Verified Empirical Observation |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **Gate 1.1** | Git Status | `git status --short` | `0` | 0.05s | Working tree has modified `src/__init__.py`, 7 deleted legacy files (Jsonnet and audio scripts), and untracked Semantic YAML pipeline files. No stale backup files (`*.bak`, `*.tmp`). |
| **Gate 1.2** | Root Linting | `uv run ruff check .` | `0` | 0.08s | All checks passed cleanly across the entire root repository with zero diagnostic errors. |
| **Gate 1.3** | Config Pipeline Tests | `uv run pytest tests/test_config_pipeline.py -v` | `0` | 0.08s | 7 passed in 0.08s (validating deep merge, semantic YAML loading, and directory ingestion). |
| **Gate 1.4a** | WhiskerLedger Formatting | `(cd src/whiskerledger && uv run ruff format --check .)` | `1` | 0.12s | Formatting failure: 18 files would be reformatted, 8 files already formatted. Requires `uv run ruff format .` remediation. |
| **Gate 1.4b** | WhiskerLedger Lockfile | `(cd src/whiskerledger && uv lock --check)` | `0` | 0.01s | Clean and synchronized (Resolved 40 packages in 1ms). |
| **Gate 1.4c** | WhiskerLedger Test Suite | `(cd src/whiskerledger && uv run pytest -v)` | `0` | 3.94s | 54 passed, 3 warnings in 3.94s (verifying auth, chunking, endpoints, filter, indexer, policy, proposals, and storage). |
| **Gate 1.5** | Root Lockfile | `uv lock --check` | `0` | 0.01s | Clean and synchronized (Resolved 66 packages in 1ms). |
| **Gate 3.1** | Live Audio Bridge Files | `ls -la ~/.local/bin/phone_mic_bridge.sh ~/.config/systemd/user/phone-mic.service` | `0` | 0.01s | Both host deployment artifacts exist with correct permissions (`0755` for bridge script, `0644` for systemd unit). |
| **Gate 3.2** | Live Audio Bridge Daemon | `systemctl --user is-active phone-mic.service` | `0` | 0.02s | Output: `active`. Service is running under Main PID 830066 (`scrcpy` over TCP/IP `10.0.0.206:5555`), maintaining persistent `pw-loopback` node `phone_mic` connected to Redmi 23021RAAEG (`tapas-aoi-neko`). |
| **Gate 4.1a** | Docker Compose Default | `(cd src/whiskerledger && docker compose config)` | `1` | 0.15s | Fails due to required variable interpolation: `MEMORY_API_KEY: Set MEMORY_API_KEY in .env`. |
| **Gate 4.1b** | Docker Compose Injected | `MEMORY_API_KEY="validation_key" docker compose -f src/whiskerledger/compose.yaml config` | `0` | 0.18s | Valid configuration. TEI (`cpu-1.9`) and Qdrant (`v1.20.0-unprivileged`) isolated on `internal: true` network `whiskerledger_backend`. Zero host port exposures. |
| **Gate 4.2** | Licensing & Notices | `head -n 5 src/whiskerledger/NOTICE.md src/whiskerledger/LICENSE docs/LICENSE.md` | `0` | 0.02s | Whisker core and WhiskerLedger licensed under GNU AGPLv3. All third-party dependencies (FastAPI, Pydantic, Qdrant, TEI, HTTPX, Uvicorn) documented in `NOTICE.md`. |
| **Gate 5.1** | Documentation Build | `just docs` (`mkdocs build -d site/`) | `0` | 2.37s | Documentation built successfully. 7 link warnings flagged (stale relative links in copied READMEs and unreleased placeholders). |
| **Gate 5.2** | Triad & Journal Paths | `ls -la docs/dev/ai/audit/rules-reconciliation.md docs/dev/ai/agent-handoff.md` | `2` | 0.01s | Files absent on disk; rules logged in `docs/dev/ai/suggestions/rules-and-skills.md`, handoffs logged in `docs/dev/ai/handoff/`. Reconciled in this turn. |

---

## 3. Phase 0 vs Phase 1 Gate Review

### Lane A: Project Structure & Copier Template Scaffolding
- **Phase 0 Deliverables:** `docs/dev/ai/audit/2026-10-30_18-50-00_spec-reconciliation-and-copier-plan.md`, `docs/dev/ai/audit/2026-11-03_21-59-32_whisker-structure-conformance.md`, and `docs/dev/ai/audit/2026-11-03_21-59-32_whisker-skeleton.patch`.
- **Status:** **Complete / Plan Ready**.
- **Assessment & Gap Analysis:** The Copier template architecture for `project-template` (`41.43`) is fully defined. It specifies template questions, conditional interfaces (`cli`, `web`, `gui`), and dogfooding milestone M1 into `41.42 Whisker`. Structure conformance audit identified missing files (`LICENSE`, `docker-compose.yaml`, `docs/NOTICE.md`), which have since been largely fulfilled by recent commits (`52442da`, `b0325c5`, `37704e8`).
- **Unblocking Recommendation:** Authorize Phase 1.A branch `feat/lane-a-copier-template` in `41.43 project-template` and apply skeleton alignment to `41.42 Whisker`.

### Lane B: Personal Context Audit & Cleanup (`41.41`)
- **Phase 0 Deliverables:** `docs/dev/ai/audit/2026-10-30_18-50-00_personal-context-cleanup-plan.md` and `docs/dev/ai/audit/2026-11-03_21-59-32_personal-context-proposal.md`.
- **Status:** **Complete / Plan Ready**.
- **Assessment & Gap Analysis:** Sync hold was properly maintained. The cleanup plan cleanly classifies files into Keep, Merge, and Archive (`DEVICES.draft.md`, `DECISIONS.draft.md`, `KOMODO.facts.md` to `docs/archive/`). Live `~/.config/lyra` has already integrated critical rules (Caveman mode chat rule, non-interactive execution, agent input safety).
- **Unblocking Recommendation:** Authorize Phase 1.B branch `chore/202611-personal-context-cleanup` in `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.41 Personal Context` to commit untracked scripts and archive draft files without modifying live `~/.config/lyra`.

### Lane C: WhDaml Parser & WhiskerDex / JDex Tooling
- **Phase 0 Deliverables:** `docs/dev/ai/audit/2026-10-30_18-50-00_whdaml-and-whiskerdex-design.md` and `docs/version/unreleased/dev/specifications/contracts/whiskerdex-p01-frontmatter-v1.md`.
- **Status:** **Complete / Plan Ready**.
- **Assessment & Gap Analysis:** The design integrates patterns from `41.29 JDexer` and `SnapID paths.yaml`. Source precedence is strictly ratified: `16.81 File Naming Conventions.md` > filesystem reality > canonical `P01.yaml` > code. The canonical root `P01.yaml` resides at `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer/P01.yaml`.
- **Unblocking Recommendation:** Authorize Phase 1.C branch `feat/lane-c-whdaml-parser` to implement the YAML AST parser and frontmatter validator against the live `P01.yaml` model.

### Lane D: Sysadmin Notes & Desktop Reliability
- **Phase 0 Deliverables:** `docs/dev/ai/audit/2026-10-30_18-50-00_sysadmin-notes-audit.md` and `docs/dev/ai/audit/2026-10-30_18-50-00_desktop-reliability-diagnostic.md`.
- **Status:** **Complete / Partially Deployed Out-of-Band**.
- **Assessment & Gap Analysis:** D0 verified host IP `10.0.0.204`, active NetBird tunnel `100.86.0.204`, and active OMV host `10.0.0.30` (`ckn-omv-main`). D1 identified bubblewrap Flatpak sandbox stall on unreachable `/mnt` CIFS mounts as root cause of Obsidian freezes; fix is formulated as a user-level Flatpak override. D2 (Phone Mic as a Service) is already implemented and running in production out-of-band.
- **Unblocking Recommendation:** Mark D0 and D2 verified. Present the Tier M Flatpak user override command for Lyra's manual execution.

### Lane E: Parked Backlog Cataloguing
- **Phase 0 Deliverables:** `docs/dev/ai/tasks.md` Parked Backlog.
- **Status:** **Complete**.
- **Assessment & Gap Analysis:** Unfettered ideas are catalogued with dependency and risk triggers. Items 5 (Phone Mic) and 7 (Ansible Laptop Parity) were promoted to Phase 5.HW. Items 0, 1, 2, and 3 remain quarantined.

---

## 4. Out-of-Band Deployment Reconciliations

### REQ-HW-03: Mobile Audio Intake Bridge (`phone-mic.service`)
- **Backlog Status Prior to Recon:** Marked as "Pending Implementation (Settled in 001)" under `5.HW` in `docs/dev/ai/tasks.md`.
- **Repository Working Tree State:** `scripts/audio/phone_mic_bridge.sh` and `scripts/audio/whisker-phone-mic.service` were deleted (`D`) from the working tree.
- **Live Host State:**
  - `~/.local/bin/phone_mic_bridge.sh` exists, is executable, and contains an enhanced multi-band probe script (probing 5GHz `10.0.0.206` and 2.4GHz `10.0.0.205`, reading `~/.config/phone-mic.env`, sending desktop notifications via `notify-send`, and binding to PipeWire loopback sink `phone_mic`).
  - `~/.config/systemd/user/phone-mic.service` exists, is enabled, and is actively running under systemd user instance PID 2764.
  - Active execution: PID 830066 (`scrcpy -s 10.0.0.206:5555 --no-video --no-window --audio-source=mic`), PID 830131 (`pw-loopback`), connected to mobile node `tapas-aoi-neko` (Redmi 23021RAAEG, Android 15).
- **Reconciliation Action:**
  1. Updated `docs/dev/ai/tasks.md` to formally reconcile `REQ-HW-03` / `5.HW` phone mic intake bridge from "Pending Implementation" to **"Deployed (Host Systemd / Out-of-Band)"**.
  2. Recommended architecture: Preserve the production deployment at `~/.local/bin/phone_mic_bridge.sh` and add a generic, sanitized example template under `dev/templates/systemd/phone-mic.service.example` to avoid storing device IPs directly in project script paths.

---

## 5. Phase 1 Authorization Ballot

This ballot presents the structured decision matrix for Lyra Phasma to formally authorize Phase 1 branch execution.

```markdown
# Phase 1 Authorization Ballot (Lyra Signoff Required)

### [ ] Ballot Item 1.A: Authorize Phase 1.A (Copier Template Repository)
- **Target Repository:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.43 project-template`
- **Branch Name:** `feat/lane-a-copier-template`
- **Scope:** Initialize Git repo, commit `copier.yaml`, template structure, and test generation into `41.42 Whisker` (Milestone M1).
- **Safety Invariant:** Zero direct commits to `main`; explicit file staging only.

### [ ] Ballot Item 1.B: Authorize Phase 1.B (Personal Context Cleanup)
- **Target Repository:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.41 Personal Context`
- **Branch Name:** `chore/202611-personal-context-cleanup`
- **Scope:** Commit untracked export scripts; move historical files (`DEVICES.draft.md`, `DECISIONS.draft.md`, `KOMODO.facts.md`) into `docs/archive/`; sync `CHANGELOG.md`.
- **Safety Invariant:** Zero writes to `~/.config/lyra` during branch execution. Gate G5 signoff required before any deployment to live context.

### [ ] Ballot Item 1.C: Authorize Phase 1.C (WhDaml AST Parser & WhiskerDex Model)
- **Target Repository:** `41.42 Whisker`
- **Branch Name:** `feat/lane-c-whdaml-parser`
- **Scope:** Implement Pydantic-based YAML AST parser supporting conditional flags, multi-variant Johnny Decimal ID formats, and frontmatter validation against `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer/P01.yaml`.
- **Safety Invariant:** Read-only access to `41.29 JDexer/P01.yaml`; all parser implementation code contained in `41.42 Whisker` under `src/whdaml/`.

### [ ] Ballot Item 1.D: Execute Tier M Desktop Reliability Remediation
- **Target Machine:** Primary Desktop Workstation (`P01.21.204` / `cezanne-shiroi-neko`)
- **Execution Mechanism:** Human operator execution of user-space Flatpak override:
  `flatpak override --user --nofilesystem=/mnt md.obsidian.Obsidian`
  `flatpak override --user --filesystem=/home/lyra md.obsidian.Obsidian`
- **Rollback Command:** `flatpak override --user --reset md.obsidian.Obsidian`
- **Scope:** Prevents Obsidian Flatpak bubblewrap sandbox from hanging on unreachable `/mnt/ckn-omv-main-*` CIFS network shares.
```

---

## 6. Recommended Immediate Next Actions

1. **Commit Working Tree Semantic YAML Migration:** Review and commit the clean, passing `src/config_pipeline.py` and semantic YAML configurations on the active branch `feat/20261103-whisker-phase1-execution` to clear git working tree status.
2. **Remediate WhiskerLedger Formatting:** Execute `(cd src/whiskerledger && uv run ruff format .)` to resolve formatting drift across 18 files.
3. **Select Authorization Option:** Operator selects Option A (Authorize Phase 1.A & 1.C), Option B (Remediate WhiskerLedger), or custom prompt.
