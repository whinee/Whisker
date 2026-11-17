# Active Specifications Suite (Unreleased)

This directory serves as the primary index for active specifications, architectural contracts, design tokens, and deployment procedures in the Whisker unreleased development stream.

## Master Specification

- **[Master Specification (`MASTER-SPEC.md`)](MASTER-SPEC.md):** Unified, compiled specification containing machine-readable agent routing tables and full text across all ratified domain modules.

## Unified Domain Specifications

- **[Domain 1: Deterministic Sync, `030` Storage, Database Backups & Cold Replication (`sync-and-storage.md`)](sync-and-storage.md):** Hardware ground truth, mandatory VM snapshots, directory sync over NetBird, hybrid vector search caching, and dynamic throttled Restic cold storage.
- **[Domain 2: Hyper.Decimal (`JHdS`), `JDexer` (`jdaml`/`JDJudge`), & `FoldHer` (`jhds-jdexer-foldher.md`)](jhds-jdexer-foldher.md):** Canonical naming, unbounded nesting, Extend the End `+` prefix, schema privacy overlays, declarative FoldHer engine schema, and headless CLI contract.
- **[Domain 3: `41.44 WhiskerFleet` (Ansible + `chezmoi`) & `i3wm` Workspace Topology (`whiskerfleet-and-hosts.md`)](whiskerfleet-and-hosts.md):** Dotfile vs system division of labor, dual-monitor workspace map, hardware profiles, phone audio bridge (`phone-mic.service`), and 5-layer agent execution governance.
- **[Domain 4: `WhiskerDesktop`, `WhiskerMusic`, `WhiskerMobile`, & `hibi.garden` (`whiskerdesktop-mobile-apps.md`)](whiskerdesktop-mobile-apps.md):** Widevine Electron shell, embedded IDE, WhiskerTalk conversational chat with model failover, WhiskerWork 5-column Kanban and triage bulletin, smart FLAC acquisition, and SvelteKit 5 Capacitor mobile bridge.
- **[Domain 5: Life-Management Suite, Clinical `Pebble Recall`, Jobs, & Homework (`life-management-suite.md`)](life-management-suite.md):** Financial receipt scraping and ₱0 cooling-off vault, Pebble Recall clinical pre-visit summaries and XeLaTeX packet, job alerts queue, LaTeX homework assistant, and voice memos.
- **[Domain 6: Security (`PenTester` & `Verma`), Context Tiering, & `lyra-on.top` (`security-verma-and-web.md`)](security-verma-and-web.md):** Multi-entity isolation (P01/K11/R41), pre-flight alphanumeric PII redactor (`VAR_*_001`), atomic tombstone erasure, PenTester remediation, Authentik SSO, Verma secrets manager, and Cloudflare Pages static hosting.

## Auxiliary Specifications & Design Guidelines

- **[Pebble Recall Clinical Specification (`pebble-recall-clinical.md`)](pebble-recall-clinical.md):** Detailed feature inventory, mood/valence mapping, and Round 4 clinical psychiatrist packet requirements ported from `41.33`.
- **[Foundation Decisions (`foundation-decisions.md`)](foundation-decisions.md):** Architectural decisions and rationale: Pi Zero 2W cyberdeck host, Johnny Decimal store, decoupled microservices, and repo invariants.
- **[Design System M3 (`design-system-m3.md`)](design-system-m3.md):** Material Design 3 design tokens, color roles, elevation steps, and Lyra's personal aesthetic palette (`#191a28`, `#ae89ff`, `#fd7da6`, `#75beff`).

## Specification Subdirectories

- **[Contracts (`contracts/`)](contracts/README.md):** Formal data schemas and metadata contracts governing inter-system interoperability.
  - **[WhiskerDex P01 Frontmatter Contract v1.0.0](contracts/whiskerdex-p01-frontmatter-v1.md):** Specification for device-keyed frontmatter metadata, schema enforcement, and Johnny Decimal filesystem consistency.
- **[Deployment (`deployment/`)](deployment/README.md):** Operational deployment playbooks and infrastructure specifications.
  - **[Cloudflare Pages Static Hosting](deployment/cloudflare-pages.md):** Static hosting pipeline for `site/` with Wrangler CLI and CI/CD secret automation.
- **[Deferred Specifications (`deferred/`)](deferred/README.md):** Parked architectural designs, interaction models, and tool evaluations deferred to Phase 2+.
  - **[Architecture and Tools Backlog](deferred/architecture-and-tools-backlog.md):** Dual-interface model (WhiskerTalk vs. WhiskerWork), 5-layer agent hierarchy, and tooling evaluations.
- **[Archive (`archive/`)](archive/README.md):** Superseded early-phase specification documents.
