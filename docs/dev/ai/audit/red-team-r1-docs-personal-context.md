# Red Team Audit Report: Documentation, Personal Context, Copier Template & Web (R1)
**Auditor**: Red Team Agent RT-07 (Docs, Personal Context, Copier Template & Web)
**Date**: 2026-11-18
**Evaluation Standard**: Cartesian Zero-Trust Invariant ("Unless You See It, Don't Believe It")
**Repository Root**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker`
**Assigned Scope**:
- `41.42 Whisker`: `docs/`, `mkdocs.yml`, `justfile`
- `41.41 Personal Context`: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.41 Personal Context`
- `41.38 lyra_dev_tools`: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.38 lyra_dev_tools`
- `41.28 lyra-on.top`: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.28 lyra-on.top`

---

## 1. Executive Summary & Zero-Trust Verdicts

An empirical adversarial audit was conducted across Whisker documentation, Personal Context, the Lyra Copier repository template, and the web/reverse proxy routing architecture under the Cartesian Zero-Trust Invariant. Every documentation claim, link target, security rule, secret hygiene boundary, token budget calculation, and reverse proxy punch-out specification was tested against actual files on disk, test suites, and build scripts.

| Domain / Claim | Feature Audited | Zero-Trust Verdict | Primary Vulnerability / Discrepancy |
|---|---|---|---|
| **Personal Context Deployment** | Invariant #0 deployment to live agent environment (`~/.config/lyra/`) | **REFUTED / CRITICAL DRIFT** | Invariant #0 is present in the `41.41 Personal Context` repository, but completely absent from live `/home/lyra/.config/lyra/`. `just check` fails with 27 errors across all 7 agent runtimes. |
| **Context Token Budget** | `CORE-ALWAYS.md` token ceiling (<1200 tokens via `just check-core`) | **REFUTED / HIGH FRAGILITY** | `CORE-ALWAYS.md` consumes 1198/1200 tokens (4791 characters, 99.83% of budget). A 9-character addition fails CI. Heuristic divides characters by 4 rather than measuring actual tokenizer output. |
| **Copier Template Bump Script** | Version freeze automation in `41.38 lyra_dev_tools` (`bump.py`) | **REFUTED / CRITICAL DATA LOSS** | `reset_unreleased_dev` unlinks (deletes) all specification files under `docs/version/unreleased/dev/`, destroying all active specs and breaking `mkdocs.yml` navigation completely. |
| **Copier Template Linting** | Scaffolding linting recipe in `justfile.jinja` | **REFUTED / LINT MASKING** | `just lint` redirects all output to `/dev/null` and appends `|| true` to `black`, `nio`, and `ruff`, guaranteeing exit code 0 even on fatal syntax, type, and lint failures. |
| **Authentik SSO & Punch-Outs** | Specification Q5.01 SSO protection & API punch-out routing | **REFUTED / PHANTOM SPECIFICATION** | Claim that all self-hosted services are fronted by Authentik with `/api/*`, `/remote.php/dav/*`, `/ocs/*` punch-outs is entirely unimplemented in `41.28 lyra-on.top`. Zero proxy rules exist. |
| **Whisker Documentation Links** | Internal Markdown reference resolution during `just docs` | **REFUTED / BROKEN LINKS** | Navigable docs contain 3 broken links (`dev/specifications/README.md` and phantom interview followup `001.md`). `mkdocs.yml` suppresses errors via `unrecognized_links: warn`. |
| **Documentation Assets** | Stylesheet and script hygiene in `mkdocs.yml` and `docs/` | **REFUTED / MISSING ASSET & POLLUTION** | `mkdocs.yml` specifies `stylesheets/extra.css`, which does not exist in `docs/stylesheets/`. `just docs` hacks around this post-build. `docs/.obsidian/` contains JavaScript and CSS files. |
| **Git Tracking of Build Output** | Ignored build directory status (`site/`) | **REFUTED / TRACKED ARTIFACTS** | `.gitignore` line 349 contains `!site/`, overriding line 248 `/site`. The entire compiled HTML site distribution is tracked and committed in git. |
| **Upload Watcher Secrets** | Secret handling in `scripts/ai/watch-whisker-upload.sh` | **CONFIRMED / CODE HYGIENE FLAW** | `OPENWEBUI_HOST` and `OPENWEBUI_API_KEY` are read from environment and the file is gitignored. However, hardcoded database UUIDs violate the Generics First invariant. |
| **Personal Context Test Suite** | Automated verification gate in `41.41 Personal Context` | **CONFIRMED / TEST PASS** | `just test` passes 100% (11/11 skills pass with score >= 80, anti-slop scan clean, 22/22 pytest cases pass). |

