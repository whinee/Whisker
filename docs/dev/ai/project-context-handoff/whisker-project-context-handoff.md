# Whisker — Project Context Handoff (PCH)

Authored by: Lyra Phasma & Antigravity  
Last Updated at: 2026-11-18 05:30 (Asia/Manila)  
Last Updated by: Gemini (Layer 0 Collaborator & Architect)  
Full Transcripts & Interviews: `docs/dev/ai/condom/layer-0/002.md`–`016.md` & `docs/dev/ai/specification-interviews/001.md`–`004.md`  
Compiled Master Spec: `docs/version/unreleased/dev/specifications/MASTER-SPEC.md`

---

## 0. Machine-Readable Agent Routing Table (Read This First)

To prevent context overload and token waste, **read only the sections assigned to your role**:
- **All Agents (Mandatory):** Read `§1 (Mission)`, `§2 (Hard Rules)`, `§3 (Raw Context)`, and `§4 (Do-Not-Believe Table)`.
- **Layer 1 / Layer 2 Chatbots & Managers:** Also read `§5 (Ratified Architecture Matrix)` and `§7 (Deferred Wave 5 Questions)`.
- **Layer 3 / Layer 4 Orchestrators & Sub-Agents:** Skip `§7`, read your assigned task row in `§6 (Ordered Execution Queue)` plus its linked domain spec in `docs/version/unreleased/dev/specifications/`, and report using `§10`.

---

## 1. Mission & Foundational Philosophy

Whisker (`whisker*`) is Lyra Phasma's personal life-restoration and digital infrastructure constellation: multi-tier agent orchestration, Johnny.Decimal / Hyper.Decimal (`JHdS`) knowledge indexing (`JDexer` / `jdaml` / `whdaml`), local-first memory (`WhiskerLedger`), unified comms (`WhiskerTalk`, `WhiskerChat`, `WhiskerMail`), Kanban/DAG supervision (`WhiskerWork`), Castlabs Electron desktop (`WhiskerDesktop` / `WhiskerMusic` / `WhiskerCode`), Capacitor mobile (`WhiskerMobile`), and fleet configuration (`WhiskerFleet`).

**Foundational Philosophy:** *Whisker exists to make life easier to live, not infrastructure easier to expand.* AI handles the menial digital janitorial work so Lyra has the time and mental space to be with her girlfriend, feel her emotions, and make poetry and art.

---

## 2. Hard Rules & Invariants (Never Break)

0. **Cartesian Zero-Trust Invariant ("Unless You See It, Don't Believe It"):** Every agent, orchestrator, and collaborator must treat all prior completion claims, handoff tables, commit messages, test counts, and specification checkboxes as **UNVERIFIED / FALSE** until empirically reproduced and observed firsthand via live commands, file reads, AST/test execution (`exit code 0`), or runtime probes. Never parrot a prior agent's summary without re-verifying the underlying artifact on disk.
1. **Human Authority Over Agents (No Agent Nannying):**
   - Lyra is the creator and final authority. Agents must **never** restrict or refuse Lyra when she explicitly commands an override (e.g., touching `P01.21.203` Windows PC or running unbounded chains).
2. **Confidentiality, Schema Privacy & Pure-Markdown `docs/`:**
   - Never expose, commit, or transmit the internal structure of `P01.1x` (Life Admin), `A01`, `R41`, or `K11`.
   - `systems/P01/schema.yaml` is split into tracked `schema.yaml`, gitignored `.private.schema.yaml` (encrypted via `chezmoi` `age`), and `schema.example.yaml`. Never store `K11`, `R41`, `A01`, or `P01.1x` schemas inside `docs/`.
   - **Pure-Markdown `docs/`:** Never put `.css` or `.js` files inside `docs/`. Custom MkDocs CSS lives in `dev/templates/mkdocs/stylesheets/extra.css` and is copied into `site/stylesheets/extra.css` by `just docs`.
   - **Browser Rule:** Logged-in Firefox profile is allowed; `forum.johnnydecimal.com` and public `johnnydecimal.com/10-19-concepts/...` docs (`14.21-extend-the-end`) are allowed; paid Johnny.Decimal University / workbook pages are strictly forbidden.
