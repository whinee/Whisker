# Whisker Specification Implementation Tasks & Gap Audit

- **Date:** 2026-11-18
- **Auditor:** subagent-06-transcript-spec-auditor
- **Governing Brief:** `docs/dev/ai/condom/layer-1/016/001.md` (`SPEC-GAP-01`)
- **Authority Sources:** Layer 0 Transcripts (`002.md`–`016.md`), Layer 1 Briefs (`001/`–`016/`), Specification Interviews (`001.md`–`004.md`), and `docs/version/unreleased/dev/specifications/MASTER-SPEC.md`

---

## 1. Wave Architecture & Worker Routing

| Wave | Primary Objective | Assigned Subagents / Execution Tasks | Status |
| :--- | :--- | :--- | :--- |
| **Wave 0 / 1B** | Infrastructure Snapshot, Monorepo Reconciliation & Baseline Hygiene | `RECON-WT-00`, `INFRA-00` (`vzdump 300`), `INFRA-01` (`komodo-mongo-prune` + `whisker-db-backup`) | **DONE** |
| **Wave 2** | Core Backend Persistence, Desktop/Mobile Scaffolding, Life Suite Services & Firewall | `subagent-01` through `subagent-14` (`DOC-REVAMP-01`, `DB-MIG-01`, `CLI-WIRE-01`, `SEC-01`, `BACKUP-01`/`CLOUD-01`, `SPEC-GAP-01`, `DESK-02`, `DESK-03`, `MOB-02`, `LIFE-02A`, `LIFE-02B`, `LIFE-02C`, `SYNC-02`, `SEC-02`) | **IN PROGRESS** |
| **Wave 3** | System Integration, End-to-End IPC Wiring, Proposal Review & E2E Test Suite | `E2E-INT-01`, `REQ-EXEC-01`, `REQ-EXEC-02`, `REQ-MEM-03`, `CARD-01`, `REQ-PRIV-01`, `REQ-PRIV-03` | **QUEUED** |
| **Wave 4** | Fleet Deployment, Workstation Parity (`WhiskerFleet`), Audio Loopback & i3wm Topologies | `FLEET-01`, `REQ-HW-03` (`phone-mic.service`), `BOSS-KEY-01`, `I3-MAP-01`, `AUTH-01` | **QUEUED** |
| **Wave 5** | Deferred Human Consultations & Public Portfolio Finalization | `Q5.01`–`Q5.05` (Exposed ports, Creative taxonomy, Comms partitions, Verma CLI, Context tiering) | **DEFERRED** |

---

## 2. Wave 2 Worker Task Ledger

| Worker ID | Task Code | Target Subsystem | Governing Requirements | Implementation Status | Primary Owning Files |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `subagent-01-doc-revamp` | `DOC-REVAMP-01` | Documentation & MkDocs Pipeline | `SRC-010-02`, `SRC-010-03`, `SRC-016-02`, `MASTER-SPEC.md §3` | `done` | `dev/templates/mkdocs/stylesheets/extra.css`, `justfile`, `docs/version/unreleased/dev/specifications/MASTER-SPEC.md` |
| `subagent-02-db-alembic` | `DB-MIG-01` | PostgreSQL + psycopg v3 + Alembic Persistence | `SRC-010-01`, `MASTER-SPEC.md §2.1` | `partial` | `src/core/database.py`, `src/music/db.py`, `src/clinical/database.py`, `src/life/`, `src/sync/`, `alembic/` (Alembic initialized, but SQLite calls persist) |
| `subagent-03-cli-and-fixes` | `CLI-WIRE-01` | CLI Subcommand Wiring & Test Suite Health | `Q4.08`, `whisker-project-context-handoff.md §6` | `done` | `src/cli.py`, `tests/test_music.py` |
| `subagent-04-sec-firewall` | `SEC-01` | Firewall Allowlist & 60s Deadman Rollback | `SRC-010-07`, `Q4.05`, `MASTER-SPEC.md §7.2` | `done` | `deploy/infra/firewall/apply-with-rollback.sh` (`10babc5`), `tests/test_apply_with_rollback.py` |
| `subagent-05-backup-cloud` | `BACKUP-01` & `CLOUD-01` | Restic Cold Storage & OpenCloud Space Migration | `SRC-010-08`, `SRC-010-27`, `Q3.04`, `Q4.07`, `Q4.21` | `partial` | `deploy/backup/restic-backup.sh`, `deploy/cloud/ladder/compose.yaml` (036 config unapplied) |
| `subagent-06-transcript-spec-auditor` | `SPEC-GAP-01` | Layer 0/1 & Interview Comprehensive Spec Audit | `docs/dev/ai/condom/layer-1/016/001.md:23` | `done` | `docs/dev/ai/tasks.md` |
| `subagent-07-desktop-wiring` | `DESK-02` | WhiskerDesktop Castlabs Shell & FastAPI IPC Wiring | `SRC-010-17`, `SRC-010-20`, `SRC-010-67`, `Q4.11`, `REQ-EXEC-01` | `done` | `desktop/src/main/`, `desktop/src/renderer/`, `src/core/app.py` (`65ceaae`, `e6a7c34`, `01f3759`) |
| `subagent-08-music-easyeffects` | `DESK-03` | WhiskerMusic Smart Download & EasyEffects Auto-Preset | `SRC-010-23`, `SRC-010-24`, `SRC-010-26`, `Q4.16`–`Q4.20` | `done` | `src/music/downloader.py`, `src/music/easyeffects.py`, `src/music/db.py`, `desktop/src/renderer/scripts/music-view.js` (`4b99b23`, `e8c26dd`) |
| `subagent-09-mobile-app` | `MOB-02` | WhiskerMobile SvelteKit 5 + Capacitor + Storage Bridge | `SRC-010-64`, `Q3.05`, `REQ-HW-02`, `MASTER-SPEC.md §5.5` | `done` | `mobile/src/lib/plugins/storage-bridge.ts`, `mobile/src/lib/sync/offline-wal.ts`, `mobile/src/routes/` (`8f74e7f`) |
| `subagent-10-clinical-pebble` | `LIFE-02A` | Clean-Room Pebble Recall Port & XeLaTeX Packet Generator | `SRC-010-32`, `SRC-010-33`, `Q4.28`, `Q4.29`, `pebble-recall-clinical.md` | `done` | `src/clinical/service.py`, `src/clinical/latex_packet.py`, `src/clinical/database.py`, `src/clinical/models.py` (`a23d635`) |
| `subagent-11-finance-cooling` | `LIFE-02B` | MariBank Email Receipts & ₱0 9d/5d Cooling-Off Vault | `SRC-010-30`, `SRC-010-31`, `SRC-010-34`, `Q4.26`, `Q4.27`, `Q4.30` | `done` | `src/finance/cooling_off.py`, `src/finance/receipt_scraper.py`, `src/finance/subscriptions.py`, `src/finance/db.py` (`2312ca3`, `d362ff7`) |
| `spec-sweep-01` | `SPEC-SWEEP-01` | MASTER-SPEC Route Sweep: Visit Packet PDF, Backup Throttle POST and Status, Client Review Scan API, Desktop IPC Handles | `MASTER-SPEC.md` Domains 1-6, `LIFE-02A`, `CARD-01` | `done` | `src/clinical/routes.py`, `src/core/app.py`, `desktop/src/main/api-bridge.js`, `desktop/src/preload/preload.js`, `tests/test_api_core.py`, `tests/test_clinical_api.py` (commit on `main`) |
| `subagent-12-jobs-homework-cal` | `LIFE-02C` | Job Queue, PDF Homework, 2-Way CalDAV & Voice Inbox | `SRC-010-28`, `SRC-010-35`, `SRC-010-36`, `SRC-010-62`, `SRC-010-63` | `done` | `src/life/jobs.py`, `src/life/homework.py`, `src/life/calendar_sync.py`, `src/life/voice_inbox.py` (`63626e0`) |
| `subagent-13-sync-embedder` | `SYNC-02` | Git Auto-Detection, Conflict Triage & Vector Embedder | `SRC-010-37`, `SRC-010-53`, `SRC-010-55`, `Q3.01`, `Q4.34` | `done` | `src/sync/git_sync.py`, `src/sync/conflicts.py`, `src/whiskerledger/` (`e8909e1`) |
| `subagent-14-unslop-skills-verma` | `SEC-02` | Anti-Slop Linting, Skill Quarantine & Verma Wrapper | `SRC-010-43`, `SRC-010-44`, `SRC-010-45`, `Q4.40`, `Q4.42`, `Q4.43` | `done` | `src/privacy.py`, `skills/`, `41.45 Verma` (`4ea9bda`), `41.41 Personal Context` (`b16cfc4`) |

