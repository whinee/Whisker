<h1 align="center" style="font-weight: bold">
    Changelog
</h1>

This software uses [Semantic Versioning v2.0.0](https://semver.org/spec/v2.0.0.html). This changelog is based on [keepachangelog.com v1.1.0](https://keepachangelog.com/en/1.1.0/).

**Types of Changes**

- `Added` for new features.
- `Changed` for changes in existing functionality.
- `Deprecated` for soon-to-be removed features.
- `Removed` for now removed features.
- `Fixed` for any bug fixes.
- `Security` in case of vulnerabilities.

## [Unreleased]

### Added

- Initial canonical project structure scaffolded with Copier.
- Formalized Product Requirements (`docs/version/unreleased/dev/specifications/product-requirements.md`) with 17 binding specifications (REQ-EXEC-01..04, REQ-MEM-01..05, REQ-PRIV-01..04, REQ-HW-01..04) derived from Specification Interview 001.
- Architectural Follow-ups and Trade-off Analyses (`docs/dev/ai/specification-interviews/001/followups/001.md`) for 8 deferred interview questions across execution loops, vault sync, chunking, and privacy compliance.

### Changed

- Architecture Specification (`docs/version/unreleased/dev/specifications/architecture.md`) updated with asymmetric compute topology (`P01.21.030` server, `P01.21.204`/`P01.21.200` workstation clients, `P01.21.205` mobile controller), memory sync pipeline, and RA 10173 data privacy boundaries.
- Whisker Tasks & Parked Backlog (`docs/dev/ai/tasks.md`) updated with Phase 5 implementation DAG, unblocked Lane E ideas (phone mic audio bridge, Ansible laptop parity), and refreshed 5-Minute Triage Bulletin.