3. **Database Architecture Standard (`PostgreSQL` + `Alembic` + `psycopg`):**
   - Primary relational database for all Whisker backend services is **PostgreSQL** (`postgresql+psycopg://`) with **SQLModel / SQLAlchemy async**, **`psycopg[binary]` (`psycopg` v3)**, and versioned **Alembic** migrations (`alembic/`). Ad-hoc `CREATE TABLE IF NOT EXISTS` DDL is banned. Standalone offline mode uses `sqlite+aiosqlite:///` managed by the exact same Alembic migration tree.
4. **PII Redaction & Entity Isolation:**
   - Outbound payloads to external LLMs must pass through `BidirectionalRedactor` (`src/privacy.py`) using alphanumeric tokens (`VAR_USER_EMAIL_001`). Never use bracketed `[REDACTED]` tokens (breaks XeLaTeX/JSON).
   - Cross-system access (`P01` <-> `K11` <-> `R41`) triggers a warning and requires a session-scoped override (`override_until_session_close`).
5. **Direct-to-`main` Solo-Developer Workflow & Backup-First Safety:**
   - Work and commit directly on `main` (zero feature branches). Stage explicit file paths only (never `git add .` or `git commit -a`). Run `gitleaks dir .` (`0 leaks`), `uv run ruff check .`, and `uv run pytest` (`exit code 0`) before every commit. **Never execute `git push`** without Lyra's explicit approval via `agent-push`.
   - Enforce a **60-second firewall deadman rollback** (`systemd-run --on-active=60`) on all `nftables` mutations across `015`, `003`, and `030`.
   - Never modify `§3 Raw Context`, human-authored notes, or verbatim transcripts. AI memory writes are append-only to `00.05 AI/13 memory-logs/`. Invalidated facts go to `00.05 AI/14 file-of-shame/file-of-shame.md` (excluded from Qdrant/FTS5).
6. **Proof & Loop-Kill-Resummon Supervision:**
   - **Agent Chain Limits:** Generic default is `max_depth: 5`, `timeout: 3600s`. In Lyra's personal overlay (`*.env.yaml`), `max_depth: 0` and `timeout: 0` (unlimited).
   - **Loop-Kill-Resummon Protocol:** If a sub-agent loops (3 identical failing commands, 5 zero-progress turns, or 180s command hang), pause it, harvest its context/diff + send a 30s post-mortem `"What happened?"` query, let it retry once, and if it loops a second time, **kill that agent and summon a fresh agent injected with the harvested context + post-mortem**. If a task fails verification twice, halt only that DAG task and log a Blocked Card in WhiskerWork while parallel tasks continue.
7. **Styling, Pronunciation & Naming Law:**
   - First-party product/repo names and JD folders use **Stylistic / PascalCase** (`WhiskerFleet`, `JDexer`, `FoldHer`, `AllTheUtils`, `WhDafuq`, `JDJudge`).
   - Inside a repository: internal CLI/repo slugs and documentation folders/files use `kebab-case`; Python packages/modules use `snake_case`; never hard-wrap lines (`MD013: false`).
   - **Canonical Pronunciations:** `JDaml` = "J-Dam"; `WhDaml` = "What Damn Hell"; `JDJudge` = JDexer linter; `WhDafuq` = Whisker linter interface.

---

## 3. Raw Context (Human-Only — Do Not Edit)

- Primary Developer: Lyra Phasma (whinyaan `lyraphasma@gmail.com`)
- Core Workstations:
  - `P01.21.204`: `cezanne-shiroi-neko` (AMD Ryzen 5 5600G, Fedora + i3wm) — Main Desktop
  - `P01.21.200`: `yoga-akai-neko` (Lenovo Yoga Slim 7, Intel, Fedora + i3wm) — Main Laptop
  - `P01.21.003`: `cezanne-kuro-neko` (AMD Ryzen 5 5600G, 1x16GB RAM) — Homelab Hypervisor Server
  - `P01.21.030`: `ckn-omv-main` — Main OMV VM 300 on `003` (Central Docker / Processing Host; mounts `1TB HDD 1` and `500GB HDD`)
  - `P01.21.036`: `ckn-opencloud` — Active OpenCloud VM on `003` (`10.0.0.36`, for Client/Worker file sync, mounts `/export/Data` via NFS from `030`)
  - `P01.21.203`: `acer-shiroi-fukurou` — Family Windows PC (holds relocated `320GB HDD`; excluded from Ansible by default)
  - `P01.21.205`: `tapas-aoi-neko` (Android Phone / Audio Source / Mobile Controller)
  - `P01.21.212`: `whiskerframe` (Raspberry Pi Zero 2W Cyberdeck, ARM64, scope: `P01.9008`)
