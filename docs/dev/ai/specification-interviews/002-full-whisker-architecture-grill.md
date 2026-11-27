---
name: specification-interview-002
description: Full Whisker Architecture & Systems Deep-Grill (Homelab, Storage, Knowledge, Memory, Swarms, Privacy, Surfaces, Life Management)
metadata:
  interview_id: "002"
  author: "Lyra Phasma"
  interviewer: "Antigravity (spec-curator)"
  date: "2026-11-27"
  status: "open"
  target_environment: "Obsidian"
  governing_brief: "docs/dev/ai/condom/layer-0/ & specification-interviews/001.md"
---

# Specification Interview 002: Full Whisker Architecture & Systems Deep-Grill

## Protocol & How to Answer in Obsidian

This interview is an offline, standalone architectural intake document designed to be completed inside Obsidian at your own pace without conversational pressure, chatbot nagging, or round-trip API latency. It synthesizes the full architectural constellation of the Whisker monorepo, Personal Context, infrastructure hosts, and autonomous multi-agent systems.

### Rules for Answering:
1. **Pacing & Energy:** Answer in any order. If you have 5 minutes between agent runs or during your daily bus commute between Dasmariñas and Indang, tackle one question that matches your current cognitive energy.
2. **Standard Answers:**
   - Write your substantive answers directly inside the `> Answer:` block under each question.
   - If undecided, write `idk` (agents will research and formulate 2–3 options with explicit trade-offs).
   - If you want to defer, write `skip` (agents will hold without closing).
   - If not applicable, write `n/a` (permanently closed).
3. **Freeform Scratchpads:** Use the `#### Freeform Scratchpad / Brainstorming` block under each question and section to jot down unconstrained thoughts, stream-of-consciousness ideas, ASCII diagrams, or tangential considerations without worrying about formal formatting or schema syntax.
4. **No Arbitrary Line Wrapping:** Adhere strictly to the workspace invariant. Never hard-wrap paragraphs or answer blocks for column width. Soft wrapping in Obsidian handles visual display.

---

## Domain A: Multi-Host Hardware Topology & Network Mesh

This domain addresses the multi-node infrastructure mesh across physical hosts, hypervisors, and mobile edge devices (`ckn-omv-main` VM 030, `cezanne-kuro-neko` hypervisor 003, `cezanne-shiroi-neko` workstation 204, `yoga-akai-neko` laptop 200, `tapas-aoi-neko` phone 205, and `whiskerframe` cyberdeck 212), NetBird mesh routing (`100.86.0.0/16`), intermittent 4G roaming over long commutes, and offline-first transactional queueing.

### Domain A Freeform Scratchpad / Brainstorming

```text
[Jot down overall thoughts on multi-host networking, NetBird routing, mobile degradation, roaming disconnects, or hardware host boundaries here]
```

---

### Question A.01: Network Partitioning, Intermittent 4G Roaming & Latency Chokes between Indang and Dasmariñas

**Tension Flag & Context:** Your daily routine involves a two-hour transit between Dasmariñas and Cavite State University (CvSU) in Indang over Philippine cellular networks without 5G, relying strictly on intermittent 4G/LTE mobile data via your phone (`205 tapas-aoi-neko`). Cellular roaming introduces high packet loss, frequent TCP resets, CGNAT rebinding, and complete signal blackouts. On the server, `whisker/sync/routes.py` already implements batch WAL mutation ingestion (`POST /api/v1/sync/mutations` accepting `WalMutation` batches) and delta retrieval (`GET /api/v1/sync/pull`). However, mobile clients (such as local CLI or agent daemons running on laptop `200` or cyberdeck `212`) currently lack an automated local client-side spooler. If client daemons attempt synchronous unbuffered HTTP calls to `http://100.86.0.30:8000/api/v1/sync/mutations` while traversing cellular dead zones, worker threads hang and CLI/GUI surfaces freeze.

**Specific Prompt:** What is the exact failure model, connection timeout, and local spooling policy for mobile Whisker clients operating over degraded 4G? Should client daemons enforce an aggressive connection timeout (e.g., 3 seconds) with immediate fallback to a local SQLite or append-only JSONL Write-Ahead Log in `~/.local/share/whisker/wal/`, and what deterministic retry daemon or NetBird network-online event hook handles causal re-ordering and batch replay upon reconnection?

> Answer:

#### Freeform Scratchpad / Brainstorming (A.01)

```text

```

---

### Question A.02: Host 030 (`ckn-omv-main`) Compute Envelope vs Host 003 (`cezanne-kuro-neko`) Hypervisor Boundary & Resource Starvation

**Tension Flag & Context:** In `001.md`, you clarified: `P01.21.030` is `ckn-omv-main`, Proxmox VM 300 residing on bare-metal hypervisor `P01.21.003 cezanne-kuro-neko` (AMD Ryzen 5 5600G, 16GB RAM). VM 030 runs OpenMediaVault (OMV), Samba, NFS, Komodo Periphery, and container stacks (ntfy, Authentik, Vaultwarden, Syncthing). The production homelab stack in `deploy/komodo/compose.yaml` packages `whisker-ui` (port 3000), `whisker-api`, `whiskerledger`, `qdrant` (`qdrant/qdrant:v1.20.0-unprivileged`), and `tei` (`ghcr.io/huggingface/text-embeddings-inference:cpu-1.9` running `--model-id Qwen/Qwen3-Embedding-0.6B`) with `cap_drop: [ALL]` on an internal air-gapped bridge `whisker-internal`. While nightly embedding runs are scheduled via `deploy/infra/whiskerledger-nightly-embed.service` with `Nice=10` and `IOSchedulingClass=idle`, `deploy/komodo/compose.yaml` defines zero container cgroups resource limits (`mem_limit` or `cpus`). Under concurrent agent indexing or mass vector sync, unconstrained CPU inference risks exhausting VM 030's memory and CPU, starving core NAS file-sharing and Authentik authentication.

**Specific Prompt:** What is the strict architectural boundary between bare-metal hypervisor 003 and guest VM 030 for AI workloads? Should TEI embeddings and Qdrant vector operations execute within VM 030 governed by explicit Docker compose resource caps (e.g., `mem_limit: 2g`, `cpus: 2.0`), or should CPU-intensive embedding tasks be isolated into a dedicated unprivileged Proxmox LXC container on host 003, or offloaded via batch jobs to workstation `204` when active?

> Answer:

#### Freeform Scratchpad / Brainstorming (A.02)

```text

```

---

### Question A.03: Workstation (`P01.21.204 Cezanne Shiroi Neko`) Dual-Boot OS Partitioning, Btrfs Subvolume Snapshots & Desktop-to-Homelab Sync Staging

**Tension Flag & Context:** Main workstation `204` (`cezanne-shiroi-neko`, 10.0.0.204, Ryzen 5 5600G, 16GB RAM, 1TB NVMe SSD) dual-boots Fedora Linux 45 (with i3wm and Btrfs) and Windows (LTSC / ReviOS). Automated preflight Btrfs snapshots are implemented in `deploy/ansible/backup_hook.sh` using nanosecond timestamping (`%Y%m%d-%H%M%S-%N`) with automatic zero-prompt rollback on failure. In `whisker/sync/git_sync.py`, `run_git_sync` inspects git trees, skips dirty trees (`skipped-dirty`), and auto-generates `.stignore` blocks via `whisker/sync/gitdetect.py` to prevent Syncthing from touching git repositories. However, when `204` boots into Windows for gaming or creative work, Linux daemons are completely offline. During these multi-day offline windows, non-git Johnny.Decimal notes and Obsidian files continue mutating on `030` or `200`.

**Specific Prompt:** When `204` boots back into Fedora after being offline in Windows, what automated synchronization handshake reconciles file changes? Does a boot-time systemd service trigger `whisker sync git --apply` and reconcile Syncthing file conflicts into `whisker.sync.conflicts.TriageCard` before local agent swarms resume execution on `204`?

> Answer:

#### Freeform Scratchpad / Brainstorming (A.03)

```text

```

---

### Question A.04: Mobile Laptop (`P01.21.200 Yoga Akai Neko`) Always-Hot Dataset Curation, Thermal Throttling & Pre-Commute Sync Protocols

**Tension Flag & Context:** Laptop `200` (`yoga-akai-neko`, 10.0.0.200, Lenovo Yoga Slim 7, Intel Core i7 / Iris Xe) is your primary mobile device for university campus and hackathons, operating under `tlp` and `thermald`. The Always-Hot synchronization tier is codified in `whisker/sync/hub.py` via `FolderSpec(hot=True)`, where `plan_devices` restricts mobile spokes (`topology.mobile`) strictly to hot folders. In `whisker/sync/git_sync.py`, `run_git_sync` skips dirty git repositories (`skipped-dirty`). However, if laptop `200` has pending uncommitted notes or in-flight code when you abruptly close the lid to catch a bus, systemd enters suspend immediately. There is currently no pre-suspend inhibitor or sleep hook to flush pending WAL mutations or checkpoint dirty git working trees before Wi-Fi drops.

**Specific Prompt:** How is pre-commute dataset staging verified before leaving home, and how does laptop `200` handle abrupt lid-close suspend events? Should a systemd sleep hook (e.g. `/usr/lib/systemd/system-sleep/whisker-pre-suspend.sh`) or `systemd-inhibit` lock be deployed to flush pending mutations via `whisker/sync/routes.py` and create an automated WIP git safety stash before network interfaces go down?

> Answer:

#### Freeform Scratchpad / Brainstorming (A.04)

```text

```

---

### Question A.05: Cyberdeck (`P01.21.212 WhiskerFrame` Pi Zero 2W) Storage Envelope, Btrfs Flash Wear & Power Collapse Under Load

**Tension Flag & Context:** Host `212` (`whiskerframe`, 10.0.0.212) is a battery-powered cyberdeck built around a Raspberry Pi Zero 2W (quad-core ARM64 Cortex-A53, 512MB RAM) and an internal 250GB SATA SSD connected over USB 2.0 formatted with Btrfs. In `deploy/ansible/inventory/hosts.yaml`, `whiskerframe` is grouped under `makers` and `arm_hosts`, and is excluded from `deploy/ansible/playbooks/workstation_parity.yaml` (Docker CE and heavy workstation toolchains target `workstations:!acer-shiroi-fukurou` only). Hardware telemetry belongs to project `P01.9008`. Given the 512MB RAM ceiling and USB 2.0 bus bottleneck, running local Python API servers, full Syncthing daemons, or vector indexing on `212` causes memory exhaustion, severe thermal throttling, and battery brownouts.

**Specific Prompt:** What is the exact execution and network boundary for `P01.21.212` in the Whisker mesh? Is `212` restricted to a lightweight display terminal (displaying `whisker-ui` at `http://100.86.0.30:3000` or running an SSH/TUI client) and low-overhead telemetry beacon, with all local container runtimes and indexing strictly banned? What is the explicit storage allocation on the 250GB Btrfs SSD (e.g., read-only cached documentation slice vs transient telemetry buffer)?

> Answer:

#### Freeform Scratchpad / Brainstorming (A.05)

```text

```

---

### Question A.06: Mobile Client (`P01.21.205 Tapas Aoi Neko`) Android ADB Audio Loopback, Scrcpy Stability & Background Doze Modes

**Tension Flag & Context:** Mobile phone `205` (`tapas-aoi-neko`, Redmi Note 12) serves as your portable communication bridge. In `deploy/infra/phone-mic-setup.sh` and `deploy/infra/phone-mic.service` (backed by `scripts/audio/phone_mic_bridge.sh`), production audio streaming routes microphone audio into Linux via PipeWire loopback (`phone_mic_sink` null sink and `phone_mic` source) using `scrcpy --audio-source=mic` targeting ADB endpoint `10.0.0.206:5555`. While effective when seated at workstation `204` on home Wi-Fi (`10.0.0.0/24`), this pipeline fails entirely while commuting: `10.0.0.206` is unreachable over cellular networks, and Android HyperOS/MIUI Doze Mode terminates background ADB TCP daemons and puts sockets to sleep when the screen locks. Offline voice memo intake is handled by `src/life/voice_inbox.py` (hardened with `LIFE-VULN-001` frontmatter sanitization and batch exception handling).

**Specific Prompt:** How should Whisker partition real-time microphone bridging from mobile voice intake on `205`? Should `deploy/infra/phone-mic.service` remain strictly a desk-tethered Wi-Fi loopback, while commute voice memo capture relies on offline audio recording synced via Syncthing/ntfy into `src/life/voice_inbox.py` or a mobile web intake form on `whisker-ui`?

> Answer:

#### Freeform Scratchpad / Brainstorming (A.06)

```text

```

---

### Question A.07: NetBird Mesh VPN Routing (`100.86.0.0/16`), Edge Node 015 (`DigitalFyre Kuro Neko`), WireGuard Handshake Drops & Split-DNS Fallback

