# Product Requirements Specification: Whisker

- **Status:** Approved / Binding
- **Author:** Antigravity (requirements-engineer / Sub-Agent 1)
- **Governing Source:** `docs/dev/ai/specification-interviews/001.md`
- **Architecture Specification:** [`architecture.md`](architecture.md)
- **Project Changelog:** [`docs/CHANGELOG.md`](../../../../../CHANGELOG.md)
- **Target Release:** Unreleased (Phase 1 Synthesis -> Phase 5 Implementation)
- **Version:** 1.0.0-unreleased

---

## 1. Executive Summary & Specification Context

This document establishes the binding product requirements for Whisker, synthesized directly from Specification Interview 001 with Lyra Phasma. Whisker is an offline-first, privacy-defensive, asynchronous life and infrastructure management system designed to minimize cognitive overhead, eliminate neurodivergent executive dysfunction traps (ADHD and Bipolar I), safely coordinate multi-tier AI agent execution, and maintain strict data privacy compliance under the Philippine Data Privacy Act of 2012 (RA 10173).

All requirements in this specification are binding contracts. Each requirement records Lyra's verbatim intent, architectural and interface specifications, verification methods, and cross-references to Specification Interview 001.

---

## 2. Domain A: Execution & Cognitive Loop Requirements (REQ-EXEC)

### REQ-EXEC-01: WhiskerTalk & WhiskerWork Dual Surface
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "Layer 1 thinks that its too unrealistic for me. But, fr, I want a unified Svelte + FastAPI web application, and maybe a desktop application for the much lighter stuff... Think of the desktop application as doing the lighter works, and the web application as being feature parity with the desktop application. but, the logic sits on the server. like, the heavy processing happens there, and the web/desktop client just sees the results and interfaces with the server's. ofc, i did say that i want shit to be generic. so, were gonna make the desktop application be able to run anything standalone. this is in consideration of people who dont have a server huhuuu... model it like omniroute: able to be ran in server and standalone :3 Of course, like OmniRoute, and everything else, it should run in P01.21.030 (for [IMPORTANT] CLARIFICATION, this is ckn-omv-main, P01.21.003's [Cezanne Kuro Neko] main VM, which runs OMV... not the cyberdeck... that one has designation of P01.21.212... huhuuu... get ur facts straight bestieee, its literally in the global personal context!!)"
- **Technical Specification:** Whisker exposes two integrated operational surfaces via a unified Svelte frontend and FastAPI backend: (1) **WhiskerTalk**, a conversational chatbot interface for real-time natural language dialogue; and (2) **WhiskerWork**, an operational dashboard visualizing agent execution Directed Acyclic Graphs (DAGs), task states, quarantined memory proposals, and middle-manager queries via an interactive Kanban board. For Lyra's personal environment, WhiskerTalk conversational chat sessions operate online-first, connecting directly to central server `P01.21.030` (`ckn-omv-main`) or external cloud frontier models (Claude Sonnet/Opus, Google Gemini) for high-cognition reasoning. All conversation history and chat session turns must persist durably in a local SQLite database (`whisker.db`) on the active workstation or server. In accordance with OmniRoute architectural parity, a standalone local processing toggle remains fully supported for single-machine users or environments with local GPU/inference hardware, enabling the entire stack to run autonomously offline without server dependencies.
- **Verification Method:** Automated API tests (`pytest tests/`) validating FastAPI endpoints for chat streaming and Kanban state, SQLite schema verification asserting durable session persistence in `whisker.db`, static frontend build verification (`npm run build` in UI package), and configuration pipeline tests (`src/config_pipeline.py`) validating both server-backed and standalone runtime profiles.
- **Source:** Interview 001 Question A.01