- External Systems:
  - `K11`: Klik-A-Snap Photography Services (ID Making, commercial client data)
  - `R41`: Raizen Systems (Bespoke SME software, co-founders DaisuKie and Sechi)
  - `A01`: Small Business System Template and Reference Index
- Foundational Philosophy: **Whisker exists to make life easier to live, not infrastructure easier to expand.**

---

## 4. Do-Not-Believe Table (Superseded Facts)

| Superseded / Wrong Claim | Canonical Truth (Ratified) |
| :--- | :--- |
| Ad-hoc raw SQLite DDL (`CREATE TABLE IF NOT EXISTS`) | **PostgreSQL + SQLModel + `psycopg` (v3) + Alembic** migrations (`sqlite+aiosqlite` offline fallback only) |
| `docs/stylesheets/extra.css` inside `docs/` | Moved to **`dev/templates/mkdocs/stylesheets/extra.css`**; `docs/` is 100% pure Markdown |
| `K11`/`R41` schema drafts inside `docs/.../drafts/` | **Strictly forbidden in `docs/`**; live exclusively in gitignored `.private.schema.yaml` overlays |
| `P01.70-79` is an `Ikobitestan`-specific area | `P01.70-79` is general **Creative Arts, Writing & Design** (`Ikobitestan` is just one historical archive) |
| Uncertainty over whether `036` is a typo for `030` | **`P01.21.036` (`ckn-opencloud`, `10.0.0.36`) is a real separate VM on `003`** mounting NFS from `030` |
| Work on feature branches (`feat/...`) in solo repos | Reconciled onto `main`; work & commit directly on `main` |
| Root `P01.yaml` monolith is canonical | The 7 split YAMLs under `systems/P01/` + `.private.schema.yaml` are canonical |
| `id: 30` (integer) or `P01.9009 PenTester` | `id: "030"` (3-digit string); PenTester is `P01.9029.11` |
| `JHDS` acronym; depth warning enabled | `JHdS` (`Hyper.Decimal`); unbounded $\infty$ depth with **zero** depth warnings |
| Omit `SYS.` prefix across different systems | Never omit `SYS.` when cross-referencing systems; omit only within the same system |
| Subfolders in `00.05 AI` start at `01` | Standard JD rule: `00–09` are reserved zeros and `10` is management; items start at **`11`** |
| `21.031 ckn-nextcloud` active or deploy Nextcloud | `21.031` is deleted and Nextcloud is rejected as too bloated. Use **`21.036 ckn-opencloud`** (clients) + custom Whisker CalDAV/calendar sync |
| Copyparty or Google Drive for client file sync | Copyparty is dead/broken. Use **OpenCloud (`21.036`)** with native desktop client for clients/workers |
| GCash or SMS for budget receipt tracking | GCash is banned/blocked on SMS. **MariBank** is primary; track via **email receipts** (`₱` PHP & `$` USD) |
| Autostart VS Code on `i3wm` WS 3; WS 8 for NSFW | Do **not** autostart VS Code; autostart **Orca IDE** on WS 3. **WS 6** = NSFW; **WS 8** = Media/Shows |
| `.docx` export for university coursework | Export coursework strictly to **PDF (`latexmk -xelatex`)** — zero `.docx` |
| `WhiskerMusic` auto-DL at `>5` plays in Opus/MP3 | Auto-download at **`play_count >= 3` (`>= 50%` played, not skipped/disliked) OR Liked**, saved as **`FLAC`** |