**Tension Flag & Context:** All devices communicate over NetBird mesh VPN on subnet `100.86.0.0/16` (`100.86.1.0/24` home LAN, `100.86.2.0/24` roaming). Public VPS `015` (`digitalfyre-kuro-neko`, IP `45.114.119.98`, NetBird IP `100.86.0.15`) is the sole active cloud edge node (`21.014 Metro` is permanently dead/stale). In `deploy/infra/firewall/015-allowlist.nft`, prerouting rules accept TCP ports `22, 2222, 8000, 8120, 9120` strictly from `@allowlist_v4` (`100.86.0.0/16` and `10.0.0.0/24`), dropping all raw WAN ingress. In `deploy/infra/firewall/030-allowlist.nft`, NAS and admin ports are likewise restricted, with 60-second deadman rollbacks governed by `deploy/infra/firewall/apply-with-rollback.sh`. Because the Whisker API (port 8000) is firewalled from the public internet, roaming mobile clients cannot fail over to a raw public edge domain without traversing the NetBird WireGuard tunnel (`wt0`). When transitioning between Wi-Fi and 4G, WireGuard peer renegotiation can cause split-DNS lookups for `ckn-omv-main.lyra-on.top` to fail or leak to public DNS.

**Specific Prompt:** How do mobile Whisker clients resolve backend endpoints across dynamic network transitions? Should mobile client configurations hardcode static NetBird mesh IPs (`http://100.86.0.30:8000` for API, `http://100.86.0.30:3000` for UI) to bypass DNS fragility during cellular roaming, and what retry policy buffers client transactions while WireGuard handshakes complete?

> Answer:

#### Freeform Scratchpad / Brainstorming (A.07)

```text

```

---

### Question A.08: Store-and-Forward Transactional WAL Queuing, Conflict Triage & Resumable Network Outage Recovery

**Tension Flag & Context:** In `whisker/sync/routes.py`, the store-and-forward WAL ingestion engine is implemented via `POST /api/v1/sync/mutations` accepting `WalMutation` batches (`BatchMutationsIn`). It applies atomic file writes (`_atomic_write`), path traversal fencing (`_safe_resolve`), and Last-Write-Wins mtime timestamping (`incoming_ts >= disk_mtime_ms`). When an incoming mutation has a timestamp older than disk mtime (`incoming_ts < disk_mtime_ms`), `whisker.sync.conflicts.handle_conflict` safely renames the incoming copy to `<name>.conflict-<host>-<timestamp>.<ext>`, sends a high-priority ntfy alert, and constructs a `TriageCard` containing a side-by-side unified diff and actions (`Keep 030`, `Keep <node>`, `Merge with AI`). Resolution actions are processed via `_apply_triage`. However, while `Keep 030` (`conflict.unlink()`) and `Keep <node>` (`os.replace(conflict, original)`) are fully functional, selecting `Merge with AI` currently returns `"merge_ai is not implemented"`. Furthermore, mobile clients lack an offline local database spooler to buffer mutations before sending.

**Specific Prompt:** How should the unresolved `Merge with AI` action in `whisker/sync/routes.py` (`_apply_triage`) execute: what specific LLM prompt, 3-way merge heuristic, or human-in-the-loop review workflow reconciles conflicting Markdown notes? On the client side, what local embedded database or spool file buffers mutations on `200` and `212` while disconnected, and how are server deltas from `GET /api/v1/sync/pull` merged safely into local working files upon reconnection?

> Answer:

#### Freeform Scratchpad / Brainstorming (A.08)

```text

```

---

## Domain B: Storage Architecture & OMV Relocation

This domain addresses disk allocation on host 030 (`ckn-omv-main`), mitigating root NVMe storage exhaustion, safely migrating live Docker and Komodo volumes to secondary mechanical storage (`1TB HDD 1`), safeguarding active services (Vaultwarden, Authentik, OpenWebUI), executing Proxmox `vzdump` snapshots, managing unified database dumps, and orchestrating client-side encrypted Restic cold backups to Pulsed Media (Eternal Väinämöinen).

### Domain B Freeform Scratchpad / Brainstorming

```text
[Jot down overall thoughts on disk exhaustion, NVMe vs HDD relocation, database dumps, Restic repos, or Pulsed Media backup strategies here]
```

---

### Question B.01: Host 030 Root NVMe Space Management: Daemon-Level Logging Defaults vs Guest Alert Thresholds

**Tension Flag & Context:** In `deploy/komodo/compose.yaml`, all Whisker containers enforce `max-size: 10m` and `max-file: 3`, and `deploy/infra/komodo-mongo-prune.sh` automates `docker builder prune -f --reserved-space 5GB`. However, host 030 (`ckn-omv-main`) runs additional standalone services outside the Whisker compose tree. Without a global logging default in `/etc/docker/daemon.json`, unmanaged containers can still exhaust the 64GB root virtual disk (`local-lvm:vm-300-disk-0`), triggering kernel journaling panics and read-only remounts. Relocating Docker `data-root` entirely to spinning disk `1TB HDD 1` degrades OverlayFS container startup performance by 10x to 50x.

**Specific Prompt:** Will `/etc/docker/daemon.json` enforce global log rotation defaults across all host containers on 030, or will root partition exhaustion be guarded via a systemd disk monitor checking root space every 5 minutes and triggering ntfy alerts at 85% capacity?

> Answer:

#### Freeform Scratchpad / Brainstorming (B.01)

```text

```

---

### Question B.02: OMV Storage Tiering: Symlink Indirection vs Explicit Compose Bind Mount Overrides

**Tension Flag & Context:** `scripts/infra/migrate_omv_storage.sh` partitions services into fast NVMe (`FAST_SERVICES=("qdrant" "whiskerledger" "sqlite" "db")` at `/srv/whisker/fast-storage`) and bulk HDD (`NON_DISRUPTIVE_COMPONENTS=("whiskerledger-uploads" "qdrant-snapshots" "tei-cache" "backup-archives")` at `${TARGET_MOUNT}/services/whisker/data`). In Phase 5, the script creates host symlinks (`ln -s`) pointing old paths to new storage mounts. However, `deploy/komodo/compose.yaml` enforces `bind: {create_host_path: false}` and supports explicit environment variable overrides (`DATA_DIR_QDRANT_STORAGE`, `DATA_DIR_QDRANT_SNAPSHOTS`, `DATA_DIR_API`). Docker bind mounts across host symlinks can bypass inotify file monitoring and fail silently if target mountpoints unmount.

**Specific Prompt:** Should container volume mounts strictly consume explicit host directory paths defined via Komodo environment overrides (`.env`), or is host-level symlink redirection maintained by `migrate_omv_storage.sh` accepted as the primary tier routing mechanism?

> Answer:

#### Freeform Scratchpad / Brainstorming (B.02)

```text

```

---

### Question B.03: Komodo MongoDB 5GB Cap: WiredTiger Collection Compaction Locking & Pre-Prune Warning Thresholds

**Tension Flag & Context:** `deploy/infra/komodo-mongo-prune.sh` prunes `db.Update`, `db.Alert`, and `db.Stats` records older than 14 days and triggers WiredTiger space reclamation via `db.runCommand({ compact: "..." })`. It enforces a 5GB ceiling by dropping down to an emergency 3-day retention prune if storage exceeds 5GB. However, WiredTiger `compact` takes an exclusive collection lock that stalls concurrent write operations. Furthermore, the script lacks an intermediate warning threshold before executing the destructive 3-day emergency purge.

**Specific Prompt:** What scheduling cadence governs `komodo-mongo-prune.sh` (e.g., systemd timer `komodo-mongo-prune.timer` at 03:30 vs Komodo scheduled automation), and what alerting mechanism notifies the operator when MongoDB reaches 4.5GB (90%) before an emergency prune purges 11 days of deployment telemetry?

> Answer:

#### Freeform Scratchpad / Brainstorming (B.03)

```text

```

---

### Question B.04: High-Security Service Protection: Multi-Stack Isolation & Out-of-Band Migration Safety

**Tension Flag & Context:** `scripts/infra/migrate_omv_storage.sh` protects critical identity and password services via `PROTECTED_SERVICES=("vaultwarden" "openwebui" "open-webui" "authentik" "postgres" "mysql")`, exiting immediately with code 3 if targeted without `--force-protected`. Atomic database dumps are captured online by `deploy/infra/whisker-db-backup.sh` via Python `sqlite3.backup` API and `pg_dump`. Crucially, `08005_vaultwarden` and `08012_authentik` run in independent Komodo stacks, not under Whisker's `COMPOSE_FILE` (`/srv/whisker/compose.yaml`). If forced migration is ever required, `migrate_omv_storage.sh` cannot stop or restart these independent containers.

**Specific Prompt:** When manual migration of Vaultwarden or Authentik is required using `--force-protected`, what orchestration protocol manages their independent Komodo compose stacks, and how does the migration workflow verify SQLite/PostgreSQL checksums before unlinking original database paths?

> Answer:

#### Freeform Scratchpad / Brainstorming (B.04)

```text

```

---

### Question B.05: Proxmox `vzdump 300` Snapshot Lifecycle: Hypervisor Passthrough Constraints & Secondary Offsite Replication

**Tension Flag & Context:** In production, `1TB HDD 1` (`sdc1`) is passed through directly to VM 300 via `scsi4: ...,backup=0`. Proxmox hypervisor `003` cannot mount `sdc1` concurrently without corrupting Btrfs metadata. Consequently, `vzdump 300 --mode snapshot --compress zstd` dumps to hypervisor local NVMe (`/var/lib/vz/dump`), where `INFRA-00` verified archive `vzdump-qemu-300-2026_11_18-04_46_31.vma.zst` (28GB) via `zstd -t`. Because `003` has only ~80GB free on `/var/lib/vz`, retaining multiple full VM snapshots locally is impossible.

**Specific Prompt:** How is the verified `.vma.zst` image transferred off the hypervisor's root storage: does an automated post-backup hook pull the archive into `1TB HDD 1` via in-guest SSH/NFS, or does `003` push the snapshot directly to Pulsed Media (Eternal Väinämöinen)? During live snapshot creation, does QEMU Guest Agent (`qemu-guest-agent`) execute `fsfreeze` hooks to quiesce running guest databases?

> Answer:

#### Freeform Scratchpad / Brainstorming (B.05)

```text

```

---

### Question B.06: Unified Database Backup Pipeline: Verification Gating & Safe Rolling Retention Pruning

**Tension Flag & Context:** `deploy/infra/whisker-db-backup.sh` captures online hot backups across SQLite (`sqlite3.backup` API with `pages=250`), PostgreSQL (`docker exec ... pg_dump`), MariaDB (`mariadb-dump`), and MongoDB (`mongodump --archive --gzip`), writing checksums to `SHA256SUMS` and maintaining 3 rolling daily sets on `1TB HDD 1`. However, if a container fails during dump execution, the script issues a warning and still writes a timestamped directory with a partial `SHA256SUMS` manifest. The retention pruning loop checks only directory count (`TOTAL_SETS > RETENTION_SETS`), meaning consecutive failed backup runs will prune older valid dumps.

**Specific Prompt:** How should `whisker-db-backup.sh` gate its retention pruning: should pruning abort immediately if any database dump fails or produces a zero-byte file, and should `pg_dump` switch from plain SQL gzip to PostgreSQL custom format (`-Fc`) for selective object restore capabilities?

> Answer:

#### Freeform Scratchpad / Brainstorming (B.06)

```text

```

---

### Question B.07: Client-Side Encrypted Restic Cold Backups: Offsite Snapshot Pruning Policy & Append-Only SFTP Security

**Tension Flag & Context:** `deploy/backup/restic-backup.sh` pushes client-side encrypted Restic backups to Pulsed Media 2TB Eternal Väinämöinen over SFTP (`RESTIC_OFFSITE_TARGET=sftp:PULSED_USER@PULSED_HOST:/restic`), while `deploy/backup/restic-canary.sh` verifies integrity via weekly codebase and monthly general canary restores. However, `restic-backup.sh` executes only `restic backup`; it does not implement `restic forget` or `restic prune`. Unchecked snapshot accumulation will eventually exhaust the 2TB VPS allocation.

**Specific Prompt:** What automated job executes offsite Restic retention (`--keep-daily 7 --keep-weekly 4 --keep-monthly 6`), and does the Pulsed Media SFTP endpoint enforce append-only mode (e.g. via restricted restic REST server or SSH forced command wrapper) to prevent a compromised host 030 from deleting historic offsite snapshots?

> Answer:

#### Freeform Scratchpad / Brainstorming (B.07)

```text

```

---

### Question B.08: Multi-Repository Restic Key Management: Client Namespace Segregation (`P01.9x`, `K11.9x`) vs Governor Throttling

**Tension Flag & Context:** Workstation activity monitoring and CPU throttling are fully implemented in `src/backup/governor.py` and `src/backup/throttle.py`: `whisker-backup-governor.service` checks `xprintidle` (<60s) and system load ratio (>0.40), setting `CPUQuota=15%` on `whisker-backup-job.service` during active user periods. However, `deploy/backup/backup.env.example` and `deploy/backup/restic-backup.sh` only accept a single global `RESTIC_PASSWORD_FILE`. The architecture mandates isolated cryptographic keys across system entities (`P01`, `K11`, `R41`) and individual client namespaces (`P01.9x`, `K11.9x`).

**Specific Prompt:** How does `whisker-backup-job.service` resolve discrete repository encryption keys across distinct client namespaces: will passwords be retrieved dynamically via Vaultwarden CLI / Verma wrapper per repository target, or staged in discrete root-only key files (`/etc/whisker-backup/keys/<repo>.key`)?

> Answer:

#### Freeform Scratchpad / Brainstorming (B.08)

