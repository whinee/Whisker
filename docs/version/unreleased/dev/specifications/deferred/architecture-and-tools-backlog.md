# Architecture and Tools Backlog (Deferred Specifications)

## Status and Rationale

- **Status:** Deferred (Phase 2+ Backlog)
- **Authority:** Lyra Phasma (Direct architectural instruction, November 2026; Layer 1 Orchestrator Brief `docs/dev/ai/condom/layer-1/009/002.md`; Layer 0 Prompt `docs/dev/ai/condom/layer-0/009.md`)
- **Purpose:** Document deferred architectural concepts, multi-tier agent execution models, and third-party tooling evaluations. Preserves intellectual property, technical insights, and architectural decisions without committing to premature implementation during Phase 1 skeleton stabilization.

---

## 1. Dual-Interface Interaction Model: WhiskerTalk vs. WhiskerWork

The Whisker operational architecture separates conversational interaction from execution observability and status tracking to avoid polluting conversational contexts with high-frequency agent telemetry.

### WhiskerTalk (Conversational Interface)

- **Role:** Primary conversational interface for human interaction, intent elicitation, task submission, and conversational triage.
- **Underlying Technology:** OpenWebUI instance deployed at `chat.lyra-on.top`.
- **Integration Boundary:** OpenWebUI acts as the frontend client interfacing with Whisker backends via OpenWebUI Pipelines and Filter Functions (such as `src/whiskerledger/open-webui/whiskerledger_filter.py`).
- **Upstream Compatibility Invariant:** Avoid hard forks or modifications to the OpenWebUI core frontend to maintain continuous compatibility with upstream releases. Use official plugin, tool, pipeline, and filter extension points.
- **Future Direction:** Evaluation of a custom minimal chat interface is deferred until backend interfaces, memory schemas, and execution pipelines reach specification freeze.

### WhiskerWork (Execution and Observability Interface)

- **Role:** Real-time visibility and supervision over autonomous and semi-autonomous agent execution fleets.
- **Core Views:**
  - **Agent Status Board:** Real-time process monitoring tracking agent session states, tool invocations, CPU/memory usage, and heartbeats.
  - **Kanban Execution Board:** Work-item lifecycle tracking partitioned into lanes (`Planned`, `In Progress`, `Needs Approval / Escalation`, `Review`, `Done`).
  - **Blocker Resolution View:** Dedicated triage inbox showing agents paused on ambiguous inputs, permission requests, or bubbling queries awaiting human decision.
- **Architectural Approach:** A lightweight web dashboard built with FastAPI, SQLite, and server-sent events (SSE) or WebSockets, consuming execution events emitted by Layer 3 orchestrators. Eliminates the overhead of bloated third-party orchestration suites while providing focused operational oversight.

---

## 2. 5-Layer Agent Hierarchy

The agent hierarchy establishes clear separation of concern across authority, triage, domain management, execution orchestration, and leaf task execution.

### Layer Definitions

| Layer | Designation | Primary Role | Operational Scope and Boundary |
| :--- | :--- | :--- | :--- |
| **Layer 0** | Human Operator (Lyra Phasma) | Ultimate Authority and Governance | Retains sole authorization for destructive actions, external repository pushes, database schema drops, financial decisions, and architectural baseline changes. Enforces Safe Autocommit and Push policies. |
| **Layer 1** | Chatbots / User Interface | Conversational Entrypoint and Triage | Interfaces directly with Layer 0 via WhiskerTalk (OpenWebUI). Interprets natural language requests, clarifies ambiguity, decomposes open-ended goals into structured requests, and routes intent to appropriate domain managers. |
| **Layer 2** | Managers | Context Management and Lane Coordination | Domain-specialized supervisory agents (for example: Development, Infrastructure, Database, Bookkeeping, Legal / DPA Compliance, Systems Engineering). Maintains domain context, selects relevant skills and tooling, batches requirements, and formulates execution specifications for orchestrators. |
| **Layer 3** | Orchestrators | Execution Loop and DAG Management | Receives execution specifications from Layer 2. Generates task Directed Acyclic Graphs (DAGs), enforces barrier synchronization gates, manages concurrent worker pools, monitors sub-agent execution limits, and verifies test exit codes prior to reporting completion. |
| **Layer 4** | Sub-Agents | Specialized Leaf Workers | Ephemeral, hermetic execution workers assigned strictly disjoint file ownership or isolated git worktrees. Operates with bounded tool sets (e.g., single-file edits, compiler/test runs) to complete concrete leaf tasks without cross-branch interference. |

