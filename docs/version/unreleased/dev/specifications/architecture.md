# Architecture Specification

## Whisker

> Whisker? I barely know 'er!

### Overview

Whisker is a personal life and automation management system designed for Lyra Phasma. Its core objective is to reduce cognitive overhead, manage personal computing infrastructure across homelab and mobile nodes, and supervise autonomous and semi-autonomous AI agent workflows with structural safety guarantees.

### Subsystems and Components

- **WhiskerLedger (`src/whiskerledger/`):** Standalone AGPL-3.0 personal AI memory service interfacing with OpenWebUI via custom pipeline filters, providing scoped retrieval, semantic indexing, and proposal auditing under RA 10173 data privacy boundaries.
- **Configuration Pipeline (`src/config_pipeline.py`):** Deterministic configuration compilation system rendering runtime configs and secrets from canonical YAML templates and environment overlays.
- **WhiskerDex / JDexer Integration (`41.29 JDexer`):** Optional filesystem and metadata indexing engine supporting Johnny.Decimal conventions, YAML round-trip editing via `ruamel.yaml`, and device-keyed frontmatter parsing.
- **WhiskerFrame Cyberdeck Host:** Physical edge deployment on Raspberry Pi Zero 2W (`Midori Neko`) coordinating hardware telemetry, I2C/serial watchdogs, and battery power management.

### Specifications Index

#### Active Contracts

- [WhiskerDex P01 Frontmatter Contract v1](contracts/whiskerdex-p01-frontmatter-v1.md): Specification for device-keyed frontmatter metadata, schema enforcement, and Johnny.Decimal filesystem consistency.

#### Deferred Specifications and Architectural Backlog

- [Architecture and Tools Backlog](deferred/architecture-and-tools-backlog.md): Parked architectural designs, interaction models, and tool evaluations deferred to Phase 2+ to preserve intellectual property without premature implementation.
  - **WhiskerTalk vs. WhiskerWork:** Dual-interface model separating the OpenWebUI chat interaction layer (`chat.lyra-on.top`) from the real-time agent status board and execution Kanban.
  - **5-Layer Agent Hierarchy:** Structured escalation chain (Layer 0 Human Operator -> Layer 1 Chatbots -> Layer 2 Managers -> Layer 3 Orchestrators -> Layer 4 Sub-Agents) with bubbling query escalation.
  - **Tool Evaluations:** Architectural evaluations for `nizos/probity` (TDD guardrails), `spec-kitty/spec-kitty` (spec-driven development), `borghei/Claude-Skills` (modular skills catalog), and `OrchestratorInc/agent-orchestrator` (fleet supervision).

