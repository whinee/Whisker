# Domain Specification 1: Deterministic Sync, `030` Storage, PostgreSQL/Alembic Persistence & Cold Replication

- **Status:** Ratified / Binding
- **Governing Interviews:** Specification Interviews 002, 003, & 004 + Round 5 Overrules (`014.md`–`016.md`)

---

## 1. Relational Database & Schema Migration Standard (`PostgreSQL` + `Alembic` + `psycopg`)

1. **Primary Database Engine:** All stateful Whisker backend services (`src/core/`, `src/music/`, `src/finance/`, `src/clinical/`, `src/life/`, `src/sync/`, and `WhiskerLedger` metadata) standardize on **PostgreSQL** (`postgresql+psycopg://`) accessed via **SQLModel / SQLAlchemy (async)** and **`psycopg[binary]` (`psycopg` v3)**.
2. **Mandatory Alembic Migrations:** Ad-hoc `CREATE TABLE IF NOT EXISTS` DDL statements in application startup code are banned. Every schema change must be authored and applied via versioned **Alembic** migrations (`alembic/versions/`, `alembic revision --autogenerate`, `alembic upgrade head`).
3. **Standalone Offline Fallback (`REQ-EXEC-01`):** For single-machine offline users running without a PostgreSQL server, setting `DATABASE_URL=sqlite+aiosqlite:///...` runs the exact same SQLModel models and Alembic migration history against local SQLite.

---

## 2. Hardware Storage Ground Truth & Asymmetric Compute Split (`P01.21.003`, `030`, `036`)

- **`P01.21.003` (`cezanne-kuro-neko`, `10.0.0.3`):** AMD Ryzen 5 5600G hypervisor hosting Proxmox VE 9.
- **`P01.21.030` (`ckn-omv-main`, `10.0.0.30`, VM 300):** Central Docker, PostgreSQL, Qdrant, TEI, and storage processing host.
  - **Root OS Virtual Disk (on `512GB NVMe SSD`):** Hosts OS, `.78` Docker Compose/config files, PostgreSQL data volumes, active Qdrant vector indices, and **Komodo MongoDB capped/pruned to `<= 5GB`** (verified at `559 MB` after `INFRA-01` prune, backed by `04:46` `vzdump-qemu-300` snapshot on `003`). Enforces Docker JSON log rotation (`max-size: 10m`, `max-file: 3`), weekly `docker builder prune`, and `journald` `SystemMaxUse=500M`.
  - **`1TB HDD 1` (`/export/1tb-hdd-1`):** Stores canonical `P01`, `CLIENT-B`, and `CLIENT-A` data trees, live `chezmoi` dotfile backups, full `vzdump 300` VM backup images (`P01.21.003.49.13`), NFS exports to `036`, and the **last 3 rolling daily database dumps** from `whisker-db-backup.timer`.
  - **`500GB HDD`:** Stores cold/bulk `.28` service runtime blobs, media files, and heavy archives.
  - **Decommissioned Drives:** `320GB HDD` moved to `P01.21.203` (`acer-shiroi-fukurou`); `2TB HDD` dead and removed.
- **`P01.21.036` (`ckn-opencloud`, `10.0.0.36`):** Separate active Proxmox VM on `003` running OpenCloud for client/worker native desktop file sync, mounting `/export/Data` via NFS from `030`'s `1TB HDD 1`.

---

## 3. Directory-Level Deterministic Sync (`204 <-> 030 <-> 200`)

1. **Auto-Detection Engine Split (`src/sync/`):**
   - **Git Repositories (`.git` present):** 100% excluded from Syncthing via auto-generated `.stignore`. Code syncs via self-hosted **Gitea (`08004_gitea`)** (`whisker-git-sync`), while untracked local overlays (`.env`, `.private.schema.yaml`) sync via `WhiskerFleet` (`chezmoi` with `age` encryption).
   - **Non-Git Trees:** Sync hub-and-spoke (`204 <-> 030 <-> 200`) via Syncthing over NetBird (`100.86.0.0/16`), excluding `.venv/`, `node_modules/`, `__pycache__/`, and `.pytest_cache/`.
2. **Always-Hot Mobile/Laptop Tier (`200` & `205`):**
   - `P01d` (`P01 Lyra Personal Index`), `00.05 AI`, active semester coursework/PDFs (`30-39 Education`), auto-downloaded `FLAC` music, and repos tagged `active-mobile` (or linked to calendar events within 72h) auto-sync continuously. An optional night-before departure prompt lets Lyra pin extra projects.
3. **Deterministic Conflict Resolution:**
   - Never overwrite or erase conflicting edits. Rename conflicting copies (`<name>.conflict-<host>-<timestamp>.<ext>`), emit an `ntfy` (`08003_ntfy`) alert, and surface a **5-Minute Triage Card in WhiskerWork** with side-by-side diffs and 3 actions: **`Keep 204`**, **`Keep 200`**, or **`Merge with AI`**.
4. **Offline Queue & Resilient Reconnection (`REQ-HW-02`):**
   - Portable nodes (`200`, `205`, `212`) buffer offline mutations in a local SQLite WAL queue and drain idempotently into `030`'s PostgreSQL API upon NetBird reconnection.

---

## 4. Hybrid Semantic Search & Ephemeral Vector Cache (`REQ-MEM-02`)

1. **Dual-Engine Hybrid Retrieval:** Combines SQLite FTS5 / PostgreSQL full-text lexical precision (BM25) with Qdrant dense vector search (`Qwen/Qwen3-Embedding-0.6B` via TEI), unified via Reciprocal Rank Fusion ($k=60$).
2. **Heading-Aware AST Markdown Chunking:** Splits notes on `H2`/`H3` boundaries ($\le 400$ tokens) with inherited frontmatter context.
3. **Ephemeral Cache Invariant:** Vector indices and search tables are strictly rebuildable projections of the local-first Markdown source of truth.

---

## 5. Unified Database Backup Service & Dynamic Compute-Throttled Cold Backups

1. **Unified Database Backup Service (`whisker-db-backup.timer` on `030`):**
   - Executes atomic hot dumps across PostgreSQL (`pg_dump` for Whisker, Authentik, Gitea), SQLite (`sqlite3 .backup` for Vaultwarden, OpenWebUI), MariaDB (`mariadb-dump`), and MongoDB (`mongodump` for Komodo), retaining the **last 3 daily dump sets** with `SHA256SUMS` on `1TB HDD 1`.
2. **Client-Side Encrypted Restic to Pulsed Media (`Eternal Väinämöinen` 2TB VPS):**
   - **3 System Repositories:** `repo-p01`, `repo-k11`, `repo-r41` (separate AES-256-GCM keys in Vaultwarden).
   - **Per-Client Isolated Repositories:** Dedicated Restic repository and unique encryption key per client (`P01.9x` and `CLIENT-A.9x`), governed by the **6-Month Human-Gated Review Card** (`backup-review-card.md`) before cryptographic erasure under RA 10173 Section 16.
3. **Dynamic Compute-Throttle & Canary Restores:**
   - `whisker-backup-governor.service` throttles Restic and nightly `P01d` embedding jobs (`CPUQuota=15%`, `ionice -c 3`) whenever `xprintidle` on `204`/`200` is active or `030` CPU load exceeds `40%`, alongside `whisker backup throttle <on|off|pause>` CLI and `i3bar` status telemetry.
   - **Tiered Canary Restores:** Automated **weekly** canary restore + SHA-256 verification for codebase repositories; **monthly** canary restore verification for all other backup buckets.
