# Agent Instructions: Whisker

## Foundational Philosophy
**Whisker exists to make life easier to live, not infrastructure easier to expand.**

- Comprehensive technical documentation is required; excessive exposure of implementation detail in everyday human-facing documentation is avoided.
- Reusable cross-repository skills live in Personal Context; only genuinely Whisker- and cyberdeck-specific instructions live locally.

## Global Skills Integration
This repository inherits and applies the authoritative global Agent Skills deployed from Personal Context:

- `workspace-hygiene`: Enforces the absolute no-word-wrapping policy, `scripts/ai/` workspace conventions, and prompt scratch file cleanup.
- `git-shell-safety`: Enforces non-interactive shell execution, terminal circuit-breaking, explicit-path Git staging, and human consultation gates.
- `changelog-semver`: Enforces Keep a Changelog v1.1.0 and SemVer v2.0.0 standards for `docs/CHANGELOG.md`.
- `documentation-sync`: Maintains synchronization across the documentation triad (Rationale, Contracts, History).
- `code-quality-verification`: Bounded verification loops, fact-grounding, and running project-configured linters/tests.
- `agent-handoff`: Context survival across agent sessions and interrupted turns.
- `python-uv`: Virtual environment management, `uv run` command execution, and lockfile synchronization.
- `project-structure`: Structural invariance, kebab-case documentation, and reproducible software workflows.
- `personal-context`: Lyra's personal context, host inventory, and privacy scope boundaries.

## Local Whisker Rules (`.agents/rules/`)
The following rules contain domain-specific constraints for the cyberdeck and Whisker architecture:

- `field-robustness.md`: Hard physical constraints, I2C, serial resilience, watchdogs, systemd recovery, and power management.
- `orchestrator.md`: Whiskerframe Cyberdeck Supervision Loop, Pi Zero 2W host coordination, ESP32 CYD, and Ansible tasks.
- `reproducible-build.md`: Hardware step reproduction, wiring, PlatformIO pins, and hardware step logs in `docs/dev/manual-hardware-steps.md`.
- `api-docs.md`: Local docstring template (`dev/templates/others/autodoc.mustache`) and `pdoc3` generation via `just docs`.
- `document-architecture-sync.md`: Local triad paths (`docs/dev/ai-decisions.md`, `docs/dev/specifications/`, `docs/CHANGELOG.md`).
- `handoff-protocol.md`: Timestamped handoff archives (`docs/dev/ai/handoff/y-MM-dd_H-m-s.md`, `docs/dev/ai/recovery/`).
- `lint-and-fix.md`: Local toolchain execution (`just lint`, `just test`, strict `mypy`, `ruff` rules).
- `gitignore-sync.md`: Tooling for maintaining `.gitignore` via `dev/scripts/py/fetch_gitignore.py`.

## Core Workspace Invariants
1. **Absolute No-Word-Wrapping**: Never hard-wrap or reflow text, markdown, docstrings, code, configs, or changelogs for line width. Soft wrapping by editors/terminals is expected.
2. **Agent Script Placement**: Reusable agent tools belong in `scripts/ai/`; temporary scratch files belong in `scripts/ai/tmp/` (Git-ignored). Never create helper scripts in the root or `scripts/`.
3. **Reproducible Python Environment**: Use project `.venv` managed via `uv` through `.direnvrc.uv` and `.envrc` (`layout uv`). Execute commands using `uv run`.
