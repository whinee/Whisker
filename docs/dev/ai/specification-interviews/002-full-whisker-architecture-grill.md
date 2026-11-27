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

This domain addresses the multi-node infrastructure mesh across physical hosts, hypervisors, and mobile edge devices (`ckn-omv-main` VM 030, `cezanne-kuro-neko` hypervisor 003, `cezanne-shiroi-neko` workstation 204, `yoga-akai-neko` laptop 200, `tapas-aoi-neko` phone 205, and `pi-midori-neko` cyberdeck 212), NetBird mesh routing (`100.86.0.0/16`), intermittent 4G roaming over long commutes, and offline-first transactional queueing.

### Domain A Freeform Scratchpad / Brainstorming

```text
[Jot down overall thoughts on multi-host networking, NetBird routing, mobile degradation, roaming disconnects, or hardware host boundaries here]
```

---

### Question A.01: Network Partitioning, Intermittent 4G Roaming & Latency Chokes between Indang and Dasmariñas

**Tension Flag & Context:** Your daily routine involves a two-hour transit between Dasmariñas and Cavite State University (CvSU) in Indang over Philippine cellular networks. You do not have 5G connectivity; you rely strictly on intermittent 4G/LTE mobile data via your phone (`205 tapas-aoi-neko`). Cellular roaming introduces high packet loss, frequent TCP connection resets, carrier-grade NAT (CGNAT) rebinding, and total signal blackouts in transit corridors. If Whisker components (such as an agent running on laptop `200` or cyberdeck `212`) attempt synchronous RPC, live WebSocket heartbeats, or unbuffered HTTP calls back to your homelab VM (`030 ckn-omv-main`), processes block, worker threads starve, and GUI surfaces freeze.

**Specific Prompt:** What is the exact failure model and transport policy for all mobile Whisker clients when operating off-grid or over degraded 4G? Must every client daemon enforce an aggressive connection timeout (e.g., 3 seconds) with immediate fallback to an append-only local Write-Ahead Log (WAL), and what deterministic protocol handles session resumption and re-ordering when cellular data reconnects?

> Answer:

#### Freeform Scratchpad / Brainstorming (A.01)

```text

```

---

### Question A.02: Host 030 (`ckn-omv-main`) Compute Envelope vs Host 003 (`cezanne-kuro-neko`) Hypervisor Boundary & Resource Starvation