### REQ-EXEC-02: Multi-Tier Escalation and Question Bubbling Protocol
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "I think it should be queued in a notification try, or more like in WhiskerWork, it sits in a kanban board. The AI managers are authorized to resolve it, if, in the personal context, they saw that thats how i work, and they believe that it is in the spirit of the prompt and the personal context for them to decide as such. however, if there's even like a 25% ambiguity or doubt, it should be bubbled up to the next competent AI, without the actual problem being diluted (DO NOT REPHRASE THE EXACT PROBLEM FROM THE VERY LOWEST LEVEL but instead, append the thoughts of the 'appealing' AI when bubbling up to the next authority, until it reaches the most competent entity to answer the thing)"
- **Technical Specification:** System coordinates a 5-layer escalation hierarchy: Layer 0 (Lyra) -> Layer 1 (AI Chatbots) -> Layer 2 (AI Managers: legal, dev, infra, bookkeeping) -> Layer 3 (AI Orchestrators) -> Layer 4 (AI Sub-agents). Layer 2 Managers are authorized to resolve operational ambiguities autonomously by matching task context against canonical personal context (`~/.config/lyra/`). If an ambiguity or decision uncertainty exceeds 25%, the issue must bubble up to the next competent tier. The bubbling payload must preserve the original raw problem statement verbatim from the lowest reporting level without semantic rephrasing or lossy summarization; each escalating entity appends its analytical thoughts, reasoning, and trade-offs as an immutable cumulative appeal chain. Blockers reaching Layer 0 are queued as triage cards on the WhiskerWork Kanban board and surfaced in the desktop notification tray.
- **Verification Method:** Unit tests for escalation data models verifying verbatim preservation of the root prompt and append-only accumulation of intermediate layer appeal thoughts across simulated 4-tier escalation traces.
- **Source:** Interview 001 Question A.02

### REQ-EXEC-03: Autonomous Execution Threshold and Mutual Agent Auditing
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "Ideally, almost everything that cant be interpreted with more than 25% ambiguity or doubt can be executed outright... honestly, i would like to need more details, but small details need not be worried about, but should be flagged in a seperate file, to be reviewed by the higher competent entity up the chain... Confirmation bias should be REMOVED from the chain by having everyone double check everyone's work... idk how this should work... like, i dont want the agents to TRUST each other. all transactions should be met with ABSOLUTE doubt, unless met with verifiable truth that isnt just the abstract output of a test the agent doesnt even know the contents of..."
- **Technical Specification:** Operational tasks with ambiguity or doubt <= 25% proceed with autonomous execution without human gatekeeper prompts. Minor ambiguities, non-blocking assumptions, or cosmetic anomalies are logged to a dedicated anomaly review log (`docs/dev/ai/anomalies.md`) for asynchronous middle-manager review. To eliminate agent confirmation bias and sycophancy, agents are forbidden from accepting self-reported completion claims from peer agents. Multi-agent tasks require independent verification by an isolated auditor sub-agent evaluating deterministic proofs: non-interactive automated test suites exiting with code 0 (`exit code 0`), strict AST/linter checks, and explicit file diff inspections.
- **Verification Method:** Integration test simulating an agent outputting self-reported `PASS` with failing underlying assertions, verifying that the orchestrator rejects the claim and halts execution via the circuit breaker.
- **Source:** Interview 001 Question A.04

