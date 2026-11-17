# Architecture Specification: Whisker

- **Status:** Approved / Binding
- **Author:** Antigravity (requirements-engineer / Sub-Agent 1)
- **Governing Sources:** Specification Interview 001 (`docs/dev/ai/specification-interviews/001.md`), Product Requirements ([`docs/version/unreleased/dev/specifications/product-requirements.md`](product-requirements.md)), and Ratified Follow-ups ([`docs/dev/ai/specification-interviews/001/followups/001.md`](../../../../../dev/ai/specification-interviews/001/followups/001.md))
- **Project Changelog:** [`docs/CHANGELOG.md`](../../../../../CHANGELOG.md)
- **Target Release:** Unreleased (Phase 1 Synthesis -> Phase 5 Implementation)
- **Version:** 1.0.0-unreleased

---

## 1. System Overview & Foundational Philosophy

Whisker is a personal life and automation management system engineered for Lyra Phasma. Its governing objective is grounded in a singular axiom: **Whisker exists to make life easier to live, not infrastructure easier to expand.**

The system provides autonomous and semi-autonomous AI agent orchestration, unified conversational interaction, continuous personal knowledge indexing, and homelab/workstation infrastructure management. The architecture is engineered around the realities of neurodivergent executive function (ADHD and Bipolar I), long student commutes, and strict professional data protection obligations as a certified Data Protection Officer under the Philippine Data Privacy Act of 2012 (RA 10173).

### Architectural Core Invariants:
1. **Local-First Markdown Source of Truth:** Markdown files in the Obsidian vault and Johnny.Decimal filesystem represent the immutable source of truth; all vector embeddings, relational projections, and lexical indices are strictly ephemeral, rebuildable caches.
2. **Asymmetric Compute Split:** Heavy centralized processing (embeddings, vector store, orchestration coordination) runs on homelab server `P01.21.030` (`ckn-omv-main`), while agent file manipulations run directly on local client workstations (`P01.21.204` desktop or `P01.21.200` laptop).
3. **Blackbox Factory with Deterministic Proofs:** Agents execute with high autonomy (<= 25% ambiguity threshold), but peer agents are never trusted on self-reported claims. Verification requires non-interactive automated test runners returning `exit code 0`, deterministic AST/linter passes, and independent auditor validation.
4. **Anti-Guilt Human-in-the-Loop Interaction:** Conversational planning, proposal reviews, and task triages are decoupled from real-time attention. Micro-decisions are presented in 2-to-5 minute bounded increments, with zero streak tracking, zero absence guilt, and explicit cognitive energy adaptation.
5. **Rigorous Data Protection & Entity Boundaries:** Strict logical and physical partitioning between personal life (`P01`), client business systems (`K11 Klik-A-Snap` / `SnapID`), and corporate ventures (`R41 Raizen Systems`), reinforced by local pre-flight PII redaction prior to external API dispatch.

---

## 2. Interface Architecture: WhiskerTalk & WhiskerWork

Whisker presents two distinct, unified operational surfaces authored in Svelte and backed by FastAPI (REQ-EXEC-01):

### WhiskerTalk (Conversational Interaction Surface)
- **Purpose:** Natural language interaction with Layer 1 AI Chatbots (`chat.lyra-on.top` or local web surface).
- **Capabilities:** Fast multi-turn dialogue, real-time response streaming, voice-intake transcription review, brainstorming, and deep conversational planning.
- **Model Routing:** Dispatches primarily to `lyra-claude-premium` (Claude Sonnet/Opus tier) with automated transparent failover to `lyra-gemini-premium` (Google AI Studio) upon rate-limit triggers or quota depletion (REQ-EXEC-04).

### WhiskerWork (Operational Supervision & Kanban Surface)
- **Purpose:** Asynchronous agent fleet monitoring, task Directed Acyclic Graph (DAG) inspection, blocked decision triage, and quarantined memory review.
- **Kanban Memory Proposal Engine:** Surfaces agent-proposed memories quarantined in `00-09 System/00 Management/05 AI/memory/proposals/`. Each card features a compact inline summary thread and an expandable deep-planning chat modal where Lyra can converse, critique, iterate, and refine the proposal with an AI agent prior to manual promotion to active status (`status: active`) (REQ-MEM-03).
- **5-Minute Triage Bulletin:** Aggregates quick wins, unclassified file sorting for `P01.01 Inbox`, and non-blocking middle-manager queries into 120-second actionable cards (REQ-MEM-04).
- **Notification Tray:** Queues escalated questions from Layer 2 Middle Managers when decision ambiguity exceeds 25% (REQ-EXEC-02).

