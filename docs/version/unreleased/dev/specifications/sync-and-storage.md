# Domain Specification 1: Deterministic Sync, `030` Storage, Database Backups & Cold Replication

- **Status:** Ratified / Binding
- **Governing Interviews:** Specification Interviews 002, 003, & 004 (`Q1.1`–`Q2.3`, `Q3.01`–`Q3.04`, `Q3.15`–`Q3.18`, `Q4.03`–`Q4.10`)

---

## 1. Hardware Storage Ground Truth (`P01.21.003` & `P01.21.030`)

- **`P01.21.003` (`cezanne-kuro-neko`):** AMD Ryzen 5 5600G hypervisor hosting Proxmox VE 9.
- **`P01.21.030` (`ckn-omv-main`, VM 300):** Central Docker and processing host.
  - **Root OS Virtual Disk (on `512GB NVMe SSD`):** Hosts OS, `.78` Docker Compose/config files, and high-IOPS hot databases (`SQLite` `.db`/WAL files, active `Qdrant` vector indices, and **Komodo MongoDB capped/pruned to 5GB max**). Enforces Docker JSON log rotation (`max-size: 10m`, `max-file: 3`), weekly `docker image/builder prune`, and `journald` `SystemMaxUse=500M`.
  - **`1TB HDD 1`:** Stores canonical `P01`, `R41`, and `K11` data trees, live `chezmoi` dotfile backups, full `vzdump 300` VM backup images (`P01.21.003.49.13`), and the **last 3 rolling daily database dumps** from the Unified Database Backup Service.
  - **`500GB HDD`:** Stores cold/bulk `.28` service runtime blobs, media files, and heavy archives.
  - **Decommissioned Drives:** `320GB HDD` moved to `P01.21.203` (`acer-shiroi-fukurou`); `2TB HDD` dead and removed.

---

## 2. Step-0 Mandatory VM Backup (`INFRA-00`)

Before any storage migration, Komodo database pruning, or firewall change on `030`:
1. Run read-only `df -hT` and `du -h --max-depth=3` on `1TB HDD 1`. If free space is insufficient for VM 300's compressed image, report deletable files to Lyra first.
2. Execute Proxmox `vzdump 300 --mode snapshot --compress zstd` writing to `1TB HDD 1`, then replicate the snapshot archive to Pulsed Media (Eternal Väinämöinen).

---

## 3. Directory-Level Deterministic Sync (`204 <-> 030 <-> 200`)

1. **Auto-Detection Engine Split:**
   - **Git Repositories (`.git` present):** 100% excluded from Syncthing via auto-generated `.stignore`. Code syncs via self-hosted **Gitea (`08004_gitea`)** (`whisker-git-sync`), while untracked local overlays (`.env`, `.private.schema.yaml`) sync via `WhiskerFleet` (`chezmoi` with `age` encryption).
   - **Non-Git Trees:** Sync hub-and-spoke (`204 <-> 030 <-> 200`) via Syncthing over NetBird (`100.86.0.0/16`), excluding `.venv/`, `node_modules/`, `__pycache__/`, and `.pytest_cache/`.
2. **Always-Hot Mobile/Laptop Tier (`200` & `205`):**
   - `P01d` (`P01 Lyra Personal Index`), `00.05 AI`, active semester coursework/PDFs (`30-39 Education`), auto-downloaded `FLAC` music, and repos tagged `active-mobile` (or linked to calendar events within 72h) auto-sync continuously. An optional night-before departure prompt lets Lyra pin extra projects.
3. **Deterministic Conflict Resolution:**
   - Never overwrite or erase conflicting edits. Rename conflicting copies (`<name>.conflict-<host>-<timestamp>.<ext>`), emit an `ntfy` (`08003_ntfy`) alert, and surface a **5-Minute Triage Card in WhiskerWork** with side-by-side diffs and 3 actions: **`Keep 204`**, **`Keep 200`**, or **`Merge with AI`**.

---

## 4. Unified Database Backup Service & Dynamic Compute-Throttled Cold Backups

1. **Unified Database Backup Service (`whisker-db-backup`):**
   - Executes atomic hot dumps across all active services on `030`: `sqlite3 .backup` (Whisker, Vaultwarden, OpenWebUI), `pg_dump` (Authentik/Postgres), `mysqldump`/`mariadump` (MariaDB), and `mongodump --archive --gzip` (Komodo).
   - Retains the **last 3 daily dump sets** locally on `1TB HDD 1`; older dumps replicate exclusively to Eternal Väinämöinen.
2. **Client-Side Encrypted Restic to Pulsed Media (`Eternal Väinämöinen` 2TB VPS):**
   - **3 System Repositories:** `repo-p01`, `repo-k11`, `repo-r41` (separate AES-256-GCM encryption keys stored in Vaultwarden).
   - **Per-Client Isolated Repositories:** Automated Python orchestrator provisions a dedicated Restic repository and unique encryption key for each client (`P01.9x` and `K11.9x`).
   - **6-Month Client Expiration Queue:** At 6 months post-delivery, WhiskerWork queues a **human-gated review card** (never silent background deletion) allowing Lyra to confirm contract status, anonymize layout templates and aggregate metrics, and then trigger cryptographic key destruction + repo purge under RA 10173 Section 16.
3. **Dynamic Compute-Throttle & Canary Restores:**
   - No fixed clock schedule. `whisker-backup-governor` throttles Restic and nightly `P01d` embedding jobs (`CPUQuota=15%`, `ionice -c 3`) whenever `xprintidle` on `204`/`200` indicates active use or `030` CPU load exceeds `40%`, plus a manual CLI/WhiskerWork/i3bar toggle (`whisker backup throttle <on|off|pause>`).
   - **Tiered Canary Restores:** Automated **weekly** canary restore + SHA-256 verification for codebase repositories; **monthly** canary restore verification for all other backup buckets.