### REQ-EXEC-04: Sub-Agent Concurrency and Tiered Model Allocation
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "Honestly, I haven't tried the limits... But I have tried... 10 subagents!! seems okay!! maybe we can stretch it to 20 sub-agents if we have different models for the lower cognition AIs for checking stuff, like mechanical/routine tasks, indeed... i use `lyra` for agents. `lyra-claude-premium` and when that runs out, `lyra-gemini-premium` for layer 1. i can make you use `lyra-low` for mechanical/routine checks, and yes, we reserving frontier commercial APIs strictly for high-cognition architectural synthesis :3 :3 :3"
- **Technical Specification:** Sub-agent execution runtime supports up to 10 concurrent sub-agents by default, with dynamic scaling up to 20 concurrent workers when utilizing tiered model allocation. The model dispatch router assigns workloads across four distinct capability tiers: (1) `lyra-low` (local small quantized models or fast low-cost endpoints) for mechanical formatting, linter checks, and routine file audits; (2) `lyra` (default balanced model) for general sub-agent implementation tasks; (3) `lyra-claude-premium` (Claude Sonnet/Opus tier) for Layer 1 conversational chat and high-cognition architectural synthesis, with automatic fallback to `lyra-gemini-premium` upon provider rate limits or credit exhaustion; and (4) strict reservation of external commercial frontier APIs exclusively for top-tier reasoning and architecture.
- **Verification Method:** Model routing unit tests verifying that tasks tagged with routine/mechanical categories dispatch to `lyra-low` and fail if directed to frontier models, with verified fallback from `lyra-claude-premium` to `lyra-gemini-premium`.
- **Source:** Interview 001 Question A.06

---

## 3. Domain B: Memory & Knowledge Management Requirements (REQ-MEM)

### REQ-MEM-01: WhDaml Johnny.Decimal CLI Interface
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "i think AST cache, or whatever is best for the agent... its just that it should be always up to date with the file, no matter what... ngl, i would love for the agent to instead just interface with WhDaml via skills, using CLI... cuz i think thats cleaner, instead of the AI doing guesswork... so scrap the AST cache, and no, not lightweight WhDaml parser, we make the WHOLE thing fast, but packed with features still :3"
- **Technical Specification:** WhDaml (Whisker Data Architecture & Metadata Language) provides a standalone, high-performance CLI utility (`whdaml`) integrated with agent environments via sanctioned Agent Skills. Agents query, validate, and manipulate Johnny.Decimal structures, device roots, and system metadata exclusively through `whdaml` CLI commands (`whdaml validate`, `whdaml query`, `whdaml lint`) rather than writing ad-hoc regex/YAML parsers or maintaining fragile in-memory AST cache state. The CLI operates natively against the seven modular YAML files in `systems/P01/` (`system.yaml`, `schema.yaml`, `device_roots.yaml`, `backup_tiers.yaml`, `data_buckets.yaml`, `config.yaml`, `linting.yaml`).
- **Verification Method:** Test suite (`tests/test_whdaml_cli.py`) testing CLI subcommands against `systems/P01/` YAML schemas, asserting valid JSON outputs, error exit codes on schema violations, and sub-second execution benchmarks.
- **Source:** Interview 001 Question B.01

### REQ-MEM-02: Ephemeral Copy Vector Re-Indexing Pipeline and Zero-Debounce Host Sync
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "okay, so, heres the thing... part of the plan for ALL of this... i havent mentioned... SO BUBBLE THIS UP TO LAYER 1 [IMPORTANT] the ultimate goal for Whisker is to manage my life. and yes, that includes managing ALL of my infrastracture. the thing is, for now, P01d (P01 index) is only in P01.21.204. but, i want it to be able to be synced to P01.21.030 ALL OF THE TIME... in any case, locally, i should have copies on my devices. it then syncs it to P01.21.030. and then, in an ephemeral directory, it copies it, and then, it does the vector re/indexing for old and new files. It just auto detects which ones are new and which ones isnt... the syncing to detecting which files has changed, to copying to ephemeral directory... all of those things costs SOOOO much time, that realistically, in my setup, i need no debounce time... but for systems that are lightweight, theyll need debounce, so set a sane default, but set it none for me :3 :3 :3"
- **Technical Specification:** Primary knowledge base Markdown notes reside on local client devices (`P01.21.204` desktop and `P01.21.200` laptop) and are continuously synchronized to central server `P01.21.030` (`ckn-omv-main`). To guarantee that vector embedding computations never lock files or block active Obsidian editing sessions, the indexing engine mirrors changed files to an isolated ephemeral staging directory (`/tmp/whisker-staging/` or `data/staging/`). The vector pipeline computes embeddings and updates Qdrant collections exclusively from this ephemeral copy. Synchronization latency between hosts and copy stages provides natural buffering: debounce time is configurable via `config.yaml`, configured with a default of 0 seconds (`debounce_seconds: 0`) for Lyra's environment, while maintaining a sensible non-zero default (5 seconds) for standalone/lightweight deployments.
- **Verification Method:** Integration test validating that file changes on the client replicate to the server staging directory, trigger incremental diff detection, generate embeddings from the staging copy without acquiring file locks on the primary vault, and execute with zero debounce delay.
- **Source:** Interview 001 Question B.02