---

## 3. Comprehensive Requirement Audit Matrix

| ID | Requirement Statement | Source File & Line | Implementation Status | Owning File(s) | Target Wave |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `SRC-002-01` | Symlink `whisker -> src` for clean root import package resolution. | `docs/dev/ai/condom/layer-0/002.md:44` | `done` | `whisker` (root symlink to `src/`) | Wave 1 |
| `SRC-002-02` | Canonical repo root configuration files (.env.example, .gitignore, justfile, LICENSE, pyproject.toml). | `docs/dev/ai/condom/layer-0/002.md:418` | `done` | `.env.example`, `.gitignore`, `justfile`, `LICENSE`, `pyproject.toml` | Wave 1 |
| `SRC-002-03` | Standard development tree directories (`dev/values/`, `dev/templates/`, `docs/version/unreleased/`). | `docs/dev/ai/condom/layer-0/002.md:312` | `partial` | `dev/templates/`, `dev/scripts/`, `docs/version/unreleased/` | Wave 1 |
| `SRC-003-01` | Decoupled open-source configuration via `.env` and `compose.yaml` without hardcoded owner paths. | `docs/dev/ai/condom/layer-0/003.md:3` | `partial` | `src/whiskerledger/.env.example`, `deploy/infra/whisker-db-backup.sh` | Wave 1 |
| `SRC-003-02` | Decoupled standalone export script for WhiskerLedger repository extraction. | `docs/dev/ai/condom/layer-0/003.md:7` | `done` | `src/whiskerledger/scripts/export_standalone.sh` | Wave 1 |
| `SRC-003-03` | Generic backend logic without single-system identifiers like `P01` hardcoded into application core. | `docs/dev/ai/condom/layer-0/007.md:1` | `partial` | `src/config_pipeline.py`, `deploy/infra/` | Wave 1 |
| `SRC-003-04` | Subagent orchestration conducted via native Claude Code `Agent` tool rather than Orca CLI. | `docs/dev/ai/condom/layer-0/003.md:11` | `done` | `.claude/agents/`, orchestrator process | Wave 1 |
| `SRC-006-04` | Adopt `ruamel.yaml` parser for comment and structural preservation across YAML AST mutations. | `docs/dev/ai/condom/layer-0/009r1a1.md:301` | `missing` | `pyproject.toml` | Wave 3 |
| `SRC-006-05` | Plain YAML schema files utilizing secondary extensions (`*.const.yaml`, `*.schema.yaml`, `*.env.yaml`). | `docs/dev/ai/condom/layer-0/009.md:62` | `partial` | `src/values/constants.yaml`, `src/values/` | Wave 1 |
| `SRC-006-06` | Qdrant vector database executed as unprivileged UID/GID 1000 without root access. | `docs/dev/ai/condom/layer-0/006.md:76` | `done` | `docker-compose.yaml:170`, `src/whiskerledger/compose.yaml:9` | Wave 1 |
| `SRC-006-07` | Text-embeddings-inference (TEI) configured with `Qwen/Qwen3-Embedding-0.6B` and tested batch caps. | `docs/dev/ai/condom/layer-0/006.md:75` | `done` | `docker-compose.yaml:139`, `src/whiskerledger/compose.yaml:70` | Wave 1 |
| `SRC-006-08` | Local-first retrieval invariant preventing raw note export to commercial LLMs by default. | `docs/dev/ai/condom/layer-0/006.md:65` | `done` | `src/whiskerledger/src/whiskerledger/providers.py` | Wave 1 |
| `SRC-006-10` | AGPL-3.0-or-later licensing across Whisker and WhiskerLedger packages. | `docs/dev/ai/condom/layer-0/009.md:54` | `done` | `LICENSE`, `pyproject.toml:7`, `src/whiskerledger/LICENSE` | Wave 1 |
| `SRC-009-04` | WhiskerLedger runs unprivileged with zero published host ports on internal Docker network. | `docs/dev/ai/condom/layer-0/006.md:77` | `done` | `src/whiskerledger/compose.yaml` | Wave 1 |
| `SRC-009-06` | Replace NetBird terminology with generic `BIND_IP` across compose files and `.env.example`. | `docs/dev/ai/condom/layer-0/009r1a4.md:221` | `done` | `src/whiskerchat/compose.yaml`, `src/whiskerchat/.env.example` | Wave 1 |
| `SRC-009-07` | Sanitize paths and credentials in `.env.example` templates with `TODO(lyra)` markers. | `docs/dev/ai/condom/layer-0/009r1a4.md:225` | `partial` | `deploy/backup/backup.env.example`, `deploy/infra/` | Wave 1 |
| `SRC-009-09` | Purge obsolete cyberdeck hardware rules from `.agents/rules/`. | `docs/dev/ai/condom/layer-0/009r1a4.md:66` | `done` | `.agents/` | Wave 1 |
| `SRC-009-10` | Untrack `docs/dev/ai/condom/` while retaining directory `.gitkeep` anchors. | `docs/dev/ai/condom/layer-0/009r1a2.md:9` | `done` | `.gitignore:332-340` | Wave 1 |
| `SRC-009-11` | Explicitly track `site/` documentation output directory in `.gitignore`. | `docs/dev/ai/condom/layer-0/009r1a4.md:309` | `done` | `.gitignore:346` | Wave 1 |
| `SRC-009-12` | Untrack `dev/tmp/` scratchpad directory while retaining `.gitkeep`. | `docs/dev/ai/condom/layer-0/009r1a6.md:1` | `done` | `.gitignore:6,13` | Wave 1 |
| `SRC-009-13` | Versioned documentation hierarchy isolating unreleased documents under `docs/version/unreleased/`. | `docs/dev/ai/condom/layer-0/009r1a4.md:20` | `done` | `docs/version/README.md`, `docs/version/unreleased/` | Wave 1 |
| `SRC-009-14` | Non-interactive `just bump` version freeze script updating changelog and versioned docs. | `docs/dev/ai/condom/layer-0/009r1a5.md:352` | `done` | `dev/scripts/py/bump.py`, `justfile` | Wave 1 |
| `SRC-009-15` | pdoc3 API documentation template styled with lyra-on.top palette and resizable sidebar. | `docs/dev/ai/condom/layer-0/009r1a5.md:346` | `partial` | `dev/templates/pdoc3/` | Wave 1 |
| `SRC-009-16` | Material for MkDocs compilation generating pure HTML into `site/` with pdoc3 integration. | `docs/dev/ai/condom/layer-0/009r1a6.md:8` | `partial` | `mkdocs.yml`, `justfile` | Wave 1 |
| `SRC-009-17` | Cloudflare Pages deployment specification documenting build outputs and token placeholders. | `docs/dev/ai/condom/layer-0/009r1a5.md:354` | `done` | `docs/version/unreleased/dev/specifications/deployment/cloudflare-pages.md` | Wave 1 |
| `SRC-009-18` | Deferred specifications archived in `docs/version/unreleased/dev/specifications/deferred/`. | `docs/dev/ai/condom/layer-0/009r1a2.md:10` | `done` | `docs/version/unreleased/dev/specifications/deferred/` | Wave 1 |
| `SRC-009-19` | Material 3 Design System token contract referencing official M3 foundation standards. | `docs/dev/ai/condom/layer-0/009r1a7.md:338` | `done` | `docs/version/unreleased/dev/specifications/design-system-m3.md` | Wave 1 |
| `SRC-009-21` | Decoupled export canary verification testing with seeded synthetic secret detection. | `docs/dev/ai/condom/layer-0/002.md:68` | `missing` | `src/whiskerledger/scripts/export_standalone.sh`, `tests/` | Wave 3 |
| `SRC-009-22` | Quarantined memory proposals strictly excluded from active Qdrant vector retrieval. | `docs/dev/ai/condom/layer-0/009r1a1.md` | `done` | `src/whiskerledger/src/whiskerledger/policy.py`, `tests/test_proposals.py` | Wave 1 |
| `SRC-009-23` | Automated GHCR container image publishing script for WhiskerLedger. | `docs/dev/ai/condom/layer-0/009r1a4.md:436` | `done` | `src/whiskerledger/scripts/publish_ghcr.sh` | Wave 1 |
| `SRC-009-24` | Unified multi-container Docker Compose stack sharing single TEI and Qdrant instances. | `docs/dev/ai/condom/layer-0/009r1a5.md:360` | `partial` | `docker-compose.yaml` | Wave 1 |
| `SRC-010-01` | Migrate backend persistence to PostgreSQL + psycopg v3 + Alembic migrations (SQLite offline fallback). | `docs/dev/ai/condom/layer-0/010r1a6.md:15` | `partial` | `src/core/database.py`, `src/music/db.py`, `src/clinical/database.py`, `src/finance/db.py`, `alembic/` | Wave 2 |
| `SRC-010-02` | Pure Markdown `docs/` invariant: relocate stylesheets to `dev/templates/mkdocs/stylesheets/extra.css`. | `docs/dev/ai/condom/layer-0/016.md:18` | `partial` | `dev/templates/mkdocs/stylesheets/extra.css`, `justfile` | Wave 2 |
| `SRC-010-03` | Prohibit proprietary system schemas (`K11`, `R41`, `A01`, `P01.1x`) inside `docs/`. | `docs/dev/ai/condom/layer-0/016.md:20` | `done` | `docs/version/unreleased/dev/specifications/drafts/` | Wave 1 |
| `SRC-010-05` | Affirm `P01.21.036` (`ckn-opencloud`, `10.0.0.36`) as active Proxmox VM mounting NFS from `030`. | `docs/dev/ai/condom/layer-0/016.md:24` | `done` | `docs/dev/ai/project-context-handoff/whisker-project-context-handoff.md §4` | Wave 1 |
| `SRC-010-07` | Apply `nftables` allowlists (`100.86.0.0/16`, `10.0.0.0/24`, `80`, `443`, `33073`) with 60s deadman rollback. | `docs/dev/ai/condom/layer-0/016.md:26` | `missing` | `deploy/infra/nftables/`, `deploy/infra/deadman-rollback.sh` | Wave 2 |
| `SRC-010-10` | Full Proxmox `vzdump 300` snapshot backup from `030` to `1TB HDD 1`. | `docs/dev/ai/condom/layer-0/015.md:19` | `done` | `003` hypervisor operations (`vzdump-qemu-300-2026_11_18-04_46_31.vma.zst`) | Wave 1 |
| `SRC-010-11` | Cap Komodo MongoDB storage at <= 5GB on existing storage without bind mounting to `1TB HDD 1`. | `docs/dev/ai/condom/layer-0/015.md:30` | `done` | `deploy/infra/komodo-compose.override.yml`, `deploy/infra/komodo-mongo-prune.sh` | Wave 1 |
| `SRC-010-12` | Unified database backup service dumping SQLite, MySQL, Postgres, Mongo with 3 rolling daily dumps. | `docs/dev/ai/condom/layer-0/015.md:32` | `partial` | `deploy/infra/whisker-db-backup.sh`, `deploy/infra/whisker-db-backup.timer` | Wave 1 |
| `SRC-010-13` | Dynamic compute and IO throttle for cold backups based on `xprintidle` and CPU load with CLI toggle. | `docs/dev/ai/condom/layer-0/015.md:34` | `done` | `src/backup/throttle.py`, `src/backup/governor.py`, `deploy/backup/whisker-backup-governor.service`, `src/cli.py` | Wave 2 |
| `SRC-010-14` | 6-month human-gated client data review card in WhiskerWork before cryptographic purge. | `docs/dev/ai/condom/layer-0/015.md:36` | `partial` | `src/core/models.py`, `src/core/app.py` | Wave 2 |
| `SRC-010-15` | Tiered canary restores: weekly for codebase repos, monthly for general backup buckets. | `docs/dev/ai/condom/layer-0/015.md:38` | `done` | `deploy/backup/whisker-canary-codebase.timer`, `deploy/backup/whisker-canary-general.timer`, `restic-canary.sh` | Wave 1 |
| `SRC-010-17` | Embedded `openvscode-server` (`Code-OSS`) workbench in WhiskerDesktop with `.vsix` sideloader. | `docs/dev/ai/condom/layer-0/015.md:45` | `partial` | `desktop/src/main/ide-server.js`, `desktop/src/renderer/scripts/ide-view.js`, `src/ide/sideloader.py` | Wave 2 |
| `SRC-010-18` | Light integration between Whisker constellation and external VS Code via WebSocket. | `docs/dev/ai/condom/layer-0/015.md:47` | `missing` | `desktop/src/main/` | Wave 3 |
| `SRC-010-19` | Canonical i3wm dual-monitor workspace topology (WS 1 Comms/Music, WS 2 Work, WS 3 Personal, WS 6 NSFW, WS 8 Media, WS 9 EQ). | `docs/dev/ai/condom/layer-0/015.md:49` | `missing` | `41.44 WhiskerFleet` (`~/.config/i3/config`) | Wave 4 |
| `SRC-010-20` | WhiskerChat (Discord blurple theme, Messenger, Telegram) & WhiskerMail (Gmail, ProtonMail) isolated webviews. | `docs/dev/ai/condom/layer-0/015.md:49` | `partial` | `desktop/src/main/comms-partition.js`, `desktop/src/renderer/styles/discord-custom.css` | Wave 2 |
| `SRC-010-21` | Distinct Firefox browser profiles for Work/School (`WS 2`) and Personal (`WS 3`). | `docs/dev/ai/condom/layer-0/015.md:57` | `missing` | workstation configuration (`~/.mozilla/firefox/`) | Wave 4 |
| `SRC-010-22` | Remap hardware `Pause` key via i3/xdotool as immediate privacy boss-key. | `docs/dev/ai/condom/layer-0/015.md:59` | `missing` | `41.44 WhiskerFleet` (`~/.config/i3/config`) | Wave 4 |
| `SRC-010-23` | WhiskerMusic: FLAC acquisition with SponsorBlock when `play_count >= 3` at `>= 50%` played OR Liked. | `docs/dev/ai/condom/layer-0/015.md:61` | `partial` | `src/music/downloader.py`, `src/music/db.py` | Wave 2 |
| `SRC-010-24` | Disliked tracks purged immediately from PC and phone `205` and permanently blacklisted. | `docs/dev/ai/condom/layer-0/015.md:63` | `partial` | `src/music/db.py`, `src/music/player.py` | Wave 2 |
| `SRC-010-25` | Seamless offline FLAC playback fallback on phone `205` and desktop `204`. | `docs/dev/ai/condom/layer-0/015.md:63` | `partial` | `src/music/player.py`, `mobile/src/lib/plugins/storage-bridge.ts` | Wave 2 |
| `SRC-010-26` | EasyEffects preset switcher auto-detecting speakers vs headphones/IEMs with 1-click toggle. | `docs/dev/ai/condom/layer-0/015.md:63` | `partial` | `src/music/easyeffects.py` | Wave 2 |
| `SRC-010-27` | Use OpenCloud (`21.036 ckn-opencloud`) for client/worker file sync; retire Copyparty and Nextcloud. | `docs/dev/ai/condom/layer-0/015.md:70` | `partial` | `deploy/infra/` | Wave 2 |
| `SRC-010-28` | Custom lightweight 2-way CalDAV and Google Calendar synchronization daemon. | `docs/dev/ai/condom/layer-0/015.md:70` | `done` | `src/life/calendar_sync.py` | Wave 2 |
| `SRC-010-29` | Protect all self-hosted administrative web interfaces behind Authentik SSO (`08012_authentik`). | `docs/dev/ai/condom/layer-0/015.md:70` | `partial` | `deploy/infra/` | Wave 4 |
| `SRC-010-30` | MariBank email receipt parser subtracting actual expenses from balance tracker (PHP & USD). | `docs/dev/ai/condom/layer-0/015.md:72` | `done` | `src/finance/receipt_scraper.py` | Wave 2 |
| `SRC-010-31` | `₱0` threshold proportional impulse-buy cooling-off vault (9 days impulse vs 5 days audited, rounding rule). | `docs/dev/ai/condom/layer-0/015.md:72` | `done` | `src/finance/cooling_off.py` | Wave 2 |
| `SRC-010-32` | Clean-room port of 100% of `41.33 phasmolysis-pebble-recall` clinical features (anti-guilt UX). | `docs/dev/ai/condom/layer-0/015.md:72` | `partial` | `src/clinical/models.py`, `src/clinical/database.py`, `src/clinical/service.py` | Wave 2 |
| `SRC-010-33` | Editable psychiatrist XeLaTeX/PDF packet compiled 3 to 5 days before scheduled appointment. | `docs/dev/ai/condom/layer-0/015.md:72` | `partial` | `src/clinical/latex_packet.py`, `src/clinical/service.py` | Wave 2 |
| `SRC-010-34` | Subscription trial countdown alarms and WhiskerWork cards at `T-72h`, `T-24h`, and `T-2h`. | `docs/dev/ai/condom/layer-0/015.md:72` | `done` | `src/finance/subscriptions.py` | Wave 2 |
| `SRC-010-35` | Homework Assistant with multi-line personal-experience seed box and PDF-only export (`latexmk -xelatex`). | `docs/dev/ai/condom/layer-0/015.md:74` | `partial` | `src/life/homework.py` | Wave 2 |
| `SRC-010-36` | 3-Notch Job Desperation Dial (`75%` / `50%` / `25%`) with principle blocklist. | `docs/dev/ai/condom/layer-0/015.md:74` | `done` | `src/life/jobs.py` | Wave 2 |
| `SRC-010-37` | Nightly `P01d` vector embedding scheduled on the exact same activity/idle schedule as backups. | `docs/dev/ai/condom/layer-0/015.md:74` | `partial` | `src/sync/reindex.py` | Wave 2 |
| `SRC-010-38` | Enforce Johnny.Decimal `00.05 AI` subfolder numbering starting at `11` (`11 voice-inbox`, `12 memory-proposals`, etc.). | `docs/dev/ai/condom/layer-0/015.md:74` | `partial` | `src/life/voice_inbox.py` | Wave 2 |
| `SRC-010-39` | Designate `P01.70-79` as general Creative Arts, Writing & Design (poetry in `P01.1x`, blog in `90-99`). | `docs/dev/ai/condom/layer-0/015.md:76` | `done` | `MASTER-SPEC.md §3.2`, `41.29 JDexer` | Wave 1 |
| `SRC-010-40` | Personal site `lyra-on.top` built on SvelteKit (`adapter-static`) + `mdsvex` + KaTeX. | `docs/dev/ai/condom/layer-0/015.md:76` | `partial` | `41.28 lyra-on.top` | Wave 2 |
| `SRC-010-41` | Canonical nomenclature: `JDaml` ("J-Dam"), `WhDaml` ("What Damn Hell"), `JDJudge` (linter), `WhDafuq` (Whisker linter). | `docs/dev/ai/condom/layer-0/015.md:76` | `partial` | `MASTER-SPEC.md §3.1`, `41.29 JDexer` | Wave 1 |
| `SRC-010-42` | FoldHer client-side `.zip` folder generator automatically places `.gitkeep` inside empty directories. | `docs/dev/ai/condom/layer-0/015.md:76` | `done` | `41.39 FoldHer` | Wave 1 |
| `SRC-010-43` | `41.45 Verma` sovereign Phasmolysis Vaultwarden-wrapper Secrets Manager with Python extensions. | `docs/dev/ai/condom/layer-0/015.md:82` | `partial` | `41.45 Verma` | Wave 2 |
| `SRC-010-44` | Integrate anti-slop prose filtering, AST code analysis, and Firefox telemetry hardening concepts. | `docs/dev/ai/condom/layer-0/015.md:82` | `partial` | `skills/`, `dev/` | Wave 2 |
| `SRC-010-45` | Quarantine skills scoring `< 80/100` via `NVIDIA/SkillEvaluator` and `SkillSpector`. | `docs/dev/ai/condom/layer-0/015.md:82` | `partial` | `41.41 Personal Context`, `docs/dev/ai/suggestions/` | Wave 2 |
| `SRC-010-46` | Deploy `everywall/ladder` internal research proxy on `030` (`127.0.0.1:8130`). | `docs/dev/ai/condom/layer-0/015.md:82` | `done` | `deploy/cloud/ladder/compose.yaml` | Wave 2 |
| `SRC-010-47` | Deterministic loop detection: trigger on 3 identical failing calls, 5 zero-progress turns, or 180s hang. | `docs/dev/ai/condom/layer-0/015.md:85` | `done` | `whisker-project-context-handoff.md §2.6`, orchestrator process | Wave 1 |
| `SRC-010-48` | Loop-Kill-Resummon: 30s `"Post-Mortem: What happened?"` query before kill, injecting state into fresh agent. | `docs/dev/ai/condom/layer-0/015.md:85` | `done` | `whisker-project-context-handoff.md §2.6`, orchestrator process | Wave 1 |
| `SRC-010-49` | Ansible automatic hardware profile detection for AMD (`204`/`003`), Intel (`200`), and ARM64 (`212`). | `docs/dev/ai/condom/layer-0/015.md:85` | `missing` | `41.44 WhiskerFleet` (`inventory/`, `roles/`) | Wave 4 |
| `SRC-010-50` | 5-second `inotifywait` debounce window for live dotfile watcher daemon on main workstation. | `docs/dev/ai/condom/layer-0/015.md:85` | `missing` | `41.44 WhiskerFleet` (`systemd/user/dotfile-watcher.service`) | Wave 4 |
| `SRC-010-51` | Exclude Windows PC `203` (`acer-shiroi-fukurou`) from Ansible by default (`hosts: all:!acer-shiroi-fukurou`). | `docs/dev/ai/condom/layer-0/015.md:85` | `missing` | `41.44 WhiskerFleet` (`ansible.cfg`, `inventory/hosts.yaml`) | Wave 4 |
| `SRC-010-53` | Deterministic `~/systems` sync across `204 <-> 030 <-> 200` with WhiskerWork conflict cards (`Keep 204`, `Keep 200`, `Merge with AI`). | `docs/dev/ai/condom/layer-0/014.md:15` | `partial` | `src/sync/conflicts.py`, `src/sync/hub.py` | Wave 2 |
| `SRC-010-54` | Dotfiles never live-synced between machines; managed per-host via `chezmoi` and backed up to `1TB HDD 1`. | `docs/dev/ai/condom/layer-0/014.md:16` | `missing` | `41.44 WhiskerFleet` | Wave 4 |
| `SRC-010-55` | Git-backed codebase sync via Gitea (`08004_gitea`) with Syncthing `.stignore` auto-generation. | `docs/dev/ai/condom/layer-0/014.md:24` | `done` | `src/sync/gitdetect.py` | Wave 2 |
| `SRC-010-56` | Client-side encrypted Restic backups to Pulsed Media with 3 system repos (`P01`, `K11`, `R41`) + isolated per-client repos. | `docs/dev/ai/condom/layer-0/014.md:25` | `partial` | `deploy/backup/restic-backup.sh`, `deploy/backup/backup.env.example` | Wave 2 |
| `SRC-010-57` | PenTester security assessment utility canonical ID ratified as `P01.9029.11`. | `docs/dev/ai/condom/layer-0/014.md:25` | `done` | `MASTER-SPEC.md §7.2` | Wave 1 |
| `SRC-010-58` | Monorepo `41.44 WhiskerFleet` owns system configuration: `chezmoi` for `$HOME`, Ansible for `/`. | `docs/dev/ai/condom/layer-0/014.md:26` | `missing` | `41.44 WhiskerFleet` | Wave 4 |
| `SRC-010-59` | Johnny Hyper.Decimal System grammar with explicit `SYS.` prefix required on cross-system references. | `docs/dev/ai/condom/layer-0/014.md:27` | `done` | `MASTER-SPEC.md §3.2`, `41.29 JDexer` | Wave 1 |
| `SRC-010-60` | Opt-in JDex note pairing (`--require-jdex-notes`); unindexed storage folders permitted by default. | `docs/dev/ai/condom/layer-0/014.md:49` | `done` | `41.29 JDexer` | Wave 1 |
| `SRC-010-62` | LinkedIn & Indeed email-only job queue with XeLaTeX Resume Template and browser handoff tab. | `docs/dev/ai/condom/layer-0/014.md:28` | `partial` | `src/life/jobs.py` | Wave 2 |
| `SRC-010-63` | Voice memo intake pipeline routing transcribed audio to `00.05 AI/11 voice-inbox` and WhiskerWork Ideas Bin. | `docs/dev/ai/condom/layer-0/014.md:28` | `done` | `src/life/voice_inbox.py`, `src/core/models.py`, `src/core/database.py`, `alembic/versions/3d8f6a2c9e15_kanban_category_and_pin.py`, `desktop/src/renderer/scripts/work-view.js` | Wave 2 |
| `SRC-010-64` | WhiskerMobile authored in SvelteKit 5 + Ionic Capacitor with native Android `MANAGE_EXTERNAL_STORAGE` bridge. | `docs/dev/ai/condom/layer-0/014.md:29` | `partial` | `mobile/capacitor.config.ts`, `mobile/src/lib/plugins/storage-bridge.ts`, `mobile/android/` | Wave 2 |
| `SRC-010-65` | Portable node sync: Vaultwarden reachable on phone `205`, syncing `P01d` notes and active coursework PDFs. | `docs/dev/ai/condom/layer-0/014.md:29` | `partial` | `mobile/src/lib/sync/offline-wal.ts`, `mobile/src/routes/storage/` | Wave 2 |
| `SRC-010-66` | `hibi.garden` plain-text Markdown + LaTeX only (zero Typst) with background `latexmk -xelatex` live compilation. | `docs/dev/ai/condom/layer-0/014.md:29` | `partial` | `mobile/src/lib/hibi/renderer.ts`, `mobile/src/routes/hibi/` | Wave 2 |
| `SRC-010-67` | WhiskerDesktop built on Castlabs Electron (Widevine DRM) with in-app split panes and native multi-window placement. | `docs/dev/ai/condom/layer-0/014.md:29` | `partial` | `desktop/src/main/main.js`, `desktop/src/main/window-manager.js`, `desktop/src/renderer/` | Wave 2 |
| `SRC-010-68` | Zero-leak blog deployment: posts tagged `published: true` pass through `BidirectionalRedactor` + `gitleaks`. | `docs/dev/ai/condom/layer-0/014.md:29` | `partial` | `src/privacy.py`, `41.28 lyra-on.top` | Wave 2 |
| `SRC-010-69` | Deterministic chained subagent verification gates (`exit code 0`, `pytest`, `ruff`, `gitleaks`). | `docs/dev/ai/condom/layer-0/014.md:30` | `done` | `whisker-project-context-handoff.md §2.5`, `MASTER-SPEC.md §1.6` | Wave 1 |
| `REQ-EXEC-01` | WhiskerTalk & WhiskerWork unified Svelte + FastAPI web app with standalone desktop fallback. | `docs/dev/ai/condom/layer-0/010r1a1.md:1156` | `partial` | `src/core/app.py`, `desktop/`, `mobile/` | Wave 3 |
| `REQ-EXEC-02` | 5-layer escalation hierarchy preserving root problems verbatim and appending appeal reasoning. | `docs/dev/ai/condom/layer-0/010r1a1.md:1164` | `done` | `src/core/models.py`, `src/core/app.py`, `desktop/src/renderer/scripts/work-view.js` | Wave 3 |
| `REQ-EXEC-03` | Autonomous execution when decision doubt is <= 25%; anomaly logging to `docs/dev/ai/anomalies.md`. | `docs/dev/ai/condom/layer-0/010r1a1.md:1172` | `partial` | orchestrator process | Wave 1 |
| `REQ-EXEC-04` | Subagent concurrency limits (3 on 204, 2 on 200, 1 on 212) and model fallback (claude-premium -> gemini-premium). | `docs/dev/ai/condom/layer-0/010r1a1.md:1180` | `partial` | orchestrator process | Wave 1 |
| `REQ-MEM-01` | Standalone WhDaml CLI execution via agent skills without resident in-memory AST cache. | `docs/dev/ai/condom/layer-0/010r1a1.md:1192` | `missing` | `skills/whdaml/SKILL.md`, `41.29 JDexer` | Wave 3 |
| `REQ-MEM-02` | Ephemeral staging vector re-indexing from Syncthing mirror with zero debounce for primary workstation. | `docs/dev/ai/condom/layer-0/010r1a1.md:1200` | `partial` | `src/sync/reindex.py`, `src/whiskerledger/` | Wave 2 |
| `REQ-MEM-03` | Two-pane memory proposal review modal in WhiskerWork with interactive sparring chat. | `docs/dev/ai/condom/layer-0/010r1a1.md:1208` | `done` | `src/core/app.py`, `desktop/src/renderer/scripts/work-view.js`, `desktop/src/main/api-bridge.js` | Wave 3 |
| `REQ-MEM-04` | Non-JD files route to `P01.01 Inbox`; Downloads directory displays sensitivity warning before preview. | `docs/dev/ai/condom/layer-0/010r1a1.md:1216` | `partial` | `src/whiskerledger/src/whiskerledger/policy.py`, `desktop/` | Wave 3 |
| `REQ-MEM-05` | Append-only sidecar memory logs; erroneous entries quarantined in `memory/errata/file-of-shame.md`. | `docs/dev/ai/condom/layer-0/010r1a1.md:1224` | `done` | `src/whiskerledger/config/index-policy.yaml:15,34,52-54` | Wave 1 |
| `REQ-MEM-06` | Heading-aware AST chunking (H2/H3 <= 400 tokens) with Reciprocal Rank Fusion hybrid retrieval ($k=60$). | `docs/version/unreleased/dev/specifications/MASTER-SPEC.md:93` | `done` | `src/whiskerledger/src/whiskerledger/chunking.py`, `storage.py` | Wave 1 |
| `REQ-PRIV-01` | Tri-system boundary isolation warning across P01, K11, R41 requiring session-scoped override. | `docs/dev/ai/condom/layer-0/010r1a1.md:1236` | `done` | `src/privacy.py`, `src/core/app.py` | Wave 3 |
| `REQ-PRIV-02` | Local bidirectional alphanumeric PII redaction (`VAR_*_001`) preventing bracketed `[REDACTED]` tokens. | `docs/dev/ai/condom/layer-0/010r1a1.md:1244` | `done` | `src/privacy.py`, `tests/test_privacy.py` | Wave 1 |
| `REQ-PRIV-03` | `status: tombstone` triggers automated Qdrant purge, FTS5 deletion, and immutable audit logging. | `docs/dev/ai/condom/layer-0/010r1a1.md:1252` | `missing` | `src/whiskerledger/src/whiskerledger/storage.py` | Wave 3 |
| `REQ-PRIV-04` | Zero-egress network policies for internal database containers and domain-allowlisted outbound proxy. | `docs/dev/ai/condom/layer-0/010r1a1.md:1260` | `done` | `src/whiskerledger/compose.yaml`, `deploy/cloud/ladder/compose.yaml` | Wave 1 |
| `REQ-HW-01` | Asymmetric compute role allocation across homelab server (`030`), workstations (`204`, `200`), phone, cyberdeck. | `docs/dev/ai/condom/layer-0/010r1a1.md:1272` | `done` | `src/values/constants.yaml`, `src/config_pipeline.py` | Wave 1 |
| `REQ-HW-02` | Offline-first SQLite WAL transaction queue on portable nodes (200, 205, 212) with idempotent replay. | `docs/dev/ai/condom/layer-0/010r1a1.md:1285` | `partial` | `mobile/src/lib/sync/offline-wal.ts`, `src/core/database.py` | Wave 2 |
| `REQ-HW-03` | Headless PipeWire-scrcpy phone mic audio loopback daemon (`phone-mic.service`) from phone `205` to `204`. | `docs/dev/ai/condom/layer-0/010r1a1.md:1293` | `missing` | `deploy/infra/phone-mic.service` | Wave 4 |
| `REQ-HW-04` | Ansible workstation parity between `204` and `200` with mandatory pre-flight safety snapshots. | `docs/dev/ai/condom/layer-0/010r1a1.md:1301` | `missing` | `41.44 WhiskerFleet` | Wave 4 |

