# Versioned Documentation Index

This directory maintains versioned snapshots of Whisker documentation, specifications, and API contracts across project release milestones and active working drafts.

For the complete chronological record of all changes, releases, bug fixes, and deprecations, refer directly to the project changelog:
- **[Whisker Changelog (`docs/CHANGELOG.md`)](../CHANGELOG.md)**

---

## Version Trees

### 1. Active Working Drafts (Unreleased)

- **[Unreleased (`unreleased/`)](unreleased/README.md):** Active specifications, developer guides, design system tokens, and API contracts for work currently under development:
  - **[Developer Guides (`unreleased/dev/`)](unreleased/dev/README.md):** Onboarding workflows and [Getting Started Guide](unreleased/dev/GETTING-STARTED.md).
  - **[Specifications (`unreleased/dev/specifications/`)](unreleased/dev/specifications/README.md):** Core architecture specifications, foundation decisions, design system tokens, contracts, and deployment guides.
  - **[API Reference (`unreleased/api/`)](unreleased/api/README.md):** Active API definitions and interfaces.

### 2. Released Versions

- **Version 0.1.0 (`0.1.0/` — unreleased):** Initial milestone release establishing the Whisker repository skeleton, standalone WhiskerLedger AGPL-3.0 service packaging, Direnv/uv reproducible environment, and foundational architectural contracts (see [Unreleased Draft](unreleased/README.md)).

---

## General Versioning Eras

Whisker adheres strictly to [Semantic Versioning v2.0.0](https://semver.org/spec/v2.0.0.html) and [Keep a Changelog v1.1.0](https://keepachangelog.com/en/1.1.0/). Project milestones correspond to Lyra's defined versioning eras:

| Version Era | Designation | SemVer Range | Milestone Objective |
| :---: | :---: | :---: | :--- |
| **vA** | Alpha | `0.1.0-alpha.*` | Initial feature implementations and structural verification. |
| **vB** | Beta | `0.1.0-beta.*` | Stabilized features prepared for external demonstration and testing. |
| **v0** | Immediate | `>= 0.1.0` | Active implementation scope wanted right now and achievable within immediate project bounds. |
| **v1** | Polished | `>= 1.0.0` | Production-grade, fully integrated personal cyberdeck and life management platform. |
| **vN** | Future Self | `>= 2.0.0` | Advanced long-term autonomous execution, multi-agent mesh, and expansive tooling. |