### REQ-MEM-03: Kanban Memory Proposal Review with Expandable Conversational Planning
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "I like the UI way of doing that, so kanban it is then :3 :3 :3 of course, i believe that every kanban items should have a short chat, and an expandable chat, where i could plan with an AI and then, after planning and endless grilling, execute the kanban board according to what i want..."
- **Technical Specification:** Memory proposals, observations, and inferred knowledge generated by agents are quarantined in `00-09 System/00 Management/05 AI/memory/proposals/` with status `proposal` and excluded from vector search until approved. The human review workflow is hosted inside WhiskerWork via an interactive Kanban board. Each Kanban card represents a proposed memory or project plan, featuring: (1) a compact inline summary chat thread for quick reviews; and (2) an expandable deep-planning chat modal where Lyra can converse, critique, iterate, and refine the proposal with an AI sparring partner. Promotion to active memory (`status: active`) and execution of planned tasks occur strictly upon human confirmation from the Kanban card interface.
- **Verification Method:** Frontend component tests and backend API test suite verifying that memory proposals load into Kanban columns, support bidirectional chat threads per card, and transition to `active` memory only upon authorized user execution.
- **Source:** Interview 001 Question B.04

### REQ-MEM-04: Unclassified Ingestion Quarantine (`P01.01 Inbox`) and Sensitive Downloads Warning
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "ideally, yes, everything that doesnt have an ID belong to P01.01 Inbox... and ofc, one of the 5 minute high energy low reward tasks should be fixing the inbox, especially the downloads! the thing though is that... it should warn the user, especially in the downloads folder, to not get horny, since i download lots of porn in there LMFAOOOO :C really sad life im living, isnt it :C"
- **Technical Specification:** Files, fleeting thoughts, attachments, and scratch notes lacking a valid Johnny.Decimal identifier are quarantined into `P01.01 Inbox` by default. Organizing and triaging items from `P01.01 Inbox` are structured as high-energy/low-friction 5-minute micro-tasks surfaced during suitable cognitive windows. Ingestion workers, file monitors, and UI views scanning or triaging the local `Downloads/` directory must render an explicit, prominent privacy and adult-content sensitivity warning banner prior to displaying directory listings, previewing thumbnails, or indexing file contents.
- **Verification Method:** Automated test verifying that files missing Johnny.Decimal identifiers are moved to `P01.01 Inbox`, and UI component test asserting that the downloads triage interface renders the mandatory sensitivity warning before displaying folder contents.
- **Source:** Interview 001 Question B.05