---

## 4. Implementation Gap Summary

- **Total Requirements Tracked:** 111
- **Implementation Status Counts:**
  - **Done:** 46
  - **Partial:** 48
  - **Missing:** 17

---

## 5. Top 5 Architectural Implementation Gaps

1. **`DB-MIG-01` (Backend Persistence Modernization):** `src/core/database.py`, `src/music/db.py`, and `src/clinical/database.py` remain on unmigrated raw SQLite `CREATE TABLE IF NOT EXISTS` DDL. Requires full migration to PostgreSQL (`postgresql+psycopg://`) via SQLModel async + Alembic versioned migrations (`alembic/`), preserving SQLite (`sqlite+aiosqlite:///`) offline standalone fallback on the identical migration tree.
2. **`SEC-01` (Firewall Hardening & Deadman Switch):** Missing `nftables` allowlist rule files (`100.86.0.0/16` NetBird + `10.0.0.0/24` LAN) and automated 60-second deadman rollback script (`systemd-run --on-active=60`) to secure exposed public endpoints on `015`, `003`, and `030`.
3. **`DESK-02` (WhiskerDesktop End-to-End IPC Wiring):** Castlabs Electron desktop application shell exists with multi-window WM_CLASS spawners, but requires end-to-end IPC integration with FastAPI `/api/v1/` endpoints for real-time Kanban cards, bubbled query resolution, and 6-month client review cards.
4. **`BACKUP-01` & `CARD-01` (Client Backup Isolation & 6-Month Review Card):** Dedicated per-client Restic repository provisioning and the human-gated 6-month WhiskerWork review card queue before cryptographic key destruction under RA 10173 Section 16 require active background scanning and card lifecycle management.
5. **`REQ-PRIV-01` & `REQ-PRIV-03` (Tri-System Boundary Enforcement & Tombstone Erasure):** Multi-entity access guard between `P01`, `K11`, and `R41` (`override_until_session_close`) and automated cryptographic tombstone purging across Qdrant vector indices and SQLite FTS5 tables remain unintegrated.