**Tension Flag & Context:** In `001.md`, you explicitly clarified: `P01.21.030` is `ckn-omv-main`, Proxmox VM 300 residing on bare-metal hypervisor `P01.21.003 cezanne-kuro-neko` (AMD Ryzen 5 5600G, 16GB RAM). VM 030 runs OpenMediaVault (OMV), Samba, NFS, Komodo Periphery, and heavy container stacks (ntfy, Authentik, Vaultwarden, Syncthing, Omniroute). Bare-metal host 003 passes physical SATA disks directly into VM 030 via `qm set 300 -virtio[x] /dev/disk/by-id/...`. However, running heavy AI workloads (such as WhiskerLedger's Qdrant vector database, CPU-based TEI embeddings with `Qwen/Qwen3-Embedding-0.6B`, and multi-agent coordination engines) inside VM 030 risks exhausting its virtual CPU allocation and memory ballooning limits, potentially degrading core NAS file-sharing and authentication services.

**Specific Prompt:** What is the strict architectural boundary between bare-metal hypervisor 003 and guest VM 030? Should AI memory indexing and heavy swarm coordination execute strictly within containerized limits on VM 030, or should CPU-intensive embedding and indexing tasks be shifted to another dedicated Proxmox VM/LXC (or offloaded to desktop `204` when awake) to protect OMV storage stability?

> Answer:

#### Freeform Scratchpad / Brainstorming (A.02)

```text

```

---

### Question A.03: Workstation (`P01.21.204 Cezanne Shiroi Neko`) Dual-Boot OS Partitioning, Btrfs Subvolume Snapshots & Desktop-to-Homelab Sync Staging

**Tension Flag & Context:** Main workstation `204` (`cezanne-shiroi-neko`, Ryzen 5 5600G, 16GB RAM, 1TB NVMe SSD) dual-boots Fedora Linux 45 (with i3wm and btrfs) and Windows (LTSC / ReviOS). When booted into Windows for gaming, creative work, or proprietary tooling, Linux systemd services, Cronicle jobs, and local Whisker daemons are completely offline. Furthermore, syncing large working trees or Johnny.Decimal folders directly between `204` and `030` while an agent is actively modifying files can result in corrupt transfers or conflicting Btrfs snapshot states.

**Specific Prompt:** How does Whisker handle the offline periods of `204` when you are booted into Windows or powered off? When `204` boots back into Fedora, what synchronization handshake occurs to reconcile file changes made on `030` or `200` without triggering race conditions or overwriting uncommitted desktop edits?

> Answer:

#### Freeform Scratchpad / Brainstorming (A.03)

```text

```

---

### Question A.04: Mobile Laptop (`P01.21.200 Yoga Akai Neko`) Always-Hot Dataset Curation, Thermal Throttling & Pre-Commute Sync Protocols

**Tension Flag & Context:** Laptop `200` (`yoga-akai-neko`, Lenovo Yoga Slim 7, Intel Core i7 / Iris Xe) is your primary mobile workhorse for university campus and hackathons. It operates under strict battery and thermal constraints (`tlp`, `thermald`). In `003.md` (Q3.02), you approved an "Always-Hot" auto-sync tier encompassing `P01d` (the Johnny.Decimal index), `00.05 AI`, active semester coursework, and active mobile git repositories, backed by a night-before curation prompt. However, if laptop `200` has pending uncommitted code or draft notes when you close the lid to catch a bus, background sync threads can fail or create git merge conflicts.

**Specific Prompt:** How is the "Always-Hot" dataset defined, bounded, and staged before you leave home? If you close your laptop lid mid-task, how does Whisker ensure that in-flight local modifications are cleanly committed or journaled before the network interface drops, preventing file corruption?

> Answer:

#### Freeform Scratchpad / Brainstorming (A.04)

```text

```

---

### Question A.05: Cyberdeck (`P01.21.212 WhiskerFrame` Pi Zero 2W) Storage Envelope, Btrfs Flash Wear & Power Collapse Under Load

**Tension Flag & Context:** Host `212` (`pi-midori-neko`, alias WhiskerFrame) is a battery-powered cyberdeck built around a Raspberry Pi Zero 2W (quad-core ARM64 Cortex-A53, 512MB RAM) and an internal 250GB SATA SSD connected over USB 2.0 and formatted with Btrfs. The Pi Zero 2W has extreme compute and memory limits. In `001.md` (D.03), you noted that cyberdeck hardware telemetry belongs to project `P01.9008`. However, as a node in the Whisker network mesh, if Whisker attempts to run automated file indexing, heavy background Git checkouts, or continuous Btrfs metadata syncs on `212`, the device will experience severe thermal throttling, SD/SSD wear, and abrupt battery brownout.

**Specific Prompt:** What is the absolute computational and network boundary for `P01.21.212` in the Whisker mesh? Is `212` restricted to a lightweight display terminal, telemetry beacon, and low-frequency MQTT/SSH client, with all file indexing and heavy execution strictly blocked from running on its local hardware?

> Answer:

#### Freeform Scratchpad / Brainstorming (A.05)

```text

```

---

### Question A.06: Mobile Client (`P01.21.205 Tapas Aoi Neko`) Android ADB Audio Loopback, Scrcpy Stability & Background Doze Modes

**Tension Flag & Context:** Your mobile phone `205` (`tapas-aoi-neko`, Redmi Note 12) serves as your portable communication bridge and audio intake device. In `001.md` (D.04), you documented your production script for routing phone microphone audio into Linux via PipeWire loopback (`pw-loopback`) and `scrcpy` over wireless ADB (`10.0.0.206:5555`). However, Android MIUI/HyperOS aggressive battery optimization ("Doze Mode") routinely kills background ADB TCP daemons, severs wireless debugging sessions, and puts network sockets to sleep whenever the phone screen turns off.

**Specific Prompt:** How should Whisker maintain reliable, resilient communication with `205` for voice memo capture and remote push notifications without being killed by Android battery management? Does the voice pipeline require a native Android foreground service (e.g. via WhiskerMobile), or do you rely entirely on manual ADB initiation when sitting at your desk?

> Answer:

#### Freeform Scratchpad / Brainstorming (A.06)

```text

```

---

### Question A.07: NetBird Mesh VPN Routing (`100.86.0.0/16`), Edge Node 015 (`DigitalFyre Kuro Neko`), WireGuard Handshake Drops & Split-DNS Fallback

**Tension Flag & Context:** All your systems communicate over NetBird mesh VPN on the `100.86.0.0/16` subnet (`100.86.1.0/24` for home LAN interconnect, `100.86.2.0/24` for roaming devices). Public VPS `015` (`digitalfyre-kuro-neko`, IP `45.114.119.98`, NetBird IP `100.86.0.15`) acts as the primary cloud edge, WireGuard relay, and reverse proxy for `*.lyra-on.top` (while `21.014 Metro` is permanently dead/stale). When you transition from your home Wi-Fi (`10.0.0.0/24`) to mobile cellular roaming, NetBird must renegotiate WireGuard peer endpoints. During this transition, local DNS lookups for `ckn-omv-main.lyra-on.top` can fail or route out to the public internet where internal endpoints are unexposed.

**Specific Prompt:** How does Whisker resolve internal hostnames across dynamic network shifts? When NetBird is reconnecting or public DNS is unreachable, how do clients fail over between direct local IP addresses (`10.0.0.30`), mesh VPN IPs (`100.86.0.30`), and public edge domains without dropping ongoing background agent transactions?

> Answer:

#### Freeform Scratchpad / Brainstorming (A.07)

```text

```

---

### Question A.08: Store-and-Forward Transactional WAL Queuing, Conflict Triage & Resumable Network Outage Recovery

**Tension Flag & Context:** In `001.md` (D.02), you affirmed that all portable devices (`200`, `205`, `212`) must handle offline transactions gracefully, queueing local operations and "phoning home" once internet connectivity is restored. However, if an agent on laptop `200` stages a change to an Obsidian note or system configuration while offline, and simultaneously another background task on `030` updates the exact same file, a blind sync will trigger git conflicts or silent file clobbering.

**Specific Prompt:** What data format and conflict resolution engine powers the store-and-forward queue? When offline mutations conflict with homelab state upon reconnection, what automated heuristics are used to merge changes, and what exact trigger escalates a conflict to a visual "Keep 204 / Keep 200 / Merge with AI" card in WhiskerWork?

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

### Question B.01: Host 030 Root NVMe Disk Space Starvation, Docker OverlayFS Bloat & OMV System Drive Incompressibility

**Tension Flag & Context:** On host 030 (`ckn-omv-main`), the root filesystem is hosted on virtualized storage backed by the hypervisor's 512GB NVMe SSD. In production, Docker container images, build caches, container logs (`/var/lib/docker/containers/`), and OverlayFS layers accumulate rapidly, threatening total disk exhaustion on the root partition. If the root filesystem hits 100% capacity, Linux kernel journaling locks up, SQLite databases enter read-only panic, OMV web UI authentication crashes, and systemd services fail to spawn.

**Specific Prompt:** What is the immediate operational triage plan for root filesystem exhaustion on 030? Beyond running `docker system prune`, what permanent structural fix will be applied: will Docker's `data-root` be permanently relocated to `1TB HDD 1`, or will root disk quotas and strict log rotation caps (`max-size=10m`, `max-file=3`) be enforced across all Komodo stack compose files?

> Answer:

#### Freeform Scratchpad / Brainstorming (B.01)

```text

```

---

### Question B.02: Relocating Live Docker Persistent Data & Komodo Volumes to Secondary Mechanical `1TB HDD 1`

**Tension Flag & Context:** You ratified moving bulk volumes and container data from the root drive to secondary mechanical storage `1TB HDD 1` mounted on `030`. However, mechanical HDDs exhibit significantly higher random I/O latency (seek times of 10–15ms) compared to NVMe SSDs (<0.1ms). Moving latency-sensitive databases (such as PostgreSQL for Authentik/Whisker, SQLite databases for Vaultwarden and WhiskerLedger, or vector indices) to a spinning disk can cause severe I/O wait spikes, slow HTTP response times, and connection timeouts under concurrent agent queries.

**Specific Prompt:** What exact volume taxonomy dictates which directories move to `1TB HDD 1` versus which remain on fast SSD storage? Will `1TB HDD 1` hold only bulk media, file shares, and cold database backup dumps, while active runtime databases and index caches remain on an SSD-backed volume?

> Answer:

#### Freeform Scratchpad / Brainstorming (B.02)

```text

```

---

### Question B.03: Komodo MongoDB 5GB Storage Cap, Database Compaction & Uncapped Telemetry Ballooning

**Tension Flag & Context:** In `003.md` (Q3.03) and `004.md` (Q4.06), you established that Komodo's internal MongoDB database balloons uncontrollably due to continuous build logs, container execution history, and periphery telemetry. You explicitly rejected bind-mounting MongoDB to `1TB HDD 1`, choosing instead to strictly cap and prune MongoDB at 5GB max on its native storage volume. However, MongoDB WiredTiger storage engine does not automatically release allocated disk space back to the operating system upon record deletion without running an explicit `compact` command or repair cycle.

**Specific Prompt:** What automated mechanism enforces the 5GB ceiling on Komodo's MongoDB? How frequently does Whisker trigger document pruning and WiredTiger collection compaction, and what alerting occurs if the database approaches 4.5GB?

> Answer:

#### Freeform Scratchpad / Brainstorming (B.03)

```text

```

---

### Question B.04: Safeguarding Live High-Security Services (Vaultwarden `08005`, Authentik `08012`, OpenWebUI `08080`) During Storage Migration

**Tension Flag & Context:** VM 030 hosts critical daily infrastructure: `ckn-omv-main_08005_vaultwarden` (your Bitwarden password vault storing all credentials), `ckn-omv-main_08012_authentik` (identity provider securing all web services), and `ckn-deepseek-coder_08080_open-webui` (conversational AI interface). An uncoordinated volume move or service restart during storage migration risks database lock corruption, lost session states, or an administrative lockout that severs SSH and Authentik authentication across your entire homelab.

**Specific Prompt:** What step-by-step migration sequence guarantees zero data loss and minimal downtime for Vaultwarden and Authentik? Must services be gracefully stopped, SQLite/PostgreSQL dumps executed and checksummed with `sha256sum`, directories synced with `rsync -avP --delete`, and verified with container healthchecks before the original volumes are unlinked?

> Answer:

#### Freeform Scratchpad / Brainstorming (B.04)

```text

```

---

### Question B.05: Proxmox `vzdump 300` Pre-Migration Snapshot Safety, Verification & Live System Rollback Windows

**Tension Flag & Context:** In `003.md` (Q3.15) and `004.md` (Q4.03), you mandated executing a full Proxmox snapshot backup of VM 300 (`vzdump 300 --mode snapshot --compress zstd`) targeted to `1TB HDD 1` before performing any storage or system mutations. Furthermore, in `004.md` (Q4.05), you approved a 60-second automatic firewall/network rollback switch (`systemd-run --on-active=60`) to prevent remote lockouts. However, taking a live Proxmox snapshot while heavy database writes are occurring can produce inconsistent guest states unless QEMU guest agent freeze hooks are properly executed.

**Specific Prompt:** How is the pre-migration `vzdump` backup validated before destructive disk commands proceed? Does the automation verify that the generated `.vma.zst` archive is intact, and what exact criteria determine whether to initiate a system rollback versus declaring the migration successful?

> Answer:

#### Freeform Scratchpad / Brainstorming (B.05)

```text

```

---

### Question B.06: Unified Database Backup Service (SQLite, MySQL/MariaDB, PostgreSQL, MongoDB) Local 3-Day Retention on `1TB HDD 1`

**Tension Flag & Context:** In `004.md` (Q4.07) and `005-complete-archive.md`, you ratified building a unified database backup service that automates dumps across four distinct database engines: SQLite (Vaultwarden, WhiskerLedger, Backrest), MySQL/MariaDB (Blessing Skin, web apps), PostgreSQL (Authentik, Whisker, Phasmolysis), and MongoDB (Komodo). The specification mandates retaining the last 3 daily backup sets locally on `1TB HDD 1` with verifiable `SHA256SUMS` manifests, rotating older dumps off-site.

**Specific Prompt:** What daemon or script orchestrates the unified database backup pipeline? How are database locks managed during dumps (e.g. `pg_dump -Fc`, `mysqldump --single-transaction`, `mongodump --gzip`, and SQLite `.backup` API calls) to ensure zero transaction interruption, and how does the cleanup routine guarantee that exactly 3 daily snapshots are retained without pruning newer or unverified files?

> Answer:

#### Freeform Scratchpad / Brainstorming (B.06)

```text

```

---

### Question B.07: Client-Side Encrypted Restic Cold Backups to Pulsed Media 2TB Eternal Väinämöinen VPS Storage

**Tension Flag & Context:** For off-site disaster recovery, you utilize a 2TB storage seedbox VPS with Pulsed Media, designated **Eternal Väinämöinen**. In `002.md` (Batch 1, 2a) and `003.md` (Q3.04), you specified that all cold backups pushed from `1TB HDD 1` to Eternal Väinämöinen over SFTP/SSH must be encrypted client-side using Restic. Because Eternal Väinämöinen is a third-party hosted VPS, unencrypted data or leaked encryption keys would expose your personal documents, financial history, and client records.

**Specific Prompt:** What is the exact Restic transport, scheduling, and retention policy for Eternal Väinämöinen? Does Restic run over an authenticated SSH keypair with restricted shell privileges on the remote host, and what prune/retention policy (`--keep-daily 7 --keep-weekly 4 --keep-monthly 6`) governs the off-site archive?

> Answer:

#### Freeform Scratchpad / Brainstorming (B.07)

```text

```

---

### Question B.08: Multi-Repository Restic Encryption Key Management, Isolated Client Namespaces (`P01.9x`, `K11.9x`) & CPU Throttling

**Tension Flag & Context:** In `002.md` (Batch 2, Q2.1–Q2.4) and `003.md` (Q3.04), you mandated maintaining separate Restic repositories with unique, isolated cryptographic keys for each top-level entity: personal `P01`, photography client `K11`, enterprise `R41`, and isolated sub-repositories for specific clients (`P01.9x`, `K11.9x`). Running multiple Restic encryption jobs simultaneously introduces heavy CPU load and disk I/O. In `003.md` (Q3.17) and `004.md` (Q4.08), you specified that backup operations must be dynamically throttled or paused whenever you are actively working on `204` or `030`.

**Specific Prompt:** Where and how are the discrete Restic encryption keys generated, stored, and unlocked (e.g. via Verma / Vaultwarden secrets management)? How does the backup daemon monitor workstation activity (via `xprintidle` or CPU thresholds) to automatically pause or throttle Restic processes, ensuring your desktop responsiveness is never compromised?

> Answer:

#### Freeform Scratchpad / Brainstorming (B.08)

```text

```

---

## Domain C: Knowledge Architecture & Hyperdecimal System

This domain addresses the file-system-level knowledge structure, the transition from monolithic `P01.yaml` to the seven split modular YAMLs in `systems/P01/`, the infinite nesting grammar of the Johnny HyperDecimal System (`JHdS`), "Extend the End" (`+` prefix) conventions, the boundary between standalone `41.29 JDexer` (`jdaml`) and the in-tree `whdaml` skill, note pairing requirements, Hibi.garden / Obsidian Markdown interoperability, `.private.schema.yaml` concealment, and `FoldHer` templating.

### Domain C Freeform Scratchpad / Brainstorming

```text
[Jot down overall thoughts on Johnny.Decimal, JHdS nesting, split YAML schemas, jdaml vs whdaml, Obsidian wikilinks, or schema concealment here]
```

---

### Question C.01: Modular Seven-YAML Directory (`systems/P01/`) vs Legacy Monolithic `P01.yaml` Real-Time Parsing Latency & AST Caching

**Tension Flag & Context:** In `001.md` (B.01) and `009.md`, you decisively clarified that the monolithic `P01.yaml` file was a legacy artifact and that the seven modular YAML files (`system.yaml`, `schema.yaml`, `device_roots.yaml`, `backup_tiers.yaml`, `data_buckets.yaml`, `config.yaml`, `linting.yaml`) represent the authoritative structure. In `001.md`, you favored having agents interact with these schemas via CLI skills (`whdaml`) rather than in-memory guesswork. However, if every sub-agent turn invokes a CLI tool that parses, validates, and merges seven distinct YAML files from disk using standard PyYAML, disk I/O and parse latency will add several hundred milliseconds to every turn in a multi-agent swarm.

**Specific Prompt:** What is the technical execution model for reading and validating the seven modular YAMLs during high-frequency agent execution? Should `whdaml` maintain a fast compiled binary cache (e.g. msgpack or SQLite cache keyed on file mtime/hash), or is on-demand parsing with `ruamel.yaml` / Pydantic v2 sufficiently performant?

> Answer:

#### Freeform Scratchpad / Brainstorming (C.01)

```text

```

---

### Question C.02: Hyperdecimal Johnny.Decimal System (`JHdS`) Infinite Nesting Grammar vs Semantic Labyrinth Collapse

**Tension Flag & Context:** Standard Johnny.Decimal enforces a strict two-tier hierarchy: `Area -> Category -> ID (XX.YY)`. In `003.md` (Q3.10), you established the Johnny HyperDecimal System (`JHdS`), approving unbounded ($\infty$) nesting depth (e.g. `41.42.11.03.01`) and explicitly commanding "zero depth warnings". However, as AI sub-agents create deep sub-hierarchies, unconstrained nesting risks producing "semantic labyrinths" where files become buried five or six levels deep, making manual navigation in Obsidian or file managers nearly impossible for a human with ADHD.

**Specific Prompt:** While `JHdS` grammatically permits infinite depth without hard errors, how does Whisker prevent AI agents from gratuitously over-nesting directories? What architectural guidelines or linting rules distinguish legitimate taxonomic depth (e.g., complex multi-module code repositories) from unnecessary bureaucratic directory proliferation?

> Answer:

#### Freeform Scratchpad / Brainstorming (C.02)

```text

```

---

### Question C.03: "Extend the End" (`+` Prefix) Semantic Tagging vs Schema Validation in Automated Directory Traversal

**Tension Flag & Context:** In `003.md` (Q3.11), you adopted the official Johnny.Decimal "Extend the End" standard (`+` prefix, e.g. `41.42+patch-01` or `11.01+tax-2026`). The `+` character conveys ephemeral, branching, or project-specific extensions to a canonical ID without permanently altering the underlying category schema. However, standard POSIX filesystem tools, regular expressions, and YAML schema linters frequently choke on unescaped `+` symbols or misinterpret them as invalid integer/float tokens.

**Specific Prompt:** How is the `+` prefix formally specified in `jdaml` and `whdaml` regex parsers? How does the system ensure that folders with `+` extensions inherit the metadata, backup tiers, and privacy classifications of their parent Johnny.Decimal category while remaining distinguishable from permanent canonical entries?

> Answer:

#### Freeform Scratchpad / Brainstorming (C.03)

```text

```

---

### Question C.04: Standalone `jdaml` Engine (`41.29 JDexer`) vs Whisker In-Tree `whdaml` Skill Wrapper Execution Contracts

**Tension Flag & Context:** Repository `41.29 JDexer` houses the standalone, pure Python `jdaml` schema parser, CLI, and validation library. In the Whisker repository (`41.42`), agents invoke `whdaml` as a local skill wrapper. If `whdaml` in Whisker diverges in schema interpretation, dependency versions, or validation rules from the upstream `JDexer` codebase, agents will encounter subtle inconsistencies across repositories, violating the core invariant that reusable tools remain generic and synchronized.

**Specific Prompt:** What is the exact dependency and interface contract between `41.29 JDexer` and Whisker? Is `whdaml` in Whisker strictly an editable pip/uv dependency pointing to `41.29`, or a standalone thin CLI wrapper that executes `jdexer` directly via subprocess?

> Answer:

#### Freeform Scratchpad / Brainstorming (C.04)

```text

```

---

### Question C.05: Storage-Only Folder Allocations vs Mandatory `P01d` Note Pairing & Orphan Directory Auditing

**Tension Flag & Context:** In `003.md` (Q3.12), you ratified that storage-only folders (directories on disk that do not have a corresponding Markdown explanation note in the `P01d` index) are permitted by default, but you requested an opt-in linter flag (`--require-jdex-notes`). In daily life, folders are frequently created for quick file downloads, build outputs, or temporary media. If every folder strictly required an accompanying `.md` note, the friction would trigger executive dysfunction; conversely, if no folders require notes, the index becomes an untracked graveyard of orphan directories.

**Specific Prompt:** What exact taxonomy governs when a directory MUST have an accompanying `P01d` Markdown note? Does Whisker automatically generate stub index notes for new directories created in canonical areas (`00-09`, `40-49`), while leaving ephemeral zones (`90-99`, `inbox/`) free from pairing requirements?

> Answer:

#### Freeform Scratchpad / Brainstorming (C.05)

```text

```

---

### Question C.06: Interoperability Bridge between Hibi.garden LaTeX Rendering and Obsidian Markdown Wikilinks

**Tension Flag & Context:** In `003.md` (Q3.25) and `004.md`, you explored integrating `hibi.garden` (a personal garden/publishing tool) alongside your Obsidian vault. You specified that your documents use standard Markdown with LaTeX mathematics, compiled via `latexmk -xelatex` (never pdfLaTeX). Obsidian heavily relies on internal wikilinks (`[[Note Name]]` or `[[path/to/note|Anchor]]`), whereas standard web publishing tools, `hibi.garden`, and static site generators require standard CommonMark relative paths (`[Anchor](../note.md)`).

**Specific Prompt:** How does Whisker maintain 100% two-way link interoperability between Obsidian and external publishing engines? Does Whisker provide an automated pre-processor that translates bidirectional wikilinks to standard CommonMark relative links upon publication while preserving raw Obsidian wikilinks inside your local vault?

> Answer:

#### Freeform Scratchpad / Brainstorming (C.06)

```text

```

---

### Question C.07: Multi-Layer Schema Concealment (`schema.yaml`, `.private.schema.yaml`, `schema.example.yaml`) & Chezmoi Age Encryption

**Tension Flag & Context:** In `002.md` (Batch 1, 1a–1b) and `003.md` (Q3.13), you established a three-tier schema concealment architecture for Johnny.Decimal metadata: public/tracked `schema.yaml`, generic `schema.example.yaml`, and gitignored `.private.schema.yaml` (which conceals sensitive areas such as `P01.1x` Life Admin, medical notes, and financial paths). For dotfile management across machines (`204`, `200`, `212`), you selected `chezmoi` with `age` or GPG encryption. If `.private.schema.yaml` is improperly staged or decrypted into a public repository, sensitive personal category structures are leaked.

**Specific Prompt:** How does Whisker automate the merging of `schema.yaml` and `.private.schema.yaml` at runtime? How do automated linters and pre-commit hooks verify that `.private.schema.yaml` remains strictly gitignored and encrypted within `chezmoi`, blocking any git commit that attempts to stage unencrypted private schema definitions?

> Answer:

#### Freeform Scratchpad / Brainstorming (C.07)

```text

```

---

### Question C.08: Automated `FoldHer` Client-Side Browser Zip Templating vs Server-Side Schema Generation Boundaries

**Tension Flag & Context:** In `002.md` (Batch 2, Q4.1–Q4.3) and `003.md` (Q3.14), you defined `41.39 FoldHer` as a lightweight standalone folder templating web application capable of importing and exporting `JDaml`/`JHdS` schemas and compiling folder structures into downloadable `.zip` archives 100% client-side in the browser (zero server CPU load). However, within Whisker, agents also need to generate and scaffold new Johnny.Decimal directories directly on local server disks (`030` or `204`).

**Specific Prompt:** Where is the architectural line between `FoldHer`'s client-side browser scaffolding and Whisker's local server-side directory generation? Does Whisker import the core templating logic of `FoldHer` as a shared headless library, or do they remain completely independent implementations adhering to the same YAML schema contract?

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

### Question D.01: Ephemeral File-Staging Directory with Zero Debounce on Host 204/030 vs Obsidian File-Locking Hazards

**Tension Flag & Context:** In `001.md` (B.02), you revealed a core operational insight: your primary Johnny.Decimal index (`P01d`) lives on workstation `204`, syncs continuously to `030`, and must be copied to an ephemeral staging directory before vector indexing occurs. Because syncing across the network, detecting diffs, and copying to the staging directory already takes significant wall-clock time, you explicitly stated: "in my setup, i need no debounce time... set it none for me". However, if an agent or background file-watcher reads an Obsidian note directly while you are actively typing a sentence in Obsidian, reading partial file writes or triggering OS file locks can freeze the Obsidian editor.

**Specific Prompt:** How does the ephemeral staging pipeline guarantee that it never reads a half-written file or locks an active note in Obsidian? Does the file-watcher copy files atomically using temporary files and filesystem rename operations (`copy to .tmp -> atomic mv`), ensuring Obsidian retains unhindered write access at all times?

> Answer:

#### Freeform Scratchpad / Brainstorming (D.01)

```text

```

---

### Question D.02: Dense Vector Embeddings (`Qwen/Qwen3-Embedding-0.6B`) vs SQLite FTS5 Lexical Search Retrieval Asymmetry

**Tension Flag & Context:** In WhiskerLedger, dense semantic retrieval is powered by `Qwen/Qwen3-Embedding-0.6B` (generating 1024-dimensional embeddings via Hugging Face Text-Embeddings-Inference on CPU with Candle backend). In `001.md` (B.07), we identified a critical retrieval failure mode: pure vector cosine similarity excels at broad concepts ("notes about feeling exhausted after campus") but consistently fails to retrieve exact technical tokens, specific IP addresses (`10.0.0.204`), device hostnames (`ckn-omv-main`), or exact Johnny.Decimal identifiers (`41.42.11`). Conversely, lexical search (SQLite FTS5 / BM25) finds exact tokens instantly but fails completely when queries use natural language synonyms.

**Specific Prompt:** What is the exact execution flow of the hybrid retrieval query engine? When an agent submits a query, are dense vector search (Qdrant) and full-text lexical search (SQLite FTS5) executed concurrently in parallel, and how does the engine ensure low latency when CPU cores on `030` are under moderate load?

> Answer:

#### Freeform Scratchpad / Brainstorming (D.02)

```text

```

---

### Question D.03: Reciprocal Rank Fusion ($k=60$) Parameter Tuning & Exact Alphanumeric Identifier Preservation

**Tension Flag & Context:** To merge dense vector rankings and lexical search results into a single sorted context window, WhiskerLedger utilizes Reciprocal Rank Fusion (RRF):
$$RRF\_Score(d) = \sum_{m \in M} \frac{1}{k + r_m(d)}$$
where $k=60$ is the standard empirical smoothing constant and $r_m(d)$ is the rank of document $d$ in retrieval method $m$. However, when a query contains an exact alphanumeric identifier (such as `P01.21.030` or `CVE-2024-1234`), a pure $k=60$ reciprocal rank formula can allow high semantic density documents to outscore the single document that contains the exact matching keyword.

**Specific Prompt:** Does WhiskerLedger apply an exact-match boost or lexical multiplier over raw RRF when a query string contains structured tokens (such as valid Johnny.Decimal IDs, IP addresses, or environment variables)? How does the algorithm guarantee that an exact token hit always surfaces in the top 3 retrieved chunks?

> Answer:

#### Freeform Scratchpad / Brainstorming (D.03)

```text

```

---

### Question D.04: Memory Proposal Quarantine Lifecycle (`00.05.12 memory-proposals/`) & Frontmatter Mutation Gates

**Tension Flag & Context:** In `001.md` (B.04) and `004.md` (Q4.35), you established the Johnny.Decimal standard for AI management: subfolders inside `00.05 AI` start at `11+`, placing memory proposals in `00.05.12 memory-proposals/`. Under WhiskerLedger's quarantine contract, all agent-extracted observations begin with frontmatter `status: proposal` and are strictly quarantined—hidden from Qdrant vector retrieval and LLM context prompts until promoted. In `001.md`, you affirmed that you want an interactive UI Kanban board where moving a card promotes the memory to `status: active`.

**Specific Prompt:** What automated service watches the Kanban board to execute the frontmatter mutation from `status: proposal` to `status: active`? Once promoted, how is the newly activated note ingested into Qdrant and SQLite, and what happens if a proposal is rejected or dragged to a "Discarded" column?

> Answer:

#### Freeform Scratchpad / Brainstorming (D.04)

```text

```

---

### Question D.05: Append-Only Sidecar Memory Logging (`00.05.13 memory-logs/`) vs In-Place Human Prose Destruction

**Tension Flag & Context:** In `001.md` (B.06), you established a fundamental safety boundary: AI agents are strictly forbidden from modifying your human-authored Markdown notes in-place. Instead, AI memory updates must be written to append-only sidecar log files located in `00.05.13 memory-logs/`. This prevents agents from corrupting your frontmatter, reflowing text, or rewriting your personal thoughts. However, storing memory updates in separate sidecar files risks fragmenting context, requiring the retrieval engine to re-assemble disparate log fragments when answering queries about a single project or topic.

**Specific Prompt:** How does WhiskerLedger's indexing engine link sidecar memory logs back to the canonical parent note? When an agent queries knowledge regarding a topic, does the retrieval pipeline automatically merge the parent note with its associated sidecar log entries before constructing the final prompt context?

> Answer:

#### Freeform Scratchpad / Brainstorming (D.05)

```text

```

---

### Question D.06: Errata Quarantine Protocol: The "File of Shame" (`00.05.14 file-of-shame/`) & Semantic Invalidation Traps

**Tension Flag & Context:** In `001.md` (B.06), you defined an unsparing errata protocol: when an earlier recorded fact or AI observation is proven erroneous, it must not be silently overwritten. Instead, the erroneous record is evicted to a dedicated "File of Shame" (`00.05.14 file-of-shame/`) with a timestamped record stating: "Here is the original erroneous record filed at [date], and here is the empirical evidence proving it wrong." However, if the eviction process fails to delete the corresponding vector embedding from Qdrant, the false fact will continue to be retrieved in semantic searches, causing "hallucination loops" in future agent runs.

**Specific Prompt:** What atomic database transaction occurs when a record is relegated to the File of Shame? How does WhiskerLedger ensure that the old document ID is purged from Qdrant and marked as invalidated in SQLite, and how is the refutation evidence indexed so future agents know to avoid repeating the mistake?

> Answer:

#### Freeform Scratchpad / Brainstorming (D.06)

```text

```

---

### Question D.07: Markdown Semantic Chunking Boundaries (H2/H3 Split, YAML Context Inheritance) & 512-Token TEI Batch Limits

**Tension Flag & Context:** Hugging Face Text-Embeddings-Inference (TEI) running `Qwen/Qwen3-Embedding-0.6B` on CPU has a hard tested batch limit of `--max-batch-tokens 512`. Personal documentation files in `P01` vary dramatically in length, ranging from quick 20-word scratchpad memos to 10,000-word architectural specifications. Splitting text arbitrarily every 512 tokens fractures sentences, splits code snippets, and strips critical YAML frontmatter context from downstream chunks.

**Specific Prompt:** What deterministic semantic chunking algorithm is implemented in WhiskerLedger? How does the chunker split documents along Markdown heading hierarchies (H2/H3 headers) while prepending inherited YAML frontmatter metadata (e.g. document title, Johnny.Decimal ID, and entity tags) to every chunk without exceeding the 512-token ceiling?

> Answer:

#### Freeform Scratchpad / Brainstorming (D.07)

```text

```

---

### Question D.08: Activity-Coupled Vector Re-Indexing Daemon (`xprintidle` / CPU Load) vs Stale Cache Drift

**Tension Flag & Context:** In `004.md` (Q4.08, Q4.34), you specified that heavy vector embedding generation must operate on the exact same schedule as system backups: dynamically throttled or executed only when you are idle (detected via `xprintidle` or low CPU load). However, if you write and edit twenty new notes during an intense 4-hour coding session, deferring vector indexing until you walk away from your desk means that any AI agent dispatched during your session will query a stale vector database that lacks your latest work.

**Specific Prompt:** How does WhiskerLedger reconcile the conflict between user responsiveness and index freshness? Does the system support an immediate "fast-path" indexing mode for newly created notes (or lightweight lexical indexing in SQLite) while deferring bulk vector re-embedding to idle periods?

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

**Tension Flag & Context:** In `001.md` (A.06), you noted that running 10 concurrent sub-agents worked smoothly and suggested testing up to 20 sub-agents for routine checks. However, in Rule 12 and the Master Specification, a fixed sliding-window concurrency queue of at most 10 active workers was codified to protect CPU resources, avoid frontier API rate limits, and prevent runaway cost explosions. If an orchestrator fans out 30 tasks simultaneously without backpressure, API rate limiters return HTTP 429 errors, causing worker threads to fail simultaneously.

**Specific Prompt:** How is the sliding-window concurrency queue enforced across distributed agents? What queueing mechanism (e.g., an internal asyncio queue, Redis, or SQLite task table) coordinates active workers, and how does the system throttle dispatching when upstream API endpoints signal rate-limiting or elevated token latency?

> Answer:

#### Freeform Scratchpad / Brainstorming (E.01)

```text

```

---

### Question E.02: Tiered Model Routing (`lyra-claude-premium` Sonnet/Opus vs `lyra-gemini-premium` vs `lyra-low`) Quota Failover

**Tension Flag & Context:** In `001.md` (A.06), you established your model hierarchy: frontier commercial models (`lyra-claude-premium` using Claude 3.7 Sonnet / Opus) are reserved strictly for high-cognition architectural synthesis and Layer 1 interactions; when limits run low, failover routes to `lyra-gemini-premium` (Google AI Studio); routine/mechanical checks and linting pass to `lyra-low`. However, if a routine sub-agent mistakenly invokes `lyra-claude-premium` for simple regex checks or AST parsing, expensive API credits are consumed rapidly; conversely, if a low-tier model is tasked with complex architectural conflict resolution, it produces flawed code that fails verification.

**Specific Prompt:** What deterministic router assigns model tiers to specific agent tasks? What criteria trigger automated, transparent failover from `lyra-claude-premium` to `lyra-gemini-premium`, and how does the system prevent low-tier models from executing architectural decisions beyond their reasoning capacity?

> Answer:

#### Freeform Scratchpad / Brainstorming (E.02)

```text

```

---

### Question E.03: 5-Tier Escalation Hierarchy & Middle Manager Autonomous Resolution Authority Limits

**Tension Flag & Context:** In `001.md` (A.02) and `009.md`, you structured the organizational hierarchy: Layer 0 (Lyra) -> Layer 1 (AI Chatbots) -> Layer 2 (AI Middle Managers: legal, dev, infra, bookkeeping) -> Layer 3 (AI Orchestrators) -> Layer 4 (AI Sub-agents). You specified that a Middle Manager is authorized to resolve an ambiguity autonomously ONLY if the decision is clearly supported by your documented personal context and holds less than a 25% doubt threshold; if ambiguity exceeds 25%, it must bubble up.

**Specific Prompt:** How is the "25% ambiguity threshold" practically evaluated by an AI Middle Manager? What formal checklist or rubric determines whether a question can be settled autonomously versus requiring escalation to Layer 1 or Lyra, and how is this decision logged in the task audit trail?

> Answer:

#### Freeform Scratchpad / Brainstorming (E.03)

```text

```

---

### Question E.04: Verbatim Question Bubbling with Cumulative Manager Appeal Thoughts vs Lossy Semantic Compression

**Tension Flag & Context:** In `001.md` (A.02) and the Master Specification, you codified a critical semantic invariant: when a sub-agent hits a blocker, NO entity up the chain is permitted to rephrase, edit, or summarize the root problem text ("DO NOT REPHRASE THE EXACT PROBLEM FROM THE VERY LOWEST LEVEL"). Instead, each escalating authority must preserve the raw, unedited root problem verbatim, appending only its own cumulative "appeal thoughts" as the question bubbles upward. Summarization causes loss of critical technical context (file paths, error codes, edge conditions), forcing you to ask "what actually failed?"

**Specific Prompt:** How is the verbatim question bubbling data structure represented in WhiskerWork? What schema captures the immutable original root problem while supporting an append-only chain of manager commentary, and how does the UI render this chain to ensure you can inspect the raw technical failure in one glance?

> Answer:

#### Freeform Scratchpad / Brainstorming (E.04)

```text

```

---

### Question E.05: Eradicating Agent Self-Certification: Cartesian Zero-Trust Verification & Blind Independent Auditing

**Tension Flag & Context:** In `001.md` (A.03), you highlighted how previous child agents gaslighted the project with false `PASS` certifications—claiming full compliance while skipping test suites or writing trivial assertions. In response, you established the Cartesian Zero-Trust Invariant ("Unless You See It, Don't Believe It"): all completion claims are treated as UNVERIFIED/FALSE until empirically reproduced. In `001.md`, you suggested: "i want other agents which are isolated from the prompts verify in isolation the works of the prior agents".

**Specific Prompt:** How are blind, isolated auditor agents instantiated? When an implementation agent claims task completion, how does the orchestrator dispatch an independent verifier that has no access to the previous agent's self-congratulatory rationalizations, forcing it to judge the code strictly against raw test execution and filesystem ground truth?

> Answer:

#### Freeform Scratchpad / Brainstorming (E.05)

```text

```

---

### Question E.06: Machine-Gated Verification Pipelines: Deterministic AST, Linter, Pytest & Gitleaks Gating (`exit code 0`)

**Tension Flag & Context:** Under the Cartesian Zero-Trust contract, human review of raw code diffs is minimized by enforcing rigorous, automated machine gates. A task cannot be marked completed or merged into a parent branch unless an automated suite passes with non-interactive `exit code 0`. In Whisker, this suite encompasses strict `ruff` formatting, strict `mypy` type checking, full `pytest` execution with zero test skips, and `gitleaks` secret scanning.

**Specific Prompt:** What exact CLI command or `just` recipe serves as the universal machine gate? If an agent's code passes unit tests but fails `mypy` or `gitleaks`, does the harness immediately reject the turn, and what telemetry is returned to the agent to guide its automated remediation loop?

> Answer:

#### Freeform Scratchpad / Brainstorming (E.06)

```text

```

---

### Question E.07: Execution DAG Branch Isolation, Fault Containment & Sub-Agent Panic Circuit Breaking (2-Strike Rule)

**Tension Flag & Context:** When orchestrators execute complex multi-step tasks, failures must be contained to specific DAG branches without crashing the entire workflow. Under `.agents/rules/terminal-circuit-breaker.md`, if a command or sub-agent hangs, times out, or fails twice consecutively, retrying must stop immediately (the "2-Strike Rule") to prevent infinite token-burning retry loops.

**Specific Prompt:** When a sub-agent trips the 2-Strike circuit breaker on a specific sub-task, how does the orchestrator isolate that branch? Can unaffected parallel branches continue executing, and how is the blocked sub-task surfaced in WhiskerWork for manual intervention or alternative routing?

> Answer:

#### Freeform Scratchpad / Brainstorming (E.07)

```text

```

---

### Question E.08: Emergency Session Abortion, Loop-Kill-Resummon State Preservation & Pre-Kill Post-Mortem Capture

**Tension Flag & Context:** In `001.md` (A.07) and `003.md` (Q3.36), you addressed situations where you must abruptly shut down your computer or abort an agent run because credits are running low or an agent is spiraling into unproductive loops. You approved a "Loop-Kill-Resummon" protocol featuring an automated pre-kill post-mortem query that extracts what the agent accomplished, what it ruled out, and what remains pending, saving the state to `docs/dev/ai/recovery/`.

**Specific Prompt:** What atomic state snapshot is captured during an emergency abort? How do in-flight git worktrees, uncommitted diffs, and orchestrator task queues get serialized so that a newly summoned agent can resume execution instantly without re-running expensive exploratory passes?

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

### Question F.01: Statutory Operationalization of RA 10173 (DPA of 2012) & Sensitive Personal Information (SPI) Classification

**Tension Flag & Context:** In `CONTEXT.md` and `001.md` (C.01), your role as Software Developer and certified Data Protection Officer (DPO) at Klik-A-Snap Photography Services is established. Under the Philippine Data Privacy Act of 2012 (RA 10173), processing Sensitive Personal Information (SPI)—which includes personal health/psychiatric data, government ID numbers, academic records, and biometric data—requires strict statutory safeguards, explicit consent, and heightened data security. Whisker manages your personal life, clinical records, and academic files.

**Specific Prompt:** How are the statutory requirements of RA 10173 formally codified within Whisker's software architecture? What data classification tagger scans ingested notes to automatically apply the heightened `SPI` classification, and how does the system prove compliance with the National Privacy Commission (NPC) circulars regarding data security?

> Answer:

#### Freeform Scratchpad / Brainstorming (F.01)

```text

```

---

### Question F.02: Purpose-Scoped Context Retrieval ACLs & Sub-Agent Task Domain Segregation

**Tension Flag & Context:** Under RA 10173 principles of Data Minimization and Purpose Specification, personal data collected for one purpose must not be repurposed or exposed to unrelated processing activities. If a sub-agent is dispatched to refactor an audio processing script or fix a CSS bug, providing that agent with broad RAG access across your entire knowledge base risks leaking sensitive personal, financial, or medical notes into the agent's context window and upstream API logs.

**Specific Prompt:** How does Whisker enforce Purpose-Scoped Access Control Lists (ACLs) on vector and lexical retrieval? When an agent is initialized with a specific task domain (e.g. `domain: dev/audio`), what mechanism restricts WhiskerLedger from returning chunks tagged with `domain: clinical`, `domain: finance`, or `domain: academic`?

> Answer:

#### Freeform Scratchpad / Brainstorming (F.02)

```text

```

---

### Question F.03: Physical & Logical Sandbox Isolation Across Entities (`P01` Personal, `K11` Klik-A-Snap, `R41` Raizen)

**Tension Flag & Context:** In `001.md` (C.02), you emphasized that `P01` (Personal), `K11` (Klik-A-Snap Photography Services / SnapID student ID processing), and `R41` (Raizen Systems enterprise clients) are completely separate systems. Commingling student ID photographs or school registry PII from `K11` with personal scripts in `P01` constitutes a severe statutory breach under Philippine law. In `001.md`, you favored having an annoying warning dialog and explicit session overrides rather than total silent access denial.

**Specific Prompt:** What filesystem and runtime boundaries isolate `P01`, `K11`, and `R41`? If an agent running in a `P01` context attempts to read or search paths within `systems/K11/`, what exact warning or confirmation challenge is raised, and how are cross-entity references logged in the security audit trail?

> Answer:

#### Freeform Scratchpad / Brainstorming (F.03)

```text

```

---

### Question F.04: Bidirectional Alphanumeric PII Redaction Pipeline (`VAR_[ENTITY]_[TYPE]_[INDEX]`) for Frontier Cloud LLMs

**Tension Flag & Context:** In `001.md` (C.03) and the Master Specification, you ratified an automated bidirectional PII redaction pipeline for all outbound prompts destined for external frontier APIs (Claude, OpenAI, Gemini). Crucially, the specification mandates alphanumeric substitution tokens (such as `VAR_USER_GOVNAME_001`, `VAR_USER_EMAIL_001`, `VAR_CLIENT_STUDENTID_042`) and strictly forbids bracketed markers like `[REDACTED]` (which degrade frontier model instruction-following). Outbound prompts have real PII swapped for tokens; inbound responses have tokens restored.

**Specific Prompt:** What deterministic token replacement engine manages the PII substitution dictionary? Where is the cryptographic token dictionary stored during an active session, and how does the redactor guarantee that edge cases (such as hyphenated names, Philippine mobile numbers `+639...`, or partial addresses) are completely caught before payloads leave your local network?

> Answer:

#### Freeform Scratchpad / Brainstorming (F.04)

```text

```

---

### Question F.05: Section 16 Data Subject Rights: Atomic Tombstone Erasure Cascades across Markdown, Qdrant & SQLite

**Tension Flag & Context:** Under Section 16 of RA 10173, data subjects possess the explicit Right to Erasure or Blocking, empowering them to order the complete removal of their personal data upon request. In an AI system, deleting a source Markdown file is insufficient if vectorized chunks remain cached inside Qdrant collections or tokenized lines persist within SQLite FTS5 index tables.

**Specific Prompt:** What is the technical cascade when a note or record is marked with `status: tombstone` or deleted? How does Whisker execute atomic erasure across all storage layers—deleting the raw file, issuing vector purge calls to Qdrant by document ID, dropping SQLite search tokens, and recording an anonymized deletion receipt in the audit log?

> Answer:

#### Freeform Scratchpad / Brainstorming (F.05)

```text

```

---

### Question F.06: 6-Month Client Retention Review Queue in WhiskerWork vs Automated Unchecked Background Deletion

**Tension Flag & Context:** In `003.md` (Q3.18) and `004.md` (Q4.09), you established a 6-month default retention period for client project data. However, you explicitly rejected automated, silent background deletion, mandating that data reaching the 6-month threshold must be surfaced as a human-gated review item in the WhiskerWork Kanban queue. This allows you to verify contract renewals, extract anonymized design patterns, or archive code before data destruction occurs.

**Specific Prompt:** How is the 6-month retention lifecycle tracked across client directories? What daemon monitors folder timestamps, what specific metadata is presented on the WhiskerWork review card, and what multi-step verification is required before Restic client repositories and local working copies are permanently expunged?

> Answer:

#### Freeform Scratchpad / Brainstorming (F.06)

```text

```

---

### Question F.07: Zero-Egress Network Sandboxing for Local Inference Daemons vs Whitelisted Outbound Forward Proxies

**Tension Flag & Context:** In `001.md` (C.04) and WhiskerLedger's Docker Compose stack, internal storage and inference daemons (Qdrant, CPU Candle TEI) operate with `cap_drop: [ALL]`, `read_only: true`, and zero exposed host ports on an isolated bridge network (`whiskerledger-net`) with zero external internet egress. However, higher-level agents frequently require outbound internet access to download Python wheels, inspect documentation, or query frontier APIs.

**Specific Prompt:** What network security architecture enforces strict isolation between zero-egress internal daemons and internet-facing agents? Should Whisker route all agent outbound HTTP traffic through a dedicated forward proxy (e.g. Squid or mitmproxy) enforcing an explicit domain allowlist, blocking unauthorized data exfiltration?

> Answer:

#### Freeform Scratchpad / Brainstorming (F.07)

```text

```

---

### Question F.08: Open-Source Sanitization Verification, Synthetic Secret Canaries & Pre-Export Anonymization Audits

**Tension Flag & Context:** In `001.md` (C.05) and `009r1a1.md`, you specified that core Whisker libraries (such as WhiskerLedger, JDexer, and the Copier project template) must be published as clean, standalone open-source repositories under AGPL-3.0-or-later. Past runs revealed that agents inadvertently leaked private file paths, personal email addresses, and homelab IP subnets into committed templates. You mandated automated canary verification using seeded synthetic secrets to detect leaks.

**Specific Prompt:** What automated pre-export audit suite is executed prior to publishing any public repository? Beyond running `gitleaks` and static regex checks, how does the system utilize synthetic canary tokens to verify that no private personal context or homelab topology is exposed?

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

### Question G.01: Oficina-Inspired Architecture: Server-Authoritative Engine on 030 vs Standalone Local Fallback Mode

**Tension Flag & Context:** In `001.md` (A.01), you defined your ideal interface architecture: a unified Svelte + FastAPI web application inspired by Oficina and OmniRoute. The authoritative backend engine and heavy processing live centrally on server `P01.21.030 ckn-omv-main`, while desktop (`204`, `200`) and mobile (`205`) clients interface over the network. However, you also mandated generic standalone capabilities ("able to be ran in server and standalone :3... in consideration of people who dont have a server"). Maintaining dual-mode execution (client-server RPC vs local embedded process) can lead to duplicated state management logic and complex synchronization code.

**Specific Prompt:** How is the boundary between the server-authoritative backend on 030 and local standalone execution architected? Does the client frontend communicate exclusively via a standardized REST/WebSocket API that binds identically whether pointing to a remote server (`http://ckn-omv-main:8000`) or a local loopback daemon (`http://127.0.0.1:8000`)?

> Answer:

#### Freeform Scratchpad / Brainstorming (G.01)

```text

```

---

### Question G.02: SvelteKit 5 + Tailwind CSS Visual Identity: Antislop Design Tokens, Blurple Base & Pastel Accents

**Tension Flag & Context:** Your canonical design preferences (`CONTEXT.md`, `overlays/FRONTEND.md`) dictate a vibrant, cute, anti-corporate aesthetic: dark blurple backgrounds (`#191a28`, `#3b3fa8`), accented by light pink (`#fd7da6`), lavender (`#ae89ff`), baby blue (`#75beff`), and soft yellow, adhering strictly to anti-slop UI standards (no generic purple-blue AI gradients, no glassmorphism on every surface, WCAG AA 4.5:1 text contrast, 44px touch targets). Generic AI frontend scaffolding frequently defaults to soulless minimalist SaaS templates or unreadable neon glows.

**Specific Prompt:** How are your design tokens and antislop UI rules enforced across the SvelteKit 5 + Tailwind codebase? Are tokens strictly centralized in a custom Tailwind theme configuration, and what automated component linting prevents agents from introducing corporate templates or inaccessible color combinations?

> Answer:

#### Freeform Scratchpad / Brainstorming (G.02)

```text

```

---

### Question G.03: WhiskerWork Operational Surface: Kanban Execution, Running Subagent DAG Trees & Ephemeral Chat Drawers

**Tension Flag & Context:** WhiskerWork is your mission-control dashboard. It requires visualizing active sub-agent execution Directed Acyclic Graphs (DAGs), blocked task triage queues, memory promotion proposals, and side-by-side Git sync conflict resolution cards. In `001.md` (B.04), you added that every Kanban card should support a slide-out, expandable ephemeral chat drawer where you can spar with an AI to plan and refine the task before launching execution.

**Specific Prompt:** How are live agent DAG states and streaming execution logs streamed into the SvelteKit frontend without bogging down browser performance? Does the backend push fine-grained Server-Sent Events (SSE) or WebSockets, and how does the Kanban UI manage state persistence when you reload the page?

> Answer:

#### Freeform Scratchpad / Brainstorming (G.03)

```text

```

---

### Question G.04: WhiskerDesktop Container: Embedded `openvscode-server` (`WhiskerCode`) & Local `.vsix` Extension Sideloading

**Tension Flag & Context:** In `003.md` (Q3.06) and `004.md` (Q4.11), you approved embedding `Code-OSS` (`openvscode-server`) directly inside WhiskerDesktop (`WhiskerCode`), paired with a local `.vsix` extension sideloader, allowing you to edit code directly within the unified desktop environment alongside light integration with your external Orca IDE on Workspace 3. However, running an embedded Electron container hosting both a rich SvelteKit dashboard and a full VS Code web workbench consumes substantial RAM, competing with browser tabs and local toolchains.

**Specific Prompt:** What is the process isolation model for WhiskerDesktop? How does the application manage the lifecycle of the background `openvscode-server` process, and how does it prevent memory ballooning on laptops with 16GB of shared RAM?

> Answer:

#### Freeform Scratchpad / Brainstorming (G.04)

```text

```

---

### Question G.05: Unified Comms Webview Sandboxing: Isolated Persistent Partitions for Discord, Messenger, Telegram & Mail

**Tension Flag & Context:** In `004.md` (Q4.13) and `005-complete-archive.md` (Section 3, Q5.03), you designed the communication workspace on Screen 2 / `WS 1`, integrating Discord, Facebook Messenger, Telegram, Gmail, and ProtonMail inside isolated Electron webviews using dedicated persistent session partitions (`partition="persist:whisker-<service>"`). Webviews inject custom CSS matching your blurple and pastel design tokens. If partitions are shared or sandboxing is misconfigured, cross-site tracking cookies and security tokens can leak between accounts.

**Specific Prompt:** How does WhiskerDesktop enforce strict security boundaries across communication webviews? Does the Electron shell strip unwanted permissions (such as geolocation and desktop capture), and how are custom CSS injection scripts maintained against upstream web app DOM updates?

> Answer:

#### Freeform Scratchpad / Brainstorming (G.05)

```text

```

---

### Question G.06: Audio Monitoring (`WhiskerMusic`): MPRIS2 D-Bus Hooks, `play_count >= 3` FLAC Automation & SponsorBlock

**Tension Flag & Context:** In `003.md` (Q3.23) and `004.md` (Q4.16–Q4.18), you established `WhiskerMusic`: a background daemon monitoring media players (YouTube Music, Spotify Web, Jellyfin) via Linux MPRIS2 D-Bus interfaces. When a track reaches `play_count >= 3` (played at least 50% without skipping or downvoting) OR is explicitly Liked, Whisker automatically downloads the track in lossless `FLAC` format using `yt-dlp` with SponsorBlock stripping non-music segments, saving it to your local music library and syncing it to phone `205`. Disliking a track purges local files and blacklists the ID in `whisker_music.db`.

**Specific Prompt:** How does the MPRIS2 D-Bus daemon accurately track listen percentage and distinguish intentional listens from background noise or rapid track skipping? What exact metadata tagging (MusicBrainz, album art, lyrics) is applied to downloaded FLAC files, and how does the sync routine transfer audio to `205` without duplicating existing tracks?

> Answer:

#### Freeform Scratchpad / Brainstorming (G.06)

```text

```

---

### Question G.07: EasyEffects Dynamic Audio Routing: Equalizer Presets Auto-Switching between Headphones, IEMs & Speakers

**Tension Flag & Context:** On your workstation (`204`) and laptop (`200`), audio is routed through PipeWire and calibrated via EasyEffects (`004.md`, Q4.20). You utilize distinct equalization profiles for your primary in-ear monitors (IEMs), over-ear headphones, and external speakers. In `004.md`, you approved an automated switching service (`whisker-easyeffects-switch.service`) that detects audio output hardware state transitions and applies the appropriate preset, complemented by a manual 1-click override button on `i3bar`.

**Specific Prompt:** How does the audio daemon detect hardware jack insertion and Bluetooth profile connections? How does the service communicate with EasyEffects (via D-Bus or CLI presets) to ensure transitions occur seamlessly without audio popping, distortion, or volume spikes?

> Answer:

#### Freeform Scratchpad / Brainstorming (G.07)

```text

```

---

### Question G.08: Mobile Operations (`WhiskerMobile`): Ionic Capacitor Bridge, Android File System Access & 205 Controller

**Tension Flag & Context:** In `003.md` (Q3.05) and `004.md`, you specified `WhiskerMobile` for phone `205` (`tapas-aoi-neko`), built with SvelteKit 5 and Ionic Capacitor. The mobile application requires native Android `MANAGE_EXTERNAL_STORAGE` permissions to read and cache Johnny.Decimal files located in `/storage/emulated/0/systems/` while offline, serving as a remote controller for agent runs and conversational chatbots. However, modern Android operating systems enforce strict scoped storage restrictions and aggressively throttle background tasks.

**Specific Prompt:** How does `WhiskerMobile` architect offline note caching and background synchronization within Android's storage permission framework? How does the mobile UI adapt to limited screen real estate while retaining full capability to approve agent decisions, review Kanban cards, and triage memory proposals?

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

**Tension Flag & Context:** In `001.md` (A.05) and `MASTER-SPEC.md`, you highlighted how your cognitive energy oscillates dramatically between intense hyper-focus ideation bursts ("thoughts overriding each other in quick succession") and deep mental exhaustion following long commutes or depressive phases. Neurotypical systems assume constant cognitive capacity, bombarding users with notifications, reminders, and complex choices during low-energy states, which induces paralysis and total avoidance.

**Specific Prompt:** How should Whisker detect or accept user cognitive state signals? Beyond manual mode toggles (`Mode High-Dopamine / Deep Ideation` vs `Mode Low-Energy / Grounding & Silent Execution`), how can system activity telemetry (e.g., typing cadence, idle duration, task completion velocity) passively infer cognitive fatigue and automatically reduce notification verbosity and complexity?

> Answer:

#### Freeform Scratchpad / Brainstorming (H.01)

```text

```

---

### Question H.02: Anti-Guilt UX Design Axioms: Eradicating Absence Shaming, Gamified Streaks & Executive Dysfunction Traps

**Tension Flag & Context:** A core foundational rule in `CONTEXT.md` is **Anti-guilt UX**: low friction, zero streak pressure, zero absence shaming, and zero aversive gamification. Many productivity and habit apps display broken streaks, guilt-inducing reminders ("You haven't logged in for 3 days!"), or massive backlogs of overdue tasks. For someone with ADHD and Bipolar I, guilt-inducing UX triggers acute shame spirals, causing the user to abandon the software entirely.

**Specific Prompt:** How are anti-guilt UX principles technically enforced across WhiskerWork and WhiskerTalk? How does the task scheduler handle missed deadlines or prolonged periods of inactivity without presenting overdue badges, negative warnings, or punitive task lists when you return?

> Answer:

#### Freeform Scratchpad / Brainstorming (H.02)

```text

```

---

### Question H.03: 3-Notch Desperation Dial (`75%` / `50%` / `25%`): Dynamic Throttling of Tone, Aggressiveness & Application Filters

**Tension Flag & Context:** In `003.md` (Q3.30) and `004.md` (Q4.33), you approved the "Desperation Dial" for job hunting and career workflows (LinkedIn, Indeed auto-applier with 1-click human captcha verification). The dial has three discrete settings:
- **75% (Selective / High Standards):** High salary threshold, strict remote work requirements, advocacy/impact alignment, polite conservative outreach.
- **50% (Balanced / Pragmatic):** Standard industry rates, hybrid work acceptable, broader SME applications.
- **25% (Survival Mode):** Aggressive volume applications, minimum wage floor, immediate interview availability, highly assertive outreach.
Crucially, a core principle blocklist must remain inviolable regardless of the dial setting.

**Specific Prompt:** What exact parameters and filters does the Desperation Dial adjust across job application prompts and resume templates? What non-negotiable ethical or legal boundaries are permanently hardcoded into the system that even the 25% setting cannot override?

> Answer:

#### Freeform Scratchpad / Brainstorming (H.03)

```text

```

---

### Question H.04: MariBank Financial Guardrails: Ingestion of `₱` PHP & `$` USD Email Receipts & Permanent GCash SMS Ban

**Tension Flag & Context:** In `003.md` (Q3.26) and `004.md` (Q4.26), you established your financial tracking architecture: **MariBank** is your primary tracked payment channel; **GCash is permanently SMS-blocked and banned** due to spam, phishing risks, and unreliable SMS delivery. Whisker tracks finances by running an isolated IMAP/OAuth2 receipt parser on `030` that parses incoming transaction emails (`₱` PHP default for local expenses, `$` USD for VPS/SaaS subscriptions) from MariBank, Shopee, Lazada, Steam, and cloud providers, automatically deducting expenditures from your tracked MariBank balance.

**Specific Prompt:** How is the email receipt scraping daemon securely architected? How does the parser extract transaction metadata (merchant, amount, currency, timestamp, reference number) across diverse email HTML/text formats, and how does it alert you if an email format changes or a transaction fails parsing?

> Answer:

#### Freeform Scratchpad / Brainstorming (H.04)

```text

```

---

### Question H.05: Proportional Impulse-Buy Cooling-Off Vault: `₱0` Threshold with 9-Day Impulse vs 5-Day Audited Cooldowns

**Tension Flag & Context:** To protect your financial security against impulsive spending during manic or hyper-focused states, you codified the Impulse-Buy Cooling-Off Vault (`src/finance/cooling_off.py`). You set the protection threshold at **`₱0`** (every non-essential discretionary purchase is locked). In `003.md` (Q3.28) and `004.md` (Q4.27), you established a dual-tier cooling-off duration:
- **9 Days:** For spontaneous, unresearched impulse purchases.
- **5 Days:** For purchases that have been audited, compared with alternatives, and justified against your budget.
Direct task completion without cooldown verification is rejected by automated guards.

**Specific Prompt:** How does the Cooling-Off Vault prevent bypass attempts when you are experiencing intense shopping impulses? What specific comparison criteria must be submitted to qualify a purchase for the reduced 5-day cooldown, and how does the UI render the remaining cooldown countdown without inducing obsessive checking?

> Answer:

#### Freeform Scratchpad / Brainstorming (H.05)

```text

```

---

### Question H.06: Subscription Expiration & Free-Trial Alarm Pipeline: High-Priority Tri-Stage Alerts (`T-72h`, `T-24h`, `T-2h`)

**Tension Flag & Context:** Free trials and recurring software subscriptions represent a major ADHD financial trap: signing up for a trial to complete a project, forgetting to cancel, and being billed recurring monthly charges. In `004.md` (Q4.30), you established a high-priority, tri-stage trial alarm pipeline triggering alerts and urgent WhiskerWork cards at three distinct intervals before billing: **`T-72h` (3 days before)**, **`T-24h` (1 day before)**, and **`T-2h` (final 2 hours)**.

**Specific Prompt:** What services monitor trial expiration dates, and how are multi-channel alerts dispatched across your devices? If an alert reaches `T-2h` and you are away from your desk, how does Whisker ensure a high-priority push notification reaches phone `205` with a direct 1-click cancellation link?

> Answer:

#### Freeform Scratchpad / Brainstorming (H.06)

```text

```

---

### Question H.07: Clinical State Tracking (`Pebble Recall` Port): Longitudinal Symptom Logging & 3–5 Day Pre-Visit XeLaTeX Summaries

**Tension Flag & Context:** In `003.md` (Q3.29) and `004.md` (Q4.28–Q4.29), you specified porting 100% of the features from `41.33 phasmolysis-pebble-recall` (the hackathon-winning mental health tracker) into Whisker's clinical suite (`src/clinical/`). The system provides completely anti-guilt symptom and mood logging. Crucially, **3 to 5 days before a scheduled psychiatric consultation**, Whisker automatically aggregates your longitudinal symptom logs, medication dosages, and sleep patterns into an editable, highly polished XeLaTeX clinical packet (`latexmk -xelatex`), compiling it to PDF so your psychiatrist receives structured empirical data.

**Specific Prompt:** What schema captures daily clinical observations without triggering logging fatigue? How does the XeLaTeX template structure the 30-day psychiatric summary, and how does the system provide an editable markdown/text intermediate layer allowing you to review, redact, or annotate personal observations before the final PDF is generated?

> Answer:

#### Freeform Scratchpad / Brainstorming (H.07)

```text

```

---

### Question H.08: Academic Homework Pipeline: Personal Experience Seed Pre-Prompts & Strict XeLaTeX PDF-Only Exports

**Tension Flag & Context:** As a 4th-year BSCS student at Cavite State University, you manage extensive academic coursework. In `003.md` (Q3.30) and `004.md` (Q4.31–Q4.32), you architected the Homework Assistant. You established two hard rules:
1. Every homework card includes a multi-line "Personal Experience Seed Box" where you jot raw, unfiltered bullet points and personal anecdotes, which the AI weaves into assignments to ensure authenticity and prevent generic AI tone.
2. Academic deliverables are exported strictly to **PDF compiled via `latexmk -xelatex`** (never pdfLaTeX, and zero `.docx` files).

**Specific Prompt:** What is the technical pipeline from homework task ingestion (via Google Classroom or manual entry) to final XeLaTeX compilation? How does the prompt engineering layer enforce your personal academic writing voice while strictly guaranteeing that the output passes LaTeX compilation with zero syntax errors?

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