---

## 5. Ratified Architecture Matrix (Build to These Specs)

| Domain | Ratified Engineering Contract (`docs/version/unreleased/dev/specifications/`) |
| :--- | :--- |
| **1. Sync, Storage & DB (`sync-and-storage.md`)** | **PostgreSQL + `psycopg` (v3) + Alembic** across all stateful services (SQLite offline fallback). `030` `vzdump 300` snapshot verified (`c12a3a8`). Auto-detect `.git`: Git repos excluded from Syncthing and synced via Gitea (`08004_gitea`) + `WhiskerFleet`/`chezmoi`. Non-Git trees sync via Syncthing over NetBird. Conflicts -> side-by-side files + `ntfy` + WhiskerWork card. Komodo MongoDB capped at **5GB** (`559 MB` active). Unified DB Backup Service (`whisker-db-backup.timer`) retains 3 rolling daily dumps on `1TB HDD 1`. Encrypted Restic to Pulsed Media: 3 system repos + **per-client isolated repos** (6m human-gated review card in `backup-review-card.md`). Dynamic CPU/IO throttle (`whisker-backup-governor`) + weekly codebase / monthly general canary restores. |
| **2. `JHdS`, `JDexer`, `FoldHer` & Docs (`jhds-jdexer-foldher.md`)** | `JHdS` ("Hyper.Decimal"): opt-in unbounded $\infty$ depth, zero depth warnings, `+` "Extend the End" (`14.21`), `00.05 AI` (`11+`: `11 voice-inbox`, `12 memory-proposals`, `13 memory-logs`, `14 file-of-shame`, `15 handoffs`), `P01.70-79` general **Creative Arts, Writing & Design**. Split `schema.yaml` + gitignored `.private.schema.yaml` (`P01.1x`) + `schema.example.yaml`. `JDaml` ("J-Dam") in `41.29 JDexer`; `WhDaml` ("What Damn Hell") skill in Whisker; `JDJudge` / `WhDafuq` linter (`--require-jdex-notes`). Pure-Markdown `docs/` (CSS moved to `dev/templates/mkdocs/stylesheets/extra.css`). `41.39 FoldHer`: static SvelteKit client-side browser `.zip` + `.gitkeep` generator from `foldher.yaml`. |
| **3. `WhiskerFleet` & `i3wm` (`whiskerfleet-and-hosts.md`)** | `41.44 WhiskerFleet`: **`chezmoi`** manages `$HOME` (with 5s `inotifywait` live backup to `1TB HDD 1` + Gitea, and `age` encryption for `.private.schema.yaml`); **Ansible** manages `/` via `ansible_facts` for **AMD** (`204`, `003`), **Intel** (`200`), and **ARM64** (`212`), excluding Windows `203` by default (`hosts: all:!acer-shiroi-fukurou`). `i3wm` workspace map: **WS 1 (Screen 2):** `WhiskerMusic` + `WhiskerChat` (Discord themed, Messenger, Telegram) + `WhiskerMail` (Gmail, ProtonMail); **WS 2 (Screen 1):** Work/School Firefox; **WS 3 (Screen 1):** Personal Firefox + Orca IDE + `WhiskerDesktop`; **WS 6 (Screen 1):** NSFW; **WS 8 (Screen 1):** Media/Shows; **WS 9 (Screen 2):** `EasyEffects`; **WS 4, 5, 7, 10:** Flex. **`Pause` key** = privacy boss-key. |
| **4. `WhiskerDesktop` & `WhiskerMobile` (`whiskerdesktop-mobile-apps.md`)** | **`WhiskerDesktop`:** Castlabs Electron (Widevine DRM), in-app split-panes + multi-window `WM_CLASS` routing, embedded `openvscode-server`/`Code-OSS` + `.vsix` sideloader (`WhiskerCode`) + lightly integrated external VS Code, Orca IDE integration. **`WhiskerMusic`:** YouTube Music, Spotify Web, Jellyfin + MPRIS2 + SponsorBlock; auto-downloads **`FLAC`** to `P01` library & `205` when **`play_count >= 3` (`>= 50%` played, not skipped/disliked) OR Liked**; thumbs-down purges local file & blacklists track. `EasyEffects` auto-switches headphone/IEM vs. speaker presets. **`hibi.garden`:** Markdown + LaTeX only with background `latexmk -xelatex`. **`WhiskerMobile` (`205`):** SvelteKit 5 + Capacitor + native Android `MANAGE_EXTERNAL_STORAGE` bridge. |
| **5. Life Suite (`life-management-suite.md`)** | **Budget:** `₱` PHP (default) & `$` USD; **MariBank** primary (GCash SMS-blocked); email receipt parser deducting MariBank balance; trial `T-72h`/`T-24h`/`T-2h` alarms; **`₱0` threshold** cooling-off vault (**9 days** unresearched impulse vs. **5 days** compared/audited). **Clinical (`41.33`):** Port 100% of `phasmolysis-pebble-recall` features (100% anti-guilt) + editable XeLaTeX psychiatrist summary **3–5 days pre-visit** (`pebble-recall-clinical.md`). **Jobs:** LinkedIn + Indeed email parser, **3-Notch Desperation Dial**, Resume Template PDF + `WhiskerDesktop` browser review tab. **Homework:** Google Classroom + Messenger + LaTeX intake; **multi-line personal-experience seed box**; export strictly to **PDF (`latexmk -xelatex`)**. **Cloud/Cal:** **`21.036 ckn-opencloud`** (`10.0.0.36`) for clients/workers (retire `08002_copyparty`); custom Whisker CalDAV/GCal 2-way sync (no Nextcloud). **Groupmates:** Discord API + Messenger browser copy-paste tab. |
| **6. Security, `Verma`, & Web (`security-verma-and-web.md`)** | **`P01.9029.11 PenTester`:** Lock exposed endpoints (`015`, Komodo) behind **Authentik SSO (`08012_authentik`)** + **60s firewall deadman rollback**. **`41.45 Verma`:** Sovereign Phasmolysis **Vaultwarden-wrapper Secrets Manager** on `200`/GitHub with optional `whisker*` extensions. **Skills & Anti-Slop:** Wire `NVIDIA/SkillEvaluator` & `SkillSpector` (`<80/100` quarantined) + `erkamyaman/unslopovich` anti-slop linter; tier `41.41 Personal Context` (`CORE-ALWAYS.md` + domain overlays); deploy `everywall/ladder` internal proxy (`127.0.0.1:8130`). **Blog & Site (`41.28`):** Re-organize poetry (`P01.1x`), creative (`P01.70-79`), blog (`P01.9011`); build `lyra-on.top` in **SvelteKit + `mdsvex` + KaTeX** with `BidirectionalRedactor` + `gitleaks`. |

