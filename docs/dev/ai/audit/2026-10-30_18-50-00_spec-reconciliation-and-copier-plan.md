# Spec Reconciliation & Copier Template Plan (Lane A — Phase 0)

- **Date:** 2026-10-30
- **Auditor / Planner:** Layer 1 Orchestrator
- **Subject:** Canonical Project Structure & Copier Scaffolding Template
- **Governing Brief:** `docs/dev/ai/condom/layer-1/001/002.md`

---

## 1. Spec Reconciliation Findings (A1)

1. **Root directory `[project_name]`:**
   - In canonical tree, `[project_name]` is a descriptive label for the top-level repository workspace root directory, not a nested Python package folder. The Python package root lives in `src/`.
2. **`docs/dev/codebase-configuration-files.md`:**
   - Formally recognized as an integral architecture specification. Reconciled with the tree to describe the Jsonnet/Libsonnet/YAML cascade.
3. **`dev/values/outputs/` directory:**
   - Added to the canonical template to store machine-generated configuration artifacts (`*.json`) consumed by external tools, matching the configuration cascade graph.
4. **Folder conventions:**
   - Documentation directories follow `kebab-case`. Programmatic directories follow `snake_case`.
   - Tool configuration lives in `.config/` per `pi0/config-dir`, invoked via `justfile` recipes.
   - Root strictly excludes `README.md` and `index.*` per Lyra's invariant specification. Documentation index resides in `docs/README.md`.

---

## 2. Copier Template Architecture (A2)

- **Repository Proposal:**
  - Name: `project-template` (JD ID: `41.43`)
  - Target Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.43 project-template`
- **Questions in `copier.yaml`:**
  - `project_name`: Human readable title (e.g. `Whisker`)
  - `project_slug`: Kebab-case directory identifier (`whisker`)
  - `app_id`: Reverse-domain application identifier (e.g. `top.lyra-on.whisker`)
  - `site`: URL endpoint (e.g. `whisker.lyra-on.top`)
  - `synopsis`: Short phrase (e.g. *Whisker? I barely know 'er!*)
  - `description`: Detailed project scope
  - `copyright_holder`: Defaults to `Copyright (c) {{ '%Y' | strftime }} Lyra Phasma <lyraphasma@gmail.com>`
  - `interfaces`: Multiselect — `cli` (always included), `web` (adds `dev/values/constants/text/web/`), `gui` (adds `dev/values/constants/text/gui/`)
  - `license`: Default `MIT`
- **Milestone M1 Plan (Dogfooding):**
  - Once Copier template is committed on branch in `41.43`, generate the initial Whisker skeleton into `41.42 Whisker`.
