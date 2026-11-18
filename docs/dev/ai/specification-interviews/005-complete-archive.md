# Specification Interview 005: Complete Full-System Archive (2026-11-18)

- **Date:** 2026-11-18
- **Authority:** Synthesized by Lyra Phasma and Antigravity
- **Scope:** Whisker Monorepo, Personal Context, and Constellation Repositories
- **Sources Consolidated:** `001.md` through `004.md` in `docs/dev/ai/specification-interviews/`, `002.md` through `019.md` in `docs/dev/ai/condom/layer-0/`, Wave 5 Ratified Q&A (`Q5.01`–`Q5.05`), Grill-Me Round 1 Q&A (`Q1`–`Q7`), 11 External Tooling Evaluations, Hardware Ground Truth, and FSM Skill Contract.

---

## 1. Non-Negotiable Invariants & Execution Governance

### Invariant 0: Cartesian Zero-Trust ("Unless You See It, Don't Believe It")
Every agent, orchestrator, and collaborator must treat all prior completion claims, handoff tables, commit messages, test counts, and specification checkboxes as **UNVERIFIED / FALSE** until empirically reproduced and observed firsthand via live commands, file reads, AST/test execution (`exit code 0`), or runtime probes. Never parrot a prior agent's summary without re-verifying the underlying artifact on disk.

### Operational and Engineering Invariants
1. **Absolute No-Word-Wrapping**: Never hard-wrap or reflow text, markdown, docstrings, code, configs, or changelogs solely for width. Soft wrapping is standard. MD013 is permanently disabled.
2. **Explicit-Path Git Staging**: Never run `git add .`, `git add -A`, or `git commit -a`. Stage explicit file paths only. Never execute raw `git push`. Pushes run strictly via `~/.config/agent-policy/bin/agent-push` following operator authorization.
3. **Database Architecture**: Primary relational store is PostgreSQL (`postgresql+psycopg://`) via SQLModel/SQLAlchemy async and `psycopg` v3. Migrations use versioned Alembic (`alembic/`). Offline standalone mode runs `sqlite+aiosqlite:///` using the exact same migration tree.
4. **Data Privacy & RA 10173**: Outbound external LLM calls must pass through `BidirectionalRedactor` using alphanumeric substitution tokens (`VAR_USER_EMAIL_001`). Never use bracketed tokens like `[REDACTED]`. Third-party PII (students, clients, patients) is quarantined.
5. **Generics First, Specifics Second**: All core engines, schemas, and templates are generic. Personal identifiers, hostnames, and private IPs belong strictly in local `.env` and configuration overlays (`*.env.yaml`).

---

## 2. Full-System Specification & Interview Archive (`001.md`–`004.md`, `002.md`–`019.md`)

### Domain 1: PenTester Remediation & Backup Architecture (`Q4.01`–`Q4.05`)
- **PenTester Output**: Penetration testing findings write to stdout and Markdown reports, not SQLite.
- **Exposure Concerns**: Prioritize services facing the public internet, particularly Komodo and unauthenticated reverse proxy endpoints.
- **Proxmox VM 030 Backup**: Snapshot backup via `vzdump 300 --mode snapshot --compress zstd` targeted to `1TB HDD 1`, with secondary replication to Eternal Vainamoinen (Pulsed Media).
- **Disk Space Forensics**: Prior to purging, run read-only `du -h --max-depth=3` on `1TB HDD 1` to baseline usage without pre-assumptions.
- **Firewall Deadman Switch**: Enforce a 60-second automatic firewall rollback (`systemd-run --on-active=60`) on `003`, `030`, and `015` before testing any `nftables` mutations.