### Escalation Protocols

#### Bubbling Query Escalation (Bottom-Up)

To prevent terminal lockups and minimize human intervention interruptions (governed by the Babysitting Frequency evaluation metric):

1. **Layer 4 Blocker:** When a leaf sub-agent encounters missing documentation, an unexpected file conflict, or ambiguity, it does not immediately halt or interrupt Layer 0.
2. **Escalation to Layer 3 (Orchestrator):** The sub-agent pauses and passes a structured query to its supervising Orchestrator. The Orchestrator inspects the overall execution DAG, adjacent task outputs, and cached project invariants. If resolvable from context, the Orchestrator responds and resumes the sub-agent.
3. **Escalation to Layer 2 (Manager):** If the Orchestrator cannot resolve the query, it bubbles the request to the relevant domain Manager. The Manager checks domain-specific context (e.g., specifications, architectural standards, legal requirements) or coordinates with peer managers.
4. **Escalation to Layer 1 / Layer 0:** If the query represents an unresolvable contradiction, missing business logic, or a trade-off requiring human preference, the Manager forwards the query through Layer 1 to Layer 0 (Lyra Phasma). The query is presented with concise context and a recommended default.

#### Approval Escalation (Top-Down Security Gates)

Actions classified as hazardous or policy-constrained bypass intermediate caching and trigger immediate top-down approval gates:

- **Destructive File Operations:** Mass deletion, git resets discarding unstaged changes, or overwriting unversioned user assets.
- **External Network Actions:** Git pushes to remote origins (strictly governed by `agent-push`), external API calls sending local data, or container deployments to live hypervisors.
- **Secret Access:** Decryption of credential stores, access to production tokens, or modification of security boundary configurations.

---

## 3. Tool Evaluations and Future Integration Targets

### 3.1 `nizos/probity`

- **Repository:** `https://github.com/nizos/probity`
- **Category:** Verification, Guardrails, and Test-Driven Development (TDD) Enforcement.
- **Core Functionality:**
  - Hooks directly into AI coding agent runtimes (Claude Code, Codex, Copilot CLI) to intercept file writes and shell execution commands before they occur.
  - Implements deterministic pattern matching and AST-level inspections alongside agent transcript validation.
  - Enforces strict TDD lifecycles: blocks production code writes unless preceded by an observed failing unit test, requiring red-green-refactor discipline.
  - Built-in rules include `enforceTdd()`, `forbidCommandPattern()`, `requireCommand()`, `forbidContentPattern()`, and `enforceFilenameCasing()`.
- **Whisker Assessment and Applicability:**
  - **Pros:** Directly prevents the common failure mode where coding agents write speculative production code without verification, or write tests that pass trivially. Enforces filename casing (`kebab-case` documentation, `snake_case` Python) programmatically at write time.
  - **Cons:** Introduces a TypeScript/Node.js runtime dependency into a repository primarily standardized on Python (`uv`) and shell automation. May add turn latency when using AI-validated rules.
  - **Verdict:** Deferred for Phase 1. Highly attractive as a Layer 3 pre-execution gate in Phase 2 once multi-agent execution loops are formalized. Alternatively, implement lightweight Python-native equivalents using `pytest` hooks and pre-commit checks.

### 3.2 `spec-kitty/spec-kitty`