---

## 6. Ordered Execution Queue (Direct on `main`)

| # | Task ID & Title | Target Repo / Host | Status & Gate |
| :-: | :--- | :--- | :--- |
| **0** | **`RECON-WT-00`: Multi-Worktree & Branch Reconciliation onto `main` + Specs Deduplication** | All Repos | **DONE** (`c6c2a5c`, `f90afbb`, `ab0e4e7`, `a1cf499`, `af05012`) |
| **1** | **`INFRA-00`: Full VM 300 (`030`) `vzdump` Backup to `003` Storage** | `P01.21.003` / `030` | **DONE** (`c12a3a8` — `vzdump-qemu-300-2026_11_18-04_46_31.vma.zst` verified) |
| **2** | **`INFRA-01`: Cap Komodo MongoDB (`559 MB <= 5GB`) + Unified DB Backup Service (`3` Rolling Dumps)** | `P01.21.030` | **DONE** (`19eea63` — pre-prune `vzdump` verified; active timers running) |
| **3** | **`DB-MIG-01`: Migrate Backend Persistence (`core`, `music`, `finance`, `clinical`, `life`, `sync`) to PostgreSQL + `psycopg` (v3) + Alembic** | `41.42 Whisker` (`main`) | **PARTIAL** (Alembic initialized, SQLModel tables defined, but raw SQLite calls persist in `cooling_off.py`, `database.py`, `music/db.py`) |
| **4** | **`DOC-REVAMP-01`: Relocate `docs/stylesheets/extra.css` -> `dev/templates/mkdocs/stylesheets/extra.css`, Scrub Draft Leaks, Fix `70-79`, Recompile `MASTER-SPEC.md`** | `41.42 Whisker` & `41.38` (`main`) | **DONE** (`901f696`, `ad2bb12` — pure Markdown `docs/`, `just specs compile` & `just docs` exit 0) |
| **5** | **`CLI-WIRE-01`: Wire `whisker backup throttle` into `src/cli.py`, Fix `test_music.py` Blacklist Assertion, & Verify `28c55fa` in `lyra-on.top`** | `41.42` & `41.28` (`main`) | **DONE** (`baf44f6`, `569354a`) |
| **6** | **`SEC-01`: Apply `nftables` Allowlist (`100.86.0.0/16` + `10.0.0.0/24`) on `015`/`003`/`030` with 60s Deadman Rollback** | `015` / `003` / `030` | **DONE (REPO)** (`10babc5` — `deploy/infra/firewall/apply-with-rollback.sh` + 5 unit tests; live host run deferred per rbw quarantine) |
| **7** | **`BACKUP-01` & `CLOUD-01`: Deploy Restic Cold Backups (`030` -> Pulsed Media), Configure `036 ckn-opencloud` Spaces, Retire `08002_copyparty`, Deploy `ladder`** | `030` / `036` | **PARTIAL** (`ladder` compose deployed; restic configs authored; 036 live provisioning quarantined) |
| **7a** | **`SPEC-SWEEP-01`: Diff MASTER-SPEC against routes; add visit-packet PDF, backup `POST /throttle` and `GET /status`, review-scan API, desktop IPC handles** | `41.42 Whisker` (`main`) | **DONE** (this commit; 549 pytest passed, ruff clean, gitleaks 0 leaks, `just docs` exit 0. Bridge handles are unverified at runtime with Electron) |
| **8** | **`E2E-INT-01`: Full End-to-End Integration & Wiring Pass Across `WhiskerDesktop`, `WhiskerMobile`, `WhiskerFleet`, `FoldHer`, & `Verma`** | All Repos (`main`) | **IN PROGRESS** (Desktop WhiskerTalk `65ceaae`, WhiskerWork `e6a7c34`, WhiskerMusic `e8c26dd`; Mobile `8f74e7f`; JDexer `84b428c`; Verma `4ea9bda`; Personal Context `b16cfc4`) |