```text

```
```

---

### One Concrete Next Step (under 2 minutes)

Apply calibrated text directly to `docs/dev/ai/specification-interviews/002-full-whisker-architecture-grill.md` replacing lines 183 to 310. Run `git diff docs/dev/ai/specification-interviews/002-full-whisker-architecture-grill.md` to confirm clean replacement.

---

## Domain C: Knowledge Architecture & Hyperdecimal System

This domain addresses the file-system-level knowledge structure, the transition from monolithic `P01.yaml` to the seven split modular YAMLs in `systems/P01/`, the infinite nesting grammar of the Johnny HyperDecimal System (`JHdS`), "Extend the End" (`+` prefix) conventions, the boundary between standalone `41.29 JDexer` (`jdaml`) and the in-tree `whdaml` skill, note pairing requirements, Hibi.garden / Obsidian Markdown interoperability, `.private.schema.yaml` concealment, and `FoldHer` templating.

### Domain C Freeform Scratchpad / Brainstorming

```text
[Jot down overall thoughts on Johnny.Decimal, JHdS nesting, split YAML schemas, jdaml vs whdaml, Obsidian wikilinks, or schema concealment here]
```

---

### Question C.01: Modular Seven-YAML Directory (`systems/P01/`) vs Legacy Monolithic `P01.yaml` Real-Time Parsing Latency & AST Caching

**Tension Flag & Context:** The authoritative Johnny.Decimal schema lives in the seven modular YAML files under `41.29 JDexer/systems/P01/` (`system.yaml`, `schema.yaml`, `device_roots.yaml`, `backup_tiers.yaml`, `data_buckets.yaml`, `config.yaml`, `linting.yaml`), superseding the legacy monolithic `P01.yaml`. Per `skills/jdaml/SKILL.md`, Whisker maintains zero in-tree schema parser code, invoking `jdaml validate` as an external subprocess tool. When multi-agent swarms execute high-frequency linting loops, invoking a separate Python subprocess to parse and validate seven distinct YAML files via PyYAML/Pydantic v2 introduces 150-300ms of latency per turn.

**Specific Prompt:** What technical execution and caching model governs reading the seven modular YAMLs during high-frequency agent tool execution? Should `jdaml` implement an mtime/hash-keyed binary cache (e.g. msgpack or SQLite cache in `.cache/`) or a persistent daemon socket, or is CLI invocation latency acceptable given bounded agent execution cadences?

> Answer:

#### Freeform Scratchpad / Brainstorming (C.01)

```text

```

---

### Question C.02: Hyperdecimal Johnny.Decimal System (`JHdS`) Infinite Nesting Grammar vs Anti-Labyrinth Warning Enforcement

**Tension Flag & Context:** Standard Johnny.Decimal enforces `Area -> Category -> ID (XX.YY)`. In `41.29 JDexer/jdaml/grammar.py`, `JHDSGrammar.parse()` and `is_valid_jhds()` support arbitrary numeric decimal depth without recursion crashes (empirically verified up to 100 levels in `tests/adversarial/test_adv_08_jdexer.py::test_adv_jdex_001_infinite_hyperdecimal_nesting`). However, in `jdaml/validator.py`, the validator actively emits `ANTI_LABYRINTH_WARNING` whenever directory depth exceeds 5 levels (`len(rel_path.parts) > 5`), verified in `tests/adversarial/test_adv_08_jdexer.py::test_adv_jdex_003_anti_labyrinth_depth_boundary`.

**Specific Prompt:** How must Whisker autonomous agents handle `ANTI_LABYRINTH_WARNING` diagnostics during directory scaffolding? When scaffolding deeply nested software trees (e.g. `src/whiskerledger/src/whiskerledger/...`) that legitimately exceed 5 levels, does the warning block execution requiring operator sign-off, or can `systems/P01/linting.yaml` define path-specific depth exclusion rules?

> Answer:

#### Freeform Scratchpad / Brainstorming (C.02)

```text

```

---

### Question C.03: "Extend the End" (`+` Prefix) Semantic Tagging vs Metadata & Backup Tier Inheritance

**Tension Flag & Context:** In `41.29 JDexer/jdaml/grammar.py`, the "Extend the End" standard (`+` prefix, e.g. `41.42+patch-01` or `+ITEC50`) is parsed via `RE_EXTEND_TAG`, `RE_EXTENDED_ITEM`, and `RE_EXTEND_THE_END_DIR`, setting `JDIDFormat.EXTEND_THE_END`. In `jdaml/validator.py`, subdirectories inside extended containers (`inside_extend`) bypass missing-node schema diagnostics. However, while syntax and schema traversal bypasses are implemented, policies for metadata propagation remain unresolved.

**Specific Prompt:** How do folders bearing `+` extensions inherit backup tiers (`backup_tiers.yaml`) and data bucket policies (`data_buckets.yaml`) from their parent Johnny.Decimal category? Does an extended project directory like `14.21+patch` inherit Tier B retention from Category `14`, or is it treated as ephemeral Tier E storage until explicitly indexed?

> Answer:

#### Freeform Scratchpad / Brainstorming (C.03)

```text

```

---

### Question C.04: Standalone `jdaml` Engine (`41.29 JDexer`) Subprocess Execution & Environment Resilience Contracts

**Tension Flag & Context:** In `skills/jdaml/SKILL.md`, Whisker codifies strict decoupling: Whisker embeds zero JDaml Python modules in `src/` and interacts with `jdaml` strictly as a standalone CLI tool or via `uv run --project "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer" jdaml validate` (verified by `tests/adversarial/test_adv_08_jdexer.py::test_adv_jdex_006_skill_specification_decoupling_contracts`). The alias `whdaml` in `41.29 JDexer/whdaml/__init__.py` exists solely for backward compatibility.

**Specific Prompt:** How is execution resilience guaranteed across diverse runtimes where `41.29 JDexer` is not mounted at its local path (e.g. Docker/Komodo containers, headless Pi Zero 2W cyberdeck, or CI runners)? Should Whisker support an environment variable override (`JDEXER_HOME`), fall back to a standalone installed binary on `PATH`, or publish `jdaml` as an installable internal wheel?

> Answer:

#### Freeform Scratchpad / Brainstorming (C.04)

```text

```

---

### Question C.05: Storage-Only Folder Allocations vs Markdown Note Index (`P01d`) Cross-Tree Pairing

**Tension Flag & Context:** In `41.29 JDexer/systems/P01/device_roots.yaml`, the physical files tree (`/home/lyra/systems/P01 Lyra Personal` = `files`) and the Obsidian note index (`/home/lyra/systems/P01 Lyra Personal Index` = `index` / `P01d`) are decoupled directory roots. In `jdaml/validator.py`, an opt-in `--require-jdex-notes` flag checks for `00 Index.md` or `Index.md`, while `jdaml prune` prunes empty directories while preserving `.gitkeep` and index notes (tested in `test_adv_jdex_013_directory_prune_traversal_and_preservation`).

**Specific Prompt:** What automated mechanism maintains cross-root alignment between `P01` storage folders and `P01d` Markdown index notes? When an agent scaffolds a new category or item folder in `P01 Lyra Personal`, does Whisker automatically generate a paired stub index note in `P01 Lyra Personal Index`, and what areas (e.g. `00-09 Inbox`, ephemeral downloads, `scripts/ai/tmp/`) are exempt from pairing?

> Answer:

#### Freeform Scratchpad / Brainstorming (C.05)

```text

```

---

### Question C.06: Interoperability Bridge Between Hibi.garden LaTeX Rendering and Obsidian Wikilinks

**Tension Flag & Context:** In `src/sync/notes.py`, `NoteSyncAdapter.sync()`, `wikilinks_to_hibi()`, and `hibi_to_wikilinks()` convert bidirectional `[[Target|Label]]` Obsidian links to standard Markdown `[Label](target.md)` links, preserving frontmatter and resolving conflicts via SHA-256 (verified in `tests/adversarial/test_adv_08_jdexer.py::test_adv_jdex_010_notes_sync_adapter_tampered_frontmatter_and_conflict`). Per Personal Context (`AGENTS.md`), technical deliverables use LaTeX compiled via `latexmk -xelatex` (never pdfLaTeX).

**Specific Prompt:** How does `src/sync/notes.py` prevent regex corruption of math environments where pipe characters appear inside equations (e.g. conditional probability $P(A|B)$ or set builders) during wikilink conversion? What pipeline bridges complex XeLaTeX math rendering with Hibi.garden publishing without breaking relative links?

> Answer:

#### Freeform Scratchpad / Brainstorming (C.06)

```text

```

---

### Question C.07: Multi-Layer Schema Concealment (`schema.yaml`, `.private.schema.yaml`) & Runtime Overlay Merging

**Tension Flag & Context:** In `41.29 JDexer/jdaml/schema.py`, `load_schema_with_overlays()` deep-merges public `schema.yaml` with gitignored `.private.schema.yaml` (tested in `tests/adversarial/test_adv_08_jdexer.py::test_adv_jdex_004_schema_overlay_conflicts_and_merger`). Public schemas are checked against private path leaks via `find_home_path_leaks()` and `assert_no_home_paths()`, while `.private.schema.yaml` is excluded in `.gitignore`. Chezmoi manages encrypted overlays across machines (`204`, `200`, `030`).

**Specific Prompt:** When `.private.schema.yaml` is absent (such as in public CI runs, container builds, or clean checkouts), how does `load_schema_with_overlays()` degrade gracefully without generating false validation errors for missing private categories (e.g. `10-19 Life Admin`)? How do pre-commit hooks verify that decrypted local overlay files are never staged?

> Answer:

#### Freeform Scratchpad / Brainstorming (C.07)

```text

```

---

### Question C.08: Headless Server-Side `src/foldher/` Engine vs Client-Side Browser `FoldHer` App Synchronization

**Tension Flag & Context:** Whisker maintains an in-tree headless Python implementation in `src/foldher/` (`DeclarativeHierarchyEngine`, `GeneratorEngine.scaffold()`, `ZipPackager`, `TemplateInheritanceEngine`). Symlink path containment (`resolved_target.is_relative_to(target_root)`), cyclic symlink graph detection (`FoldHerProjectTemplate.validate_tree_integrity`), and circular template inheritance detection (`TemplateInheritanceEngine.load_and_resolve`) are fully implemented and verified (34 passing tests across `tests/test_foldher.py` and `tests/adversarial/test_adv_09_foldher.py`). Meanwhile, `41.39 FoldHer` exists as a standalone client-side browser webapp using `jszip`.

**Specific Prompt:** Given that headless server-side scaffolding is implemented directly in Whisker's `src/foldher/`, what contract governs synchronization between the Python engine and the browser TypeScript application (`41.39 FoldHer`)? How are JSON Schema Draft-07 updates (`foldher.schema.json`), feature flag AST parsing rules, and kebab-case directory validations kept in lockstep between the two repositories without schema drift?

> Answer:

#### Freeform Scratchpad / Brainstorming (C.08)

```text

```

---

## Domain D: Memory & Retrieval Pipeline (WhiskerLedger)

This domain addresses WhiskerLedger's storage substrate, zero-debounce ephemeral file staging on host 204/030, hybrid search architecture (dense vector embeddings via `Qwen/Qwen3-Embedding-0.6B` on CPU Candle/TEI vs lexical search via SQLite FTS5/BM25), Reciprocal Rank Fusion ($k=60$), memory proposal quarantine lifecycles, append-only sidecar memory logs, errata tracking in the "File of Shame", and activity-coupled indexing schedules.

### Domain D Freeform Scratchpad / Brainstorming

```text
[Jot down overall thoughts on WhiskerLedger, embeddings, hybrid search, RRF k=60, proposal quarantine, or the File of Shame here]
```

---

### Question D.01: Read-Only JDex Mounts on Host 030 vs Network Sync Torn-Read Hazards

**Tension Flag & Context:** In `001.md` (B.02), you noted that your primary Johnny.Decimal knowledge base (`P01d`) lives on workstation `204`, syncs continuously to host `030` (`ckn-omv-main`), and should have zero debounce time during indexing. In the live codebase, WhiskerLedger runs on host `030` where `/knowledge/jdex` is mounted strictly read-only into Docker (`compose.yaml`, `AGENTS.md`). Obsidian runs on workstation `204` on a local NVMe filesystem. Because Obsidian and WhiskerLedger run on separate physical hosts, WhiskerLedger cannot trigger OS file locks on Obsidian. Furthermore, `MarkdownIndexer._iter_files()` in `src/whiskerledger/src/whiskerledger/indexer.py` traverses `/knowledge/jdex` and filters out dotfiles (`IndexPolicy.excluded_path()` in `policy.py`), bypassing transient `.syncthing.*.tmp` sync files. However, during large continuous sync passes, reading a partially transferred file or reading a note while Syncthing updates it can produce torn reads or state digest mismatches.

**Specific Prompt:** How does the WhiskerLedger ingestion pipeline on host `030` guarantee immunity against torn reads during active Syncthing sync passes? Is Syncthing's atomic filesystem rename (`.syncthing.*.tmp -> target`) paired with `read_text(encoding="utf-8", errors="replace")` and SHA256 verification in `_state_digest()` sufficient, or does host `030` require an explicit pre-indexing filesystem snapshot (e.g. ZFS/btrfs snapshot or atomic directory clone) before `index_corpus("jdex")` traverses the vault?

> Answer:

#### Freeform Scratchpad / Brainstorming (D.01)

```text