- **Repository:** `https://github.com/spec-kitty/spec-kitty`
- **Category:** Spec-Driven Development (SDD) and Governed Software Factory CLI.
- **Core Functionality:**
  - Establishes a repository-native workflow: `spec -> plan -> tasks -> next -> review -> accept -> merge`.
  - Maintains mission artifacts, specifications, and lifecycle lanes (`planned`, `in_progress`, `for_review`, `approved`, `done`) directly inside git under `kitty-specs/`.
  - Spawns isolated git worktrees (`.worktrees/`) for parallel agent execution to prevent git branch collisions and index corruption.
  - Provides runtime governance commands (`spec-kitty dispatch`, `spec-kitty next`) and integration with multiple agent CLIs (Claude Code, Codex, Cursor).
- **Whisker Assessment and Applicability:**
  - **Pros:** Directly mirrors Lyra's architectural philosophy of git-native source-of-truth and disciplined phase transitions. The isolated git worktree model solves multi-agent workspace collision issues.
  - **Cons:** Adds operational weight and requires adherence to Spec Kitty's specific CLI conventions and directory naming layouts, which may conflict with Whisker's custom Johnny Decimal filesystem indexing.
  - **Verdict:** Deferred. Whisker Phase 1 utilizes native Claude Code subagent orchestration (`Agent` tool) with explicit disjoint directory ownership. Re-evaluate in Phase 2 for cross-repository worktree orchestration across `41.42 Whisker` and `41.29 JDexer`.

### 3.3 `borghei/Claude-Skills`

- **Repository:** `https://github.com/borghei/Claude-Skills`
- **Category:** Reusable Agent Skills, Domain Personas, and Standard Library Tools.
- **Core Functionality:**
  - Packaging of 385+ modular agent skills, 76 specialized domain personas (e.g., `startup-cto`, `product-manager`, `cs-security-auditor`), and 906 stdlib Python tools.
  - Covers engineering, project management, legal analysis, GDPR/compliance frameworks, finance, and system operations.
  - Tools are implemented in pure Python using only standard library modules, making them zero-dependency and executable across constrained environments.
- **Whisker Assessment and Applicability:**
  - **Pros:** The stdlib Python tool design aligns with Whisker's philosophy of zero bloat and reproducible environments. Skills in compliance (GDPR, RA 10173 data privacy) and security audits directly serve Layer 2 Manager roles.
  - **Cons:** Massive surface area; importing the entire catalog wholesale would introduce noise and dilute project-specific invariants.
  - **Verdict:** Deferred wholesale adoption. Cherry-pick specific relevant domain skills (such as compliance checklists, code security auditing, and metric calculators) into `~/.config/lyra/skills/` or `.agents/rules/` on an as-needed basis.

### 3.4 `OrchestratorInc/agent-orchestrator`

- **Repository:** `https://github.com/OrchestratorInc/agent-orchestrator`
- **Category:** Fleet Supervision, Multi-Agent Desktop/Mobile Orchestration, and Kanban Lifecycle Management.
- **Core Functionality:**
  - Local desktop application (macOS, Windows, Linux) and paired mobile application (iOS, Android) for planning, running, and supervising fleets of coding agents.
  - Provides a live Kanban session board categorizing agent sessions into `Working`, `Needs you`, `In review`, and `Ready to merge`.
  - Manages git worktrees per task and automatically routes CI failures, pull request review comments, and merge conflicts back to the responsible agent session.
  - Sends push notifications to mobile devices when an agent is blocked, allowing the operator to reply, approve, or inspect the terminal remotely.
- **Whisker Assessment and Applicability:**
  - **Pros:** Validates the WhiskerWork concept and provides a ready-made mobile approval loop matching Lyra's requirement for untethered monitoring during commutes.
  - **Cons:** Heavy electron/desktop footprint; includes telemetry that must be disabled; potential licensing and platform divergence from Whisker's headless homelab host (`ckn-omv-main`) and cyberdeck target (`Midori Neko` Pi Zero 2W).
  - **Verdict:** Deferred. Useful as an architectural reference for WhiskerWork's event schema, state derivation model, and mobile notification patterns. Long-term preference remains a headless, self-hosted daemon running on `ckn-omv-main` exposed via NetBird mesh VPN.