---

## 7. Deferred Wave 5 Questions (Do Not Block Execution — Ask Only When Lyra Invites)

- **Q5.01 (`030` Exposed Services Inventory):** Which exact ports/domains routed through `015 DigitalFyre Kuro Neko` to `030` should sit behind Authentik forward-auth vs. NetBird-only internal access?
- **Q5.02 (`P01.70-79` Creative Arts Subcategories):** Once `P01.70-79` is initialized, what exact categories (`71`–`79`) do you want under `70-79 Creative Arts, Writing & Design`?
- **Q5.03 (`WhiskerMail` & `WhiskerChat` Session Isolation):** Should `WhiskerChat` and `WhiskerMail` run in isolated Electron `partition="persist:..."` webviews with custom blurple/pastel CSS injection?
- **Q5.04 (`41.45 Verma` Vaultwarden CLI/SDK Contract):** Should `Verma` wrap `bws`/`rbw` against `08005_vaultwarden` exposing `verma run -- <cmd>` (in-memory env injection without `.env` files on disk)?
- **Q5.05 (`41.41 Personal Context` Tiering Split):** Confirm exact file split for `CORE-ALWAYS.md` (< 1,200 tokens) + domain context overlays (`INFRA`, `ACADEMIC`, `PRIVACY-DPO`, `FRONTEND`).

---

## 8. Done (Verified Baseline)

