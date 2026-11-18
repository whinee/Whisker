# Foundation Decisions: Architectural Foundations and Invariants

**Status:** Approved / Active  
**Version:** 1.0.0  
**Authority:** Synthesized from Layer 0 Prompts (`docs/dev/ai/condom/layer-0/001*.md`) by Lyra Phasma  
**Scope:** Whisker Monorepo and Physical Cyberdeck Architecture

---

## 1. Context and Foundational Philosophy

Whisker exists to make personal life easier to live, not infrastructure easier to expand. Its core objective is to restore digital life management into a newly organized, sustainable state that did not previously exist. Rather than accumulating unbounded, unreviewed automation, Whisker establishes deterministic boundaries between human cognition, conversational interfaces, and autonomous agent execution.

This document records the foundational architectural decisions synthesized from Layer 0 specifications. These decisions represent durable structural constraints across all phases of Whisker implementation.

---

## 2. Decision 1: Local-First Physical Cyberdeck Architecture (Raspberry Pi Zero 2W + SSD)

### Context

Cloud-dependent personal assistants introduce continuous operational costs, network latency, data privacy vulnerabilities, and vendor lock-in. Furthermore, running local language model inference directly on low-power battery devices is physically constrained by compute and thermal limits.

### Decision

Deploy Whisker's physical edge host on a dedicated cyberdeck unit (`WhiskerFrame`, host designation `Midori Neko` / `P01.21.200`) powered by a Raspberry Pi Zero 2W coupled with an internal 250GB SATA SSD formatted with btrfs:

1. **Storage Topology and Integrity:** The root and data volumes reside on the internal SSD with btrfs filesystem guarantees, mitigating SD card wear and filesystem corruption during unexpected power loss.
2. **Headless Execution Priority:** All core orchestration operations run headlessly or via RPC. Graphical interfaces are strictly decoupled from system supervision loops.
3. **Hardware Watchdogs and Telemetry:** Physical hardware telemetry (battery level, thermals, I2C bus state, and serial interfaces) is supervised by dedicated microcontrollers (such as ESP32 CYD) and monitored via systemd services with watchdog auto-recovery.
4. **Compute Decoupling:** Heavy inference and indexing workloads are offloaded across the private local network (`10.0.0.0/24`) or encrypted NetBird mesh (`100.86.0.0/16`) to dedicated homelab hypervisors (such as Cezanne Kuro Neko `10.0.0.30`), keeping the cyberdeck responsive, thermally stable, and battery-efficient.

---

## 3. Decision 2: Johnny Decimal (JDex) as Canonical Knowledge Store

### Context

Personal knowledge bases frequently degrade into fragmented, unstructured folders across disparate cloud services and local disks. Configuration drifts when multiple systems attempt to act as simultaneous sources of truth.

### Decision

Establish the Johnny Decimal (JDex) filesystem as the sole canonical source of truth for personal knowledge, documents, and system configuration:

1. **Filesystem Primacy:** The hierarchical structure documented in `16.81 File Naming Conventions.md` represents the canonical authority. Machine encodings (such as unified `P01.yaml` or per-system configuration models) are derived formalizations and must conform to the convention document.
2. **Read-Only Knowledge Ingestion:** AI agents access the canonical JDex filesystem exclusively in a read-only capacity. No autonomous agent is granted arbitrary write access to the knowledge store without explicit operator review.
3. **Derived Metadata and Device-Keyed Frontmatter:** File metadata, device root mappings, and storage tags are parsed via deterministic tools (such as WhiskerDex / WhDaml) using device-keyed YAML frontmatter, ensuring lossless round-trip validation and strict schema conformance.

---

## 4. Decision 3: Decoupled Microservices Split (WhiskerChat and WhiskerLedger)

### Context

Coupling conversational chat interfaces directly to agent execution loops and memory storage creates fragile architectures where a frontend upgrade can corrupt long-term memory or hang background workflows.

### Decision

Split personal AI interaction into two isolated microservices with distinct boundaries:

### 4.1. WhiskerChat (Conversational Interface Tier)