---

## 4. Integration Roadmap and Promotion Criteria

A backlog item or tool evaluated in this document may be promoted to active implementation when the following criteria are met:

1. **Phase 1 Stability:** Whisker monorepo core contracts, configuration pipelines, and JDexer synchronization pass all verification suites without manual intervention.
2. **Explicit Operator Approval:** Layer 0 (Lyra Phasma) issues a formal promotion directive designating the target component and scope.
3. **Hermetic Packaging:** Any third-party tool must operate in a headless, reproducible manner under `uv` or containerized under Komodo without compromising repository hygiene or hard-wrapping policies.

---

## 5. Svelte Mobile Execution Assessment: Expo Go Incompatibility vs. SvelteKit + Capacitor

### 5.1 Context and Upstream References

- **Reference Implementations:** Phasmadrosophila Verma (`https://github.com/Phasmadrosophila/Verma`) and Expo Application Framework (`https://expo.dev/`).
- **Context:** Whisker requires an eventual mobile companion interface for Layer 0 supervision, triage, and task tracking (WhiskerWork mobile client). The chosen frontend stack across Lyra's personal ecosystem is standardized on Svelte (SvelteKit + Tailwind CSS + Vite). Evaluation assesses whether Expo / React Native tooling can host Svelte components directly versus deploying a hybrid native container.

### 5.2 Technical Incompatibility: Svelte in Expo Go and React Native

Executing Svelte natively inside the Expo Go runtime is architecturally impossible without an intermediate DOM emulation layer that compromises performance and stability. The incompatibility stems from fundamentally divergent compilation and rendering paradigms:

```
React Native / Expo Architecture:
[React JSX Component] -> [React Reconciler (Fiber)] -> [Virtual DOM Diffing] -> [React Native Bridge / JSI] -> [Native OS Widgets: UIView / android.view.View]

Svelte Native Web Architecture:
[Svelte Template] -> [Svelte Compiler (Svelte 5 Runes)] -> [Imperative JavaScript DOM Mutations] -> [Browser DOM APIs: createElement, appendChild, textContent]
```

1. **Virtual DOM Bridge vs. Imperative DOM Mutation:**
   - **React Native / Expo:** React does not target the browser DOM. JSX expressions compile into `React.createElement` invocations that construct an in-memory virtual DOM tree. The React reconciler calculates tree mutations and communicates layout/widget descriptions across the JavaScript Interface (JSI) or legacy asynchronous bridge to native UI engines. In iOS, this instantiates `UIView` / `UIStackView`; in Android, `android.view.View` / `android.widget.ViewGroup`.
   - **Svelte:** Svelte eliminates the virtual DOM entirely. At build time, the Svelte compiler compiles `.svelte` source files into surgical, imperative JavaScript code that directly drives the browser's Document Object Model (e.g., `document.createElement('div')`, `node.appendChild(child)`, `node.textContent = value`). Svelte components assume a native W3C DOM runtime is present in global execution scope (`window`, `document`, `Element`, `Node`, `MutationObserver`).

2. **JavaScript Engine Limitations in Expo Go:**
   - Expo Go executes application code using the Hermes engine (or JavaScriptCore on legacy configurations). Hermes is a lightweight, headless ECMAScript engine optimized for fast React Native startup times, ahead-of-time bytecode compilation, and low memory footprints.
   - Hermes strictly provides JavaScript standard library primitives (`Object`, `Array`, `Promise`, `Math`, `JSON`). It contains zero browser DOM implementations, no layout calculation engine (which React Native delegates to Yoga), and no HTML rendering tree.
   - When compiled Svelte code executes in an unshimmed Hermes environment, execution halts immediately with terminal runtime exceptions:
     ```text
     ReferenceError: Property 'document' doesn't exist
         at create_fragment (Component.svelte:12:8)
         at init (svelte/internal/client:45:12)
     ```