### Domain 2: Database Management, Throttling & Context Tiering (`Q4.06`–`Q4.10`)
- **Komodo DB Management**: Do not relocate Komodo MongoDB to `1TB HDD 1`. Cap and prune MongoDB at 5GB max on its native storage volume.
- **Unified Database Backups**: Retain the last 3 daily backups of SQLite, MySQL/MariaDB, PostgreSQL, and MongoDB locally on `1TB HDD 1`, offloading older archives to Eternal Vainamoinen.
- **Dynamic Compute Throttling**: Support dual-mode throttling via automated idle telemetry (`xprintidle` / CPU thresholds) and manual override buttons in WhiskerWork and `i3bar`.
- **6-Month Client Data Lifecycle**: Surface client data approaching 6 months as human-gated review cards in WhiskerWork rather than executing background automated deletion.
- **Canary Restores & Context Tiering**: Run weekly automated canary restores for codebases, monthly for system state. Tier personal context into a compact always-loaded core (`CORE-ALWAYS.md` < 1,200 tokens) and domain-specific overlays.

### Domain 3: Desktop Environment, Workspaces & Unified Comms (`Q4.11`–`Q4.15`)
- **Embedded IDE Workbench**: Embed `openvscode-server` (`Code-OSS`) inside WhiskerDesktop with local `.vsix` sideloader support (`WhiskerCode`).
- **Orca IDE & Workspace Map**:
  - Screen 2 / `WS 1`: WhiskerMusic, WhiskerChat (Discord, Facebook Messenger, Telegram with custom CSS), WhiskerMail (Gmail, ProtonMail).
  - Screen 1 / `WS 2`: Academic & external work Firefox.
  - Screen 1 / `WS 3`: Personal Firefox, Orca IDE, WhiskerDesktop (WhiskerWork, WhiskerCode).
  - Screen 1 / `WS 6`: Private personal workspace.
  - Screen 1 / `WS 8`: Media and streaming.
  - Screen 2 / `WS 9`: Background utilities (EasyEffects, monitors).
  - Flex: `WS 4, 5, 7, 10`.
- **Boss Key**: Hardware `Pause` key configured via `i3` and `xdotool` to mute audio, pause `WS 6`/`WS 8` playback, and switch monitors to `WS 2`/`WS 1`.

### Domain 4: Music Downloader & Audio Processing (`Q4.16`–`Q4.20`)
- **Download Automation Trigger**: Automate download when a track reaches `play_count >= 3` (>= 50% played without skips/downvotes) or is explicitly liked.
- **Format Standard**: Download audio in FLAC with SponsorBlock stripping non-music intro/outro segments.
- **Dislike Purge**: Downvoting a track removes local files on desktop and host `205`, blacklisting the track ID in `whisker_music.db`.
- **EasyEffects Presets**: Extract and preserve active IEMs preset and secondary speaker preset from `204` (`equalizerrc`), managing transitions via `whisker-easyeffects-switch.service`.

---

## 3. Wave 5 Ratified Specifications (`Q5.01`–`Q5.05`)

### Q5.01: Authentik SSO & API Punch-Outs
- All internal self-hosted services are fronted by Authentik SSO (`https://authentik.lyra-on.top`).
- Reverse proxies punch out only native programmatic and DAV endpoints that enforce their own token or Bearer authentication (`/api/*`, `/remote.php/dav/*`, `/ocs/*`).

### Q5.02: Canonical P01.70-79 Creative Arts Structure
The Johnny Decimal category `70-79 Creative Arts & Expression` is structured as follows:
- `70`: Creative Management & Overview.
- `71`: Creative Writing & Worldbuilding (includes `Ikobitestan` as an archived subfolder).
- `72`: Visual Design & Branding.
- `73`: 3D Art & Hardware Enclosures.
- `74`: Music Production & Audio Engineering.
- `75–79`: Reserved for future artistic disciplines.

### Q5.03: WhiskerChat & WhiskerMail Electron Webviews
- Unified communication services run inside isolated Electron webviews using dedicated persistent session partitions: `partition="persist:whisker-<service>"` (targets: `discord`, `messenger`, `telegram`, `gmail`, `protonmail`).
- Webviews inject custom CSS adhering to Lyra's blurple (`#191a28`, `#3b3fa8`) and pastel accent tokens (lavender `#ae89ff`, pink `#fd7da6`, blue `#75beff`).

