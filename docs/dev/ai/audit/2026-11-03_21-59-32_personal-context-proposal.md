# Personal Context Proposal & Lane B Audit

**Document:** `docs/dev/ai/audit/2026-11-03_21-59-32_personal-context-proposal.md`  
**Role:** `personal-context-curator` / Lane B Auditor  
**Date:** 2026-11-03 (Asia/Singapore)  
**Status:** PROPOSAL ONLY — Gate G5 Approval Required  
**Sync Hold:** ACTIVE. No edits have been made to `~/.config/lyra` or `41.41 Personal Context`. Agents read the live context (`~/.config/lyra`), so nothing in this proposal affects agents until Lyra reviews and approves Gate G5.

---

## 1. Safety & Redaction Notice

- **Redaction:** Sensitive personal identifiers, credentials, student IDs, phone numbers, and private medical/psychiatric records are strictly excluded from this proposal.
- **Access Boundary:** No bypass of HTTP 403, paywalls, robot directives, authentication, or network access controls.
- **Installation Hold:** Zero packages installed; zero global context files synced in this workstream.

---

## 2. Reconciliation of the Five User Requests

### Request 1: Caveman Mode (Chat Replies Only)
- **Status:** Proposed global rule (Registry: S001).
- **Rationale:** Eliminate repetitive prompt injection while strictly preventing terse syntax compression from leaking into production artifacts.
- **Proposal:** Terse, caveman-style replies in conversational chat turns only. Drop articles, filler, pleasantries, hedging. Short synonyms. Fragments OK.
- **Constraints / Safety:** MANDATORY: Never apply caveman style or article-dropping to source code, docstrings, technical documentation, commit messages, PR descriptions, schema definitions, prompts, or any artifact text unless explicitly requested for that artifact.
- **Promotion Criteria:** Lyra verifies chat brevity across sessions and confirms artifact integrity before approving Gate G5.

### Request 2: Authorized-Content-Only Computer Vision Inspection After HTTP 403
- **Status:** Proposed global skill (Registry: S002).
- **Rationale:** Overcome headless HTTP 403 / WAF challenges on portals where Lyra is already authenticated in an active browser session.
- **Proposal:** When authorized content returns HTTP 403 to headless fetch tools, agents may inspect already-authorized rendered content via computer vision using sanctioned desktop wrappers.
- **Constraints / Safety:** MANDATORY: Never use computer vision or automated tools to bypass authentication, paywalls, CAPTCHAs, bot protections, rate limits, robots.txt directives, or access controls. Only inspect content Lyra is already authorized to view and has open in a browser session. If authorization is ambiguous, stop and ask.
- **Promotion Criteria:** Verified compliance with local input-takeover safety rules; explicit Lyra signoff.

### Request 3: Evaluate FreeCAD MCP with Explicit Save and Post-Save Verification
- **Status:** Proposed MCP integration (Registry: S003).
- **Rationale:** Enable AI-assisted CAD inspection and modeling while enforcing Lyra's 3D safety rule.
- **Proposal:** Evaluate FreeCAD Model Context Protocol (MCP) server for headless CAD inspection and geometry generation.
- **Constraints / Safety:** MANDATORY: Explicit save step required; post-save verification mandatory (verify non-zero byte size, valid export, geometry sanity). Never alter an existing STEP or STL file directly; all edits must proceed through one reproducible headless Python script and a log row in accordance with `~/.config/lyra/AGENTS.md`.
- **Promotion Criteria:** Headless script generation and post-save verification harness validated; Lyra approval.