### REQ-MEM-05: Append-Only Sidecar Memory Mutation and "File of Shame" Audit Trail
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "It should be append only, unless the earlier records is found erroneous, in which case, its binned to another file, where its put in a 'file of shame' where the AI says 'here's the original erroneous record filed @ [date]. here's the evidence that its erroneous.' or some shit, frfr"
- **Technical Specification:** Agents are strictly prohibited from editing human-authored Markdown notes in-place. All agent-generated knowledge, state tracking, and memory mutations must be written exclusively as append-only records within dedicated AI sidecar files in `00-09 System/00 Management/05 AI/memory/logs/`. When an earlier memory record or agent-derived fact is discovered to be inaccurate or superseded, the system must not silently mutate or overwrite the historical entry. Instead, the invalid entry is marked superseded and archived into a dedicated, immutable "file of shame" errata log (`memory/errata/file-of-shame.md`), recording: the original record content, original timestamp, date of invalidation, and explicit factual evidence/proof establishing why the record was erroneous. **Vector Exclusion Invariant:** All errata records, specifically files matching `memory/errata/**` and `file-of-shame.md`, must be strictly excluded from Qdrant dense vector indexing and SQLite FTS5 full-text lexical search. This structural exclusion guarantees that invalidated or erroneous historical facts cannot be retrieved into agent context windows during similarity or keyword search.
- **Verification Method:** Memory mutation test asserting that in-place modification of existing human notes raises a permission error, while updates append new sidecar records and write invalidated entries with factual rationale into the errata log. Vector and lexical indexing tests asserting that files under `memory/errata/**` and `file-of-shame.md` are completely omitted from Qdrant point upserts and SQLite FTS5 index tables.
- **Source:** Interview 001 Question B.06

---

## 4. Domain C: Personal Privacy & DPO Compliance Requirements (REQ-PRIV)

### REQ-PRIV-01: Multi-Entity Boundary Warning and Session-Scoped Override
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "`CLIENT-A` is a seperate system, bestieee... the clients i come across in personal capacity stays in `P01`. i promise!! `CLIENT-B` is also seperate from the two... i dont think complete denial is the true thingy... but i think that an annoying warning always should work, and overriding that warning is also allowable... only for within session..."
- **Technical Specification:** Multi-entity boundaries between personal life management (`P01`), client business data (`CLIENT-A Klik-A-Snap` / `SnapID`), and corporate venture entities (`CLIENT-B Raizen Systems`) are strictly isolated. Whisker enforces runtime boundary detection: any agent attempting to access paths, read memory, or cross-reference data across disparate entity boundaries is intercepted. Rather than an outright system crash, Whisker displays an insistent, explicit multi-entity privacy boundary warning. Lyra is permitted to grant a temporary override, which is strictly scoped to the active interactive session (`override_until_session_close`). Session overrides expire automatically upon terminal close, agent restart, or session timeout, and all cross-entity operations are logged in the security audit journal.
- **Verification Method:** Test case attempting to access `systems/CLIENT-A/` from a `P01` agent context, verifying interception, boundary warning emission, requirement of explicit session override token, and automatic expiration of override upon session teardown.
- **Source:** Interview 001 Question C.02

### REQ-PRIV-02: Bidirectional Token Dictionary Pre-Flight PII Redaction Pipeline
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "that sounds really good! yep, on board with that!!!"
- **Technical Specification:** All outbound prompts and payloads destined for third-party commercial LLM APIs (Anthropic, OpenRouter, Groq, Google AI Studio) must pass through a local, deterministic pre-flight PII redaction pipeline running on local workstation hardware. The redaction middleware employs a bidirectional substitution dictionary replacing real identities and sensitive identifiers with opaque surrogate tokens. **Surrogate Token Syntax Mandate:** Bracketed markdown surrogate tokens (e.g., `[REDACTED_...]`) are strictly disallowed because unescaped brackets and underscores cause fatal syntax parsing failures in LaTeX compilers (`XeLaTeX via latexmk`), markdown AST parsers, and strict JSON schema validators. Surrogate tokens must be formatted strictly as alphanumeric programming identifiers (e.g. `Jeremy Vien G. Arriola` -> `VAR_USER_GOV_NAME_001`, `whinyaan@gmail.com` -> `VAR_USER_EMAIL_001`, `10.0.0.204` -> `VAR_LAN_IP_001`, telephone numbers -> `VAR_PHONE_NUM_001`). Responses received from external APIs pass through the reverse dictionary pass, restoring original tokens transparently before displaying to Lyra or writing to local storage.
- **Verification Method:** Automated unit tests (`tests/test_pii_redaction.py`) processing sample texts containing government name, home IP addresses, email, and phone numbers, asserting 100% surrogate token replacement outbound using strict `VAR_*_001` identifier syntax, zero occurrences of bracketed tokens, successful compilation through XeLaTeX mock pipelines, and exact lossless token recovery on simulated inbound API payloads.
- **Source:** Interview 001 Question C.03