### Q5.04: 41.45 Verma Secrets Management Architecture
- Verma wraps `rbw` connecting to Vaultwarden (`https://vaultwarden.lyra-on.top/`).
- Employs `rbw` native local encrypted offline cache (`~/.cache/rbw/`) with opportunistic background `rbw sync`.
- Strictly enforces explicit secret allowlisting via `verma run --only KEY1,KEY2 -- <cmd>`.
- Integrates `BidirectionalRedactor` to sanitize command stdout and stderr streams.
- Exposes plugin extension entry points (`verma.extensions`) for WhiskerLedger and JDaml.

### Q5.05: 41.41 Personal Context Progressive Disclosure
- `CORE-ALWAYS.md`: Tier 0 essential identity, non-negotiable invariants, privacy boundaries, and interaction protocols (< 1,200 tokens, enforced by `check-core`).
- Domain Overlays (`overlays/`): Loaded on demand only when a task touches that specific domain:
  - `overlays/INFRA.md`: Homelab, hosts, network ranges (`10.0.0.0/24`, `100.86.0.0/16`), Komodo, WhiskerFrame.
  - `overlays/ACADEMIC.md`: CvSU, academic writing, XeLaTeX via latexmk, lore.
  - `overlays/PRIVACY-DPO.md`: RA 10173, DPO duties, SnapID, Raizen NDA scope, secret redaction.
  - `overlays/FRONTEND.md`: SvelteKit, Tailwind, Vite.js, blurple/pastel tokens, antislop UI design.

---

## 4. Grill-Me Round 1 Ratified Specifications (`Q1`–`Q7`)

### Q1: Cooling-Off Vault Schema & Formula Migration
- Migrate `cooling_off_vault.db` into the unified monolithic PostgreSQL/SQLModel tree managed by `alembic/` (`CoolingOffItem`, `CoolingOffAuditLog`).
- Enforce the ratified `Q4.27` cooldown formula:
  `Cooldown Hours = round_up(Base(24h) + (Price_PHP / 250 * 12h) * (1.5 if 0 alternatives else 0.75 if >=2 alternatives), day if >=12h else hour)`
- Base threshold is ₱0, targeting a cooldown of 9 days for unresearched impulse items versus 5 days for researched/audited items with 2+ alternatives.

### Q2: Core Sync Endpoints
- Implement dedicated endpoints `POST /api/v1/sync/mutations` and `GET /api/v1/sync/pull` in `src/sync/routes.py`, mounted into `src/core/app.py`.

### Q3: Multi-User Clinical Isolation (Pebble Recall Port)
- Add multi-user Authentik OIDC binding (`user_id` foreign key) to `src/clinical/` (porting `41.33 Pebble Recall`).
- Ensure multi-user tenant isolation while fully preserving Lyra-specific anti-guilt tracking and 3-5 day editable psychiatrist XeLaTeX PDF generation.

### Q4: EasyEffects Configuration Extraction
- Extract live EasyEffects equalizer JSON curves from `204` (`equalizerrc`: active preset = IEMs, secondary preset = Speakers) into `41.44 WhiskerFleet`.
- Automate preset switching via `whisker-easyeffects-switch.service`.

### Q5: Unified Async Database EngineManager
- Implement a unified asynchronous `EngineManager` in `src/db/` supporting `postgresql+psycopg://` as primary and `sqlite+aiosqlite:///` as offline fallback.
- Run `alembic upgrade head` on application startup across all application domains (`core`, `music`, `finance`, `clinical`, `life`, `sync`).
- Provide a standalone asynchronous engine in `whiskerledger`.

### Q6: Personal Context Script Sanitization
- Sanitize `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.41 Personal Context/scripts/ai/watch-whisker-upload.sh` to read `OPENWEBUI_HOST` and `OPENWEBUI_API_KEY` from environment variables.
- Add local overrides to `.gitignore` and rotate any exposed API keys.