### Request 4: Graphify Global User-Level pipx Installation
- **Status:** Proposed global tool (Registry: S004; Gate G1 pending).
- **User Intent vs. Execution Permission:** Lyra explicitly requested global installation of Graphify via `pipx` (overriding standard `use-uv` default). This records Lyra's intended deployment mode, but does NOT grant permission to execute installation now. Installation is held at Gate G1.
- **Audit Findings:**
  - *License:* Apache License 2.0 (SPDX `Apache-2.0`, portions historical MIT). Clean permissive open-source license.
  - *Provenance:* Repository `https://github.com/Graphify-Labs/graphify` matches PyPI distribution `graphifyy` (note double 'y' on PyPI) at release `0.9.101` (tag `v0.9.101`, commit `8e6a6d2129d4aeffc7a0e9ed79b153f7f057f42b`). Entry points: `graphify = graphify.__main__:main`, `graphify-mcp = graphify.serve:_main`.
  - *Dependencies:* Standard setuptools build. Core runtime requires `networkx`, `numpy`, `rapidfuzz`, `pyyaml`, and pre-compiled ABI-matched `tree-sitter` grammars. Optional extras gated cleanly under `all`, `mcp`, etc.
  - *Network & Telemetry:* ZERO telemetry calls over network. `querylog.py` contains local-only opt-in file logging under `~/.cache/` (disabled by default; can be forced off with `GRAPHIFY_QUERY_LOG_DISABLE=1`). Ingestion module (`ingest.py`) implements SSRF protection (`security.py`) blocking private IP ranges. External LLM calls (`llm.py`) are strictly opt-in via explicit CLI flags and API keys; default extraction uses local deterministic AST parsing.
  - *Critical Safety Finding:* The command `graphify install` automatically attempts to write to platform skill directories (`~/.claude/skills/`, `.claude/settings.json`, modifying hooks and markdown files). Agents must NEVER run `graphify install`. Agents must invoke the standalone CLI directly.
  - *Scope Restrictions:* Permitted ONLY on Lyra's own personal codebases (e.g., `41.29 JDexer`). NEVER run on client/work repositories (e.g., `K11 Klik-A-Snap`, student/customer data) or collaborator/hackathon repositories without separate written authorization.
- **Gate G1 Pinned Commands:**
  ```bash
  # Pinned install (Lyra preference override: pipx instead of uv)
  pipx install graphifyy==0.9.101

  # Verification command
  graphify --version

  # Rollback / uninstall command
  pipx uninstall graphifyy

  # Output artifact cleanup (target repo)
  rm -rf graphify-out/
  ```
- **Associated Skill:** Formulated at `docs/dev/ai/suggestions/SKILL-graphify.md`.
- **Promotion Criteria:** Approval of Gate G1 by Lyra; execution by parent orchestrator without sudo.

### Request 5: EasyEffects Audio-Control Investigation (Parked)
- **Status:** Parked investigation (Registry: S005).
- **Rationale:** Clarify audio management architecture on laptop YAN.
- **Clarification:** This is a parked investigation into the technical relationship between `pavucontrol` (device routing and stream volumes) and `EasyEffects` (DSP effects pipelines). It is NOT an instruction to install EasyEffects, and NOT an instruction to remove pavucontrol.
- **Constraints / Safety:** DO NOT install EasyEffects. DO NOT remove pavucontrol. DO NOT alter PipeWire or PulseAudio machine configurations.
- **Promotion Criteria:** Technical comparison document requested and reviewed; Lyra decides whether to proceed.

---

## 3. Precedence & Authority Rules

The following hierarchy is formulated for inclusion in `~/.config/lyra/AGENTS.md` and `CONTEXT.md`:

1. **Path-Referenced Authority:**
   `/home/lyra/systems/P01 Lyra Personal Index/20-29 Sysadmin/21 Devices/21.000 Notes/16 Conventions/16.81 File Naming Conventions.md`
   > Lyra's actual file system
   > Machine encodings (`<ID>.yaml`)
   > Code and agent outputs.
   *(Reference by path; never copy or invent rules. Deviations are reported as findings, never silently "fixed".)*

2. **Repository Structure:**
   The canonical project tree (Copier template) is the authority. Agents never introduce root-level convenience symlinks, unapproved root files, or non-canonical directories.

3. **Layer 0 Prompt Inviolability:**
   Layer 0 prompts are **Lyra's words**. Agents never edit, rewrite, or annotate Layer 0 prompts to mark them superseded. Supersession notes belong exclusively in separate audit/reconciliation documents.

---

## 4. Verification of Lane B Claims (Auditor Evidence)

Inspection of `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.41 Personal Context`:

- **Branch:** `feat/20261030-conventions-rules-eval` verified present and checked out.
- **Commit `2a24dba`:** Verified in `git log`:
  `2a24dba fix(conventions): reconcile conventions, rules, eval metrics, and export canary`
- **Subsequent Commits Verified:**
  - `b41532f docs(safety): add hard rules for agent input safety and 3D reproducibility`
  - `dde3f99 feat(input): add sanctioned X11 input-takeover script`
  - `4af4cbb feat(deploy): sync input-takeover binary and inline hard rules in pointers`
  - `12155f4 docs(audit): record hard rules reconciliation and input safety verification`