### REQ-PRIV-03: Atomic Memory Erasure, Vector Purge, and Research Anonymization Lifecycle
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "sounds good! but also, its acceptable to anonymize these files first for extended research, as also signed in our agreements, right???"
- **Technical Specification:** Implements data subject rights under RA 10173 Section 16 (Right to Erasure and Blocking). When a note, memory node, or entity is tagged with `status: tombstone` or marked for deletion, WhiskerLedger executes an atomic purge across all storage layers: (1) permanently deletes corresponding vector points and payload metadata from Qdrant collections; (2) removes all entries from SQLite FTS5 lexical search indexes; and (3) logs the erasure event in an append-only cryptographic audit journal. If the data subject has consented to research data retention under signed study agreements, the note payload passes through an anonymization transform that permanently strips all direct personal identifiers, retaining only de-identified interaction metrics and behavioral data before purging the underlying raw source records.
- **Verification Method:** Integration test verifying that marking a note with `status: tombstone` triggers atomic deletion across Qdrant and SQLite, logs the deletion event in the audit trail, and generates an anonymized research derivative if flagged.
- **Source:** Interview 001 Question C.06

### REQ-PRIV-04: Pragmatic Frontier API Utilization with Mandatory Local Pre-Flight Sanitization
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "i dont mind anymore... they provide good service, and the only way to survive in this world is to be preyed on... i submit... but we fight back where we can!!!"
- **Technical Specification:** Whisker permits the pragmatic utilization of commercial frontier APIs (Claude Sonnet/Opus, Google Gemini, Groq) for high-cognition architectural reasoning despite commercial vendor logging and retention policies. Permission is conditioned upon strict enforcement of local defensive measures: zero raw unredacted personal data or client SPI may ever leave the local network boundary. All outbound calls must be sanitized via REQ-PRIV-02 (Bidirectional PII Redaction) and vetted against REQ-PRIV-01 (Multi-Entity Isolation) prior to external transmission.
- **Verification Method:** Outbound HTTP transport mock test intercepting outbound requests, verifying that 100% of payloads have undergone local pre-flight tokenization and that unredacted identifiers fail with immediate request cancellation.
- **Source:** Interview 001 Question C.07

---

## 5. Domain D: Hardware & Multi-Host Topology Requirements (REQ-HW)

