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

- Quarantined memory proposal file review API (`/api/v1/proposals`) supporting Markdown proposals under `00.05 AI/12 memory-proposals/`, promotion to `13 memory-logs/`, and append-only JSONL audit logs (`REQ-MEM-03`).
- Two-pane memory proposal review modal in WhiskerDesktop WhiskerWork view featuring proposal summary and source citations in left pane and interactive AI sparring chat in right pane (`REQ-MEM-03`).
- Escalation question bubbling choices with 2-3 discrete options and recommended default resolution in WhiskerWork (`REQ-EXEC-02`).
- Initial canonical project structure scaffolded with Copier.
- Formalized [Product Requirements](version/unreleased/dev/specifications/archive/product-requirements.md) (`docs/version/unreleased/dev/specifications/archive/product-requirements.md`) with 17 binding specifications (REQ-EXEC-01..04, REQ-MEM-01..05, REQ-PRIV-01..04, REQ-HW-01..04) derived from Specification Interview 001.
- Architectural Follow-ups and Trade-off Analyses (`docs/dev/ai/specification-interviews/001/followups/001.md`) for 8 deferred interview questions across execution loops, vault sync, chunking, and privacy compliance.
- Phone audio intake bridge service unit `scripts/audio/whisker-phone-mic.service` and executable bridge script `scripts/audio/phone_mic_bridge.sh` utilizing mDNS host resolution (`tapas-aoi-neko.local`) and PipeWire loopback sink.
- Index policy unit test `test_errata_and_file_of_shame_are_excluded` asserting rejection of errata and invalidated notes in `src/whiskerledger/tests/test_policy.py`.

### Changed

- [Architecture Specification](version/unreleased/dev/specifications/archive/architecture.md) (`docs/version/unreleased/dev/specifications/archive/architecture.md`) updated with asymmetric compute topology (`P01.21.030` server, `P01.21.204`/`P01.21.200` workstation clients, `P01.21.205` mobile controller), memory sync pipeline, and RA 10173 data privacy boundaries.
- Whisker Tasks & Parked Backlog (`docs/dev/ai/tasks.md`) updated with Phase 5 implementation DAG, unblocked Lane E ideas (phone mic audio bridge, Ansible laptop parity), and refreshed 5-Minute Triage Bulletin.
- Ratified all 8 architectural follow-ups in `docs/dev/ai/specification-interviews/001/followups/001.md`.
- Hardened WhiskerLedger index policy in `src/whiskerledger/config/index-policy.yaml` with explicit exclusion rules for `memory/errata/**` and `file-of-shame.md`.
- Applied architectural errata to [Product Requirements](version/unreleased/dev/specifications/archive/product-requirements.md) (`docs/version/unreleased/dev/specifications/archive/product-requirements.md`) (`REQ-EXEC-01` durable SQLite chat history, `REQ-MEM-05` vector exclusion invariant, `REQ-PRIV-02` alphanumeric redaction tokens `VAR_*_001`, `REQ-HW-03` phone hostname `tapas-aoi-neko` and systemd service).
- Updated [Architecture Specification](version/unreleased/dev/specifications/archive/architecture.md) (`docs/version/unreleased/dev/specifications/archive/architecture.md`) with ratified follow-up statuses, alphanumeric redaction tokens, and node naming.
- Updated `docs/dev/ai/tasks.md` closing ratified follow-up micro-decisions.
