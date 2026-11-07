# Whisker Version 0.1.0 Documentation Snapshot

**Release:** 0.1.0  
**Status:** Released Milestone  
**License:** GNU Affero General Public License v3.0 or later (AGPL-3.0-or-later)  
**Changelog Reference:** [docs/CHANGELOG.md](../../CHANGELOG.md#010---2026-11-03)

---

## 1. Overview of Release 0.1.0

Version 0.1.0 represents the stabilized foundational milestone for Whisker. This release establishes the project skeleton, developer environment standards, standalone personal AI memory services, and authoritative documentation triads.

## 2. Key Capabilities and Milestones

- **Standalone WhiskerLedger Package (`src/whiskerledger/`):** Implementation of the standalone AGPL-3.0 personal AI memory service featuring FastAPI REST endpoints, Qdrant vector storage integration, TEI embedding pipelines, and proposal-based memory staging under RA 10173 data privacy boundaries.
- **Deterministic Configuration Pipeline (`src/config_pipeline.py`):** Schema-validated configuration compilation engine rendering runtime YAML/JSON configs from canonical templates and environment overlays without circular dependencies.
- **Reproducible Python Toolchain:** Implementation of `.direnvrc.uv` and `.envrc` utilizing `uv` for reproducible, isolated virtual environments and lockfile synchronization.
- **Architectural Contracts and Design Baseline:** Authoring of the WhiskerDex P01 Frontmatter Contract v1.0.0, Material Design 3 design system tokens, and Cloudflare Pages deployment workflows.

## 3. Related Documentation

- **[Unreleased Working Drafts (`../unreleased/`)](../unreleased/README.md):** Active specifications and features evolving beyond the 0.1.0 baseline.
- **[Changelog (`../../CHANGELOG.md`)](../../CHANGELOG.md):** Detailed list of added, changed, and fixed features in this release.