### Q7: Vesktop Camera & Screen-Share Fix
- Deploy Linux portal fixes in `41.44 WhiskerFleet`:
  - Install and configure `xdg-desktop-portal` and `xdg-desktop-portal-gtk` (`portals.conf`: `[preferred] default=gtk`).
  - Add `dbus-update-activation-environment --systemd DISPLAY XAUTHORITY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS` to `i3/config` prior to keyring and portal daemon initialization.
  - Ensure user membership in the `video` group.
  - Configure launcher override flag `--ozone-platform=x11`.

---

## 5. External Tooling & Repository Evaluations

1. **NVIDIA/SkillEvaluator & NVIDIA/SkillSpector**: Enforce a 7-stage quality and security gate for all agent skills. Skills scoring below 80/100 or failing security heuristics are quarantined to `docs/dev/ai/suggestions`.
2. **aitmpl.com (`davila7/claude-code-templates` & `senior-frontend`)**: Adapt templates into `senior-sveltekit-m3` using offline local catalogs only.
3. **langchain-ai/rag-from-scratch**: Implement Query Decomposition and Corrective RAG (CRAG) grading in pure Python directly on top of WhiskerLedger Reciprocal Rank Fusion (RRF). No external `langchain` dependency.
4. **everywall/ladder**: Internal bypass proxy configured at `127.0.0.1:8130` on the private `whisker-net` bridge.
5. **erkamyaman/unslopovich**: Anti-slop prose and documentation linter enforcing natural, human technical writing.
6. **GoogleChrome/modern-web-guidance**: Baseline web platform standards, Core Web Vitals, and WCAG AAA accessibility compliance.
7. **Heuristic Anti-Slop Concepts (`heydamir/unslop`)**: Banning generic filler, signposting announcements, and chatbot conversational closers.
8. **AST Static Analysis Concepts (`meta/astryx`)**: Abstract syntax tree static analysis rules for Python modules.
9. **Browser Hardening Concepts (`AntiFox-AI/antifox`)**: Hardened `user.js` preferences for Firefox profiles.
10. **File Obfuscation Concepts (`h4ckf0r0day/obscura`)**: Obfuscation analysis for telemetry and confidential payload testing.

---

## 6. Hardware & Runtime Ground Truth

1. **Host P01.21.003 Compute Constraints**: Single-channel 1x16GB DDR4-3200 memory architecture limits bandwidth to approximately 22–25 GB/s. With 4–6GB free RAM, local DeepSeek V4 Flash inference drops to 4–5 tokens/s. Route interactive inference via `20128_omniroute` until host is upgraded to dual-channel 32GB/64GB RAM or dedicated GPU compute.
2. **Fedora Docker Standard**: Standardize strictly on official Docker CE packages (`docker-ce`, `docker-ce-cli`, `containerd.io`, `docker-buildx-plugin`, `docker-compose-plugin`). Never install Fedora `moby-engine`.
3. **Vaultwarden & RBW Version Compatibility**: Vaultwarden 1.37.5 introduces the `encryptedFor` field. Clients require `rbw >= 1.15.0` to parse encrypted responses without deserialization failures.

---

## 7. State Machine Refactoring Protocol (`skills/state-machine-refactor/`)

Refactor boolean soup (`isLoading`, `isError`, `isStreaming`, `isRetrying`) into strict finite state machines:
- **Phase 1**: Construct a read-only boolean flag inventory matrix and a Mermaid `stateDiagram-v2` documenting all valid lifecycle states and transitions.
- **Phase 2**: Implement the FSM using `StrEnum` (Python) or discriminated union types (TypeScript), validating transitions and raising `InvalidStateTransitionError` on illegal actions, while exposing legacy boolean getters for backwards compatibility.
- **Phase 3**: Develop exhaustive unit tests validating all valid transitions, verifying illegal transition rejection, and verifying boolean property backwards compatibility.