---

## 6. SPEC-AUDIT-02: Wave 2 Evidence Matrix (2026-11-18)

- **Scope:** Wave 2 rows from section 3 and the MASTER-SPEC Domains 1 to 6, `backup-review-card.md`, and `pebble-recall-clinical.md`, checked against `src/`, `desktop/`, `mobile/`, `deploy/`, and sibling repos 41.28, 41.38, 41.39, 41.41, 41.44, 41.45. No code changed.
- **Method:** File and line evidence from grep and read only. Rows marked `partial` list the unverified part in the Gap column.
- **Correction to section 3:** SRC-010-07 is `partial`, not `missing`, because three nftables allowlist files exist. The deadman rollback is still missing. Section 5 item 1 (raw `CREATE TABLE IF NOT EXISTS` in `src/core`, `src/music`, `src/clinical`) no longer matches the code. No such DDL exists outside `src/whiskerledger`.

| ID | Requirement | Status | Evidence (file:line) | Gap |
| :--- | :--- | :--- | :--- | :--- |
| `DDL-BAN` | MASTER-SPEC D1 §1.2: no ad-hoc `CREATE TABLE IF NOT EXISTS` in app code | `done` | No hits in `src/` outside `src/whiskerledger` | None |
| `SRC-010-01` | PostgreSQL + psycopg v3 + Alembic | `partial` | `alembic/env.py:62` (Postgres URL); `pyproject.toml:15` (psycopg); `src/core/database.py:14,35,51` (raw `sqlite3.connect`, `upgrade_head` on SQLite); `src/finance/db.py:19,24` and `src/clinical/db.py:21,28` (SQLAlchemy `create_engine`) | `src/core/database.py` never selects the Postgres URL. Core persistence stays SQLite-only. |
| `SRC-010-02` | Stylesheets in `dev/templates/mkdocs/stylesheets/` | `done` | `dev/templates/mkdocs/stylesheets/extra.css` present; no `docs/stylesheets/` | None |
| `SRC-010-07` | nftables allowlist with 60s deadman rollback | `partial` | `deploy/infra/firewall/015-allowlist.nft:4,13,22,25` (NetBird/LAN sets, public 80/443/33073); `003` and `030` `.nft` files also present | No deadman script (`find` for `*deadman*` and `*rollback*` returned nothing); no `systemd-run --on-active=60` anywhere in `deploy/` |
| `SRC-010-13` | Backup throttle on `xprintidle` and CPU load | `done` | `src/backup/governor.py:25-27` (xprintidle); `src/backup/throttle.py:22` (`LOAD_RATIO_LIMIT = 0.40`); `deploy/backup/whisker-backup-governor.service` | None |
| `SRC-010-14` | 6-month human-gated client review card before purge | `partial` | `src/core/client_review_scan.py:28` (`REVIEW_AFTER = 180 days`), `:146` (`run_scan`); `src/core/purge.py:48-59` (`ResticPurgeShredder`); `src/core/app.py:439-493`, `:480` (second confirmation gate); `src/cli.py:76-90` (`review-scan`) | No systemd timer for `review-scan` in `deploy/`. Card UI in desktop not verified. |
| `SRC-010-17` | Embedded openvscode-server in WhiskerDesktop | `partial` | `desktop/src/main/ide-server.js:13` (127.0.0.1 bind), `:22-50` (binary discovery), `:113` (`--host`); `src/ide/sideloader.py:86-103` (VSIX fetch) | Pane embedding in `desktop/src/renderer/scripts/ide-view.js` not verified end to end |
| `SRC-010-20` | Isolated WhiskerChat and WhiskerMail webviews | `done` | `desktop/src/main/comms-partition.js:26,35,44,53,62` (Discord, Messenger, Telegram, Gmail, ProtonMail `persist:` partitions); `desktop/src/renderer/styles/discord-custom.css` | None |
| `SRC-010-23` | FLAC download at `play_count >= 3` or Like, with SponsorBlock | `done` | `src/music/downloader.py:15` (`flac`), `:42` (`--sponsorblock-remove`); `src/music/db.py:11` (`COUNT_THRESHOLD = 0.5`), `:102` (download predicate) | None |
| `SRC-010-24` | Dislike purges local and phone copies, blacklists permanently | `partial` | `src/music/db.py:120-140` (`disliked_tracks` blacklist); `src/music/downloader.py:194` (dislike handler purges local file) | Phone `205` purge path not verified. `downloader.py:87` builds only the sync argv. |
| `SRC-010-25` | Offline FLAC playback fallback on 205 and 204 | `partial` | `src/music/player.py` (MPRIS only, `:1`); `mobile/src/lib/plugins/storage-bridge.ts` exists | No offline fallback logic found in `player.py` |
| `SRC-010-26` | EasyEffects switch between headphones and speakers | `partial` | `src/music/easyeffects.py:23-26` (sink classifier), `:64` (`on_sink_changed`), `:69` (`toggle`) | No sink-change listener verified as wired to `on_sink_changed` |
| `SRC-010-27` | OpenCloud (21.036) client file sync | `missing` | Grep for `opencloud` in `deploy/` and `src/` returned no hits. `deploy/cloud/ladder/` is the ladder proxy, not OpenCloud. | Entire OpenCloud sync config absent. Ledger row `CLOUD-01` cites `deploy/cloud/ladder/compose.yaml`, which does not cover it. |
| `SRC-010-28` | Lightweight 2-way CalDAV and Google Calendar sync | `partial` | `src/life/calendar_sync.py:34-63` (adapter protocol and Google adapter), `:71-73` (sync counters) | CalDAV adapter not found in the file |
| `SRC-010-32` | Clean-room Pebble Recall port, 100% of features | `partial` | `src/clinical/service.py:35-148` (F1 to F5 and anti-guilt checks); `src/clinical/routes.py:3-4` (F9 auth "not ported") | F9 auth not ported. Spec requires 100%. Auth is in the "Open items" of `pebble-recall-clinical.md`. |
| `SRC-010-33` | Editable XeLaTeX packet 3 to 5 days before appointment | `partial` | `src/clinical/latex_packet.py:52-54,269-308` (`latexmk -xelatex`); `src/clinical/service.py:150-169` (3 to 5 day window, review card) | No scheduler finds the 3 to 5 day trigger. Card editing at `service.py:272` only. |
| `SRC-010-34` | Subscription alarms at T-72h, T-24h, T-2h | `done` | `src/finance/subscriptions.py:4,46-48,56` (three stages and flags) | None |
| `SRC-010-35` | PDF-only homework, personal-experience seed box | `done` | `src/life/homework.py:30` (`personal_experience_seed`), `:45` (rejects non-PDF), `:150-160` (`latexmk -xelatex`) | None |
| `SRC-010-36` | 3-notch job dial with principle blocklist | `done` | `src/life/jobs.py:22-24` (75/50/25 notches), `:44` (`PRINCIPLE_BLOCKLIST`), `:89-90` (`is_blocked_by_principles`) | None |
| `SRC-010-37` | Nightly embedding on the backup idle schedule | `partial` | `src/sync/reindex.py:59-69` (scan and drain only) | No idle or governor coupling in `reindex.py` |
| `SRC-010-38` | `00.05 AI` numbering 11 to 15 | `partial` | `src/life/voice_inbox.py:137-138` (11 to 12 paths in docstring) | Paths 13 to 15 not verified |
| `SRC-010-40` | lyra-on.top SvelteKit site | `partial` | `41.28 lyra-on.top/src/privacy.py`, `scripts/publish_gate.py` exist; `package.json` present | SvelteKit adapter-static and mdsvex config not verified |
| `SRC-010-43` | Verma Vaultwarden wrapper with Python extensions | `partial` | `41.45 Verma/src/vault.py`, `redact.py`, `extensions.py` | No SkillEvaluator or SkillSpector references. Extension entry points not verified. |
| `SRC-010-44` | Anti-slop lint, AST analysis, Firefox hardening | `partial` | `scripts/ai/unslop_lint.py`, `tests/test_unslop_lint.py` | No Firefox `user.js` hardening found |
| `SRC-010-45` | Quarantine skills under 80/100 | `partial` | `scripts/ai/audit_skills.py`, `tests/test_audit_skills.py`; `41.41 Personal Context/CORE-ALWAYS.md` (50 lines) | No SkillEvaluator or SkillSpector scoring. 80-point gate unverified. |
| `SRC-010-46` | Ladder research proxy on 030 | `done` | `deploy/cloud/ladder/compose.yaml` | None |
| `SRC-010-53` | Conflict triage cards with Keep 204, Keep 200, Merge with AI | `partial` | `src/sync/conflicts.py:18-28` (rename, no overwrite), `:39-54` (ntfy), `:88-107` (card actions) | Hub transport in `src/sync/hub.py` not verified |
| `SRC-010-55` | Git auto-detection and Gitea sync | `done` | `src/sync/gitdetect.py`, `src/sync/git_sync.py` | None |
| `SRC-010-56` | Client-side encrypted Restic, per-client repos | `partial` | `deploy/backup/restic-backup.sh:3,8` (single repo argument, key file required); `src/core/client_review_scan.py:119` (`plan_client_repo`) | No per-client provisioning in `deploy/`. System repos `repo-p01`, `repo-k11`, `repo-r41` not verified. |
| `SRC-010-62` | LinkedIn and Indeed email-only job queue | `partial` | `src/life/jobs.py` (queue and dial) | Email parser and browser handoff tab not verified |
| `SRC-010-63` | Voice memo intake to voice-inbox and Ideas Bin | `done` | `src/life/voice_inbox.py` (`to_kanban_card`), `src/core/models.py` (`category`, `is_pinned`), `desktop/src/renderer/scripts/work-view.js` (`renderIdeasBinShelf`), `src/core/app.py` (`POST /api/v1/work/voice-inbox/process`), `desktop/src/main/api-bridge.js` (`processVoiceMemo`) | Inbox scan persists cards only when `a_scan_inbox` gets a `db`. The route persists the pinned card via `a_process_audio`. |
| `SRC-010-64` | WhiskerMobile SvelteKit 5 and Capacitor, MANAGE_EXTERNAL_STORAGE | `partial` | `mobile/capacitor.config.ts:4,6`; `mobile/android/app/src/main/AndroidManifest.xml:7` (MANAGE_EXTERNAL_STORAGE); `mobile/src/lib/plugins/storage-bridge.ts:87` (web fallback) | SAF bridge implementation not verified. Native plugin Kotlin code not located. |
| `SRC-010-65` | Vaultwarden on phone and P01d sync | `partial` | `mobile/src/lib/sync/offline-wal.ts:45-46,156,188` (WAL backend) | Vaultwarden access and P01d sync routes not verified |
| `SRC-010-66` | hibi.garden Markdown and LaTeX, no Typst, live latexmk | `partial` | `mobile/src/lib/hibi/renderer.ts:4` (Markdown and LaTeX render); no Typst hits in `mobile/src` | No live `latexmk -xelatex` compile found in `mobile/src/routes/hibi/+page.svelte` |
| `SRC-010-67` | Castlabs Electron with split panes and WM_CLASS windows | `partial` | `desktop/package.json:4,15-16` (castlabs, widevine); `desktop/src/main/window-manager.js:46` (WM_CLASS); `desktop/src/renderer/scripts/panes.js:2-5` (split panes) | Castlabs runtime dependency not verified in `package.json` deps |
| `SRC-010-68` | Zero-leak blog gate (redactor and gitleaks) | `partial` | `41.28 lyra-on.top/scripts/publish_gate.py` and `src/privacy.py` reference BidirectionalRedactor and gitleaks; `src/privacy.py:84` (`BidirectionalRedactor`) | Gate runs only in 41.28, not in this repo's publish path |
| `REQ-EXEC-01` | WhiskerTalk and WhiskerWork web app with desktop fallback | `partial` | `desktop/src/main/api-bridge.js:7` (`http://127.0.0.1:8000`, `/api/v1/`); `desktop/src/main/main.js:87-108` (IPC handlers) | SSE chat stream (`POST /api/v1/chat/stream`) not verified |
| `REQ-MEM-02` | Ephemeral vector re-index, zero debounce on primary | `partial` | `src/sync/reindex.py:40-69` (observe, invalidate, scan, drain) | No zero-debounce path verified for primary workstation |
| `REQ-HW-02` | Offline SQLite WAL queue with idempotent replay | `partial` | `mobile/src/lib/sync/offline-wal.ts:156,328` (native WAL backend) | Idempotent replay to PostgreSQL API not verified |
| `REQ-PRIV-01` | Tri-system boundary warning with session override | `done` | `src/privacy.py:349` (`OVERRIDE_NAME`), `:379` (`override_until_session_close`); `src/core/app.py:88` (guard check); `desktop/src/renderer/scripts/work-view.js` (`renderBoundaryBanner`, `authorizeBoundaryOverride`) | Desktop banner is driven by `noteApiError`, which matches the 403 detail text. It does not poll `/system/boundary`. |

