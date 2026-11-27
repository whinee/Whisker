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

- Refero design system specification in `docs/version/unreleased/dev/specifications/refero-design-system.md` synthesizing execution health KPI strips (n8n analytics), agent fleet inventory 2x2 grid (Parallel platform), and execution filter/inspector flow (n8n flow #9539/#9522) into Lyra's blurple theme and Antislop UI rules.

- Ideas Bin pin for Kanban cards: `KanbanCard`, `KanbanCardCreate`, and `KanbanCardUpdate` gain `category` and `is_pinned`, persisted in `src/core/database.py` and returned by the work task routes (`SRC-010-63`).
- `POST /api/v1/work/voice-inbox/process` transcribes one memo, persists its pinned Ideas Bin card to Kanban, and returns the card (`SRC-010-63`). Desktop bridge `processVoiceMemo` and IPC `whisker:api:work:voice-inbox:process` expose it.
- Alembic migration `3d8f6a2c9e15` adding nullable `category` and `is_pinned` (default false) to `kanban_cards` (`SRC-010-63`).
- `VoiceMemoProposal.to_kanban_card()` in `src/life/voice_inbox.py` builds a pinned `ideas_bin` backlog card from a voice memo (`SRC-010-63`).
- WhiskerWork Ideas Bin shelf in `desktop/src/renderer/scripts/work-view.js` showing pinned memos with timestamp, source path, and a convert-to-backlog button that clears `is_pinned` (`SRC-010-63`).
- Tri-system boundary warning banner in `desktop/src/renderer/scripts/work-view.js` shown on a 403 containing `override_until_session_close`, with an "Authorize Session Override" button and dismiss control (`REQ-PRIV-01`).
- Tri-system boundary status and session override routes `GET /api/v1/system/boundary`, `POST /api/v1/system/override`, and `DELETE /api/v1/system/override` backed by `BoundaryGuard` (`REQ-PRIV-01`).
- Desktop bridge methods `getBoundaryStatus` and `setBoundaryOverride`, IPC channels `whisker:api:system:boundary:get` and `whisker:api:system:boundary:override`, and matching preload exposure under `whiskerDesktop.api.system` (`REQ-PRIV-01`).
- `CalDAVCalendarProvider` in `src/life/calendar_sync.py` implementing fetch, create, update, and delete over WebDAV REPORT and PUT/DELETE with httpx, with iCalendar VEVENT parsing and generation (`SRC-010-28`).
- Firewall allowlist application script `deploy/infra/firewall/apply-with-rollback.sh` with 60-second `systemd-run --on-active=60` deadman rollback timer (`SEC-01`, `10babc5`).
- SSE streaming chat endpoint `POST /api/v1/chat/stream` with transparent model failover from `lyra-claude-premium` to `lyra-gemini-premium` on HTTP 429 (`UI-TALK-01`, `d450a05`).
- WhiskerTalk chat interface in `desktop/src/renderer/scripts/chat-view.js` with SSE chunk streaming, conversational branching, and active failover pill (`UI-TALK-01`, `65ceaae`).
- WhiskerWork Kanban task board in `desktop/src/renderer/scripts/work-view.js` with bubbled query resolution cards, proposal review modal, and backup throttle control (`UI-WORK-01`, `e6a7c34`).
- WhiskerMusic dislike-aware play tracking, staging queue, and EasyEffects auto-switcher in `src/music/` and `desktop/src/renderer/scripts/music-view.js` (`DESK-05`, `4b99b23`, `e8c26dd`).
- Clean-room Pebble Recall clinical port (`src/clinical/`) with mood, sleep, and medication adherence logging, pre-visit summary card, and XeLaTeX packet generation (`LIFE-03A`, `a23d635`).
- MariBank-first impulse-buy cooling-off vault and anti-bypass guard rejecting direct task completion without cooldown verification (`src/finance/cooling_off.py`, `2312ca3`, `d362ff7`).
- Conflict triage card model (`TriageCard`) with Keep 204, Keep 200, and Merge with AI actions, plus reciprocal rank fusion (RRF k=60) hybrid vector/FTS5 retrieval module (`SYNC-03`, `e8909e1`).
- WhiskerMobile SvelteKit 5 + Capacitor offline storage bridge, hibi editor, FLAC player, and offline SQLite WAL reconciliation (`MOB-03`, `8f74e7f`).
- 6-month client review card scanner and database migration adding review card title (`CARD-01`, `02b4830`).
- Headless `whisker serve` API server launcher reading mode 600 key from `~/.config/whisker/api-key` (`baf44f6`).
- Clinical visit packet endpoints `POST /api/v1/clinical/visit-packet/generate` and `GET /api/v1/clinical/visit-packet/{visit_id}/pdf` that compile the psychiatrist packet with `latexmk -xelatex` and return the PDF (SPEC-SWEEP-01).
- Backup status endpoint `GET /api/v1/backup/status` reporting mode, governor action, user idle time, and load ratio (SPEC-SWEEP-01).
- Backup throttle `POST /api/v1/backup/throttle` alias for the existing `PUT` route (SPEC-SWEEP-01).
- Client review scan endpoints `POST /api/v1/backup/review-scan` and `POST /api/v1/work/client-reviews/scan` that create 6-month review cards from restic snapshots (SPEC-SWEEP-01).
- Desktop IPC handles and preload methods `generatePacketPdf`, `getBackupStatus`, and `triggerReviewScan` for the new routes (SPEC-SWEEP-01).
- Clinical routes return 503 instead of an AttributeError when the clinical service is not attached, and the core app now attaches the clinical service and maps `AntiGuiltViolationError` to HTTP 422 (SPEC-SWEEP-01).
- Quarantined memory proposal file review API (`/api/v1/proposals`) supporting Markdown proposals under `00.05 AI/12 memory-proposals/`, promotion to `13 memory-logs/`, and append-only JSONL audit logs (`REQ-MEM-03`).
- Two-pane memory proposal review modal in WhiskerDesktop WhiskerWork view featuring proposal summary and source citations in left pane and interactive AI sparring chat in right pane (`REQ-MEM-03`).
- Escalation question bubbling choices with 2-3 discrete options and recommended default resolution in WhiskerWork (`REQ-EXEC-02`).
- Initial canonical project structure scaffolded with Copier.
- Formalized [Product Requirements](version/unreleased/dev/specifications/archive/product-requirements.md) (`docs/version/unreleased/dev/specifications/archive/product-requirements.md`) with 17 binding specifications (REQ-EXEC-01..04, REQ-MEM-01..05, REQ-PRIV-01..04, REQ-HW-01..04) derived from Specification Interview 001.
- Architectural Follow-ups and Trade-off Analyses (`docs/dev/ai/specification-interviews/001/followups/001.md`) for 8 deferred interview questions across execution loops, vault sync, chunking, and privacy compliance.
- Phone audio intake bridge service unit `scripts/audio/whisker-phone-mic.service` and executable bridge script `scripts/audio/phone_mic_bridge.sh` utilizing mDNS host resolution (`tapas-aoi-neko.local`) and PipeWire loopback sink.
- Index policy unit test `test_errata_and_file_of_shame_are_excluded` asserting rejection of errata and invalidated notes in `src/whiskerledger/tests/test_policy.py`.

### Changed

- WhiskerLedger `LexicalStore` (`src/whiskerledger/src/whiskerledger/storage.py`) runs on a standalone async SQLAlchemy engine (`sqlite+aiosqlite`, `NullPool`) with `a_*` coroutines. The sync methods keep their names and wrap the async code. Adds `sqlalchemy` and `aiosqlite` to the whiskerledger package (`src/whiskerledger/pyproject.toml`). No import from `whisker.db`, so the package stays decoupled. Completes the `LexicalStore` item of tasks.md §7.
- `mkdocs.yml` sets `exclude_docs: dev/ai/`, so internal agent notes no longer build into the static site. The 94 tracked `site/dev/ai/` pages were removed with `git rm`.
- [Architecture Specification](version/unreleased/dev/specifications/archive/architecture.md) (`docs/version/unreleased/dev/specifications/archive/architecture.md`) updated with asymmetric compute topology (`P01.21.030` server, `P01.21.204`/`P01.21.200` workstation clients, `P01.21.205` mobile controller), memory sync pipeline, and RA 10173 data privacy boundaries.
- Whisker Tasks & Parked Backlog (`docs/dev/ai/tasks.md`) updated with Phase 5 implementation DAG, unblocked Lane E ideas (phone mic audio bridge, Ansible laptop parity), and refreshed 5-Minute Triage Bulletin.
- Ratified all 8 architectural follow-ups in `docs/dev/ai/specification-interviews/001/followups/001.md`.
- Hardened WhiskerLedger index policy in `src/whiskerledger/config/index-policy.yaml` with explicit exclusion rules for `memory/errata/**` and `file-of-shame.md`.
- Applied architectural errata to [Product Requirements](version/unreleased/dev/specifications/archive/product-requirements.md) (`docs/version/unreleased/dev/specifications/archive/product-requirements.md`) (`REQ-EXEC-01` durable SQLite chat history, `REQ-MEM-05` vector exclusion invariant, `REQ-PRIV-02` alphanumeric redaction tokens `VAR_*_001`, `REQ-HW-03` phone hostname `tapas-aoi-neko` and systemd service).
- Updated [Architecture Specification](version/unreleased/dev/specifications/archive/architecture.md) (`docs/version/unreleased/dev/specifications/archive/architecture.md`) with ratified follow-up statuses, alphanumeric redaction tokens, and node naming.
- Updated `docs/dev/ai/tasks.md` closing ratified follow-up micro-decisions.

### Fixed

- Stage 1 and Stage 2 post-crash reconciliation on `main`: resolved 26 modified pre-crash files across desktop UI, clinical backend, core database engine, and music downloader.
- Reconciled `SPONSORBLOCK_CATEGORIES` (`intro,outro,music_offtopic`), `TARGET_205_PATH` (`/storage/emulated/0/systems/Music`), and timeout-guarded SSH commands across `src/music/` and `tests/test_music.py`.
- Reconciled bytecode awaitable inspection in `src/db/engine.py` by narrowing caught exception types, and simplified nested `if` conditions in `src/music/easyeffects.py`.
- Codified Invariant #0 Cartesian Zero-Trust across MASTER-SPEC, foundation decisions, project context handoff, and Personal Context (`CORE-ALWAYS.md` maintaining <1,200 token budget).
- Verified and tracked complete Stage 1 mega-dump (`020-mega-dump-2026-11-18.md`) and specification interview archives (`005-complete-archive.md`) via explicit `.gitignore` rules while preserving `site/` exclusion in `mkdocs.yml`.
- Remediated 58 adversarial audit findings from Red Team R1 across 7 domains with disjoint Green Team ownership on `main`: Core/DB/CLI (C-01..C-07), Desktop UI (D-01..D-09), Music/Audio (M-01..M-06), Backend Services (B-01..B-05), JDexer/FoldHer (J-01..J-04, F-01..F-04), WhiskerFleet/Verma (WF-01..WF-05, V-01..V-05), and Docs/Personal Context (DC-01..DC-09).
- Remediated holistic red-team audit findings (HOL-189 through HOL-203), eradicating forbidden unicode em-dash characters across system specifications, enforcing absolute no-word-wrapping, validating Keep a Changelog v1.1.0 unreleased structure, and verifying MkDocs navigation integrity.