3. **Deficiencies of DOM Polyfills and Abandoned Bridges:**
   - Polyfilling the DOM inside React Native (e.g., via `react-native-dom` or headless DOM shims) introduces heavy runtime overhead, layout synchronization stutter, high garbage-collection latency, and incomplete CSS standard coverage.
   - Projects attempting native Svelte bindings (such as Svelte Native built on NativeScript) remain unmaintained, unsupported in Expo Go, incompatible with modern Svelte 5 runes, and prone to breaking changes across major mobile operating system updates.
   - Verma (`Phasmadrosophila/Verma`) demonstrates this structural boundary: its desktop core utilizes Vite + browser DOM, while its experimental mobile prototype (`apps/mobile`) uses React 19, React Native 0.86, and Expo 57, maintaining an isolated client path rather than attempting to render desktop web components directly in native mobile shells.

### 5.3 Recommended Architecture: SvelteKit + Capacitor

The verified, high-performance architecture for deploying Svelte to mobile clients is **SvelteKit coupled with Ionic Capacitor**.

```
+---------------------------------------------------------------------------------------+
| SvelteKit Mobile Client Application (Capacitor Container)                             |
|                                                                                       |
|  +---------------------------------------------------------------------------------+  |
|  | Web Application Layer (Svelte 5 Runes, Tailwind CSS, Vite)                      |  |
|  | - Single Page Application (SPA) compiled via @sveltejs/adapter-static           |  |
|  | - Direct W3C DOM mutation via system WebEngine (WKWebView / Android System WebView) |
|  | - Local state management, offline UI routing, optimistic UI updates            |  |
|  +---------------------------------------------------------------------------------+  |
|                                          |                                            |
|                                [Capacitor Plugin Bridge]                              |
|                                          |                                            |
|  +---------------------------------------------------------------------------------+  |
|  | Native Device Integration Plugins (@capacitor/*)                                |  |
|  | - Local Storage / Preferences (@capacitor/preferences)                          |  |
|  | - Network Status Supervision (@capacitor/network)                               |  |
|  | - Push Notifications & Local Alerts (@capacitor/push-notifications)              |  |
|  | - Secure Keystore Access (@capacitor-community/secure-storage)                     |  |
|  | - Biometrics & Haptic Feedback (@capacitor/haptics)                              |  |
|  +---------------------------------------------------------------------------------+  |
+---------------------------------------------------------------------------------------+
                                           |
                                [Encrypted VPN Transport]
                                (NetBird Mesh: 100.86.0.0/16)
                                           |
+---------------------------------------------------------------------------------------+
| Whisker Homelab & Cyberdeck Infrastructure                                            |
|  - Cezanne Kuro Neko (100.86.0.2 / ckn-omv-main): FastAPI Backends, WhiskerLedger     |
|  - WhiskerFrame Cyberdeck (100.86.0.200 / Midori Neko): Supervision Daemon, CYD Bridge|
|  - OpenWebUI (chat.lyra-on.top): Conversational Layer 1 Triage Gateway                |
+---------------------------------------------------------------------------------------+
```

### 5.4 Architectural Mechanics and Operational Benefits

1. **Native WebEngine Execution Without Emulation:**
   - SvelteKit generates a static SPA via `@sveltejs/adapter-static` (`fallback: 'index.html'`, `prerender: false`).
   - Capacitor packages the static output directly inside a native platform wrapper: `WKWebView` on iOS and Android System WebView (Chromium) on Android.
   - Svelte's compiled DOM mutations execute directly against the platform's hardware-accelerated browser engine, achieving native 60fps/120fps UI fluidity without virtual DOM diffing or JSI bridge serialization overhead.