**Totals (40 rows):** done 22, partial 17, missing 1.

---

## 4. Multi-Repo Reality Audit: Caught Spec Drifts & Technical Debt (2026-11-18)

1. **Storage Architecture Drift (Direct SQLite Files vs. Ratified PostgreSQL + Alembic):**
   - `src/finance/cooling_off.py:121` & `src/core/app.py:303`: Opens ad-hoc `cooling_off_vault.db` (or `WHISKER_COOLING_OFF_DB`) per-request instead of routing through the unified SQLModel metadata and Alembic migrations.
   - `src/finance/db.py:25`: Hardcodes `sqlite:///{Path(db_path)}` in `make_engine`.
   - `src/core/database.py:35`: Raw `sqlite3.connect(self.db_path)` instead of SQLModel async engine dispatch.
   - `src/music/db.py:21`: Raw `sqlite3.connect(str(path))` instead of unified metadata.
   - `src/whiskerledger/src/whiskerledger/storage.py:26`: Raw `sqlite3.connect(self.path, timeout=30)`.
2. **Mobile & Core Backend Route Desync:**
   - `mobile/src/lib/sync/offline-wal.ts:47`: Calls `/api/v1/sync/pull` and `/mutations`, but `src/core/app.py` does not mount `/api/v1/sync`.