- **SPEC-SWEEP-01 (async store conversion and doc hygiene, 2026-11-18):** `LexicalStore` moved to a standalone async engine (`src/whiskerledger/src/whiskerledger/storage.py`, `a_*` coroutines, sync wrappers kept). `PlayTracker` and `CoolingOffVault` were already async. No `sqlite3.connect` remains in `src/` production code. `mkdocs.yml` excludes `dev/ai/` and 94 tracked `site/dev/ai/` pages were removed. Verified: `uv run pytest tests` 410 passed / 1 skipped, whiskerledger tests 77 passed, ruff clean, `just specs compile` and `just docs` exit 0, gitleaks 0 leaks. Open: root `uv run pytest` fails at collection on `src/whiskerledger/tests` (`No module named 'whiskerledger'`), pre-existing.
- **Voice inbox process route (`04d032a`, docs `1eb6b3c`):** `POST /api/v1/work/voice-inbox/process` persists the pinned Ideas Bin card via `a_process_audio`; desktop `processVoiceMemo` IPC wired. Verified: 564 pytest passed, 3/3 Postgres integration tests (readiness now probes TCP inside the container), ruff clean, 59 node tests, gitleaks 0 leaks, `just docs` exit 0.
- **Wave 0 & Wave 1B Direct-to-`main` Reconciliation:** Completed across `41.42 Whisker` (`c6c2a5c`), `41.29 JDexer` (`f90afbb`, 158 tests), `41.41 Personal Context` (`ab0e4e7`, 37 tests + SkillSpector 80+ gate), `41.44 WhiskerFleet` (`a1cf499`), and `41.39 FoldHer` (`af05012`, 24 tests).
- **`INFRA-00` (`c12a3a8`) & `INFRA-01` (`19eea63`):** Proxmox `vzdump-qemu-300-2026_11_18-04_46_31.vma.zst` verified on `003`; Komodo MongoDB pruned to `559 MB` (`<= 5GB`); `whisker-db-backup.timer` active on `030` retaining 3 rolling daily dump sets on `1TB HDD 1`.
- **Wave 2 & Wave 3 Modules Committed on `main` Across Repos:**
  - `41.42 Whisker`: `e8c26dd` (WhiskerMusic view & partitions), `d362ff7` (finance rounding), `2312ca3` (cooling-off bypass guard), `e6a7c34` (WhiskerWork board), `a23d635` (clinical Pebble port & R1/R2 cards), `4b99b23` (music play tracker & API), `65ceaae` (WhiskerTalk chat UI & SSE), `e8909e1` (sync triage cards & RRF hybrid RAG), `8f74e7f` (WhiskerMobile hibi editor, FLAC player, WAL), `10babc5` (60s deadman rollback script & unit tests), `d450a05` (SSE chat streaming route), `01f3759` (Castlabs multi-window shell), `63626e0` (LIFE-03C tests), `02b4830` (client review scan & title), `366e01d` (proposal review modal), `baf44f6` (whisker serve key reader), `569354a` (route E2E tests). 499 pytest passed, ruff clean, gitleaks 0.
  - `41.29 JDexer`: `84b428c` (JHdS unbounded depth, JDJudge checks, 70-79 rules, 175 tests pass).
  - `41.41 Personal Context`: `52a7e8d` (CORE-ALWAYS token gate), `b16cfc4` (grill-me skill adoption, 97/100 NVIDIA audit pass, clean security).
  - `41.44 WhiskerFleet`: `600644c` (rbw config sanitization & family-host exclusion check).
  - `41.45 Verma`: `4ea9bda` (mandatory --only, token scrub stream, 36 tests pass).
  - `41.28 lyra-on.top`: `a5ac69e` (redactor import from Whisker, publish leak gate, 8 tests pass).
  - `41.39 FoldHer`: `af05012` (AST evaluator, JSZip generator, 24 tests).