2. **Offline-First PWA Caching for Commute Resilience:**
   - Designed for intermittent connectivity during daily transit (e.g., student commute along Cavite transit corridors).
   - Combines Service Worker caching (Cache Storage API) for application assets and IndexedDB (via Dexie.js or native `idb`) for local task queues, pending approval items, and offline notes.
   - When network drops occur, actions append to a local transactional outbox. Upon reconnection, Capacitor's Network listener triggers a background replay against homelab API endpoints.

3. **Native Device Integration:**
   - Capacitor plugins provide TypeScript-native access to hardware capabilities:
     - `@capacitor/push-notifications` and `@capacitor/local-notifications`: Alert the human operator (Layer 0) when an autonomous agent pauses on a blocking query or hits a safety gate.
     - `@capacitor/preferences` and `@capacitor-community/secure-storage`: Store authentication credentials and NetBird node certificates securely in iOS Keychain / Android KeyStore.
     - `@capacitor/haptics`: Distinct tactile feedback patterns for urgent blocker escalations vs. completed batch jobs.

4. **Homelab and Zero-Trust Mesh VPN Integration:**
   - The mobile client communicates with homelab backends over NetBird Mesh VPN (`100.86.0.0/16`), routing securely to Cezanne Kuro Neko (`100.86.0.2` / `ckn-omv-main`) or the WhiskerFrame cyberdeck (`100.86.0.200` / `Midori Neko`).
   - Eliminates public ingress requirements, avoiding third-party cloud intermediaries and preserving strict RA 10173 data privacy boundaries.

---

## 6. Universal Agent Task Delegation and Multi-Service Integration Patterns: ViQuery Synthesis

### 6.1 Architectural Analysis of ViQuery

- **Reference Implementation:** Schmayterling ViQuery (`https://github.com/schmayterling/viquery`).
- **Core Purpose:** Offline, local-first media search indexing pictures, video, and spoken dialogue using strictly on-device neural models (ONNX Runtime, CLIP ViT-B/32, PP-OCRv5, Whisper base.en) and hybrid search retrieval (vector scan + SQLite FTS5 reciprocal rank fusion).
- **Key Architectural Paradigms Extracted:**
  - **Thin Coordinator Pattern:** The main coordinator process remains lightweight and non-blocking, delegating all I/O and heavy compute to isolated background worker processes (`utilityProcess`).
  - **Single-Writer Database Concurrency:** SQLite persistence is isolated to a single dedicated writer worker, eliminating WAL contention, locking errors, and multi-thread race conditions.
  - **Deterministic, Idempotent Task Lifecycle:** Work jobs are keyed by stable content hashes. Processing is resumable and safe against sudden process crashes.
  - **Strict Trust Boundary Sanitization:** Strict boundary validation at every IPC crossing, filesystem read, and model inference output, preventing unvalidated inputs from corrupting application state.

### 6.2 Universal Agent Delegation Architecture for Whisker

Synthesizing ViQuery's local-first systems patterns with Whisker's 5-Layer Agent Hierarchy yields a resilient, multi-service task delegation model:

```
+---------------------------------------------------------------------------------------+
| Layer 1 / Layer 2: Conversational Triage & Domain Management                          |
| (WhiskerTalk / OpenWebUI Filter / FastAPI Coordinator)                                |
|                                                                                       |
|  - Translates user intent into structured mission specifications                      |
|  - Enforces policy invariants, scope constraints, and safety gates                    |
+---------------------------------------------------------------------------------------+
                                          |
                              [Async Mission Envelope]
                                          |
                                          v
+---------------------------------------------------------------------------------------+
| Layer 3: Orchestrator Engine (Thin Coordinator & DAG Supervisor)                      |
|                                                                                       |
|  - Decomposes mission into Directed Acyclic Graph (DAG) with explicit barrier gates   |
|  - Enforces execution timeouts, token budgets, and terminal circuit breakers          |
|  - Dispatches leaf tasks to hermetic workers via bounded IPC / Process Pools          |
+---------------------------------------------------------------------------------------+
           |                              |                               |
           v                              v                               v
+-----------------------+     +-----------------------+     +-----------------------+
| Layer 4 Worker Pool:  |     | Layer 4 Worker Pool:  |     | Layer 4 Worker Pool:  |
| File & Code Engine    |     | Media & Indexing      |     | Notification & Sync   |
|                       |     |                       |     |                       |
| - Hermetic worktree   |     | - Whisper audio       |     | - Matrix / Ntfy push  |
| - Safe Git staging    |     | - OCR & text parse    |     | - Email dispatch      |
| - Linter / pytest     |     | - Vector embedding    |     | - Mesh state sync     |
+-----------------------+     +-----------------------+     +-----------------------+
           \                              |                              /
            \                             |                             /
             v                            v                            v
+---------------------------------------------------------------------------------------+
| Central Persistence & Invariant Gates                                                 |
|                                                                                       |
|  - Dedicated SQLite / Qdrant Single-Writer Worker (WAL mode, serialized commits)      |
|  - Audit Log & Handoff Store (append-only Markdown records)                           |
|  - Top-Down Security Gate (interception of destructive actions / external pushes)     |
+---------------------------------------------------------------------------------------+
```

### 6.3 Multi-Service Integration and Adapter Decoupling Patterns

To maintain repository modularity and avoid vendor lock-in across homelab services, the delegation architecture applies four structural patterns:

1. **Thin Coordinator, Isolated Worker Processes:**
   - Following ViQuery's utility process model, the Layer 3 Orchestrator acts as a thin supervisor. High-compute tasks (e.g., embedding generation, AST linting, test suite execution, audio transcription) execute in isolated child processes (`multiprocessing` or subprocess workers managed under `uv run`).
   - If a worker crashes or exceeds memory budgets (e.g., during heavy embedding generation), the coordinator isolates the fault, logs diagnostic metrics, and reschedules the bounded unit without dropping orchestrator state.

2. **Single-Writer Persistence Architecture:**
   - Concurrent agents writing to SQLite databases simultaneously trigger database locked errors and database fragmentation.
   - Whisker enforces ViQuery's single-writer invariant: all metadata writes, ledger updates, and vector index updates route through a dedicated persistence channel. Leaf workers emit structured append events; the persistence worker validates schemas and executes transactional commits in sequence.

3. **Pluggable Service Adapters with Strict Type Boundaries:**
   - All external service integrations implement abstract adapter interfaces, separating agent reasoning from protocol implementation:
     - **Notification Adapter:** Abstract `NotificationProvider` with implementations for `NtfyNotificationProvider` (homelab priority alerts), `MatrixNotificationProvider` (secure team channels), and `ConsoleFallbackProvider`.
     - **Email Adapter:** Abstract `EmailIngestionProvider` handling IMAP polling, PII redaction, and thread deduplication without exposing raw credentials to agent contexts.
     - **Media & Perception Adapter:** Abstract `MediaProcessor` wrapping local Whisper, OCR, and CLIP pipelines, following ViQuery's design where heavy models run strictly offline and communicate through normalized JSON metadata schemas.
     - **Execution & Tooling Adapter:** Abstract `ExecutionSandbox` wrapping local bash runners, verifying that all executed commands comply with non-interactive flags, timeout limits, and explicit path staging rules before touching the shell.

4. **Idempotent Job Lifecycle and Resume Semantics:**
   - Tasks are dispatched with deterministic task fingerprints (`task_hash = hash(input_artifacts, instructions, model_parameters)`).
   - If an agent turn is interrupted or disconnected, restarting the task looks up the execution journal. Already verified sub-steps are skipped, and execution resumes from the last uncommitted DAG barrier, preventing duplicate API charges, duplicated email dispatches, and corrupted git branches.