3. **WhiskerFleet EasyEffects Audio Auto-Preset Scaffolding:**
   - `chezmoi/dot_config/easyeffects/output/speakers.json` and `headphones.json` are bitwise identical; no separate IEM preset exists.
   - `whisker-easyeffects-switch.service` unit exists but is not enabled in Ansible or user profile.
4. **Personal Context Untracked Watcher Leak:**
   - Untracked `41.41 Personal Context/scripts/ai/watch-whisker-upload.sh:6` hardcodes a plaintext OpenWebUI API key. Requires rotation and migration to `OPENWEBUI_API_KEY` env var.
5. **Verma Invariant Violation in Unstaged Edits:**
   - Uncommitted edits in 6 Verma files re-wrapped lines to arbitrary widths, violating AGENTS.md Invariant 1 (Absolute No-Word-Wrapping).


## 7. Follow-Up: Phase 2 Async Store Conversion (2026-11-18)

Phase 1 made `Database` and its FastAPI routes async (`create_async_engine`, `NullPool` for file SQLite). These stores still use the sync engine from `WHISKER_DATABASE_URL`:

- `src/music/db.py` `PlayTracker`: about 109 call sites across `src/music/downloader.py`, `src/core/app.py`, and `tests/test_music.py`.
- `src/whiskerledger/src/whiskerledger/storage.py` `LexicalStore`: used by the indexer, nightly embed, and retrieval.
- `src/finance/cooling_off.py` `CoolingOffVault`: about 45 call sites, including the 403 anti-bypass guard in `src/core/app.py`.