---

## 2. In-Depth Adversarial Findings

### Finding DC-01: Critical Deployment Drift: Invariant #0 Completely Absent from Live `~/.config/lyra/`
- **Severity**: Critical (Deployment Failure / Stale Agent Governance)
- **Affected Files**:
  - `/home/lyra/.config/lyra/CORE-ALWAYS.md` (lines 15-24)
  - `/home/lyra/.config/lyra/AGENTS.md` (lines 83-100)
  - `/home/lyra/.config/lyra/CONTEXT.md` (lines 50-60)
  - Source repo: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.41 Personal Context`
- **Vulnerability Mechanism**:
  CLAUDE.md commands all agents at session startup: "read `/home/lyra/.config/lyra/CONTEXT.md` then `/home/lyra/.config/lyra/AGENTS.md`".
  In the repository `41.41 Personal Context`, Invariant #0 ("Cartesian Zero-Trust Invariant ('Unless You See It, Don't Believe It')") was codified into `CORE-ALWAYS.md:17`, `AGENTS.md:85`, and `CONTEXT.md:54`.
  However, `scripts/deploy.sh deploy` was never executed after this commit.
  Empirical inspection of the deployed live environment `/home/lyra/.config/lyra/` reveals that Invariant #0 is completely absent:
  ```bash
  grep -in "Cartesian Zero-Trust" /home/lyra/.config/lyra/*.md
  # Returns exit code 1 (0 matches)
  ```
  In `/home/lyra/.config/lyra/CORE-ALWAYS.md`, line 17 begins directly with `1. Input Safety`, omitting Invariant 0 entirely.
  In `/home/lyra/.config/lyra/AGENTS.md`, line 85 begins directly with `### Agent input safety`, omitting Invariant 0 entirely.
- **Reproduction Command**:
  ```bash
  cd "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.41 Personal Context"
  just check
  ```
- **Observed Output**:
  ```
  Checking /home/lyra/.config/lyra against /home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.41 Personal Context
    ! DRIFT: CONTEXT.md differs (source vs deployed)
    ! DRIFT: AGENTS.md differs (source vs deployed)
    ! DRIFT: CORE-ALWAYS.md differs (source vs deployed)
    ! DRIFT: skills/agent-handoff/SKILL.md mirror differs from source
    ! not deployed to mirror: skills/grill-me/SKILL.md
    ! not deployed to mirror: skills/state-machine-refactor/SKILL.md
    ! DRIFT: claude-code skill agent-handoff differs from source
    ! claude-code: skill grill-me not installed
    ! claude-code: skill state-machine-refactor not installed
    ... (drift across codex, gemini-cli, kiro, opencode, universal-agents, antigravity)
  27 problem(s) found.
  error: recipe `check` failed on line 15 with exit code 1
  ```
- **Refutation Analysis**:
  Any claim that AI agents operate under the Cartesian Zero-Trust invariant globally is refuted. Because live agent sessions read from `~/.config/lyra/`, every agent spawned in this environment receives stale instructions lacking Invariant #0, lacks access to newly added skills (`grill-me`, `state-machine-refactor`), and operates with un-synchronized instructions.

---

### Finding DC-02: High Token Overflow Risk: `CORE-ALWAYS.md` at 99.83% of Token Budget
- **Severity**: High (CI/CD Fragility / Context Overflow Risk)
- **Affected Files**:
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.41 Personal Context/CORE-ALWAYS.md`
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.41 Personal Context/justfile` (lines 53-55)
- **Vulnerability Mechanism**:
  The budget gate in `justfile` is defined as:
  ```bash
  python3 -c "import sys; n = len(open('CORE-ALWAYS.md', encoding='utf-8').read()); t = -(-n // 4); print(f'CORE-ALWAYS.md ~{t}/1200 tokens ({n} chars)'); sys.exit(t > 1200)"
  ```
  Current file metrics:
  - File size: 4791 characters
  - Word count: 625 words
  - Token estimate (`-(-4791 // 4)`): 1198 tokens
  - Remaining headroom: 2 tokens (9 characters, or 4800 - 4791)
- **Reproduction Command**:
  ```bash
  cd "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.41 Personal Context"
  just check-core
  ```
- **Observed Output**:
  ```
  CORE-ALWAYS.md ~1198/1200 tokens (4791 chars)
  ```
- **Refutation Analysis**:
  The token check is in a state of extreme fragility. Adding 9 characters (such as clarifying a path or adding a bullet point) will immediately fail `just check-core` and cause `just test` to fail.
  Furthermore, the heuristic estimation (`-(-n // 4)`) is fundamentally flawed: 625 words in standard English prose corresponds to approximately 812 tokens in cl100k or Claude tokenizers. The character-based ceiling treats every 4 characters (including whitespace and markdown formatting) as a token, penalizing markdown indentation and headings rather than semantic content.

---

### Finding DC-03: Critical Data Loss Bug in `lyra_dev_tools` Bump Script (`bump.py`)
- **Severity**: Critical (CWE-404: Uncontrolled Resource Consumption / Data Loss)
- **Affected Files**:
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.38 lyra_dev_tools/template/dev/scripts/py/bump.py` (lines 85-100, 152-154)
  - Copied to `41.42 Whisker/dev/scripts/py/bump.py` (function at line 85, call at line 153)
- **Vulnerability Mechanism**:
  In `bump.py`, the function `reset_unreleased_dev` is executed whenever a version bump occurs:
  ```python
  def reset_unreleased_dev(dev_dir: Path) -> list[str]:
      """Reset docs/version/unreleased/dev/ for next development cycle while maintaining subfolder structure."""
      removed_files: list[str] = []
      if not dev_dir.exists() or not dev_dir.is_dir():
          return removed_files
      for item in list(dev_dir.rglob("*")):
          if item.is_file():
              if item.name == ".gitkeep":
                  continue
              removed_files.append(str(item))
              item.unlink()
      for root, dirs, files in os.walk(dev_dir):
          dir_path = Path(root)
          if not any(dir_path.iterdir()):
              (dir_path / ".gitkeep").touch()
      return removed_files
  ```
  In lines 152-153:
  ```python
  if unreleased_dev.exists() and unreleased_dev.is_dir():
      reset_unreleased_dev(unreleased_dev)
  ```
- **Adversarial Exploitation / Impact**:
  In Whisker and all repos generated from this template, canonical live specifications live in `docs/version/unreleased/dev/specifications/` (`MASTER-SPEC.md`, `sync-and-storage.md`, `whiskerfleet-and-hosts.md`, `design-system-m3.md`, etc.).
  If an operator runs `just bump patch` (or `python dev/scripts/py/bump.py patch`), `reset_unreleased_dev` recursively deletes every single active markdown specification in `docs/version/unreleased/dev/`!
  After the bump, all specification files are gone, replaced by empty folders containing only `.gitkeep`.
  Because `mkdocs.yml` nav is hardcoded to paths such as `version/unreleased/dev/specifications/MASTER-SPEC.md`, the nav entries for those files dangle. MkDocs reports each missing nav target as a warning, so the build may still succeed and hide the loss unless `strict` mode is enabled. The number of affected entries was not counted in this audit.
- **Proof via Dry Run**:
  ```bash
  python dev/scripts/py/bump.py --dry-run patch
  ```
  Output confirms: `[DRY-RUN] Would reset .../docs/version/unreleased/dev while maintaining subfolder structure`.

---

### Finding DC-04: High / Insecure Scaffolding: `justfile.jinja` Silences and Masks All Lint Errors
- **Severity**: High (Silent Failure / Quality Gate Bypass)
- **Affected Files**:
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.38 lyra_dev_tools/template/justfile.jinja` (lines 12-29)
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/justfile` (lines 12-23)
- **Vulnerability Mechanism**:
  The linting recipe in `justfile.jinja` is scaffolded as follows:
  ```just
  [private]
  black:
      @ uv run black -q src tests > /dev/null 2>&1 || true

  [private]
  nio:
      @ uv run no-implicit-optional src tests 2>/dev/null || true

  [private]
  ruff:
      @ uv run ruff check --fix --exit-zero src tests 2>/dev/null || true

  lint:
      @ just black
      @ just nio
      @ just ruff
  ```
- **Adversarial Exploitation / Impact**:
  1. `black` output is redirected to `/dev/null` and followed by `|| true`.
  2. `no-implicit-optional` output is redirected to `/dev/null` and followed by `|| true`.
  3. `ruff` uses `--exit-zero` and is followed by `|| true`.
  As a direct result, `just lint` ALWAYS returns exit code 0. Even if a developer or agent introduces catastrophic syntax errors, unparseable Python ASTs, type errors, or security violations, `just lint` succeeds silently without printing a single error or warning.
  This creates a false assurance of code quality and allows broken code to pass unchecked into version control.

---

### Finding DC-05: High / Architectural Refutation: Authentik SSO & Reverse Proxy Punch-Outs Are Phantom Specifications
- **Severity**: High (Specification Non-Conformance / Unimplemented Security Boundary)
- **Affected Files**:
  - `41.42 Whisker`: `docs/dev/ai/specification-interviews/005-complete-archive.md` (lines 62-65), `docs/dev/ai/condom/layer-0/020-mega-dump-2026-11-18.md` (lines 62-65). The file `docs/version/unreleased/dev/specifications/security-verma-and-web.md` (lines 19-22) does not contain the Q5.01 punch-out text. It only states that admin UIs sit behind Authentik and that non-HTTP ports are restricted to NetBird and LAN.
  - `41.28 lyra-on.top`: `wrangler.toml`, `worker/main.py`, `src/api/middlewares/auth.py`
- **Vulnerability Mechanism**:
  Whisker Specification Q5.01 explicitly asserts:
  "Q5.01: Authentik SSO & API Punch-Outs
  - All internal self-hosted services are fronted by Authentik SSO (`https://authentik.lyra-on.top`).
  - Reverse proxies punch out only native programmatic and DAV endpoints that enforce their own token or Bearer authentication (`/api/*`, `/remote.php/dav/*`, `/ocs/*`)."
- **Empirical Refutation**:
  1. `41.28 lyra-on.top` is deployed as a static site directly on Cloudflare Workers Static Assets (`wrangler.toml` pointing to `./dist`).
  2. The API worker (`worker/main.py`) routes `api.lyra-on.top/*` on Cloudflare Workers.
  3. Neither `41.28 lyra-on.top` nor any software project repository contains reverse proxy configuration files (no Caddyfile, Nginx config, Traefik dynamic rules, or Cloudflare WAF/Transform rules) implementing the `/api/*`, `/remote.php/dav/*`, or `/ocs/*` punch-out logic.
  4. In `41.28 lyra-on.top/src/api/middlewares/auth.py`, authentication is handled by a legacy cookie JWT parser verifying `ENV_VARS["JWT_SECRET"]` rather than Authentik forward-auth or OIDC tokens.
  5. The WebDAV punch-out targets (`/remote.php/dav/*` and `/ocs/*`) belong to Nextcloud/ownCloud instances hosted on internal server storage (`ckn-omv-main`), not `lyra-on.top`.
- **Security Implications**:
  Because punch-out rules are not codified or version-controlled in software repositories, edge proxy rules are maintained out-of-band on edge nodes. If a reverse proxy unconditionally punches out `/api/*` to bypass Authentik SSO without verifying that downstream backend microservices strictly enforce Bearer authentication on every sub-route, unauthenticated external requests bypass the SSO perimeter entirely.

---

### Finding DC-06: Medium Broken Documentation Links & Error Suppression in `mkdocs.yml`
- **Severity**: Medium (Broken Hyperlinks / Masked Build Failures)
- **Affected Files**:
  - `docs/dev/README.md` (line 7)
  - `docs/version/unreleased/dev/specifications/archive/architecture.md` (lines 5, 221)
  - `mkdocs.yml` (lines 83-86)
- **Vulnerability Mechanism**:
  When compiling documentation with `just docs` (`uv run mkdocs build`), the build emits 3 broken link warnings:
  ```
  WARNING -  Doc file 'dev/README.md' contains a link 'specifications/README.md', but the target 'dev/specifications/README.md' is not found among documentation files.
  WARNING -  Doc file 'version/unreleased/dev/specifications/archive/architecture.md' contains a link '../../../../../dev/ai/specification-interviews/001/followups/001.md', but the target 'dev/ai/specification-interviews/001/followups/001.md' is not found among documentation files.
  WARNING -  Doc file 'version/unreleased/dev/specifications/archive/architecture.md' contains a link '../../../../../dev/ai/specification-interviews/001/followups/001.md', but the target 'dev/ai/specification-interviews/001/followups/001.md' is not found among documentation files.
  ```
  Root Causes:
  1. `docs/dev/README.md` links to `specifications/README.md` expecting `docs/dev/specifications/README.md` to exist. That directory was moved to `docs/version/unreleased/dev/specifications/README.md`, leaving the index link broken.
  2. `architecture.md` links to `dev/ai/specification-interviews/001/followups/001.md`. This path does not exist on disk anywhere in the repository, and even if it existed, `dev/ai/` is excluded from MkDocs via `exclude_docs`.
  3. In `mkdocs.yml`, the validation section specifies:
     ```yaml
     validation:
       omitted_files: ignore
       unrecognized_links: warn
     ```
     Using `unrecognized_links: warn` instead of `raise` allows broken links to be silently deployed to production without failing the build.

---

### Finding DC-07: Medium Documentation Asset Hygiene Deficiencies: Missing Stylesheet & Committed Build Artifacts
- **Severity**: Medium (Broken Direct Builds & Git Repository Bloat)
- **Affected Files**:
  - `mkdocs.yml` (lines 22-23)
  - `justfile` (lines 48-56)
  - `.gitignore` (lines 248, 349)
  - `docs/.obsidian/plugins/`
- **Vulnerability Mechanism**:
  1. **Missing Stylesheet in `docs/`**: `mkdocs.yml` declares:
     ```yaml
     extra_css:
       - stylesheets/extra.css
     ```
     MkDocs requires `stylesheets/extra.css` to reside inside `docs_dir` (`docs/stylesheets/extra.css`). That file does not exist. Instead, `just docs` contains a hack:
     ```just
     uv run mkdocs build -d site/
     @mkdir -p site/stylesheets
     cp dev/templates/mkdocs/stylesheets/extra.css site/stylesheets/extra.css
     ```
     If anyone runs `mkdocs build` or `mkdocs serve` directly without `just docs`, the stylesheet is missing and the site renders without customized Material styling.
  2. **Committed Build Artifacts (`site/`)**:
     In `.gitignore`, line 248 contains `/site`. However, line 349 contains `!site/`.
     Consequently, git tracks all generated HTML, JS, search indexes, and CSS files in `site/` (over 100 generated files). The repository carries compiled build artifacts in version control, leading to frequent merge conflicts and repository bloat.
  3. **Non-Documentation Files in `docs/`**:
     Inside `docs/.obsidian/plugins/`:
     - `docs/.obsidian/plugins/automatic-table-of-contents/main.js`
     - `docs/.obsidian/plugins/obsidian-qrcode-plugin/main.js`
     - `docs/.obsidian/plugins/obsidian-qrcode-plugin/styles.css`
     JavaScript executables and CSS live inside the `docs/` root directory.

---

### Finding DC-08: Low / Medium Copier Template Scaffolding Omissions
- **Severity**: Medium (Propagated Architectural Defects)
- **Affected Files**:
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.38 lyra_dev_tools/template/mkdocs.yml.jinja`
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.38 lyra_dev_tools/template/.gitignore`
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.38 lyra_dev_tools/template/docs/dev/README.md.jinja`
- **Vulnerability Mechanism**:
  The Copier template in `41.38 lyra_dev_tools` propagates multiple structural defects to every scaffolded project:
  1. `template/mkdocs.yml.jinja` does not include `exclude_docs: dev/ai/`. Any agent prompt scratchpad or condom files created in newly generated repositories are included in public documentation builds by default.
  2. `template/mkdocs.yml.jinja` declares `extra_css: - stylesheets/extra.css`, but `template/docs/stylesheets/extra.css` is absent.
  3. `template/.gitignore` explicitly unignores `/site/` on lines 45-46 and line 339 (`!/site/`, `!site/`), forcing every new project to track build artifacts in git.
  4. `template/docs/dev/README.md.jinja` contains the broken relative link `specifications/README.md` pointing to `docs/dev/specifications/README.md`.
  5. `41.38 lyra_dev_tools` has no root `pyproject.toml`, no root `justfile`, and zero automated test cases (`nodeids: []`).

---

### Finding DC-09: Low Code Hygiene: OpenWebUI Watcher Hardcodes Specific Entity UUIDs
- **Severity**: Low (Rule Invariance / Generics First Violation)
- **Affected Files**:
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.41 Personal Context/scripts/ai/watch-whisker-upload.sh` (lines 19-21)
- **Vulnerability Mechanism**:
  `watch-whisker-upload.sh` correctly reads sensitive credentials from environment variables:
  ```bash
  if [ -z "${OPENWEBUI_HOST:-}" ]; then exit 1; fi
  if [ -z "${OPENWEBUI_API_KEY:-}" ]; then exit 1; fi
  ```
  The script is listed in `.gitignore` (line 167) and no active or historical secrets were committed.
  However, lines 19-20 hardcode environment-specific UUIDs:
  ```bash
  FILE_ID="${FILE_ID:-f5c525ae-c5cd-413c-951c-d0b82fb44c66}"
  KB_ID="e3322af6-3c01-45b6-ae43-243e1cd4bac2"
  ```
  Hardcoding database IDs directly in utility scripts violates the "Generics First, Specifics Second" invariant codified in `CORE-ALWAYS.md` and `CONTEXT.md`.
  Additionally, the script runs an unbounded `while true; do ... sleep 5; done` loop without a circuit breaker or timeout.

---

## 3. Remediation Roadmap

The following prioritized remediation actions are recommended to restore documentation integrity, align context deployment, and fix scaffolding bugs:

1. **Deploy Personal Context Immediately (Priority 1 - Critical)**:
   Run `scripts/deploy.sh deploy` in `41.41 Personal Context` to synchronize `CORE-ALWAYS.md`, `CONTEXT.md`, `AGENTS.md`, and missing agent skills (`grill-me`, `state-machine-refactor`) to `/home/lyra/.config/lyra/` and all agent runtimes.
2. **Defuse `bump.py` Specification Deletion (Priority 1 - Critical)**:
   In `41.38 lyra_dev_tools/template/dev/scripts/py/bump.py` and `41.42 Whisker/dev/scripts/py/bump.py`, remove `reset_unreleased_dev(unreleased_dev)`. Never delete active specification directories during SemVer bumps.
3. **Fix Scaffolding Linting in `justfile.jinja` (Priority 2 - High)**:
   In `41.38 lyra_dev_tools/template/justfile.jinja` and `41.42 Whisker/justfile`, remove `> /dev/null 2>&1 || true` and `--exit-zero` from linting recipes so that lint failures return non-zero exit codes.
4. **Relax `CORE-ALWAYS.md` Heuristic Budget (Priority 2 - High)**:
   Update `check-core` in `41.41 Personal Context/justfile` to evaluate actual word/token counts or trim non-essential whitespace, raising the headroom above the razor-thin 2-token margin.
5. **Fix Documentation Links & Strict MkDocs Validation (Priority 3 - Medium)**:
   - Update `docs/dev/README.md` to point to `version/unreleased/dev/specifications/README.md`.
   - Remove or replace broken links to phantom path `001/followups/001.md` in `architecture.md`.
   - Change `unrecognized_links: warn` to `unrecognized_links: raise` in `mkdocs.yml` to fail fast on dead links.
6. **Move `extra.css` into `docs/stylesheets/` (Priority 3 - Medium)**:
   Copy `dev/templates/mkdocs/stylesheets/extra.css` to `docs/stylesheets/extra.css` so that standard `mkdocs build` and `mkdocs serve` work without custom `justfile` hacks.
7. **Ignore `site/` Distribution in Git (Priority 3 - Medium)**:
   Remove `!site/` from `.gitignore` in Whisker and `41.38 lyra_dev_tools`, and untrack compiled static files from git history.
8. **Codify Edge Reverse Proxy Configuration (Priority 3 - Medium)**:
   Implement version-controlled reverse proxy configurations (Caddyfile, Nginx config, or Cloudflare Worker routes) for Authentik SSO forward-auth and explicit `/api/*` and DAV punch-out rules.