### Deployment Topologies: Server-Backed vs. Standalone (OmniRoute Pattern)
Whisker follows the OmniRoute deployment model:
- **Server-Backed Mode (Default):** The Svelte frontend and client daemons connect over the local network or NetBird mesh VPN (`100.86.0.0/16`) to the central FastAPI service running on `P01.21.030`. All heavy processing, vector re-indexing, and container management are handled centrally.
- **Standalone Mode (Generic Distribution):** For single-machine users or fully offline environments without dedicated homelab servers, the entire application stack (FastAPI backend, local SQLite indexes, and Svelte UI) can compile and execute locally on a single workstation without server dependencies.

---

## 3. Compute Architecture & Multi-Host Hardware Topology

Whisker coordinates compute and storage across a distributed multi-node topology connected via NetBird Mesh VPN (`100.86.0.0/16`) and local LAN (`10.0.0.0/24`) (REQ-HW-01):

```text
                           +-------------------------------------------------------+
                           |  Central Server: P01.21.030 (ckn-omv-main)            |
                           |  - Docker: WhiskerLedger, Qdrant, TEI Embeddings      |
                           |  - Central SQLite Indexes & Task Orchestration Engine |
                           |  - Ephemeral Staging Copy & Vector Re-Indexing        |
                           +-------------------------------------------------------+
                                        ^                         ^
                 NetBird 100.86.0.0/16  |                         |  Syncthing Mesh
                 Encrypted WireGuard    |                         |  Continuous Sync
                                        v                         v
       +---------------------------------------------+   +---------------------------------------------+
       | Desktop Workstation: P01.21.204             |   | Laptop Workstation: P01.21.200              |
       | Hostname: cezanne-shiroi-neko               |   | Hostname: yoga-akai-neko                    |
       | Hardware: AMD Ryzen 5 5600G, Fedora + i3wm  |   | Hardware: Lenovo Yoga Slim 7, Fedora + i3wm |
       | Role: Primary Daily Development Workspace   |   | Role: Mobile & Hackathon Workspace          |
       | - Local NVMe Markdown Vault Storage         |   | - Local NVMe Markdown Vault Storage         |
       | - Local Agent File Operations & Git Repos   |   | - Local Agent File Operations & Git Repos   |
       | - Pre-Flight PII Redaction Pipeline         |   | - Pre-Flight PII Redaction Pipeline         |
       | - PipeWire Mobile Audio Intake Bridge       |   | - Btrfs Snapshot Ansible Parity Target      |
       +---------------------------------------------+   +---------------------------------------------+
                                        ^                         ^
                                        |                         |
                                        +------------+------------+
                                                     |
                                                     v
       +---------------------------------------------+   +---------------------------------------------+
       | Mobile Controller: P01.21.205               |   | Cyberdeck Node: P01.21.212                  |
       | Hostname: tapas-aoi-neko (Android Phone)    |   | Hostname: whiskerframe                      |
       | Role: Remote Controller & Mobile Audio      |   | Hardware: Raspberry Pi Zero 2W + 250GB SSD  |
       | - WhiskerTalk Mobile UI & Remote Triage     |   | Role: Edge Companion Node (Scope: P01.9008) |
       | - PipeWire-scrcpy Mic Stream (10.0.0.206)   |   | - Standalone Offline Task WAL Queue         |
       +---------------------------------------------+   +---------------------------------------------+
```

### Node Roles and Responsibilities:
- **Central Server `P01.21.030` (`ckn-omv-main`):** Hypervisor VM 300 hosted on Cezanne Kuro Neko (`P01.21.003`). Executes all heavy Docker services: WhiskerLedger, Qdrant vector database, text-embeddings-inference (TEI with `Qwen/Qwen3-Embedding-0.6B`), and centralized task management. It never serves as an interactive desktop environment.
- **Primary Desktop Workstation `P01.21.204` (`cezanne-shiroi-neko`):** AMD Ryzen 5 5600G running Fedora with i3wm. Primary sitting workspace where Lyra spends most daily computing time. Autonomous developer agents execute file modifications, git staging, and code builds directly against local workstation storage.
- **Mobile Laptop Workstation `P01.21.200` (`yoga-akai-neko`):** Lenovo Yoga Slim 7 running Fedora with i3wm. Active during campus travel, university lectures, and hackathons. Agents operate directly on local laptop storage.
- **Mobile Controller Node `P01.21.205` (`tapas-aoi-neko`):** Android mobile smartphone. Acts as a lightweight client interface communicating with the central chatbot on `P01.21.030` and dispatching tasks to active workstations.
- **Cyberdeck Edge Node `P01.21.212` (`whiskerframe`):** Raspberry Pi Zero 2W with 512MB RAM and an internal 250GB SATA SSD. Functions as a dedicated edge hardware companion node (distinct from server `P01.21.030`). Hardware firmware, battery PMIC, and thermal management belong to project `P01.9008`.