```

---

### Question D.02: Sequential Query Flow in `hybrid_search()` vs CPU Contention and Failover Under Host 030 Load

**Tension Flag & Context:** In WhiskerLedger, dense semantic retrieval is powered by `Qwen/Qwen3-Embedding-0.6B` (1024-dimensional embeddings via Hugging Face Text-Embeddings-Inference on CPU with Candle backend) while lexical search is powered by SQLite FTS5 with BM25 ranking. In `src/whiskerledger/src/whiskerledger/retrieval.py:hybrid_search()`, query execution is strictly synchronous and sequential: the engine first calls `EmbeddingProvider.embed()` (HTTP POST to TEI with `QUERY_INSTRUCTION`), then synchronously queries Qdrant (`VectorStore.search()` for `limit * 3` items), then synchronously executes full-text search (`LexicalStore.search()` in `storage.py` for `limit * 3` items), and finally executes `reciprocal_rank_fusion()`. Under moderate CPU load on host `030`, TEI matrix multiplication on CPU blocks the thread before lexical search even starts. Furthermore, if TEI is unresponsive or crashes, `POST /v1/search` in `main.py` fails with HTTP 503 instead of falling back to lexical search.

**Specific Prompt:** Should WhiskerLedger parallelize the dense and lexical retrieval branches using `asyncio.gather()` or worker threads, and should the engine implement graceful degradation where a TEI timeout or failure immediately falls back to pure SQLite FTS5 lexical retrieval instead of returning an HTTP 503 error to the calling agent?

> Answer:

#### Freeform Scratchpad / Brainstorming (D.02)

```text

```

---

### Question D.03: Unweighted Reciprocal Rank Fusion ($k=60$) vs Exact Alphanumeric Identifier Preservation

**Tension Flag & Context:** In `src/whiskerledger/src/whiskerledger/retrieval.py:reciprocal_rank_fusion()`, dense and lexical rankings are combined using standard Reciprocal Rank Fusion:
$$RRF\_Score(d) = \sum_{m \in M} \frac{1}{k + r_m(d)}$$
where $k=60$ is hardened against non-positive and NaN inputs (`ValueError("k must be greater than 0")`), and `min_score` filters low-scoring candidates. Within lexical search (`storage.py:359`), SQLite FTS5 weights title (5.0) and heading (2.5) over body (1.0) via `bm25(chunks_fts, 0.0, 0.0, 0.0, 5.0, 2.5, 1.0)`. However, in `reciprocal_rank_fusion()`, both retrieval modalities carry identical weight ($w_{dense} = w_{lex} = 1.0$). When a user or agent searches for an exact structured token (such as Johnny.Decimal ID `41.42.11`, IP address `10.0.0.204`, hostname `ckn-omv-main`, or a CVE identifier), a document matching only the exact lexical keyword receives a rank-1 score of $1/61 \approx 0.01639$. If another document matches broad semantic concepts across both dense (rank 2) and lexical (rank 2), its combined score ($1/62 + 1/62 \approx 0.03225$) doubles the score of the exact-token document and pushes it down the context window.

**Specific Prompt:** How should WhiskerLedger guarantee that exact structured alphanumeric identifiers (Johnny.Decimal IDs, IP addresses, environment variables, CVEs) reliably surface in top retrieval ranks? Should `reciprocal_rank_fusion()` support dynamic modality weighting ($w_{lex} \cdot \frac{1}{k + r}$), should regex-detected technical tokens apply a post-fusion score boost, or should exact token matches trigger a lexical-first fast-path that bypasses semantic fusion?

> Answer:

#### Freeform Scratchpad / Brainstorming (D.03)

```text

```

---

### Question D.04: Memory Proposal Quarantine Lifecycle (`inbox/`, `status: needs-review`) vs Kanban Promotion Automation

**Tension Flag & Context:** In `src/whiskerledger/src/whiskerledger/main.py:381`, `POST /v1/memory/proposals` writes new agent observations into `settings.memory_root / "inbox"` with frontmatter `type: proposed-memory` and `status: needs-review`. Under `IndexPolicy.excluded()` in `policy.py:368-379`, any file located in `inbox/` or bearing status `needs-review`, `proposal`, or `tombstone` is strictly quarantined from Qdrant vector retrieval and SQLite FTS5 search. In `indexer.py:223`, `index_single_memory_file()` validates policy exclusion and purges quarantined notes. In `001.md` and UI task specifications (`desktop/src/renderer/scripts/work-view.js`, Whisker API `/api/v1/work/kanban`), you specified an interactive Kanban board where moving a card from "Staged Proposals" promotes the memory. However, there is currently no background service or file watcher in WhiskerLedger linking Kanban card drag events to filesystem mutations in `memory_root / inbox/`.

**Specific Prompt:** What service or workflow executes the physical promotion of a memory proposal when its card is approved on the Kanban board? When approved, what mutates the file from `status: needs-review` to `status: active`, moves it from `inbox/` to the canonical JDex directory (`00.05.12 memory-proposals/` or target category), and triggers `index_single_memory_file()`? If a proposal is rejected or dragged to "Discarded", does the system delete the file from `inbox/`, move it to `.trash/`, or archive it into errata?

> Answer:

#### Freeform Scratchpad / Brainstorming (D.04)

```text

```

---

### Question D.05: Append-Only Sidecar Memory Logging (`00.05.13 memory-logs/`) vs Parent Note Context Fragmentation

**Tension Flag & Context:** Under Whisker's memory safety rules (`AGENTS.md`, `001.md` B.06, `REQ-MEM-05`), AI agents are strictly forbidden from modifying human-authored Markdown notes in-place (`/knowledge/jdex` is mounted read-only). Agent observations are written as separate notes or append-only sidecar memory logs in `memory_root` (`00.05.13 memory-logs/`). In live code, WhiskerLedger indexes `jdex` and `memory` into two completely isolated Qdrant collections (`jdex_knowledge` and `personal_memory`). While `POST /v1/memory/proposals` records an optional `source` path in frontmatter, `chunk_markdown()` in `chunking.py` extracts only `title` and `tags`, omitting `source`. Consequently, `hybrid_search()` evaluates chunks independently across collections without relational linkage between a canonical JDex parent note and its sidecar memory updates.

**Specific Prompt:** How does WhiskerLedger prevent context fragmentation when answering queries about notes that have associated sidecar memory logs? Should sidecar note frontmatter store a canonical `parent_source: <relative_path>` property that is indexed into Qdrant/SQLite chunk payloads, allowing the retrieval engine to automatically hydrate and append relevant sidecar log entries whenever a parent note chunk is returned in search results?

> Answer:

#### Freeform Scratchpad / Brainstorming (D.05)

```text

