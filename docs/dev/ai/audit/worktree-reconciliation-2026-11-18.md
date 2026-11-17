# Worktree Reconciliation & Specification Deduplication Audit

- **Date:** 2026-11-18
- **Auditor:** Sub-Agent 3 (doc-deduplicator)
- **Authority:** Lyra Phasma (Layer 0 Operator & DPO)
- **Primary Working Directory:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker`
- **Current Git Branch:** `feat/20261103-whisker-phase1-execution`
- **Target Git Branch:** `main`

---

## 1. Executive Summary

This audit records the complete reconciliation of Git worktrees, branches, and architectural specifications across the Whisker repository. Prior to this pass, specification prose was fragmented across overlapping legacy documents (`architecture.md`, `product-requirements.md`, `ui-whiskertalk-whiskerwork.md`, `foldher-engine.md`, `deployment/cloudflare-pages.md`) and a redundant file copy (`MASTER-SPEC (copy 1).md`).

Through this execution pass:
1. All architectural requirements, schemas, and contracts were consolidated into the 6 ratified Domain Specifications (`sync-and-storage.md`, `jhds-jdexer-foldher.md`, `whiskerfleet-and-hosts.md`, `whiskerdesktop-mobile-apps.md`, `life-management-suite.md`, `security-verma-and-web.md`).
2. Redundant files (`foldher-engine.md` and `MASTER-SPEC (copy 1).md`) were eliminated without data loss.
3. Superseded legacy specifications were safely archived to `docs/version/unreleased/dev/specifications/archive/` with a compliant index `README.md`.
4. `mkdocs.yml` navigation was updated to list the unified domain suite cleanly under Specifications.
5. `dev/scripts/py/compile_specs.py` was enhanced to generate Python-Markdown / MkDocs-compliant anchor slugs, compiling `MASTER-SPEC.md` (9 source files, 113 sections) with zero broken internal anchor links.
6. Documentation build pipeline (`just docs`) was validated returning exit code 0.
7. Working tree security was validated via `gitleaks dir .` with zero leaks.

---

## 2. Worktree & Branch Reconciliation

### 2.1 Worktree Survey
A full audit of active Git worktrees was performed via `git worktree list`:

| Worktree Path | Active Branch | Head Commit | Purpose & State |
| :--- | :--- | :--- | :--- |
| `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker` | `feat/20261103-whisker-phase1-execution` | `8b23c89` | Primary active development tree containing 10 Phase 1 execution commits (Phase 5.EXEC headless core, JDexer decouple, YAML config pipeline, PII redactor, UI specifications). |
| `/home/lyra/orca/workspaces/41.42 Whisker/wave1-specs-and-pebble` | `wave1-specs-and-pebble` | `22f08fa` | Sibling Orca workspace focused on Wave 1 specification drafting and Pebble Recall clinical extraction. |

### 2.2 Cross-Worktree Parity Audit
A recursive file comparison between the two worktrees confirmed:
- `dev/scripts/py/compile_specs.py`: Identical across both worktrees prior to enhancement.
- `docs/dev/ai/audit/p01-creative-areas-recon.md`: Identical across both worktrees.
- `docs/version/unreleased/dev/specifications/pebble-recall-clinical.md`: Identical across both worktrees.
- `justfile`: Sibling worktree was missing recent `specs` and `docs` recipes present on `feat/20261103-whisker-phase1-execution`.

Branch relationship: `feat/20261103-whisker-phase1-execution` is a direct descendant of `22f08fa` (the head of `main` and `wave1-specs-and-pebble`), containing all unified Phase 1 deliverables ready for fast-forward or explicit commit staging to `main`.

---

## 3. Specification Deduplication & Consolidation Matrix

### 3.1 `foldher-engine.md` Consolidation
`foldher-engine.md` was fully merged into `docs/version/unreleased/dev/specifications/jhds-jdexer-foldher.md` (Domain Specification 2):
- **Core Axioms:** Declarative invariance, generics first, zero-babysitting non-interactive contract, atomic transactions, and separation of concerns.
- **Formal Schema:** Complete Draft 2020-12 `foldher.schema.json` definition for nodes, variables, features, and presets.
- **Feature Flag Matrix:** Standard capability keys (`docs`, `api`, `frontend`, `tests`, `docker`, `ci`, `hardware`, `agent`, `just`) and AST condition evaluation syntax.
- **Headless Execution Contract:** 4-phase non-interactive pipeline for `lyra project init`, Copier integration, atomic rollback engine with transaction journaling, and standard exit codes (0–4).
- **Verification Test Cases:** TC-SCHEMA-01 through TC-PERM-06.
- **Removal:** `docs/version/unreleased/dev/specifications/foldher-engine.md` was deleted after consolidation.

### 3.2 Elimination of Invalid Duplicates
- `docs/version/unreleased/dev/specifications/MASTER-SPEC (copy 1).md` was identified as an uncompiled artifact and deleted.

### 3.3 Consolidation of Legacy Prose into 6 Unified Domain Specifications

| Legacy Source Module | Superseded Sections | Target Unified Domain Specification | Consolidated Invariants & Contracts |
| :--- | :--- | :--- | :--- |
| `architecture.md` §3, `product-requirements.md` | Compute architecture, storage drives, REQ-HW-01, REQ-HW-02, REQ-MEM-02 | **Domain 1: Sync & Storage (`sync-and-storage.md`)** | `030` NVMe/HDD storage allocation, Docker JSON log rotation, journald limits, asymmetric compute split, hybrid search (SQLite FTS5 + Qdrant RRF), and offline WAL queue. |
| `architecture.md` §1 & §4, `product-requirements.md` | Invariants, Markdown source of truth, REQ-MEM-01, REQ-MEM-05, foldher-engine | **Domain 2: JHdS, JDexer & FoldHer (`jhds-jdexer-foldher.md`)** | Obsidian Markdown source of truth, frontmatter metadata contract, append-only memory logs, `14 file-of-shame` vector exclusion, and complete FoldHer engine schema/CLI contract. |
| `architecture.md` §3 & §6, `product-requirements.md` | Host topology, agent hierarchy, REQ-HW-03, REQ-HW-04, REQ-EXEC-03 | **Domain 3: WhiskerFleet & Hosts (`whiskerfleet-and-hosts.md`)** | chezmoi vs. Ansible division, dual-monitor map, PipeWire phone mic bridge (`phone-mic.service`), Ansible pre-execution snapshots, and 5-layer agent execution hierarchy with host concurrency limits. |
| `architecture.md` §2, `ui-whiskertalk-whiskerwork.md`, `product-requirements.md` | WhiskerTalk/WhiskerWork UI, REQ-EXEC-01, REQ-EXEC-02, REQ-EXEC-04, REQ-MEM-03, REQ-MEM-04 | **Domain 4: WhiskerDesktop & Mobile (`whiskerdesktop-mobile-apps.md`)** | Castlabs Electron shell, embedded IDE, WhiskerTalk SSE streaming chat with Claude/Gemini failover, WhiskerWork 5-column Kanban, question bubbling UI, quarantined proposal modal, and 5-minute triage bulletin. |
| `architecture.md`, `pebble-recall-clinical.md`, `product-requirements.md` | Life admin, clinical port, job alerts, homework | **Domain 5: Life-Management Suite (`life-management-suite.md`)** | MariBank receipt parsing, ₱0 cooling vault, Pebble Recall clinical pre-visit summary & XeLaTeX psychiatrist packet, 3-notch job queue, and LaTeX homework assistant. |
| `architecture.md` §5, `product-requirements.md`, `deployment/cloudflare-pages.md` | Privacy architecture, REQ-PRIV-01..04, Cloudflare Pages | **Domain 6: Security, Verma & Web (`security-verma-and-web.md`)** | Tri-system boundary isolation (P01/K11/R41), pre-flight alphanumeric PII redactor (`VAR_*_001`), atomic tombstone erasure, Docker `internal: true` isolation, Authentik SSO, Verma secrets manager, and Cloudflare Pages static hosting pipeline. |

### 3.4 Archive Structure
Superseded documents were moved to `docs/version/unreleased/dev/specifications/archive/`:
- `docs/version/unreleased/dev/specifications/archive/architecture.md`
- `docs/version/unreleased/dev/specifications/archive/product-requirements.md`
- `docs/version/unreleased/dev/specifications/archive/ui-whiskertalk-whiskerwork.md`
- `docs/version/unreleased/dev/specifications/archive/README.md` (mandatory index compliant with Lyra workspace hygiene standards)

---

## 4. Documentation Site & Compilation Verification

### 4.1 Navigation Unification (`mkdocs.yml`)
`mkdocs.yml` was updated to present the unified specification suite cleanly under `Specifications`:
- Overview: `version/unreleased/dev/specifications/README.md`
- Master Specification: `version/unreleased/dev/specifications/MASTER-SPEC.md`
- Domain 1 - Sync & Storage: `version/unreleased/dev/specifications/sync-and-storage.md`
- Domain 2 - JHdS, JDexer & FoldHer: `version/unreleased/dev/specifications/jhds-jdexer-foldher.md`
- Domain 3 - WhiskerFleet & Hosts: `version/unreleased/dev/specifications/whiskerfleet-and-hosts.md`
- Domain 4 - WhiskerDesktop & Mobile: `version/unreleased/dev/specifications/whiskerdesktop-mobile-apps.md`
- Domain 5 - Life Management Suite: `version/unreleased/dev/specifications/life-management-suite.md`
- Domain 6 - Security, Verma & Web: `version/unreleased/dev/specifications/security-verma-and-web.md`
- Auxiliary & Foundation: `pebble-recall-clinical.md`, `foundation-decisions.md`, `design-system-m3.md`
- Subdirectories: `contracts/`, `deployment/`, `deferred/`

### 4.2 Spec Compiler Enhancement (`compile_specs.py`)
`dev/scripts/py/compile_specs.py` was updated to utilize Python-Markdown's native slugify engine (`markdown.extensions.toc.slugify`) with graceful regex fallback. This resolved 41 heading anchor mismatches, ensuring all internal Table of Contents links in `MASTER-SPEC.md` navigate accurately to their target sections.

Execution Metrics:
- Sources compiled: 9 markdown documents.
- Sections indexed: 113 headings.
- Routing Table validation: 100% line number precision verified programmatically against generated output.
- Build Status: `just docs` executes successfully with exit code 0.

---

## 5. Security & Hygiene Verification

- **Gitleaks Compliance:** Executed `gitleaks dir .` with **0 leaks detected**.
- **Workspace Hygiene:** Absolute no-word-wrapping policy strictly maintained across all modified Markdown, YAML, and Python files.
- **Git Staging Protocol:** Explicit path staging enforced; no `git add .` or `git add -A` executed.