### Offline-First Resilient Transaction Queue
All portable devices (`P01.21.200`, `P01.21.205`, `P01.21.212`) implement an offline-first transactional queue backed by a local SQLite Write-Ahead Log (WAL) (REQ-HW-02). During commutes over intermittent 4G cellular networks, note updates, voice recordings, and agent instructions commit locally without hanging. Once NetBird connectivity (`100.86.0.0/16`) to `P01.21.030` is restored, the queue automatically reconciles transactions with the central server.

### Mobile Audio Intake Bridge
The system ingests mobile voice memos through an automated PipeWire loopback bridge paired with `scrcpy` over wireless ADB (REQ-HW-03). The bridge creates virtual PipeWire sink `phone_mic` and source `phone_mic_src`, establishes an ADB TCP/IP connection to the mobile device (`10.0.0.206:5555`), and routes raw microphone audio into local speech-to-text models (e.g. faster-whisper) on the workstation or central server without routing unencrypted voice audio to external cloud providers.

### Workstation Parity & Safe Ansible Automation
System configuration parity between desktop (`P01.21.204`) and laptop (`P01.21.200`) is managed via Ansible playbooks (REQ-HW-04). Automated execution of state-mutating plays is strictly gated by an automated pre-execution hook that creates a Btrfs subvolume snapshot or Borg backup archive of target user dotfiles and configurations immediately prior to applying changes, enabling one-click rollback upon playbook error.

---

## 4. Memory Architecture & Vector Synchronization Topology

Whisker maintains a strict separation between immutable human-authored notes and derived search indexes (REQ-MEM-02):

```text
[ Obsidian Vault on Workstation (P01.21.204 / P01.21.200) ]
        |
        | Continuous Syncthing Mesh (Over NetBird 100.86.0.0/16)
        v
[ Local Mirror on Central Server (P01.21.030) ]
        |
        | Local Filesystem Copy (Zero Debounce for Lyra)
        v
[ Ephemeral Staging Directory: /tmp/whisker-staging/ ]
        |
        +---> [ Incremental Diff Detector ] (Detects added/modified/deleted notes)
                    |
                    +---> [ AST Markdown Chunking Engine ] (Header-aware H2/H3 splitting)
                    |           |
                    |           +---> [ TEI Embedding Engine: Qwen3-0.6B ] ---> [ Qdrant Vector DB ]
                    |
                    +---> [ Lexical Tokenizer ] -------------------------------> [ SQLite FTS5 Index ]
```

### Memory Pipeline Specification:
1. **Primary Vault Editing:** Lyra edits notes exclusively on local NVMe/SATA storage using Obsidian on `P01.21.204` or `P01.21.200`. No CIFS or NFS network mounts are used, guaranteeing zero editor lockups during network partitions.
2. **Mesh Vault Replication:** Changes replicate continuously to server `P01.21.030` via Syncthing over encrypted NetBird VPN.
3. **Ephemeral Staging Copy:** Server `P01.21.030` copies modified files into an ephemeral staging directory (`/tmp/whisker-staging/` or `data/staging/`). Embedding generation and vector upserts run exclusively against this ephemeral directory, ensuring that vector indexing never blocks active Obsidian writes or causes file-locking collisions.
4. **Zero-Debounce Delay:** The sync-to-staging copy architecture introduces natural buffering. Debounce delay is configurable in `config.yaml`, configured with `debounce_seconds: 0` for Lyra's environment while supporting a standard 5-second default for lightweight single-host deployments.
5. **WhDaml CLI Tooling:** Agents interface with Johnny.Decimal structures, path schemas, and directory linting exclusively through the `whdaml` CLI (`whdaml validate`, `whdaml query`) via Agent Skills, operating on the seven modular YAMLs in `systems/P01/` (REQ-MEM-01).
6. **Unclassified Ingestion & Downloads Quarantine:** Notes or files lacking Johnny.Decimal identifiers route to `P01.01 Inbox` by default. Workstation file monitors scanning the `Downloads/` directory display a prominent adult-content and sensitivity warning banner prior to displaying directory listings or file previews (REQ-MEM-04).
7. **Append-Only Sidecars & "File of Shame" Errata:** Agents are forbidden from in-place edits on human-authored notes. Agent observations write append-only records to `00-09 System/00 Management/05 AI/memory/logs/`. When an earlier record is proven inaccurate, it is marked superseded and archived into `memory/errata/file-of-shame.md` documenting the original entry, invalidation timestamp, and verifiable evidence proving error (REQ-MEM-05). **Vector Exclusion Invariant:** All errata logs (`memory/errata/**` and `file-of-shame.md`) are strictly excluded from Qdrant dense vector indexing and SQLite FTS5 lexical search to prevent invalidated facts from contaminating agent retrieval contexts.