- **Components:** Open-WebUI instance deployed at `chat.lyra-on.top`, integrated with SearxNG for privacy-preserving web search and Apache Tika for document content extraction.
- **Integration Boundary:** Open-WebUI operates as a pure client interface. Integration with Whisker subsystems occurs strictly through standard Open-WebUI Pipelines and Filter Functions (`src/whiskerledger/open-webui/whiskerledger_filter.py`).
- **Upstream Invariant:** Core Open-WebUI code is never hard-forked or modified, preserving continuous zero-friction upstream updates.

### 4.2. WhiskerLedger (Personal AI Memory Service Tier)

- **Components:** Standalone AGPL-3.0 microservice (`src/whiskerledger/`) built with FastAPI, Qdrant vector database for semantic retrieval, and Text Embeddings Inference (TEI) for local embedding generation.
- **Proposal-Based Memory Inbox:** Long-term memory is never modified silently or directly during chat turns. Candidate memories, facts, and profile updates are stored in a staging inbox as structured proposals.
- **Audit and Verification Gate:** Proposals require deterministic validation or explicit human operator sign-off before being committed to active memory indexes.

---

## 5. Decision 4: Privacy-First Data Isolation and Governance (RA 10173)

### Context

AI agents ingesting uncurated personal files or communications risk exposing private communications, student records, family correspondence, and sensitive business data to external model APIs.

### Decision

Enforce strict privacy safeguards under the principles of the Philippine Data Privacy Act of 2012 (Republic Act No. 10173):

1. **Data Minimization and Scoped Access:** Agents receive only the minimal necessary context excerpts required for their specific bounded tasks. Full personal archives, credentials, and private directories are never fed into broad LLM contexts.
2. **Strict Redaction Tiers for Context Export:**
   - **Tier 1 (Public):** Sanitized project structures, public schemas, and generic documentation with zero personal identifiers.
   - **Tier 2 (Personal / Internal):** Device hostnames, internal IPs, and workflow templates, restricted to encrypted local nodes.
   - **Tier 3 (Never-Export):** Passwords, API tokens, cryptographic keys, student IDs, medical records, client NDAs, and third-party communications (Messenger, personal email).
3. **Prohibition of Third-Party Data Ingestion:** Autonomous scrapers or agents must never ingest third-party messaging feeds or student submission platforms containing other individuals' personal data without explicit multi-party consent.

---

## 6. Decision 5: Operational and Repository Invariants

### Context

Uncontrolled agent execution can result in hanging terminals, corrupted git histories, unreadable line reflows, and silent loss of human intent.

### Decision

Enforce non-negotiable operational invariants across all tooling, human developers, and autonomous agents:

0. **Cartesian Zero-Trust Invariant ("Unless You See It, Don't Believe It"):** Every agent, orchestrator, and collaborator must treat all prior completion claims, handoff tables, commit messages, test counts, and specification checkboxes as **UNVERIFIED / FALSE** until empirically reproduced and observed firsthand via live commands, file reads, AST/test execution (`exit code 0`), or runtime probes. Never parrot a prior agent's summary without re-verifying the underlying artifact on disk.
1. **Absolute No-Word-Wrapping Policy:** Text, Markdown, docstrings, code, configuration files (YAML/TOML/JSON), changelogs, and shell scripts must never be hard-wrapped or reflowed solely to fit an arbitrary terminal width. Soft wrapping by editors and terminals is standard. Markdownlint rule MD013 is permanently disabled.
2. **Explicit Git Staging:** Blanket staging commands (`git add .`, `git add -A`, `git commit -a`) are strictly prohibited. Every staged change must specify its exact file path to prevent accidental leakage of secrets, transient files, or unreviewed changes.
3. **Sanctioned Push Cadence:** Raw `git push` commands are forbidden. Pushes are executed exclusively via sanctioned policy wrappers (`~/.config/agent-policy/bin/agent-push`) following human operator authorization.
4. **Non-Interactive Shell Execution:** All terminal and build commands must run non-interactively without interactive pagers (`GIT_PAGER=cat`, `git --no-pager`), prompts, or terminal color interference. Commands must fail fast with deterministic zero or non-zero exit codes.
5. **Workspace Hygiene:** Helper scripts reside strictly in `scripts/ai/` and temporary probe artifacts in Git-ignored `scripts/ai/tmp/`. The repository root remains reserved for canonical project manifests and top-level configurations.