- **Stage 1 Post-Crash Reconciliation & Mega-Dump on `main` (`7552bc1`):** Invariant #0 Cartesian Zero-Trust codified across specifications and Personal Context (`CORE-ALWAYS.md` 1131 tokens, <1200 budget). Unabridged `020-mega-dump-2026-11-18.md` and complete interview archives (`005-complete-archive.md`) un-ignored in `.gitignore` and tracked in Git while keeping `site/dev/ai/` excluded in `mkdocs.yml`. Verified: `just specs compile && just docs` clean (100 sections compiled), `gitleaks dir .` 0 leaks.
- **Stage 2 Red Team vs. Green Team 14-Subagent Swarm Remediations on `main`:** All 58 adversarial audit findings across 7 domains independently reproduced, fixed, and verified on `main`:
  - `41.42 Whisker` (`159a09a`): Reconciled 26 pre-crash files; resolved sponsorblock categories, music sync paths, SSH timeouts, awaitable frame bytecode exceptions, and easyeffects listeners. 576 pytest passed, 0 ruff errors, 59 node tests passed, gitleaks 0 leaks.
  - `41.29 JDexer` (`a63ebbb`): Remediated J-01..J-08 (config path resolution, frontmatter contract, doc-sync, safe YAML numeric keys). 175 pytest passed, ruff clean, gitleaks 0.
  - `41.39 FoldHer` (`f1b5983`): Remediated F-01..F-04 (00-99 area formatting, disk persistence fallback, JDaml AST import/export, package imports). 29 pytest passed, ruff clean, gitleaks 0.
  - `41.44 WhiskerFleet` (`e189b29`): Remediated WF-01..WF-05 (EasyEffects path migration, systemd graphical session target, 60s deadman rollback script & Ansible role, pinentry template). `just test` clean, gitleaks 0.
  - `41.45 Verma` (`4ea9bda`): Remediated V-01..V-05 (offline flag, rbw >= 1.15.0 gate, stream redactor interactive flushing, mandatory --only allowlist). 36 pytest passed, ruff clean, gitleaks 0.
  - `41.41 Personal Context` (`75c5b31`): Remediated DC-01..DC-02 (deployed Invariant #0 to `~/.config/lyra/`, tightened `CORE-ALWAYS.md` token ceiling to 1131/1200). 22 pytest passed, SkillSpector 80+ gate, gitleaks 0.
  - `41.38 lyra_dev_tools` (`3ee6a58`): Remediated DC-03..DC-04 (bump script preserves active unreleased specs, restored strict non-zero exit codes in justfile). gitleaks 0.
  - `41.28 lyra-on.top` (`3ea00f4`): Remediated DC-05 (Authentik forward-auth SSO proxy rules and API punch-outs). gitleaks 0.

---

## 9. How to Update This File (Token-Conservation Protocol)

1. **In-Place Compaction (Keep Under 25KB):** Update this file on every turn by **compacting** resolved items directly into §4, §5, and §6. Store verbatim transcripts in `docs/dev/ai/condom/layer-0/` (`014.md`–`016.md`+) and interviews in `docs/dev/ai/specification-interviews/`.
2. **Never Dump PCH in Chat:** Update this file on disk; emit only a concise ≤15-line status report (§10) in chat.
3. **Compaction on Completion:** When a §6 task passes deterministic verification (`exit code 0`), move it to a 1-line summary in §8 with the exact command and commit hash on `main`.

---

## 10. End-of-Turn Agent Report Format (≤ 15 Lines in Chat)

```text
Task: #<N> <Title> — DONE | BLOCKED
Changed: <repo>@main:<explicit-file-paths>
Verification: <exact-command> -> exit 0 (<pass-count>)
Gitleaks: gitleaks dir . -> exit 0 (0 leaks)
Questions for Lyra: < concise question or "none" >
Next Ready Task: #<N+1>
```

---

## 11. Shareable Principles Extract (Zero-PII Public Reference)

**Philosophy:** Whisker exists to make life easier to live, not infrastructure easier to expand.
- **Local-First Truth:** Plain-text Markdown and LaTeX on the filesystem are canonical; databases and vector indices are disposable caches.
- **Generics First, Personal Overlays Second:** Core code is 100% generic; personal schemas, hostnames, and limits live in gitignored `.private.*` and `.env.yaml` overlays.
- **Zero Self-Certification:** Tasks are only complete when automated tests, linters, and secret scanners exit `0`.
- **Loop-Kill-Resummon Resilience:** Stuck agents are terminated after a 30s post-mortem context harvest and replaced by a fresh agent injected with the recovered state.