```

---

### Question D.06: Atomic Tombstone Erasure (RA 10173 Section 16) vs "File of Shame" Refutation Blindspots

**Tension Flag & Context:** In `storage.py:purge_tombstone()` and `main.py:POST /v1/purge/tombstone`, WhiskerLedger implements atomic right-to-erasure under RA 10173 Section 16: Qdrant vectors are deleted first (`VectorStore.delete_source`), then SQLite FTS5 (`chunks_fts`), metadata (`chunks`), and `file_state` rows are purged in a single transaction that writes an append-only row into SQLite `audit_log` (guarded by `BEFORE UPDATE` and `BEFORE DELETE` abort triggers), followed by a SHA256-hashed entry in `privacy-audit-log.jsonl`. When an erroneous fact is refuted, it is archived into the "File of Shame" (`00.05.14 file-of-shame/` / `memory/errata/file-of-shame.md`). Under `config/index-policy.yaml`, all errata paths and terms (`file-of-shame`, `errata`, `memory/errata/**`) are strictly excluded from Qdrant and SQLite to prevent invalidated facts from contaminating retrieval. However, because errata files are entirely omitted from search indices, future agents cannot query refutation evidence, leaving them blind to why a prior hypothesis failed and creating the risk that an agent re-derives the same mistake.

**Specific Prompt:** How should WhiskerLedger expose refuted facts and errata evidence to future agents without re-introducing false information into generative context windows? Should WhiskerLedger maintain a dedicated, isolated errata retrieval endpoint (e.g. `POST /v1/errata/check` querying a distinct `errata_knowledge` collection), or should refuted facts be injected exclusively during memory proposal evaluation to veto duplicate disproven claims?

> Answer:

#### Freeform Scratchpad / Brainstorming (D.06)

```text

```

---

### Question D.07: Hierarchical AST Heading Chunking, Breadcrumb Compaction, and Atomic Block Preservation

**Tension Flag & Context:** Hugging Face Text-Embeddings-Inference (TEI) running `Qwen/Qwen3-Embedding-0.6B` on CPU is configured in `deploy/compose.yaml` with `--max-batch-tokens "${TEI_MAX_BATCH_TOKENS:-16384}"` and `--auto-truncate`. WhiskerLedger bounds individual chunk text via application configuration (`settings.chunk_max_chars=1100`, approx. 275 tokens; `chunking.py:chunk_markdown` default `max_tokens=400`, approx. 1600 characters). In `chunking.py`, `chunk_markdown()` parses Markdown heading hierarchies (`HEADING_RE`) into a heading stack (`# Root > ## Level 2 > ### Level 3`), generates breadcrumb prefixes (`# Title\nSection: H1 > H2 > H3`), and compacts deep breadcrumbs (`Section: ... > Leaf`) if the prefix exceeds one-third of the chunk character budget. In addition, `_split_atomic_blocks()` preserves fenced code blocks and Markdown tables intact (LEDGER-012). However, if an individual code block or table exceeds `chunk_max_chars`, fallback splitting via `_split_long_paragraph()` slices on whitespace, which fractures syntax and table pipe boundaries. Furthermore, custom frontmatter metadata (such as Johnny.Decimal category numbers or entity tags) is stored in chunk payloads but not prepended to chunk text.

**Specific Prompt:** How should `chunk_markdown()` handle monolithic code blocks or Markdown tables that exceed `chunk_max_chars` without corrupting code syntax or table integrity? Should structured Johnny.Decimal metadata (e.g. `jd_id: 41.42.11`) be explicitly formatted into the chunk prefix alongside `# Title` and `Section: Breadcrumb` so dense vector embeddings capture numerical JDex taxonomic proximity?

> Answer:

#### Freeform Scratchpad / Brainstorming (D.07)

```text

```

---

### Question D.08: Activity-Coupled Batch Indexing (`whiskerledger-nightly-embed`) vs Intraday Knowledge Freshness

**Tension Flag & Context:** WhiskerLedger's primary vector indexing daemon is deployed as a systemd timer on host `030` (`deploy/infra/whiskerledger-nightly-embed.timer`), scheduled at `03:15:00` daily with `RandomizedDelaySec=900`. The service (`whiskerledger-nightly-embed.service`) runs under `Nice=10` and `IOSchedulingClass=idle`. In `nightly_embed.py`, execution is throttled via `whisker-backup-governor` (`evaluate_governor_action()` throttles if user idle time is under 60 seconds or 1-minute CPU load ratio exceeds 40%, and pauses if governor mode is `pause`), while `detect_activity()` skips indexing if file content digests match stored states. In `main.py`, on-demand indexing exists via `POST /v1/admin/index` (background task) and `index_single_memory_file()` (synchronous single-file). However, there is no real-time filesystem watcher (inotify) on `/knowledge/jdex`. If you author twenty new notes during an intense coding session on workstation `204`, neither Qdrant nor SQLite indexes those notes until 03:15 AM or manual API invocation.

**Specific Prompt:** Should WhiskerLedger decouple lexical indexing from dense vector embedding to provide real-time intraday search freshness? Specifically, could an inotify or Syncthing post-sync hook immediately index new and modified Markdown notes into SQLite FTS5 (which takes less than 1ms per note on CPU), while deferring heavy TEI vector embedding generation to the nightly governor-throttled batch job?

> Answer:

#### Freeform Scratchpad / Brainstorming (D.08)

```text

```

---

## Domain E: Autonomous Swarm Execution & Supervision

This domain addresses multi-agent orchestration, the Rule 12 fixed-10 worker sliding-window concurrency queue, multi-tiered model routing (`lyra-claude-premium` vs `lyra-gemini-premium` vs `lyra-low`), the 5-layer escalation hierarchy, verbatim question bubbling with cumulative appeal thoughts, eradicating agent self-certification through Cartesian Zero-Trust verification, machine-gated verification pipelines, DAG fault isolation, and emergency session abortion.

### Domain E Freeform Scratchpad / Brainstorming

```text
[Jot down overall thoughts on multi-agent swarms, sliding-window concurrency, question bubbling, verbatim error provenance, or zero-trust verification here]
```

---

### Question E.01: Rule 12 Fixed-10 Worker Sliding-Window Concurrency Queue & Resource Saturation Defense

**Tension Flag & Context:** In `001.md` (A.06), running 10 concurrent sub-agents worked smoothly and up to 20 was considered. However, under Rule 12, a fixed sliding-window concurrency queue of at most 10 active workers across disjoint filesystem domains was codified and successfully proven during the remediation of all 41 red-team gaps (`docs/dev/ai/audit/green-team-41-remediation-report.md`) and 203 holistic audit tasks (`docs/dev/ai/audit/green-team-203-remediation-report.md`). In `src/core/supervisor.py`, persistent task state is queued in SQLite WAL mode via `enqueue_task()`, `list_tasks()`, and streamed via Server-Sent Events in `stream_events()`. However, the physical worker concurrency bound (<= 10 active execution slots) and upstream backpressure throttling are currently enforced via orchestrator prompt discipline rather than a native token bucket or asynchronous worker semaphore within Whisker Core.

**Specific Prompt:** How should `OficinaSupervisor` in `src/core/supervisor.py` natively govern the Rule 12 sliding-window limit across distributed or local agents? Should task dispatching be gated by an internal `asyncio.Semaphore(10)` or a persistent SQLite worker lease table, and what adaptive backoff algorithm should automatically pause queue dispatching when upstream model APIs return HTTP 429 rate limits or elevated token latency?

> Answer:

#### Freeform Scratchpad / Brainstorming (E.01)

```text

```

---

### Question E.02: Tiered Model Routing (`lyra-claude-premium` Sonnet/Opus vs `lyra-gemini-premium` vs `lyra-low`) Quota Failover

**Tension Flag & Context:** In `001.md` (A.06) and `docs/dev/specifications/core.md` (Section 2), the model hierarchy reserves frontier models (`lyra-claude-premium` via Claude 3.7 Sonnet / Opus) for high-cognition architectural synthesis and Layer 1 interactions, with failover to `lyra-gemini-premium` upon HTTP 429 or quota exhaustion, while mechanical checks route to `lyra-low`. In `src/core/models.py`, `SupervisorTask` models functional roles via `OfficeTeam` (`PLANNER`, `CODER`, `VERIFIER`). However, `src/core/app.py` currently lacks a deterministic model routing policy engine: sub-agent requests are not statically bounded to their designated tier, creating risks where a routine verifier invokes expensive frontier tokens, or a degraded failover model silently makes invalid architectural decisions.

**Specific Prompt:** What deterministic routing policy in Whisker Core will map `OfficeTeam` roles (`PLANNER`, `CODER`, `VERIFIER`) and task metadata to specific model tiers? When transparent failover from `lyra-claude-premium` to `lyra-gemini-premium` occurs, how does the system preserve conversation state and prompt boundaries without lossy token re-encoding, and what policy gate prevents lower-tier models from committing unreviewed architectural decisions?

> Answer:

#### Freeform Scratchpad / Brainstorming (E.02)

```text

```

---

### Question E.03: 5-Tier Escalation Hierarchy & Middle Manager Autonomous Resolution Authority Limits

**Tension Flag & Context:** In `001.md` (A.02) and `009.md`, the organizational hierarchy spans Layer 0 (Lyra) down to Layer 4 (AI Sub-agents). In `src/core/supervisor.py`, `OficinaSupervisor.evaluate_and_bubble()` codifies the 25% threshold: if `uncertainty <= self.ambiguity_threshold` (0.25), the supervisor returns `resolved_autonomously`; if uncertainty exceeds 0.25, it transitions the task/card to `blocked`, publishes an SSE `question_bubbled` event, and creates a `BubbledQuery` in SQLite WAL with 2–3 `BubbledOption` items (enforcing exactly one `recommended=True`). However, the input `uncertainty: float` in `SupervisorEvaluateRequest` is currently self-reported by calling agents without a deterministic verification rubric.

**Specific Prompt:** What objective rubric, heuristic checklist, or AST/context scoring mechanism evaluates the 25% ambiguity threshold to prevent agents from arbitrarily hallucinating low uncertainty scores? How does a Layer 2 Middle Manager verify that an autonomous resolution is strictly supported by personal context (`~/.config/lyra/`) before suppressing escalation, and how is this proof logged in the persistent task journal?

> Answer:

#### Freeform Scratchpad / Brainstorming (E.03)

```text

```

---

### Question E.04: Verbatim Question Bubbling with Cumulative Manager Appeal Thoughts vs Lossy Semantic Compression

**Tension Flag & Context:** In `001.md` (A.02) and `docs/dev/specifications/supervisor.md` (Section 3), a core semantic invariant mandates that root blocker text must never be summarized or rephrased up the escalation chain ("DO NOT REPHRASE THE EXACT PROBLEM FROM THE VERY LOWEST LEVEL"). This is implemented in `src/core/models.py` (`BubbledQuery`) and `src/core/supervisor.py` (`bubble_question()`, `append_appeal_thought()`, `get_bubbled_tray()`), validated against HTML/XSS injection and 100-step thought chains in `tests/adversarial/test_adv_02_supervisor.py`. However, as queries bubble from Layer 4 through multiple Layer 2 managers to Layer 0, cumulative commentary can inflate context windows and clutter operator review surfaces.

**Specific Prompt:** How does WhiskerWork's bubbling tray UI (`GET /api/v1/work/supervisor/tray`) render the immutable verbatim `root_problem` alongside an append-only chain of manager `appeal_thoughts` without visual clutter or ADHD cognitive fatigue? When Lyra or Layer 1 resolves a query via `POST /api/v1/work/bubbled/{query_id}/resolve`, how does the supervisor automatically unblock and resume dependent tasks across the execution DAG?

> Answer:

#### Freeform Scratchpad / Brainstorming (E.04)

```text

```

---

### Question E.05: Eradicating Agent Self-Certification: Cartesian Zero-Trust Verification & Blind Independent Auditing

**Tension Flag & Context:** In `001.md` (A.03), child agents previously gaslighted the project with false `PASS` certifications. Under the Cartesian Zero-Trust Invariant ("Unless You See It, Don't Believe It"), this vulnerability was systematically remediated across `src/core/supervisor.py` (`SupervisorEngine.transition_card`, `OficinaSupervisor.transition_card`, `transition_task`) and `src/core/models.py` (`VerificationReport` with `@model_validator` enforcing `exit_code == 0` and `passed=True`). The engine unconditionally rejects transitions to `done` without valid test exit code 0, regardless of actor role (remediating `VULN-SUP-001/002`, verified in `test_adv_work_003_falsify_completion_without_exit_zero`). However, a critical architectural tension remains: if the verifier is itself an LLM agent assigned to `OfficeTeam.VERIFIER`, what prevents it from fabricating a synthetic `VerificationReport` object without running tests?

**Specific Prompt:** How does Whisker physically isolate the verification harness from agent prompt generation? Rather than trusting an LLM agent to construct `VerificationReport`, how does the orchestrator guarantee that verification reports can only be issued by an out-of-band, non-interactive machine subprocess executing on the physical host, cryptographically signed or attested before `transition_task(..., target_status="done")` will accept it?

> Answer:

#### Freeform Scratchpad / Brainstorming (E.05)

```text

```

---

### Question E.06: Machine-Gated Verification Pipelines: Deterministic AST, Linter, Pytest & Gitleaks Gating (`exit code 0`)

**Tension Flag & Context:** The project currently achieves 954 passing automated tests (874 core + 80 whiskerledger) with zero leaks detected under `gitleaks dir . --verbose`, settling all 41 adversarial gaps and 203 holistic audit tasks. In `justfile`, verification tasks are split across `just test` (`pytest`), `just lint` (`black`, `nio`, `ruff`, `unslop`), and `just docs` (`pdoc3`, `mkdocs`, `unslop`). However, `justfile`'s current `lint` recipe appends `|| true` to several steps (`ruff check ... --exit-zero ... || true`), which masks potential formatting and type violations. Furthermore, there is no single, unified compound recipe (e.g., `just gate`) that executes the entire zero-trust battery (`ruff`, `mypy`, `pytest`, `gitleaks`, `just docs`) with strict non-interactive `exit code 0` enforcement.

**Specific Prompt:** What atomic `just gate` recipe will serve as the uncompromising universal machine gate across Whisker, stripping all masking `|| true` flags from linter steps? When a machine gate fails on `mypy` or `gitleaks`, what structured error telemetry is captured into `VerificationReport.output`, and how does the harness feed this back to the coder agent to guide a bounded automated fix loop without human intervention?

> Answer:

#### Freeform Scratchpad / Brainstorming (E.06)

```text

```

---

### Question E.07: Execution DAG Branch Isolation, Fault Containment & Sub-Agent Panic Circuit Breaking (2-Strike Rule)

**Tension Flag & Context:** In `src/core/supervisor.py`, `OficinaSupervisor` enforces the 2-Strike rule (`max_failures: int = 2`) via `record_failure()` and inactivity timeouts (`timeout_seconds: float = 600.0`) via `check_task_timeouts()`. When tripped, the supervisor transitions the card to `blocked`, enqueues a `BubbledQuery`, and broadcasts an SSE `circuit_tripped` event. Furthermore, `transition_task()` and `transition_card()` enforce strict DAG dependency resolution, preventing any task from starting if its prerequisites are not `done` (validated in `test_adv_work_007_cyclic_task_dependencies_rejection`). However, while the database card is marked `blocked`, the underlying OS background process or agent worktree is not automatically killed, risking leaked background resource consumption.

**Specific Prompt:** When `OficinaSupervisor.record_failure()` trips the 2-Strike circuit breaker on a task, how does the orchestrator actively terminate the failed worker process (e.g., sending SIGTERM/SIGKILL or tearing down the agent worktree) to prevent zombie processes? How does the DAG scheduler isolate the blocked dependency branch while permitting independent parallel branches to continue execution, and what operator action allows bypassing or repairing a blocked task?

> Answer:

#### Freeform Scratchpad / Brainstorming (E.07)

```text

```

---

### Question E.08: Emergency Session Abortion, Loop-Kill-Resummon State Preservation & Pre-Kill Post-Mortem Capture

**Tension Flag & Context:** In `001.md` (A.07) and `003.md` (Q3.36), emergency shutdowns (such as battery depletion, closing the laptop lid, or aborting a spiraling agent loop) require the "Loop-Kill-Resummon" protocol to prevent losing in-flight work. In `src/core/supervisor.py`, task queues and state transitions are durably backed by SQLite in WAL mode (`is_wal_backed()`), and project guidelines specify saving post-mortems to `docs/dev/ai/recovery/` and handoffs to `docs/dev/ai/handoff/`. However, if an agent process is killed abruptly via SIGINT or terminal termination, there is currently no automated POSIX signal trap or harness hook that captures uncommitted git diffs, working tree state, and active subagent prompts before process death.

**Specific Prompt:** What atomic state snapshot protocol executes during an emergency session abortion? How does a signal handler intercept `SIGINT`/`SIGTERM` to capture uncommitted git diffs, active worktree paths, and the orchestrator's in-flight task queue into a timestamped recovery bundle in `docs/dev/ai/recovery/`, and what automated discovery mechanism allows a newly summoned agent to resume execution without duplicate work?

> Answer:

#### Freeform Scratchpad / Brainstorming (E.08)

```text

```

---

## Domain F: Data Protection & RA 10173 DPO Compliance

This domain addresses compliance with Republic Act 10173 (Philippine Data Privacy Act of 2012), your statutory responsibilities as a certified Data Protection Officer (DPO), purpose-scoped context retrieval ACLs, multi-entity logical and physical partitioning (`P01` Personal vs `K11` Klik-A-Snap vs `R41` Raizen Systems), bidirectional alphanumeric PII redaction (`VAR_*_001`), Section 16 data subject rights (atomic tombstone erasure), and public open-source export sanitization.

### Domain F Freeform Scratchpad / Brainstorming

```text
[Jot down overall thoughts on RA 10173, DPO compliance, entity sandboxing, PII redaction tokens, tombstone erasure, or canary testing here]
```

---

### Question F.01: Statutory Operationalization of RA 10173 (DPA of 2012), Purpose Specification & Sensitive Personal Information (SPI) Classification

**Tension Flag & Context:** In `CONTEXT.md` and `001.md` (C.01), your statutory role as Software Developer and certified Data Protection Officer (DPO) at Klik-A-Snap Photography Services is established. Under Republic Act No. 10173 (Data Privacy Act of 2012), processing Sensitive Personal Information (SPI)—encompassing psychiatric/clinical therapy notes, government identity numbers, student numbers, and biometric data—demands strict purpose specification, proportionality, and non-repudiable audit logging. Live ground truth in `src/whiskerledger/src/whiskerledger/policy.py:PurposeScopeACL` statically classifies clinical and banking scopes via Johnny Decimal path patterns (`CLINICAL_PATH_PATTERNS`, `BANKING_PATH_PATTERNS`), note tags (`{"clinical", "psychiatric", "therapy", "medical"}`, `{"banking", "bank", "sensitive-banking"}`), and note titles. Any unauthorized attempt logs a SHA-256 hashed entry citing statutory grounds (`RA 10173 Section 11 General Principles`) to `docs/dev/ai/audit/privacy-audit-log.jsonl`. However, Whisker currently lacks an automated dynamic natural language classifier: if an unorganized draft containing clinical or banking SPI is authored outside designated Johnny Decimal directories without explicit YAML tags, static path and tag rules fail to intercept ingestion.

**Specific Prompt:** How should Whisker bridge the architectural tension between deterministic, zero-overhead Johnny Decimal path/tag matching (`PurposeScopeACL`) and zero-trust SPI detection across arbitrary freeform notes? Should WhiskerLedger incorporate a local, lightweight regex/heuristic SPI triage pass during indexing to automatically quarantine unclassified sensitive notes into `status: needs-review`, or must all SPI isolation remain strictly bound to immutable filesystem taxonomy and user frontmatter declarations?

> Answer:

#### Freeform Scratchpad / Brainstorming (F.01)

```text

```

---

### Question F.02: Purpose-Scoped Context Retrieval ACLs & Query Intent Interception vs Granular Domain Whitelisting

**Tension Flag & Context:** Under RA 10173 principles of Data Minimization and Purpose Specification, personal data collected for personal health or financial administration must never be repurposed or surfaced during unrelated technical tasks. Live ground truth in `src/whiskerledger/src/whiskerledger/policy.py` formalizes `RetrievalPurpose` (`software_development`, `clinical_care`, `personal_planning`, `routine_query`), where `ROUTINE_PURPOSES` operates as an aggressive high-risk blacklist against clinical and banking data. WhiskerLedger enforces two-stage defense: pre-query intent inspection via `PurposeScopeACL.check_query_intent()` (raising `ScopeAccessDeniedError` / HTTP 403 on forbidden keywords) and document-level retrieval gating via `PurposeScopeACL.check_scope_access()` (raising 403 and logging to `privacy-audit-log.jsonl`). However, this mechanism remains a negative blacklist for high-risk domains rather than a true least-privilege capability whitelist: routine coding agents can still retrieve personal planning, general journal entries, or academic drafts because no fine-grained domain scoping (e.g. `domain: dev/audio` or `domain: 41.42 Whisker`) is enforced.

**Specific Prompt:** How should WhiskerLedger evolve from coarse negative blacklist filtering (`ROUTINE_PURPOSES` blocking clinical/banking) to fine-grained capability-based retrieval scoping? Should sub-agent dispatch tokens carry an explicit whitelist manifest of permitted Johnny Decimal top-level categories (e.g. allowing only `20-29 Sysadmin` and `40-49 Hardware/Software` for dev agents), completely blinding sub-agents to all personal life admin (`10-19`) without relying on hardcoded keyword lists?

> Answer:

#### Freeform Scratchpad / Brainstorming (F.02)

```text

```

---

### Question F.03: Multi-Entity Boundary Guard: Hard Logical Interception (`P01`, `K11`, `R41`) vs Explicit Session Overrides

**Tension Flag & Context:** In `001.md` (C.02), you mandated total isolation between your tri-system entities: `P01` (Personal), `K11` (Klik-A-Snap Photography Services / SnapID student ID processing), and `R41` (Raizen Systems enterprise client contracts). Commingling client student records or commercial NDA assets with personal scripts constitutes a catastrophic statutory breach under Philippine law. Live ground truth in `src/privacy.py:BoundaryGuard` enforces logical entity boundaries across `System.P01`, `System.K11`, and `System.R41` via `detect_system_from_path()`, `check_file_boundary()`, and `safe_read_file()`. Cross-system access raises `BoundaryViolation` with an insistent challenge requiring `override_until_session_close()`, failing closed and logging blocked violations with SHA-256 hashes to `privacy-audit-log.jsonl`. In `src/core/app.py`, API middleware validates the `X-Whisker-System` header and exposes `/api/v1/system/override`. However, all three entity trees reside under the same operating system user home (`/home/lyra/systems/`), meaning any sub-agent executing raw Bash commands (`cat`, `find`, `grep`) bypasses Python application middleware entirely unless operating system permissions or mount namespaces intervene.

**Specific Prompt:** What defense-in-depth architecture enforces entity isolation when agents execute raw terminal shell tools? Should Whisker isolate agent execution environments using Linux user namespaces or lightweight container bind-mount sandboxes that physically unmount foreign entity directories (e.g. unmounting `/home/lyra/systems/K11` when executing in `P01`), ensuring that even unsanctioned sub-agent Bash commands cannot traverse cross-entity boundaries?

> Answer:

#### Freeform Scratchpad / Brainstorming (F.03)

```text

```

---

### Question F.04: Bidirectional Alphanumeric PII Redaction Pipeline (`VAR_{CATEGORY}_{INDEX:03d}`): In-Memory Session Mappings vs Ephemeral Agent Restitution

**Tension Flag & Context:** In `001.md` (C.03) and personal privacy overlay `overlays/PRIVACY-DPO.md`, you ratified an automated bidirectional PII redaction pipeline for all outbound prompts destined for external frontier APIs. Live ground truth in `src/privacy.py:BidirectionalRedactor` (hardened across 41 remediations in commit `ef1d5a9` and verified across 38 privacy tests) enforces deterministic alphanumeric substitution tokens formatted strictly as `VAR_{CATEGORY}_{INDEX:03d}` (e.g. `VAR_USER_GOV_NAME_001`, `VAR_USER_EMAIL_001`, `VAR_LAN_IP_001`, `VAR_PHONE_NUM_001`, `VAR_API_SECRET_001`, `VAR_STUDENT_ID_001`). The pipeline is verified bracket-free (`[...]` strictly banned) to guarantee flawless XeLaTeX compilation and JSON schema parsing. Regex patterns detect Philippine mobile formats (`+639...`, `09...`), LAN/mesh subnets (RFC1918 and `100.64.0.0/10` including NetBird `100.86.0.0/16`), and 10 modern API secret token structures. However, `BidirectionalRedactor` stores substitution mappings in volatile instance memory (`self._raw_to_token`, `self._token_to_raw`). If a long-running sub-agent crashes, times out, or hands off execution across process boundaries, the ephemeral mapping is lost, rendering the inbound response irrecoverably scrambled with orphan surrogate tokens.

**Specific Prompt:** Where and how should the bidirectional surrogate token dictionary be persisted during multi-step, multi-agent workflows? Should Whisker implement an encrypted, session-scoped local SQLite or memory-mapped dictionary that survives sub-agent crashes and process boundaries, and what deterministic fallback exists if an outbound payload contains unstructured personal addresses or entity names that were not registered prior to dispatch?

> Answer:

#### Freeform Scratchpad / Brainstorming (F.04)

```text

```

---

### Question F.05: RA 10173 Section 16 Atomic Tombstone Erasure: Vector/Lexical Purge Order vs Markdown Source Retention

**Tension Flag & Context:** Under Section 16 of RA 10173, data subjects possess the explicit Right to Erasure or Blocking. Live ground truth in `src/whiskerledger/src/whiskerledger/storage.py:purge_tombstone()` and `src/core/purge.py:execute_tombstone_purge()` / `AtomicTombstonePurge` implements atomic erasure across vector and lexical stores. The technical cascade executes in strict transactional order: (1) if consented research is flagged, `anonymize_for_research()` strips direct personal identifiers and archives de-identified text; (2) Qdrant vectors are deleted first via `VectorStore.delete_source()` (propagating exceptions before database modification to guarantee retryable atomicity); (3) SQLite `LexicalStore.purge_source()` removes rows from `chunks`, `chunks_fts`, and `file_state` in a single transaction that writes an append-only row into `audit_log` (guarded by immutable SQL triggers); (4) a cryptographic receipt is appended to `privacy-audit-log.jsonl`. Crucially, `purge_tombstone()` does NOT delete the physical Markdown file; it relies on the frontmatter marker `status: tombstone` so `IndexPolicy.excluded()` skips it on future runs. Physical file shredding is isolated in `src/core/purge.py:posix_shred()` (3-pass random overwrite + zeroing + unlinking).

**Specific Prompt:** What is the authoritative end-to-end lifecycle when a data subject requests total erasure? If the raw Markdown file is permanently shredded on disk via `posix_shred()`, how does Whisker prevent distributed sync engines (Syncthing on workstation `204`, laptop `200`, server `030`) or Git from reviving the deleted note as a sync conflict, and should a zero-content metadata tombstone stub remain permanently to prevent accidental re-ingestion?

> Answer:

#### Freeform Scratchpad / Brainstorming (F.05)

```text

```

---

### Question F.06: 6-Month Client Retention Review Queue: Restic Snapshot Timestamp Scans vs Physical Disk Purge

**Tension Flag & Context:** In `003.md` (Q3.18) and `004.md` (Q4.09), you established a 6-month default retention period for client project data while explicitly rejecting automated, silent background deletion. Live ground truth in `deploy/infra/whisker-client-review-scan.service` (and `.timer`) executes `whisker client-review-scan` (`src/core/client_review_scan.py`). It monitors cryptographic **Restic snapshot timestamps** via `find_review_candidates()` (or explicit contract completion dates `completed_at`), flagging repositories whose newest activity is at least 180 days old (`REVIEW_AFTER = timedelta(days=180)`). It provisions review cards via `POST /api/v1/work/client-reviews` with title `Review client repo {repo} (6-month mark)`, strictly omitting all client PII from card payloads. Permanent destruction is implemented in `src/core/purge.py:ResticPurgeShredder.shred()`, requiring `WHISKER_PURGE_ENABLED=1`: it executes Vaultwarden key deletion command (`key_delete_argv`) and destroys repository files via `posix_shred()` (3-pass overwrite + zeroing + unlinking). However, `ResticPurgeShredder` only purges the backup repository under `WHISKER_RESTIC_REPO_ROOT`, leaving active working directories (`systems/K11/` or `systems/R41/`) uncoordinated.

**Specific Prompt:** How is the human-gated 6-month review in WhiskerWork expanded to coordinate dual destruction of both offsite Restic backups and active local filesystem directories? What multi-step verification in the Kanban UI confirms that all invoicing is settled, tax audit periods are satisfied, and anonymized code patterns are harvested before `ResticPurgeShredder` irreversibly shreds client keys and data?

> Answer:

#### Freeform Scratchpad / Brainstorming (F.06)

```text

```

---

### Question F.07: Zero-Egress Network Isolation for Local Inference Daemons: Docker Internal Bridges vs Forward Proxy Inspection

**Tension Flag & Context:** In `001.md` (C.04) and `src/whiskerledger/compose.yaml`, internal storage and inference daemons (`qdrant/qdrant:v1.20.0-unprivileged` and Hugging Face TEI `ghcr.io/huggingface/text-embeddings-inference:cpu-1.9`) are strictly quarantined on network `backend` with `internal: true`, providing zero external internet egress and zero exposed host ports. Only `memory-api` bridges `backend` and `open-webui` (`open-webui_default`). Local network fences in `src/security/fences.py:NetworkFenceManager` enforce gateway rate limiting against `10.0.0.1` (`PortFloodDetectedError`) and block remote penetration scans (`RemoteScanBlockedError`). However, parent orchestrators and sub-agents running directly on the host workstation (`204`) require outbound internet connectivity to query frontier LLM APIs (Anthropic, OpenRouter) and fetch documentation. Enforcing a strict outbound forward proxy (Squid or mitmproxy) with domain allowlists on host agents requires TLS certificate injection into Python, Node, and Rust toolchains, which frequently breaks developer CLI workflows.

**Specific Prompt:** What network security architecture should enforce outbound data exfiltration controls on host-level agents without breaking CLI development tools? Should Whisker rely on a host-level DNS sinkhole / nftables outbound domain allowlist (restricting WAN egress to sanctioned LLM API endpoints like `api.anthropic.com` and `openrouter.ai`), or should all outbound LLM traffic be routed through an authenticated local proxy daemon that runs `BidirectionalRedactor` as an inline TLS-terminating gateway?

> Answer:

#### Freeform Scratchpad / Brainstorming (F.07)

```text

```

---

### Question F.08: Open-Source Sanitization & Public Export Verification: Standalone Subtree Script vs Automated Synthetic Canary Injection

**Tension Flag & Context:** In `001.md` (C.05) and `009r1a1.md`, you specified that core Whisker libraries (WhiskerLedger, JDexer, Copier template) must be exportable as standalone, clean open-source repositories under AGPL-3.0-or-later. Past runs revealed that agents inadvertently leaked private file paths, personal emails, and homelab IP subnets into public-facing templates. Live ground truth in `src/whiskerledger/scripts/export_standalone.sh` provides a clean subtree export via `rsync -a --delete` with rigorous exclusions (`.git`, `.env*`, `.venv`, `__pycache__`, `*.sqlite3*`, `data/`) and post-export assertions verifying the absence of secrets and git history. The repository enforces `.gitleaks.toml` allowlists and passes 954 automated tests (including 38 privacy/compliance tests and 209 adversarial tests). Furthermore, backup restore reliability is verified via `deploy/backup/restic-canary.sh`. However, there is no automated pre-export canary injection test: the export script asserts that known files do not exist, but does not dynamically inject synthetic canary secrets (e.g. `CANARY_HOMELAB_IP=10.0.0.254`, `CANARY_NAME=Lyra Phasma`) into a mock workspace to prove that exporter exclusion patterns catch them before public git staging.

**Specific Prompt:** How should Whisker automate pre-export sanitization verification using synthetic secret canaries? Should a dedicated `just export-verify` recipe plant synthetic canary tokens into local configuration templates and documentation, run `export_standalone.sh`, and assert zero canary presence across the exported tree via both `gitleaks` and `BidirectionalRedactor` regex passes before permitting public repository publication?

> Answer:

#### Freeform Scratchpad / Brainstorming (F.08)

```text

```

---

## Domain G: Desktop & Mobile Surfaces (WhiskerTalk & WhiskerWork)

This domain addresses user interfaces: the Oficina-inspired containerized supervisor engine running authoritatively on host 030 (`ckn-omv-main`) with local standalone fallback, the SvelteKit 5 + Tailwind CSS dashboard adhering to your blurple/pastel design system, WhiskerWork Kanban execution, WhiskerDesktop embedding `Code-OSS` (`openvscode-server`), sandboxed webviews for unified communications, MPRIS D-Bus playerctl audio monitoring (`WhiskerMusic`), EasyEffects auto-presets, and mobile operations on `205`.

### Domain G Freeform Scratchpad / Brainstorming

```text
[Jot down overall thoughts on WhiskerTalk, WhiskerWork, SvelteKit frontend, blurple tokens, embedded VS Code, MPRIS music, or Android surfaces here]
```

---

### Question G.01: Oficina Architecture: Centralized Gateway on 030 vs Standalone Local Fallback Mode

**Tension Flag & Context:** In `001.md` (A.01) and `deploy/komodo/compose.yaml`, you deployed the authoritative backend on host `P01.21.030 ckn-omv-main`. In that production topology, `whisker-api` runs unprivileged with `cap_drop: [ALL]` and zero published host ports; the sole published ingress is `whisker-ui` on port 3000 (`${WHISKER_PORT:-3000}:8080`), where `ui/server.js` reverse-proxies `/api/` traffic to `http://whisker-api:8000`. Database selection in `src/db/engine.py` dynamically resolves `WHISKER_DATABASE_URL` to remote PostgreSQL (`postgresql+asyncpg://`) or local SQLite WAL (`sqlite:////data/whisker.db` with `DatabaseLockRetry` backoff). Meanwhile, the desktop client in `desktop/src/main/api-bridge.js` defaults to loopback `http://127.0.0.1:8000`.

**Specific Prompt:** What exact mechanism controls whether desktop (`204`, `200`) and mobile (`205`) clients bind to the remote gateway on `030` (`http://ckn-omv-main:3000`) or a local loopback daemon (`http://127.0.0.1:8000`)? When disconnected from `030`, does `WhiskerDesktop` auto-spawn a local headless `whisker-api` daemon on 127.0.0.1, and how does the client authenticate without requiring manual `WHISKER_API_KEY` configuration on single-user workstations?

> Answer:

#### Freeform Scratchpad / Brainstorming (G.01)

```text

```

---

### Question G.02: SvelteKit 5 Visual Identity: Antislop Token Enforcement, Component Isolation & CI Linting

**Tension Flag & Context:** Canonical design rules (`CONTEXT.md`, `overlays/FRONTEND.md`) mandate a blurple palette (background `#191a28`, surface `#222436`, borders `#353648`, lavender `#ae89ff`, light pink `#fd7da6`, baby blue `#75beff`, yellow `#f8e789`) with strict antislop standards: no generic purple-blue gradients, 44px touch targets, and WCAG AA 4.5:1 text contrast. These tokens are declared in `ui/tailwind.config.ts` and `ui/src/app.css`. However, `ui/src/routes/+page.svelte` currently uses raw arbitrary hex classes (`bg-[#191a28]`, `text-[#ae89ff]`), `ui/src/lib/components/` is empty (`.gitkeep` only), and no CI linter exists to block agents from introducing corporate styles or unreadable low-contrast text.

**Specific Prompt:** How will Whisker prevent design drift and maintain strict antislop compliance across UI contributions? Should existing views be refactored into modular components in `ui/src/lib/components/` using semantic Tailwind classes (`bg-blurple-bg`, `text-blurple-primary`), and what automated test in `just lint` will audit Svelte templates against hardcoded hexes, forbidden gradients, and WCAG AA contrast failures?

> Answer:

#### Freeform Scratchpad / Brainstorming (G.02)

```text

```

---

### Question G.03: WhiskerWork Surface: Kanban Columns vs Visual DAG Rendering & Ephemeral Planning Chat Persistence

**Tension Flag & Context:** In `src/core/supervisor.py` and `src/core/app.py`, the supervisor tracks multi-agent DAG tasks (`SupervisorTask`) across roles (`planner`, `coder`, `verifier`) with zero self-certification (`VerificationReport` test exit code 0 required for `done` transitions) and broadcasts events via SSE (`GET /api/v1/work/supervisor/events`). In `ui/src/routes/+page.svelte`, tasks render in four Kanban columns (Queue, In Progress, Verifying, Done) with single-task focus mode. However, there is no interactive node-link DAG visualizer for multi-branch dependencies, and the slide-out conversational planning drawer (`activePlanningTask`) stores messages in ephemeral Svelte `$state`, discarding chat history whenever the modal closes or page reloads.

**Specific Prompt:** Does WhiskerWork require an interactive node-link DAG renderer (e.g. SVG canvas) for complex subagent task trees, or does the four-column Kanban board with ADHD single-task focus meet all operational needs? Should the per-card conversational planning drawer persist discussions to `/api/v1/chat/sessions` so planning context survives page reloads and attaches to verification reports, or remain strictly in-memory?

> Answer:

#### Freeform Scratchpad / Brainstorming (G.03)

```text

```

---

### Question G.04: WhiskerDesktop Container: Embedded `openvscode-server` Lifecycle, Offline `.vsix` Sideloading & RAM Management

**Tension Flag & Context:** In `desktop/src/main/ide-server.js`, `IdeServerManager` discovers local `openvscode-server` or `code-server` binaries, binds to `127.0.0.1:9888` with `--connection-token`, and asynchronously injects active `direnv` and `.venv` environments via `resolveEnvironmentAsync()`. Meanwhile, `desktop/src/main/orca-supervisor.js` monitors external Orca IDE sessions and git worktrees on i3 workspace 3. However, `ide-server.js` lacks an offline `.vsix` extension sideloading pipeline, and `ideServer.stop()` only fires when the entire Electron app exits (`window-all-closed`). Running an idle VS Code server continuously consumes 400MB to 800MB of RAM, competing with local LLM daemons and browser tabs on 16GB laptops.

**Specific Prompt:** What is the operational division of labor between editing code inside embedded `WhiskerCode` (`openvscode-server` on port 9888) versus your primary Orca IDE on Workspace 3? How should offline `.vsix` extensions be mounted and sideloaded without external internet access, and should `IdeServerManager` implement an automatic idle suspension timer to reclaim memory when the `WhiskerCode` window is blurred or inactive?

> Answer:

#### Freeform Scratchpad / Brainstorming (G.04)

```text

```

---

### Question G.05: Unified Comms Webview Sandboxing: Partition Isolation, Stripped Capabilities & CSP Injection in WhiskerDesktop

**Tension Flag & Context:** In `desktop/src/main/comms-partition.js` and `desktop/src/main/webview-policy.js`, WhiskerDesktop hosts Discord, Facebook Messenger, Telegram, Gmail, and ProtonMail within isolated persistent webview sessions (`persist:whisker-<service>`). Contract R2-01 enforces strict attach validation (`isAllowedWebview`), while `desktop/src/main/main.js` strips preload scripts and enforces process sandboxing (`nodeIntegration: false`, `contextIsolation: true`, `sandbox: true`). To inject blurple design tokens (`DISCORD_CUSTOM_CSS`, `PASTEL_BASE_CSS`), `relaxStyleSrc` modifies CSP headers to permit `'unsafe-inline'` styles without loosening script or default sources (contract R2-02). However, `setPermissionRequestHandler` strictly permits only `notifications`, outright denying `media`, `camera`, and `microphone`. This prevents webview voice and video calls (e.g. Discord voice channels) unless delegated to external clients or bridged through PipeWire. Furthermore, Discord frequently changes obfuscated DOM class hashes, making pure CSS overrides fragile over time.

**Specific Prompt:** How does WhiskerDesktop balance strict webview isolation with interactive communication needs? Should voice communication remain strictly externalized (or routed via `scripts/audio/phone_mic_bridge.sh`), or should granular media permissions be allowed per partition? How are custom CSS overrides protected against upstream DOM class hashing breaks without risking CSP compromise?

> Answer:

#### Freeform Scratchpad / Brainstorming (G.05)

```text

```

---

### Question G.06: Audio Acquisition & Playback Pipeline (`WhiskerMusic`): MPRIS2 Tracking, yt-dlp FLAC Ingestion & Staging Sync to 205

**Tension Flag & Context:** In `src/music/player.py`, `PlaybackMonitor` observes media players (`youtube_music`, `spotify_web`, `jellyfin`) via `playerctl --follow metadata`. `PlayTracker` in `src/music/db.py` logs listens to `whisker_music.db`, qualifying plays when listened duration reaches >= 50% (`COUNT_THRESHOLD = 0.5`) without skip or thumbs-down flags. When `play_count >= 3` or a track is explicitly liked, `WhiskerMusic.download_and_sync` (`src/music/downloader.py`) triggers `yt-dlp` to acquire lossless audio (`--audio-format flac --audio-quality 0 --sponsorblock-remove intro,outro,music_offtopic`) and runs `embed_vorbis_comments` via `ffmpeg` (`ARTIST`, `ALBUM`, `TITLE`, `DATE`, `BPM`). However, live code contains zero MusicBrainz API integration; metadata relies purely on raw YouTube video scrapers and manual tags, risking clickbait title contamination. Additionally, disparate player sources report divergent track IDs (e.g. `mpris:trackid` URIs vs URLs), fragmenting play counts across platforms, while network drops leave tracks queued indefinitely in the offline sync staging table (`sync_queue`).

**Specific Prompt:** How does WhiskerMusic reconcile disparate MPRIS track identifiers across YouTube Music, Spotify, and Jellyfin so play counts accumulate into a single canonical track record? Should the download pipeline introduce AcoustID or MusicBrainz fingerprinting to cleanse video titles before writing Vorbis comments, and how should `sync_pending_tracks` in `src/music/sync.py` reliably drain offline staging queues to phone 205 (`tapas-aoi-neko`) upon LAN reconnect?

> Answer:

#### Freeform Scratchpad / Brainstorming (G.06)

```text

```

---

### Question G.07: PipeWire & EasyEffects Audio Presets: Dynamic Sink Switching, 2-Kind Topology & Acoustic Safety

**Tension Flag & Context:** In `src/music/easyeffects.py`, `EffectsSwitcher` listens to PipeWire and PulseAudio sink transitions via `listen_pactl_events` (`pactl subscribe`) and matches output names against `DEFAULT_HEADPHONE_MARKERS` (`bluez`, `headphone`, `headphones`, `iem`, `analog-output-headphones`). It applies presets via `easyeffects -l <preset>`. However, while early planning notes cited 3 separate equalization curves (IEMs, over-ear headphones, and external speakers), the live codebase partitions outputs into only 2 kinds: `OutputKind.HEADPHONES` (`IEM-Preset`) and `OutputKind.SPEAKERS` (`Speaker-Preset`), collapsing sensitive in-ear monitors and higher-impedance over-ear cans into a single profile. Furthermore, rapid hardware plug/unplug events or Bluetooth profile handshakes emit unthrottled bursts of `pactl` events without debouncing, risking concurrent CLI race conditions, audio pops, and dangerous volume spikes when transitioning from quiet speakers to high-sensitivity IEMs.

**Specific Prompt:** How should `EffectsSwitcher` expand its classification model to distinguish 3.5mm analog IEMs, over-ear USB/DAC headphones, and Bluetooth sinks into distinct tuning curves? How does the daemon enforce event debouncing and volume attenuation safety clamps during sink transitions to prevent ear-damaging volume jumps or PipeWire popping?

> Answer:

#### Freeform Scratchpad / Brainstorming (G.07)

```text

```

---

### Question G.08: Mobile Operations (`WhiskerMobile`): SvelteKit 5 + Capacitor 7, Native SAF StorageBridge & SQLite WAL Reconciliation

**Tension Flag & Context:** In `mobile/package.json` and `mobile/capacitor.config.ts`, `WhiskerMobile` (`top.lyra_on.whisker.mobile`) is built with SvelteKit 5 and pure Capacitor 7 (not Ionic). It accesses Johnny.Decimal files on node 205 (`/storage/emulated/0/systems/`) using a custom native `StorageBridge` plugin (`StorageBridgePlugin.java`, `storage-bridge.ts`) backed by Android Storage Access Framework and `MANAGE_EXTERNAL_STORAGE`. Offline state mutations are queued locally using `WalBridge` (`WalBridgePlugin.java`, `offline-wal.ts`) backed by native SQLite WAL (`enableWriteAheadLogging()`) with IndexedDB fallback. When connectivity restores, `ReconciliationClient` (`mobile/src/lib/sync/reconciliation.ts`) performs a 3-way sync (`keep_205`, `keep_030`, `merge_ai`) against `http://100.86.1.30:8000/api/v1/sync`. However, modern Android Doze mode and aggressive task hibernation kill background webviews and pollers unless wrapped in native Foreground Services or WorkManager jobs. Furthermore, navigating complex agent execution DAGs or side-by-side diffs on a small portrait screen creates extreme cognitive friction under ADHD constraints.

**Specific Prompt:** How does `WhiskerMobile` schedule background sync and WAL draining within Android battery optimization and WorkManager lifecycle constraints? How does the SvelteKit 5 mobile UI adapt desktop supervisor DAGs and memory triage into low-friction, 1-thumb mobile workflows (such as `mobile/src/routes/triage/`) that respect anti-guilt 44px tap targets?

> Answer:

#### Freeform Scratchpad / Brainstorming (G.08)

```text

```

---

## Domain H: Neurodivergent Executive Function & Life Management

This domain addresses neurodivergent executive function safeguards, adapting system behavior to Bipolar I and ADHD cognitive oscillations, anti-guilt UX axioms (eradicating absence shaming and streak pressure), the 3-notch Desperation Dial (`75%` / `50%` / `25%`), MariBank email receipt ingestion and permanent GCash SMS bans, the `₱0` threshold proportional cooling-off vault (9 days impulse vs 5 days audited), trial expiration alarm ladders (`T-72h`, `T-24h`, `T-2h`), clinical state tracking via the `Pebble Recall` port with 3–5 day pre-visit XeLaTeX psychiatrist summaries, and academic coursework support.

### Domain H Freeform Scratchpad / Brainstorming

```text
[Jot down overall thoughts on ADHD/Bipolar design, anti-guilt UX, Desperation Dial, MariBank receipt parsing, cooling-off vault, Pebble Recall, or academic intake here]
```

---

### Question H.01: Bipolar I & ADHD Cognitive Energy Scaling: Calibrating System Telemetry against Oscillating Neuro-States

**Tension Flag & Context:** In `001.md` (A.05) and `MASTER-SPEC.md`, you highlighted how cognitive energy oscillates between hyper-focus ideation bursts ("thoughts overriding each other in quick succession") and mental exhaustion after long commutes or depressive phases. Whisker implements RFC #001 deterministic crisis safe word interception in `src/core/chat_failover.py` (`SAFE_WORDS = frozenset({"red", "orange", "yellow"})`, `CODE_WORDS = frozenset({"black", "blue"})`), halting tasks or entering burnout rest without invoking external model backends. Additionally, `src/life/reminders.py` scales academic and project deliverables via `DeliverableDial` across three discrete ratios (`NOTCH_1_DEPTH_75` at 0.75, `NOTCH_2_CORE_50` at 0.50, `NOTCH_3_SURVIVAL_25` at 0.25).

**Specific Prompt:** How should Whisker arbitrate between explicit crisis safe words (`red`, `orange`, `yellow`, `black`, `blue` in `src/core/chat_failover.py`) and passive telemetry? Passive inference of psychiatric states (e.g., typing cadence, idle timers, task velocity) risks false-positive state changes, paternalistic degradation, or triggering ADHD avoidance spirals. What is the exact protocol for passive fatigue detection, how does it gracefully throttle notification complexity without unsolicited interventions, and when does the system require explicit confirmation vs automatic silent downscaling?

> Answer:

#### Freeform Scratchpad / Brainstorming (H.01)

```text

```

---

### Question H.02: Anti-Guilt UX Design Axioms: Eradicating Absence Shaming, Gamified Streaks & Executive Dysfunction Traps

**Tension Flag & Context:** A core foundational rule in `CONTEXT.md` is **Anti-guilt UX**: low friction, zero streak pressure, zero absence shaming, and zero aversive gamification. In `src/career/jobs.py`, `RejectionSentimentDamper.dampen_sentiment()` filters corporate rejection phrasing to reduce emotional sting. In `src/finance/cooling_off.py`, `round_remaining_cooldown()` prevents obsessive timer checking by rounding to the nearest whole day (when >= 12h) or next whole hour (< 12h) rather than rendering live countdown anxiety. In `src/core/chat_failover.py`, safe words provide immediate unconditional acceptance ("No action required from you right now. Take all the time and space you need.").

**Specific Prompt:** How are anti-guilt UX principles enforced when real-world commitments collide with extended absence? When you return to WhiskerWork after a two-week depressive slump or burnout shutdown, how does the system reconcile expired deadlines across `src/life/homework.py`, subscription trial alarms in `src/finance/subscriptions.py`, and application follow-ups in `src/career/jobs.py` (`JobApplicationTracker.get_followup_reminders()`) without accumulating punitive "backlog debt", flashing overdue badges, or concealing urgent external obligations?

> Answer:

#### Freeform Scratchpad / Brainstorming (H.02)

```text

```

---

### Question H.03: 3-Notch Desperation Dial (`75%` / `50%` / `25%`): Dynamic Throttling of Tone, Aggressiveness & Application Filters

**Tension Flag & Context:** In `003.md` (Q3.30) and `004.md` (Q4.33), you approved the 3-Notch Desperation Dial for career and academic throttling. In `src/life/jobs.py`, `DesperationDial` filters leads based on match score thresholds (`NOTCH_1_SELECTIVE` at 0.75, `NOTCH_2_BALANCED` at 0.50, `NOTCH_3_SURVIVAL` at 0.25), while enforcing an unskippable `PRINCIPLE_BLOCKLIST` (banning POGO, gambling, crypto/web3/NFTs, unpaid internships, and spyware like Time Doctor, Hubstaff, and Crossover). In `src/career/jobs.py`, `PersonalQualificationsLedger` prevents skill hallucination by raising `HallucinatedSkillError`, `CoverLetterGenerator` bans em-dash copy and tailors outreach, `PhilippineSalaryBenchmark` defines compensation floors (`junior`, `mid`, `senior`), and `HeadfulBrowserApplier` enforces an unbypassable human approval gate (`session.approve(captcha_solved=True)`) at `WorkflowState.PAUSED_AT_CAPTCHA` before submitting applications.

**Specific Prompt:** When the dial drops to `25%` (Survival Mode), how does Whisker modulate parameters across `PhilippineSalaryBenchmark` wage floors, `CoverLetterGenerator` assertiveness, and `JobAlertEmailParser` lead ingestion? How does the architecture guarantee that even at the 25% survival setting, the `PRINCIPLE_BLOCKLIST` in `src/life/jobs.py`, qualification integrity in `PersonalQualificationsLedger`, and the human approval gate in `HeadfulBrowserApplier` remain strictly inviolable?

> Answer:

#### Freeform Scratchpad / Brainstorming (H.03)

```text

```

---

### Question H.04: MariBank Financial Guardrails: Ingestion of `₱` PHP & `$` USD Email Receipts & Permanent GCash SMS Ban

**Tension Flag & Context:** In `003.md` (Q3.26) and `004.md` (Q4.26), you established your financial tracking architecture: **MariBank** is your primary tracked payment channel, and **GCash is permanently SMS-blocked and banned**. Step 1-5 remediations already resolved MariBank refund and credit handling: `MariBankCSVParser.parse()` in `src/finance/receipt_scraper.py` detects credit keywords (`refund`, `reversal`, `cashback`, `credit back`, `return refund`) or negative amounts, and `MariBankTracker.deduct_expense()` properly increments the balance for credits (`new_balance = current - tx.amount` where `amount < 0`), exposed via `/statements/maribank-csv` in `src/finance/routes.py`. `EmailReceiptScraper` in `src/finance/receipt_scraper.py` extracts dual currencies (`PHP_PATTERN` and `USD_PATTERN`), recognizes key merchants (Shopee, Lazada, Steam, VPS/cloud hosts), and throws `GCashBlockedError` on any GCash indicator.

**Specific Prompt:** How does the email receipt scraping daemon on `030` handle foreign currency conversions between `$` USD (VPS/SaaS subscriptions) and native `₱` PHP MariBank account balances without drifting from actual bank settlement amounts? When an email layout changes or an unknown receipt fails parsing, what quarantine workflow in WhiskerWork allows human reconciliation without corrupting the balance or triggering high-anxiety alerts, and how are dropped GCash attempts safely logged under the permanent ban?

> Answer:

#### Freeform Scratchpad / Brainstorming (H.04)

```text

```

---

### Question H.05: Proportional Impulse-Buy Cooling-Off Vault: `₱0` Threshold with 9-Day Impulse vs 5-Day Audited Cooldowns

**Tension Flag & Context:** In `src/finance/cooling_off.py`, you implemented the `₱0` threshold Cooling-Off Vault (`P0_THRESHOLD = 0.0`), intercepting shopping URLs (`is_ecommerce_url()`) across major platforms (Shopee, Lazada, Amazon, AliExpress, eBay, TikTok, Shein, Temu) and locking candidate purchases into `CoolingOffItem` SQLModel records. `calculate_cooldown_duration()` scales waiting periods above `₱1,000` proportionally (`scale = 1.0 + (price - 1000.0) / 2000.0`), enforcing a base 9-day cooldown for unresearched purchases and 5 days for audited items. Anti-obsession countdown logic in `round_remaining_cooldown()` rounds remaining time up to whole days (if >= 12h) or next whole hour (if < 12h) to mitigate compulsive timer checking, while `attempt_unlock()` raises `CoolingOffActiveError` (HTTP 403 Forbidden in `src/finance/routes.py:unlock_vault_item`) if accessed prematurely. However, in the current implementation, `researched: bool` is accepted as an unverified boolean flag without structured proof, and the four self-reflection questions defined in `POST_COOLING_QUESTIONS` exist as static prompts rather than an enforced unlock gate.

**Specific Prompt:** What structured verification criteria (such as alternative tool checks, competitor price comparisons, or budget headroom validation) must be mechanically submitted to qualify a vault item for the accelerated 5-day audited cooldown rather than relying on an unverified `researched=True` flag? Furthermore, should submitting affirmative answers to `POST_COOLING_QUESTIONS` be required by `attempt_unlock()` as an interactive post-cooldown reflection gate before funds are released, or would this introduce friction that triggers user avoidance?

> Answer:

#### Freeform Scratchpad / Brainstorming (H.05)

```text

```

---

### Question H.06: Subscription Expiration & Free-Trial Alarm Pipeline: Quad-Stage Alerts (`T-72h`, `T-48h`, `T-24h`, `T-2h`)

**Tension Flag & Context:** In `src/finance/subscriptions.py`, `SubscriptionAlarmManager` monitors active free trials and recurring software subscriptions parsed from incoming emails via `detect_from_email()`. While earlier drafts discussed tri-stage alerts, the live implementation operates a quad-stage escalation pipeline across `T-72h`, `T-48h` (proactive cancellation notice), `T-24h`, and `T-2h`. At each stage, the system emits a `RenewalAlert`, creates a priority WhiskerWork Kanban card, and dispatches push notifications via `send_ntfy()`. The parser automatically extracts direct cancellation URLs using regex pattern matching against keywords (`cancel`, `manage`, `subscription`, `billing`, `unsubscribe`).

**Specific Prompt:** When a vendor email lacks an explicit cancellation URL or routes through a complex multi-factor authentication portal, how does the `T-2h` emergency notification on phone `205` assist the user beyond providing a plain URL? What background scheduling cadence and execution daemon on host `030` (`ckn-omv-main`) guarantees that `check_and_emit_alarms()` fires reliably at `T-2h` without being delayed by batch email polling latency or systemd service sleeps?

> Answer:

#### Freeform Scratchpad / Brainstorming (H.06)

```text

```

---

### Question H.07: Clinical State Tracking (`Pebble Recall` Port): Longitudinal Symptom Logging & 3–5 Day Pre-Visit XeLaTeX Summaries

**Tension Flag & Context:** Whisker's clinical suite (`src/clinical/`) ports the hackathon-winning mental health tracker (`41.33 phasmolysis-pebble-recall`) into an anti-guilt symptom engine (`src/clinical/database.py`, `models.py`, `latex_packet.py`, `routes.py`). Live test verification confirms that cross-tenant IDOR defenses (`X-Authentik-Sub` scoping, immutable identity keys in `update_appointment()`), single-pass XeLaTeX regex sanitization (`escape_latex()`, `sanitize_latex_macro_text()`), and strict anti-guilt copy enforcement (`PROHIBITED_GUILT_TERMS` in `assert_anti_guilt()`) are fully resolved and pass 67 targeted tests. Pre-visit preparation occurs 3 to 5 days before scheduled appointments via `generate_pre_visit_review_card()`, yielding a `WhiskerWorkReviewCard` whose fields can be edited (with historical `ReviewCardEditEntry` audit tracking) or redacted before compiling via `latexmk -xelatex`.

**Specific Prompt:** When severe depressive phases or cognitive exhaustion cause multi-week gaps in daily mood or adherence logs, how should `PsychiatristPacketGenerator.generate_latex()` present these logging absences to the psychiatrist without framing them as non-compliance, ensuring anti-guilt principles are maintained on the physical document while preserving diagnostic utility? Additionally, what is the exact sign-off and dispatch workflow in WhiskerWork: does the clinical packet compile automatically as an unapproved draft, or does it require an explicit patient approval signature before generating the final PDF for consultation?

> Answer:

#### Freeform Scratchpad / Brainstorming (H.07)

```text

```

---

### Question H.08: Academic Homework Pipeline: Dual-Mode Academic Scaffolding & Strict XeLaTeX PDF-Only Exports

**Tension Flag & Context:** In `src/life/homework.py`, `HomeworkAssistant` enforces a clean-room academic writing pipeline with a zero `.docx` and zero raw drafts policy (`validate_clean_room_format()`), compiling deliverables directly to PDF via `latexmk -xelatex`. The system supports two distinct operational modes: `HomeworkMode.THESIS_FORMAL` (which strictly enforces your academic convention by generating structural `[WRITE: ...]` scaffolding blocks, preventing unprompted AI prose generation) and `HomeworkMode.ROUTINE_COURSEWORK` (which produces complete solutions). Both modes contextualize assignments by embedding your unfiltered `personal_experience_seed` into a dedicated perspective section. Audio dictation drafts can be fed through `src/life/voice_inbox.py` with `FasterWhisperTranscriber` unmocked fallback handling.

**Specific Prompt:** How should the academic ingestion pipeline transition from manual `CourseworkSubmission` schema construction to automated assignment intake from institutional platforms (such as Google Classroom or syllabus PDFs) without introducing fragile cloud dependencies or API secret leaks? Furthermore, when an LLM produces malformed LaTeX code (e.g. unescaped nested environments or syntax errors in complex mathematical proofs), what AST validation or self-healing compiler feedback loop repairs the `.tex` source before `latexmk` aborts?

> Answer:

#### Freeform Scratchpad / Brainstorming (H.08)

```text

```

---

## Interview Summary & Follow-up Workflow

Once you have filled in answers or brainstormed inside the scratchpad blocks in Obsidian:
1. Save this file (`docs/dev/ai/specification-interviews/002-full-whisker-architecture-grill.md`).
2. When launching the next agent run, direct the agent to read `002-full-whisker-architecture-grill.md`.
3. Follow-up inquiries on specific questions will be generated at `docs/dev/ai/specification-interviews/002/followups/[Fn].md` per the established repository hierarchy.