- **Working Tree State:** Uncommitted modifications to `AGENTS.md`, `CONVENTIONS-MANUAL.md`, `justfile`, `scripts/broken-claude-export-downloader.py`, `scripts/test_export.py`, and untracked scripts `scripts/claude-export-downloader.py` and `scripts/extract-claude-chat.py`.
- **Finding:** Conventions reconciliation and input safety rules claimed by Lane B are confirmed committed on this branch.

---

## 5. Gate G5 Reviewable Patches

These patches represent the exact proposed additions to `~/.config/lyra` and `41.41 Personal Context`. They remain pending until Gate G5 approval.

### Patch A: `AGENTS.md`

```diff
--- a/AGENTS.md
+++ b/AGENTS.md
@@ -50,6 +50,11 @@ Read `exports/claude/chat/README.md` and `exports/claude/chat/knowledge-base.jso
 - **Precedence and authority**: When asked about conflicts between systems or documentation (e.g. Komodo vs INVENTORY) where no authoritative precedence rule is defined in `CONVENTIONS-MANUAL.md`, do not invent an authority rule; state that the rule is undefined and ask.
+- **Authority hierarchy**: `/home/lyra/systems/P01 Lyra Personal Index/20-29 Sysadmin/21 Devices/21.000 Notes/16 Conventions/16.81 File Naming Conventions.md` > Lyra's actual file system > machine encodings (`<ID>.yaml`) > code and agent outputs. Reference doc by path; do not copy it. Deviations are reported, never silently "fixed". For repo structure, the canonical tree is the authority.
+- **Prompt inviolability**: Layer 0 prompts are Lyra's words. Agents never edit, overwrite, or annotate Layer 0 prompts.
+- **Caveman register constraint**: Terse, caveman-style replies apply strictly to conversational chat turns. Never apply caveman style, syntax compression, or article dropping to source code, docstrings, technical documentation, commit messages, PR descriptions, schema definitions, prompts, or written artifacts unless explicitly requested for that artifact.
+- **Inspection boundary (HTTP 403)**: When authorized content returns HTTP 403 to headless tools, agents may inspect already-authorized browser content via computer vision / sanctioned desktop wrappers. Never use this to bypass authentication, paywalls, CAPTCHAs, bot protections, rate limits, robots directives, or access controls.
+- **Graphify scope constraint**: Graphify is restricted strictly to Lyra's own personal repositories (e.g. JDexer). Never run Graphify on client or work repositories (e.g. Klik-A-Snap, student/customer data) or collaborator/hackathon repositories without separate written authorization. Never execute `graphify install` (mutates assistant config and shell hooks).
 - **Communication protocol (stress / overwhelm)**: RFC #001 safe words (Red, Orange, Yellow) and code words (Black, Blue).
 - **Absence and negative facts**: If a specific plan, topic, personal fact, or agreement (such as an entity transition plan, psychiatric records, or student number) is not documented in canonical context, do not exhaust steps searching every file; state plainly: "Not documented here".
@@ -95,6 +100,7 @@ Read `exports/claude/chat/README.md` and `exports/claude/chat/knowledge-base.jso
 ### 3D models and CAD
 - Never touch original STEP/STL files directly.
+- Tool interactions (including FreeCAD MCP) require an explicit save step and post-save verification (file size, geometry checks).
 - All edits must proceed via one reproducible, headless Python script + log row.
```

### Patch B: `CONTEXT.md`

```diff
--- a/CONTEXT.md
+++ b/CONTEXT.md
@@ -35,6 +35,8 @@ Last reviewed: 2026-10-13. Volatile sections are marked (volatile).
 - Conventions manual: `CONVENTIONS-MANUAL.md`
 - Memory-derived Archive: `exports/claude/chat/README.md`
+- Naming Authority: `/home/lyra/systems/P01 Lyra Personal Index/20-29 Sysadmin/21 Devices/21.000 Notes/16 Conventions/16.81 File Naming Conventions.md`
+- AI Suggestions Registry: `docs/dev/ai/suggestions/rules-and-skills.md`
 
 ## Architecture & Conventions
```

---

## 6. Outstanding Approvals

1. **Gate G1 Approval (Parent Orchestrator):**
   Execute pinned pipx installation of `graphifyy==0.9.101` in user space without sudo.
2. **Gate G5 Approval (Lyra):**
   Review proposed unified context patch and authorize sync from `feat/20261030-conventions-rules-eval` into `~/.config/lyra`.