### REQ-HW-01: Asymmetric Compute Split: Central Server Processing (`P01.21.030`) and Local Workstation File Operations (`P01.21.204` / `P01.21.200`)
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "for [IMPORTANT] CLARIFICATION, P01.21.030 is ckn-omv-main, P01.21.003's [Cezanne Kuro Neko] main VM, which runs OMV... not the cyberdeck... that one has designation of P01.21.212... huhuuu... get ur facts straight bestieee, its literally in the global personal context!! after you get ur facts straight, we can talk about this again... but yeah... i think P01.21.030 handles the heavy processing, other devices, especially P01.21.204, and sometimes, P01.21.200 and P01.21.205 will be clients. P01.21.204 is where i sit most often, so, when im there, i want the AI agents to fiddle the files there. when im outside, especially when i have a hackathon, i want AI agents to do stuff to P01.21.200. P01.21.205 is literally a phone, so it just controls the AI agents in P01.21.200/204, so talks with the chatbot in P01.21.030... hmmm... sounds good??"
- **Technical Specification:** Compute topology operates an asymmetric split across homelab server and client workstations:
  - **Central Processing Host (`P01.21.030`):** `ckn-omv-main`, OpenMediaVault VM 300 on Cezanne Kuro Neko (`P01.21.003`). Executes heavy computational workloads: Docker containers (WhiskerLedger, Qdrant vector database, TEI embeddings, centralized SQLite indexes), asynchronous background orchestration, and primary WhiskerTalk/WhiskerWork server instances.
  - **Primary Desktop Workstation (`P01.21.204`):** `cezanne-shiroi-neko` (AMD Ryzen 5 5600G, Fedora + i3wm). Primary daily workspace where AI developer agents operate directly on local files, git repositories, and developer toolchains.
  - **Mobile Laptop Workstation (`P01.21.200`):** `yoga-akai-neko` (Lenovo Yoga Slim 7, Fedora + i3wm). Secondary mobile workspace used during travel and hackathons; agents execute file and tool operations directly on laptop storage.
  - **Mobile Controller Node (`P01.21.205`):** `tapas-aoi-neko` (Android phone). Acts as a lightweight mobile client controller, interacting with the central chatbot on `P01.21.030` and dispatching remote tasks to the active workstation (`P01.21.204` or `P01.21.200`).
  - **Cyberdeck Edge Node (`P01.21.212`):** `whiskerframe` (Raspberry Pi Zero 2W + 250GB SATA SSD). Dedicated hardware cyberdeck node distinct from server `P01.21.030`.
- **Verification Method:** Configuration schema validation in `src/config_pipeline.py` verifying device roles, IP mappings, and workload allocations against canonical host inventory.
- **Source:** Interview 001 Question D.01

### REQ-HW-02: Offline-First Transactional Queue and Automatic Reconnection Sync for Portable Nodes
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "I don't have 5G connection, only 4G huhuuuu... anw, yes, all of my portable devices: P01.21.200, P01.21.205, and P01.21.212 should be able to handle offline transactions as best as it can before failing gracefully, and retrying once internet is back, sending back the work and phoning home :3"
- **Technical Specification:** Portable nodes (`P01.21.200` laptop, `P01.21.205` phone, `P01.21.212` cyberdeck) operate under an offline-first transactional model. When roaming over intermittent 4G cellular connections or experiencing NetBird mesh network (`100.86.0.0/16`) partitions, transactions (note edits, task dispatches, voice recordings, triage actions) are committed locally to an append-only SQLite Write-Ahead Log (WAL) queue. Portable nodes must fail gracefully without hanging processes or dropping data. Once network connectivity to `P01.21.030` is restored, an automated reconciliation worker drains the local queue, pushes pending transactions to the central server, and updates local state.
- **Verification Method:** Offline resilience test simulating network loss during transactional dispatches on a portable node, verifying clean local buffering without hangs, and automated replay/drain upon simulated network restoration.
- **Source:** Interview 001 Question D.02

