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
