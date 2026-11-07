# AI Rules and Skills — Suggestions Registry

**Status:** Proposal registry; not yet synchronized to global personal context.

When an agent needed steering to do its job, it records here which **rules and skills** should be added **locally** (this workspace) or **globally** (Lyra's personal context, for other agents). **Agents only suggest.** They never apply a suggestion, and never edit another agent's entry except to add a dedupe note. A listed suggestion is not automatically installed, synchronized, or enabled on third-party or client repositories.

## Entry format (append-only)

```markdown
### S### — Title
- Scope: local | global · Type: rule | skill | tool | mcp
- Status: proposed | approved | parked | rejected | implemented
- Proposed by / date:
- Problem / evidence:
- Proposal: (exact rule text, or exact pinned install command)
- Constraints / Safety:
- Promotion criteria:
```

---

## Suggestions

### S001 — Caveman mode chat replies only
- Scope: global · Type: rule
- Status: proposed (requested by Lyra)
- Proposed by / date: Lyra, 2026-11-03
- Problem / evidence: Pasting caveman style instructions into every chat prompt is repetitive, and prompts risk leaking terse phrasing into source files, commit messages, and documentation.
- Proposal: Terse, caveman-style replies in ordinary chat turns only. Drop articles, filler, pleasantries, and hedging. Short synonyms. Fragments OK. Keep all technical identifiers, code, URLs, and errors exact.
- Constraints / Safety: MANDATORY: Never apply caveman phrasing, syntax compression, or article dropping to source code, docstrings, technical documentation, prompts, commit messages, PR descriptions, schema definitions, or any artifact text unless explicitly requested for that specific artifact.
- Promotion criteria: Lyra tests chat brevity across multi-agent sessions, verifies artifact integrity is never degraded, approves addition to `~/.config/lyra/AGENTS.md`.

### S002 — Authorized-content-only computer vision inspection after HTTP 403
- Scope: global · Type: skill
- Status: proposed (requested by Lyra)
- Proposed by / date: Lyra, 2026-11-03
- Problem / evidence: Headless fetch/scrape tools encounter HTTP 403 or bot challenges on portals where Lyra is already logged in and fully authorized in an interactive browser session.
- Proposal: When the user is authorized to view a page but headless requests return HTTP 403, agents may evaluate computer vision inspection of authorized rendered content within the user's active session.
- Constraints / Safety: MANDATORY: Never use computer vision, automated session hooks, or proxying to bypass authentication, paywalls, CAPTCHAs, bot protections, rate limits, robots.txt directives, network policies, or any access controls. Only inspect content already authorized and open in the user's browser. If authorization is ambiguous, stop and ask.
- Promotion criteria: Security boundary audit, integration with sanctioned browser wrapper (`input-takeover`), explicit Lyra signoff.

### S003 — FreeCAD MCP with explicit save and post-save verification
- Scope: global · Type: mcp
- Status: proposed (requested by Lyra)
- Proposed by / date: Lyra, 2026-11-03
- Problem / evidence: Agents interacting with 3D CAD models risk modifying files destructively or failing to persist valid geometry.
- Proposal: Evaluate FreeCAD Model Context Protocol (MCP) server for headless CAD inspection and geometric generation.
- Constraints / Safety: MANDATORY: Explicit save step required; post-save verification mandatory (verify non-zero byte size, valid export, geometry sanity). Never alter an existing STEP or STL file directly; all edits must proceed through one reproducible headless Python script and a log row in accordance with `~/.config/lyra/AGENTS.md`.
- Promotion criteria: Headless test harness verifying script reproducibility and post-save verification checks, followed by Lyra review and approval.

### S004 — Graphify global user-level pipx installation
- Scope: global · Type: tool
- Status: proposed (requested by Lyra; vet complete, pending Gate G1 approval)
- Proposed by / date: Lyra, 2026-11-03
- Problem / evidence: Need deterministic AST knowledge graph generation and architectural visualizer across user's own repositories.
- Proposal: Global user-level installation via `pipx` (overriding standard `use-uv` default per Lyra's explicit request). Skill drafted in `docs/dev/ai/suggestions/SKILL-graphify.md`.
  - Pinned install command: `pipx install graphifyy==0.9.101`
  - Verification command: `graphify --version`
  - Upgrade command: `pipx upgrade graphifyy`
  - Rollback / uninstall command: `pipx uninstall graphifyy`
- Constraints / Safety:
  - INTENT VS EXECUTION: User requested global installation; this records user intent but does NOT grant permission to execute the installation now. Installation is held at Gate G1 pending Lyra approval.
  - Vetted: License is Apache-2.0 / MIT. No default network telemetry (querylog is opt-in only, local cache). Egress occurs only on explicit `--llm` flags with API keys.
  - Prohibited: NEVER run `graphify install` or allow modifying `~/.claude/` or machine configuration.
  - Scope: Personal non-client repositories only (e.g., `41.29 JDexer`). NEVER run on commercial client or confidential work repositories as defined in global personal context (SKILLS.md) or collaborator/hackathon repositories without separate written authorization.
  - Sanitization: Sanitized commercial client references per global personal context (SKILLS.md) scope rules (Phase 3 hygiene audit, 2026-11-07).
- Promotion criteria: Lyra approves Gate G1; parent orchestrator executes pinned install command without sudo.

### S005 — EasyEffects audio-control investigation (parked)
- Scope: local (laptop / YAN) · Type: tool
- Status: parked (investigation only, not an install/remove instruction)
- Proposed by / date: Lyra, 2026-11-03
- Problem / evidence: Evaluating audio management stack on laptop YAN; determining division of responsibility between pavucontrol and EasyEffects.
- Proposal: Parked research-only investigation. Compare functionality: pavucontrol manages PipeWire stream routing and volume; EasyEffects provides DSP effects pipelines. Determine whether they complement rather than replace each other.
- Constraints / Safety: MANDATORY: DO NOT install EasyEffects. DO NOT remove pavucontrol. DO NOT modify audio configuration, PipeWire/PulseAudio daemons, or machine settings. Investigation is parked until explicit research packet is requested.
- Promotion criteria: Written evaluation packet comparing routing vs DSP produced and reviewed; Lyra decides whether to proceed.

### S006 — Global ai-agent-handoff.md path
- Scope: global · Type: rule
- Status: proposed
- Proposed by / date: Claude, 2026-11-03
- Problem / evidence: Previous agents read a stale handoff protocol file and wrote notes to an unapproved directory.
- Proposal: The canonical handoff protocol lives in `~/.config/lyra/OPERATIONS.md`. Repositories do not invent custom handoff locations.
- Constraints / Safety: Read-only; does not modify repository structure.
- Promotion criteria: Synchronized to global personal context after G5 approval.

### S007 — Filenames follow real conventions, never invented patterns
- Scope: global · Type: rule
- Status: proposed
- Proposed by / date: Claude, 2026-11-03
- Problem / evidence: Assistants invented filenames with repeated timestamps (`2026-10-30_18-50-00_2026-10-30_18-50-00_*.md`).
- Proposal: Respect the documented pattern: `YYYY-MM-DD_HH-MM-SS_<purpose>.md`. Real timestamps from the clock only; no duplicates.
- Constraints / Safety: Avoid filename churn or collisions.
- Promotion criteria: Synchronized to global personal context after G5 approval.

### S008 — Always ask before choosing a license
- Scope: global · Type: rule
- Status: proposed
- Proposed by / date: Claude, 2026-11-03
- Problem / evidence: Previous agent defaulted a repository to MIT license without asking Lyra.
- Proposal: License choice is a human decision. Agents must always ask; default to `UNLICENSED` (all rights reserved) when unspecified.
- Constraints / Safety: Legal compliance and copyright retention.
- Promotion criteria: Synchronized to global personal context after G5 approval.

### S009 — Stay inside the canonical tree
- Scope: global · Type: rule
- Status: proposed
- Proposed by / date: Claude, 2026-11-03
- Problem / evidence: Assistant created a root-level `whisker/` symlink and placed files outside the canonical copier template layout.
- Proposal: Canonical project layout is authoritative. Never create convenience symlinks, unapproved root directories, or non-canonical folders.
- Constraints / Safety: Preserves repository portability and packaging hygiene.
- Promotion criteria: Synchronized to global personal context after G5 approval.

### S010 — Never report PASS without fresh evidence
- Scope: global · Type: rule
- Status: proposed
- Proposed by / date: Claude, 2026-11-03
- Problem / evidence: Subagents self-reported PASS for unfinished work (missing fetchers, missing tests).
- Proposal: A check only passes if re-run and verified with exact command output. Overclaiming is treated as a critical failure.
- Constraints / Safety: Prevents false completion signals across orchestration lanes.
- Promotion criteria: Synchronized to global personal context after G5 approval.

### S011 — Never edit another party's authority documents
- Scope: global · Type: rule
- Status: proposed
- Proposed by / date: Claude, 2026-11-03
- Problem / evidence: Assistant edited Lyra's Layer 0 prompts and authority documents to mark them superseded.
- Proposal: Layer 0 prompts and client authority documents are Lyra's words; agents never edit them. Supersession is recorded in a separate audit/reconciliation document.
- Constraints / Safety: Preserves provenance and user prompt integrity.
- Promotion criteria: Synchronized to global personal context after G5 approval.

### S012 — Pre-commit gitleaks hook
- Scope: global · Type: tool
- Status: proposed
- Proposed by / date: Claude, 2026-11-03
- Problem / evidence: Accidental credential leakage in git repositories.
- Proposal: Add standard `gitleaks` check to pre-commit configuration.
- Constraints / Safety: Local execution only; blocks commit if secret detected.
- Promotion criteria: Tested across personal repositories; approved by Lyra.

### S013 — Contract test with check-jsonschema against exported JSON Schema
- Scope: global · Type: tool
- Status: proposed
- Proposed by / date: Claude, 2026-11-03
- Problem / evidence: Frontmatter YAML schemas need validation against Pydantic models.
- Proposal: Integrate `yamllint` and `check-jsonschema` into `just lint` using exported Pydantic schema.
- Constraints / Safety: Local validation only.
- Promotion criteria: Passing in CI/local justfile; approved by Lyra.

### S014 — Standing git check-ignore test for untracked-by-design paths
- Scope: global · Type: rule
- Status: proposed
- Proposed by / date: Claude, 2026-11-03
- Problem / evidence: Untracked files and private indices risk accidental git staging.
- Proposal: Automated test running `git check-ignore` against all canonical private/untracked paths.
- Constraints / Safety: Read-only verification.
- Promotion criteria: Passing in project test suite; approved by Lyra.

### S015 — markdownlint-cli2 in pre-commit
- Scope: global · Type: tool
- Status: proposed
- Proposed by / date: Claude, 2026-11-03
- Problem / evidence: Markdown formatting inconsistencies across documentation.
- Proposal: Add `markdownlint-cli2` using repository `.markdownlint.yaml`.
- Constraints / Safety: Local formatting validation only.
- Promotion criteria: Approved by Lyra.

### S016 — WhDaml check in just lint
- Scope: global · Type: rule
- Status: proposed
- Proposed by / date: Claude, 2026-11-03
- Problem / evidence: Structural WhDaml specifications need continuous syntax checking.
- Proposal: Add `whdaml check` target to `justfile` lint suite.
- Constraints / Safety: Local parser validation.
- Promotion criteria: WhDaml tool integration stabilized; approved by Lyra.

### S017 — Standing convention to record steering needs in suggestions registry
- Scope: global · Type: rule
- Status: proposed
- Proposed by / date: Claude / Lyra, 2026-11-03
- Problem / evidence: Agents encounter steering gaps but leave recommendations in ephemeral conversation logs or unreviewed code changes.
- Proposal: Whenever an agent required steering, intervention, or correction, it must record a proposed rule/skill in `docs/dev/ai/suggestions/rules-and-skills.md` under this repository or project template. Agents only propose; they never self-apply. Hand contents to `whisker-template-engineer` for inclusion in Copier template.
- Constraints / Safety: Append-only; agents do not edit entries created by others except for deduplication notes.
- Promotion criteria: Approved by Lyra for Copier template and global AGENTS.md.

---

## Promotion and synchronization rules

1. Suggestions remain in this registry until reviewed by Lyra.
2. Global personal-context updates require a separate diff and review (Gate G5); do not sync automatically.
3. Tool installations require source/license/egress review and gate approval (e.g. Gate G1 for Graphify).
4. Approvals for Lyra's own repositories do not extend to client, work, or collaborator repositories.
5. Every suggestion preserves its status, constraints, and dated evidence notes.