---

## 5. Privacy Architecture & RA 10173 DPO Compliance

As a certified Data Protection Officer, Lyra embeds formal data protection controls directly into the agent runtime:

```text
[ Outbound Prompt / File Payload ]
        |
        v
[ Multi-Entity Isolation Check (REQ-PRIV-01) ]
        |---> Violation: Crosses P01 / K11 / R41 boundary?
        |        |-- YES --> Halt & display persistent boundary warning (Session Override required)
        |        |-- NO  --> Proceed
        v
[ Local Bidirectional PII Redactor (REQ-PRIV-02) ]
        |---> Injects Alphanumeric Surrogate Tokens:
        |        Jeremy Vien G. Arriola  --> VAR_USER_GOV_NAME_001
        |        10.0.0.204              --> VAR_LAN_IP_001
        |        whinyaan@gmail.com      --> VAR_USER_EMAIL_001
        v
[ Egress-Filtering Gateway (REQ-PRIV-04) ]
        |---> Outbound HTTPS to Commercial APIs (Claude / Gemini / Groq)
        |
[ Inbound API Response Payload ]
        |
        v
[ Reverse Token Restitution Engine (REQ-PRIV-02) ]
        |---> Restores VAR_*_001 surrogate identifiers back to original values
        v
[ WhiskerTalk UI / Local Working Directory ]
```

### Privacy Specification Details:
- **Multi-Entity Sandboxing (REQ-PRIV-01):** Personal context (`P01`), client photography and student ID systems (`K11 Klik-A-Snap` / `SnapID`), and business venture infrastructure (`R41 Raizen Systems`) are strictly partitioned. Whisker intercepts any cross-entity file read or context retrieval. The system displays an explicit warning and requires a temporary, session-scoped override (`override_until_session_close`) to proceed, automatically expiring upon session close and logging the access in an audit trail.
- **Bidirectional Token Dictionary (REQ-PRIV-02):** Local pre-flight redaction middleware running on workstation hardware intercepts outbound prompts. A bidirectional substitution dictionary replaces real names, student numbers, home LAN IPs (`10.0.0.0/24`), VPN IPs (`100.86.0.0/16`), email addresses, and phone numbers with surrogate tokens. **Alphanumeric Token Mandate:** To ensure strict compatibility with LaTeX compilers (`XeLaTeX via latexmk`), markdown AST parsers, and strict JSON schemas, bracketed surrogate tokens (`[REDACTED_...]`) are prohibited. Surrogate tokens must be formatted strictly as alphanumeric programming identifiers (e.g., `VAR_USER_GOV_NAME_001`, `VAR_USER_EMAIL_001`, `VAR_LAN_IP_001`, `VAR_PHONE_NUM_001`). Inbound responses undergo inverse token restitution before rendering to Lyra or writing to disk.
- **Pragmatic Frontier API Utilization (REQ-PRIV-04):** Commercial frontier APIs (Claude Sonnet/Opus, Google Gemini) are approved for high-cognition architectural reasoning despite vendor retention policies, provided that all outbound requests strictly pass through local PII tokenization and entity boundary validation. Raw unredacted personal identifiers or client SPI never cross the local network boundary.
- **Atomic Erasure & Research Anonymization (REQ-PRIV-03):** Under RA 10173 Section 16, tagging a memory node or note with `status: tombstone` triggers an atomic purge across WhiskerLedger: (1) deletes embeddings from Qdrant; (2) drops entries from SQLite FTS5 lexical indexes; and (3) records the deletion event in an append-only audit trail. If the note is marked for research data collection under signed consent agreements, an anonymization filter strips all direct identifiers and retains only de-identified behavioral/interaction metrics for research before storage purge.

---

## 6. Multi-Tier Agent Execution Hierarchy & Safety

Whisker structures human-agent collaboration into five explicit operational layers (REQ-EXEC-02, REQ-EXEC-03, REQ-EXEC-04):

