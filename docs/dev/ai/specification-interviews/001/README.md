# Specification Interview 001

- **Interviewee:** Lyra Phasma
- **Interviewer:** Claude (Layer 0 chatbot / Antigravity Layer 1 orchestrator)
- **Date Written:** 2026-10-26 (Original L0), Updated 2026-10-30 (L1 Brief)
- **Status:** Baseline Established; Pending Followups Batch Approval

---

## 1. Initial Q&A (from Layer 0 Prompt `001.md`)

> **Q:** Also, what does “restored” mean to you? Restored to what, a past state when things felt in order, or a new state that never quite existed? Those lead to pretty different projects. :3
>
> **Lyra:** The latter.

---

## 2. Resolved Decisions (October 30, 2026)

| # | Topic | Decision |
| :-: | :--- | :--- |
| 1 | Gitignore syntax | Fix bug where `**/t*` eats half project (`tests/`, `templates/`, `tasks.md`, `tmp`). Replace with `**/t` and `**/t.*`. |
| 2 | Path to AI documentation | `docs/dev/ai/` canonical everywhere (not `docs/ai/`). |
| 3 | Project Tree reconciliation | Updated tree in `002.md` wins over legacy config doc. Adds `.config/`, `dev/templates/config/`, `dev/values/dependencies/`, `dev/values/dependents/`, `src/values/`, `src/__init__.py`. |
| 4 | WhDaml Definition | WhiskerDaml: rudimentary Python parser for YAML structure spec + feature flags (CLI vs Full App toggling dirs). |
| 5 | Execution Safety & Sequence | Cleanup runs read-only first. Phase 0 plans approved in single batch before write access on branches. |
| 6 | Canonical Source of Truth | **JDex is canonical.** Personal Context is a generated view of it. |
| 7 | Structure Invariance | Canonical project structure and Keep a Changelog are non-negotiable for Lyra's own projects. Never touch foreign/collaborator structures. |
| 8 | Tiering of Backlog & Fixes | "To Fix" issues (Obsidian Flatpak, phone mic, syntax highlight) are read-only diagnostics + Tier M proposals. "Unfettered Ideas" are parked in `tasks.md` (catalog only, no actions). |
| 9 | Export Redaction Tiers | Public, Personal, Never-Export. Default export to chatbots is public-only. |
| 10 | Orchestration Evaluation | Evaluate orchestration methods on: (a) Babysitting frequency (human interventions) and (b) Handoff note quality. |
| 11 | Project Scaffolding Engine | **Copier** confirmed as scaffolding tool. |
| 12 | Definition of Done | Steps 0 to 4 done very thoroughly, subject to Step 4 gate approval. |

---

## 3. Active Follow-ups

All active follow-up questions from Phase 0 are recorded in `followups/001.md`.
