# Active Specifications Suite (Unreleased)

This directory serves as the primary index for active specifications, architectural contracts, design tokens, and deployment procedures in the Whisker unreleased development stream.

## Core Architectural Specifications

- **[Product Requirements (`product-requirements.md`)](product-requirements.md):** Binding product requirements (REQ-EXEC, REQ-MEM, REQ-PRIV, REQ-HW) synthesized from Specification Interview 001.
- **[System Architecture (`architecture.md`)](architecture.md):** Overall system architecture, high-level subsystem boundaries (WhiskerLedger, Configuration Pipeline, WhiskerDex / JDexer, WhiskerFrame Cyberdeck), and design rationale.
- **[Foundation Decisions (`foundation-decisions.md`)](foundation-decisions.md):** Durable architectural foundations synthesized from Layer 0 prompts: Raspberry Pi Zero 2W + SSD physical cyberdeck host, Johnny Decimal read-only knowledge store, decoupled WhiskerChat and WhiskerLedger microservices, RA 10173 privacy-first data isolation, and operational repo invariants.
- **[Design System M3 (`design-system-m3.md`)](design-system-m3.md):** Material Design 3 token definitions, color roles, elevation steps, typography hierarchy, and Lyra's personal aesthetic palette (`--bg-color: #191a28`, `--accent-lavender: #ae89ff`, `--accent-pink: #fd7da6`, `--accent-blue: #75beff`) for WhiskerTalk and WhiskerWork.
- **[WhiskerTalk & WhiskerWork UI (`ui-whiskertalk-whiskerwork.md`)](ui-whiskertalk-whiskerwork.md):** Comprehensive interface specification detailing conversational interaction, model routing/failover, streaming controls, 5-column Kanban supervision, memory proposal review modal (REQ-MEM-03), and question bubbling UI (REQ-EXEC-02).
- **[FoldHer Template Engine (`foldher-engine.md`)](foldher-engine.md):** Declarative, portable folder hierarchy templating engine, formal JSON schema (`foldher-v1`), dynamic feature-flag toggles, and non-interactive headless execution contract for `lyra project init` with atomic rollback guarantees.

## Specification Subdirectories

- **[Contracts (`contracts/`)](contracts/README.md):** Formal data schemas and metadata contracts governing inter-system interoperability.
  - **[WhiskerDex P01 Frontmatter Contract v1.0.0](contracts/whiskerdex-p01-frontmatter-v1.md):** Specification for device-keyed frontmatter metadata, schema enforcement, and Johnny Decimal filesystem consistency.
- **[Deployment (`deployment/`)](deployment/README.md):** Operational deployment playbooks and infrastructure specifications.
  - **[Cloudflare Pages Static Hosting](deployment/cloudflare-pages.md):** Static hosting pipeline for `site/` with Wrangler CLI and CI/CD secret automation.
- **[Deferred Specifications (`deferred/`)](deferred/README.md):** Parked architectural designs, interaction models, and tool evaluations deferred to Phase 2+ to preserve intellectual property without premature implementation.
  - **[Architecture and Tools Backlog](deferred/architecture-and-tools-backlog.md):** Dual-interface model (WhiskerTalk vs. WhiskerWork), 5-layer agent hierarchy, and tooling evaluations (`probity`, `spec-kitty`, `agent-orchestrator`).