```text
Layer 0: Lyra Phasma (Human Operator & DPO)
   |  ^
   |  | Escalation: High ambiguity (>25%), major direction changes, or irreversible operations
   v  |
Layer 1: AI Chatbots (WhiskerTalk, lyra-claude-premium / lyra-gemini-premium)
   |  ^
   |  | Escalation: Cross-domain coordination blockers and high-level architectural doubts
   v  |
Layer 2: AI Middle Managers (Legal/DPO, Software Dev, Infrastructure, Bookkeeping)
   |  ^  - Authorized to resolve ambiguities matching canonical personal context
   |  |  - Bubbles queries exceeding 25% doubt, preserving verbatim root problem statement
   v  |
Layer 3: AI Orchestrators (Master Task Fan-out, Worktree Supervision, DAG Execution)
   |  ^
   |  | Escalation: Sub-agent blockers, command hang circuit breakers (2 consecutive failures)
   v  |
Layer 4: AI Sub-agents (Isolated workers: requirements-engineer, docs-verifier, whdaml-linter)
      - Model Tiering: Routine/mechanical tasks run on lyra-low; general tasks on lyra
      - Mutual Auditing: Zero self-reported completions; all work verified by independent test gates
```

### Agent Coordination Invariants:
1. **Verbatim Question Bubbling:** When an ambiguity exceeds 25%, the appealing agent bubbles the question to the next higher layer. The original question text must be preserved verbatim from the lowest reporting level without lossy paraphrasing; each intermediate entity appends its analytical thoughts and trade-offs to the cumulative appeal thread (REQ-EXEC-02).
2. **Mutual Agent Auditing:** Confirmation bias is eradicated by prohibiting agents from trusting peer self-certifications. A completed task requires deterministic automated test exit codes (`exit code 0`), AST validation, and verification by an isolated auditor sub-agent (REQ-EXEC-03).
3. **Terminal Circuit Breaking:** If any shell command hangs, times out, or fails twice consecutively, the sub-agent halts execution immediately and surfaces the failure trace to the orchestrator rather than repeating retries.
4. **Tiered Model Routing:** Up to 10 concurrent sub-agents by default (scalable to 20). Routine file checking and linting execute on `lyra-low`, general sub-agent tasks on `lyra`, and high-cognition architectural synthesis on `lyra-claude-premium` / `lyra-gemini-premium` (REQ-EXEC-04).

---

## 7. Specifications Index & Traceability

### Active Specifications & Contracts
- **Product Requirements Specification:** [`docs/version/unreleased/dev/specifications/product-requirements.md`](product-requirements.md)
  - Formal definitions for `REQ-EXEC-01` through `REQ-EXEC-04`, `REQ-MEM-01` through `REQ-MEM-05`, `REQ-PRIV-01` through `REQ-PRIV-04`, and `REQ-HW-01` through `REQ-HW-04`.
- **Project Changelog:** [`docs/CHANGELOG.md`](../../../../../CHANGELOG.md)
  - Comprehensive chronological record of all changes, releases, and architectural ratifications following Keep a Changelog v1.1.0.
- **Follow-ups & Open Decisions (Ratified / Approved):** [`docs/dev/ai/specification-interviews/001/followups/001.md`](../../../../../dev/ai/specification-interviews/001/followups/001.md)
  - Formally ratified architectural decisions approved by Lyra across all 8 interview open items (A.03, A.05, A.07, B.03, B.07, C.01, C.04, C.05), establishing binding technical contracts for verification, cognitive modes, emergency recovery, mesh storage, hybrid RRF retrieval, DPO purpose ACLs, zero-egress networks, and canary-verified clean-room packaging.
- **WhiskerDex P01 Frontmatter Contract v1:** [`contracts/whiskerdex-p01-frontmatter-v1.md`](../contracts/whiskerdex-p01-frontmatter-v1.md)
  - Device-keyed frontmatter metadata, schema enforcement, and Johnny.Decimal filesystem consistency rules.

### Deferred & Out-of-Scope Specifications
- **Architecture and Tools Backlog:** [`deferred/architecture-and-tools-backlog.md`](../deferred/architecture-and-tools-backlog.md)
  - Evaluations of third-party tooling (`nizos/probity`, `spec-kitty/spec-kitty`, `borghei/Claude-Skills`, `OrchestratorInc/agent-orchestrator`).
- **Closed Hardware Specifications (Project `P01.9008`):**
  - Cyberdeck thermal budgets, power profiles, and Btrfs wear management (Question D.03).
  - ESP32 CYD, OLED, and i3bar hardware telemetry displays (Question D.06).
  - Low-RAM host systemd daemons and hardware watchdogs (Question D.07).