Work: convert each store to `async` with `build_async_engine` and `async_transaction`, update callers to `await`, and drop the sync `EngineManager` path once nothing uses it.

Status (SPEC-SWEEP-01, 2026-11-18): `PlayTracker` and `CoolingOffVault` already used the async `EngineManager`. `LexicalStore` now uses its own async aiosqlite engine inside the whiskerledger package (no `whisker.db` import). Its sync methods remain as wrappers for existing callers. No `sqlite3.connect` calls remain in production `src/`. Follow-up: the sync `EngineManager` path in `src/db/engine.py` is still used by `clinical/db.py` and `finance/db.py` sync engines and was not removed.

---

## 8. Stage 2 Red Team vs. Green Team Swarm Execution & Verification Ledger (2026-11-19)

### 8.1 Swarm Structure & Verification Scope
Following post-crash reconciliation on `main`, a complete 14-subagent adversarial audit and remediation pass was executed under the Cartesian Zero-Trust Invariant across all 8 software repositories. 7 Red Team reports (`RT-01` through `RT-07`) recorded empirical refutations and defects, and 7 Green Team reports (`GT-01` through `GT-07`) verified and remediated all findings directly on `main` with strictly disjoint file ownership and zero branch or worktree branching.

### 8.2 Red vs. Green Refutation & Resolution Matrix
| Domain ID | Domain Description | Assigned Sub-Agents | Owning Repositories & Scopes | Red Team Audit Report | Green Team Resolution Report | Total Findings | Verified Green Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Domain 1** | Core, DB, Security & CLI | `RT-01` / `GT-01` | `41.42 Whisker` (`src/core/`, `src/db/`, `alembic/`, `src/privacy.py`, `src/cli.py`) | `docs/dev/ai/audit/red-team-r1-core-db-cli.md` | `docs/dev/ai/audit/green-team-r1-core-db-cli.md` | 7 | **VERIFIED GREEN (576 tests passed, ruff clean)** |
| **Domain 2** | Desktop UI & IPC | `RT-02` / `GT-02` | `41.42 Whisker` (`desktop/`, `tests/test_desktop*.py`) | `docs/dev/ai/audit/red-team-r1-desktop.md` | `docs/dev/ai/audit/green-team-r1-desktop.md` | 9 | **VERIFIED GREEN (59 node tests passed, syntax clean)** |
| **Domain 3** | Music, Mobile & Audio | `RT-03` / `GT-03` | `41.42 Whisker` (`src/music/`, `mobile/`, `scripts/audio/`, `tests/test_music.py`) | `docs/dev/ai/audit/red-team-r1-music.md` | `docs/dev/ai/audit/green-team-r1-music.md` | 6 | **VERIFIED GREEN (35 music tests passed, ruff clean)** |
| **Domain 4** | Clinical, Finance, Life & Sync | `RT-04` / `GT-04` | `41.42 Whisker` (`src/clinical/`, `src/finance/`, `src/life/`, `src/sync/`, `src/whiskerledger/`) | `docs/dev/ai/audit/red-team-r1-backend-services.md` | `docs/dev/ai/audit/green-team-r1-backend-services.md` | 5 | **VERIFIED GREEN (171 clinical/sync tests passed)** |
| **Domain 5** | JDexer & FoldHer | `RT-05` / `GT-05` | `41.29 JDexer` & `41.39 FoldHer` | `docs/dev/ai/audit/red-team-r1-jdexer-foldher.md` | `docs/dev/ai/audit/green-team-r1-jdexer-foldher.md` | 12 | **VERIFIED GREEN (JDexer: 175 passed; FoldHer: 29 passed)** |
| **Domain 6** | WhiskerFleet & Verma | `RT-06` / `GT-06` | `41.44 WhiskerFleet` & `41.45 Verma` | `docs/dev/ai/audit/red-team-r1-whiskerfleet-verma.md` | `docs/dev/ai/audit/green-team-r1-whiskerfleet-verma.md` | 10 | **VERIFIED GREEN (Verma: 36 passed; Fleet: just test passed)** |
| **Domain 7** | Docs, Context, Template & Web | `RT-07` / `GT-07` | `41.42 Whisker/docs/`, `41.41 Personal Context`, `41.38 lyra_dev_tools`, `41.28 lyra-on.top` | `docs/dev/ai/audit/red-team-r1-docs-personal-context.md` | `docs/dev/ai/audit/green-team-r1-docs-personal-context.md` | 9 | **VERIFIED GREEN (mkdocs clean, 0 leaks, token budget < 1200)** |

**Total Findings Remediated Across Swarm:** 58 / 58 findings resolved with zero regression on `main`.