### REQ-HW-03: PipeWire-scrcpy Mobile Audio Intake Bridge
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "former... im doing it via the following: bash -c 'pkill -x pw-loopback; sleep 1; pw-loopback -n phone_mic_loop --capture-props=\"media.class=Audio/Sink node.name=phone_mic node.description=PhoneMic\" --playback-props=\"media.class=Audio/Source node.name=phone_mic_src node.description=PhoneMicSource\" & LOOP=$!; trap \"kill $LOOP\" EXIT; adb -d tcpip 5555; sleep 2; until adb connect 10.0.0.206:5555 | grep -q connected; do sleep 1; done; PULSE_SINK=phone_mic PIPEWIRE_NODE=phone_mic scrcpy -s 10.0.0.206:5555 --no-video --no-window --audio-source=mic'"
- **Technical Specification:** Voice memo and mobile audio intake pipeline integrates phone microphone routing from mobile node `tapas-aoi-neko` (`P01.21.205`, fallback IP `10.0.0.206`) via Linux PipeWire virtual loopback nodes paired with `scrcpy` over ADB TCP/IP. On primary workstation `P01.21.204` (`cezanne-shiroi-neko`), the intake bridge is managed as a production `systemd` user service unit (`whisker-phone-mic.service`): (1) It creates and maintains a permanent, persistent PipeWire loopback sink (`phone_mic`) and playback source (`phone_mic_src`) so downstream consumer applications, audio daemons, and speech-to-text pipelines never crash or lose audio input streams when `scrcpy` disconnects or reconnects; and (2) It dynamically resolves the phone IP address via mDNS (`tapas-aoi-neko.local`) with automatic fallback to static IP (`10.0.0.206`), establishes ADB over TCP/IP (`adb connect <resolved-ip>:5555`), and captures microphone audio via `PULSE_SINK=phone_mic scrcpy -s <resolved-ip>:5555 --no-video --no-window --audio-source=mic`. Captured audio is processed by a local speech-to-text pipeline (faster-whisper) on `P01.21.204` or `P01.21.030` to generate Markdown notes without sending raw voice data to external cloud providers.
- **Verification Method:** Script linting, systemd unit validation (`systemd-analyze verify ~/.config/systemd/user/whisker-phone-mic.service`), mDNS resolution unit tests verifying fallback from `tapas-aoi-neko.local` to static IP `10.0.0.206`, and simulated reconnection tests confirming persistent existence of PipeWire sink `phone_mic` across `scrcpy` disconnections.
- **Source:** Interview 001 Question D.04

### REQ-HW-04: Ansible Laptop Parity Management with Automated Pre-Execution Backups
- **Status:** Approved / Binding
- **Priority:** MUST
- **Rationale (Lyra's Words):** "it can... fiddle with my laptop, ig... i dont mind... as long as it goddamn knows how to do shit, and has backup of my shit... huhuuuuu :C"
- **Technical Specification:** Configuration parity between desktop workstation (`P01.21.204`) and laptop workstation (`P01.21.200`) is maintained via version-controlled Ansible playbooks. To prevent workstation breakage or configuration corruption, automated execution of mutating Ansible plays is strictly conditioned on creating an automated pre-execution backup (Btrfs subvolume snapshot or Borg backup archive of target dotfiles and system configurations) immediately prior to applying state changes. In the event of playbook failure, the snapshot is preserved with a clear rollback command.
- **Verification Method:** Ansible wrapper test verifying that mutating playbook execution is blocked if the pre-execution backup step fails, and asserting that snapshot timestamps and paths are logged before task execution.
- **Source:** Interview 001 Question D.05

---

## 6. Out of Scope & Closed Specifications

The following items from Specification Interview 001 are explicitly marked out of scope for the Whisker software core and are permanently closed:

- **Question D.03: Cyberdeck Thermal Budgets, Power Profiles & Btrfs Wear Management.** Marked `n/a` by Lyra ("this is the scope of P01.9008. dont mind the cyberdeck shenanigans... n/a"). Hardware thermal throttling, battery PMIC monitoring, and Btrfs wear optimization are delegated entirely to hardware firmware project `P01.9008` (Cyberdeck Hardware/Firmware).
- **Question D.06: Hardware Telemetry Streaming & Peripheral Display Interfaces (ESP32 CYD, OLED, i3bar).** Marked `n/a` by Lyra ("this is the scope of P01.9008. dont mind the cyberdeck shenanigans... n/a"). Serial telemetry, OLED status rendering, and ESP32 Cheap Yellow Display (CYD) firmware are delegated to `P01.9008`.
- **Question D.07: Systemd Service Architecture, Watchdogs & Out-Of-Memory (OOM) Protection on Low-RAM Host.** Marked `n/a` by Lyra ("this is the scope of P01.9008. dont mind the cyberdeck shenanigans... n/a"). Low-level cgroup memory capping and hardware watchdog integration for 512MB RAM edge nodes are delegated to `P01.9008`.
