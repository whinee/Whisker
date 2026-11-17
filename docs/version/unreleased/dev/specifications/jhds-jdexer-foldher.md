# Domain Specification 2: Hyper.Decimal (`JHdS`), `JDexer` (`jdaml`/`JDJudge`), & `FoldHer`

- **Status:** Ratified / Binding
- **Governing Interviews:** Specification Interviews 002, 003, & 004 (`1a`–`1c`, `Q4.1`–`Q4.3`, `Q3.10`–`Q3.14`, `Q4.35`, `Q4.38`–`Q4.39`), Product Requirements (`REQ-MEM-01`, `REQ-MEM-05`), and System Architecture (`architecture.md`)

---

## 1. Canonical Nomenclature & Pronunciations

- **`JHdS` ("Hyper.Decimal"):** Johnny Hyper.Decimal System — an opt-in superset of standard 2-digit Johnny.Decimal supporting unbounded ($\infty$) nesting depth with **zero** depth warnings.
- **`JDaml` (pronounced `"J-Dam"`):** Standalone YAML AST parser, schema merger, and tree validator package inside `41.29 JDexer`.
- **`WhDaml` (pronounced `"What Damn Hell"`):** Whisker-side Agent Skill (`skills/jdaml/SKILL.md`) wrapping `jdaml` CLI invocations. Zero parser logic lives in Whisker core.
- **`JDJudge`:** The deterministic linter inside `41.29 JDexer`.
- **`WhDafuq` (pronounced `"What Da Fuq"`):** The Whisker constellation's linter interface and policy runner wrapping `JDJudge`.

---

## 2. `JHdS` Grammar & Johnny.Decimal Rules

1. **Unbounded Nesting:** `SYS.AC.ID[.SUB1.SUB2...]` with arbitrary depth ($\infty$) and arbitrary numeric segment widths, inheriting the Reserved Zeroes (`00–09`) and Management (`10`) grid at every level.
2. **Explicit Cross-System Prefix Rule:**
   - Inside a known single-system context (`P01`), bare relative IDs (e.g., `21.030`) resolve to the enclosing system (`P01`).
   - Whenever cross-referencing between different systems (`P01` <-> `K11` <-> `R41` <-> `A01`), the explicit `SYS.` prefix is **mandatory** and never omitted.
3. **`+` Prefix ("Extend the End" — JD `14.21`):** Folders prefixed with `+` (e.g., `+ITEC50 Web Systems and Technologies`) follow Johnny.Decimal's official *Extend the End* specification (`johnnydecimal.com/10-19-concepts/14-advanced/14.21-extend-the-end/`), hosting a full `00–99` sub-grid inside an unnumbered domain/course container.
4. **`00.05 AI` Subfolder Numbering Law:** Per the Johnny.Decimal Handbook, items inside `00.05 AI` start at **`11`** (reserving `00–09` for standard zeros and `10` for management):
   - `11 voice-inbox` (raw & transcribed audio memos)
   - `12 memory-proposals` (quarantined WhiskerLedger proposals)
   - `13 memory-logs` (approved append-only AI memories)
   - `14 file-of-shame` (excluded errata archive)
   - `15 handoffs` (PCH & session archives)
5. **Opt-In JDex Note Pairing (`--require-jdex-notes`):** Storage-only folders without a corresponding `P01d` Markdown note are permitted by default; `JDJudge` / `WhDafuq` exposes `--require-jdex-notes` to flag unindexed storage folders when auditing.

---

## 3. Schema Privacy Overlays & Browser Guardrails

1. **Three-File Schema Split:**
   - `systems/P01/schema.yaml`: Publicly shareable non-sensitive structure.
   - `systems/P01/.private.schema.yaml`: Gitignored overlay concealing `P01.1x` (`10-19 Life Admin`, derived from Johnny Noble's paid Life Admin system), encrypted via `chezmoi` `age` when synced.
   - `systems/P01/schema.example.yaml`: Sanitized starter template for public users.
   - `JDaml` automatically deep-merges `schema.yaml` + `.private.schema.yaml` locally; `gitleaks` and pre-commit hooks block any commit containing `P01.1x`, `A01`, `K11`, or `R41` structure strings.
2. **Browser Access Policy:** Agents may use Lyra's logged-in Firefox profile and read `forum.johnnydecimal.com` plus public concept pages (`johnnydecimal.com/10-19-concepts/...`), but are strictly forbidden from accessing paid Johnny.Decimal University / workbook pages.

---

## 4. `41.39 FoldHer` Folder Templating Service & Declarative Hierarchy Engine

### 4.1 Architecture and Strategic Purpose
- **Dual-Surface Execution:**
  - **Static Web Service (`41.39 FoldHer`):** 100% static SvelteKit 5 web application hosted on Cloudflare Pages (`foldher.lyra-on.top`) with zero backend server CPU cost. Compiles folder templates into downloadable `.zip` archives **100% client-side inside the user's browser** (`fflate` / `JSZip` WebWorker), automatically placing `.gitkeep` inside empty leaf directories so OS/Git extractors preserve the tree.
  - **Headless CLI (`lyra project init`):** Non-interactive automation interface integrated with the Copier templating engine, executing atomic project scaffolding with zero-hanging terminals and transactional rollback guarantees.
- **Canonical Format:** `foldher.yaml` / `foldher.schema.json` (with optional bidirectional import/export for `JDaml` / `JHdS` schemas).
- **Core Architectural Axioms:**
  - **Axiom 1: Declarative Invariance.** Directory layout and standard boilerplate must be expressed as pure declarative data (JSON/YAML), never opaque procedural scripts. Any consumer can inspect, validate, and simulate the tree without executing arbitrary code.
  - **Axiom 2: Generics First, Specifics Second.** All schemas, templates, and presets must be generic by default. System identifiers (`P01`, `K11`, `R41`), personal network ranges (`100.86.0.0/16`), specific user paths, and credentials belong strictly in local answers, parameter overlays, or environment files.
  - **Axiom 3: Zero-Babysitting & Zero-Hanging Terminals.** In headless environments or AI agent loops, `lyra project init` must never hang waiting on interactive stdin readline prompts. Missing parameters trigger immediate structured validation failures.
  - **Axiom 4: Atomic Transactions & Zero Partial Writes.** Scaffolding is transactional. If template rendering fails, permissions are rejected, or post-init hooks fail, the rollback engine restores the filesystem to its pristine pre-execution state.
  - **Axiom 5: Absolute Separation of Concerns.** Schema defines *what* the directory structure and files are; Copier/Jinja2 define *how* file content is interpolated; and the FoldHer runtime governs *when* nodes are included, validated, and materialized.

### 4.2 JSON Schema Specification: `foldher-v1` (`foldher.schema.json`)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.lyra.personal/foldher/v1/foldher.schema.json",
  "title": "FoldHerProjectTemplate",
  "description": "Declarative, portable folder hierarchy and file templating specification for FoldHer and lyra project init.",
  "type": "object",
  "required": ["schema_version", "metadata", "variables", "features", "tree"],
  "properties": {
    "schema_version": {
      "type": "string",
      "enum": ["1.0.0"],
      "description": "FoldHer schema specification version."
    },
    "metadata": {
      "type": "object",
      "required": ["name", "slug", "description", "version"],
      "properties": {
        "name": { "type": "string", "description": "Human-readable name of the project template." },
        "slug": { "type": "string", "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$", "description": "Kebab-case identifier for the template." },
        "description": { "type": "string", "description": "Detailed explanation of template scope and application." },
        "version": { "type": "string", "description": "SemVer 2.0.0 version of this template." },
        "author": { "type": "string", "description": "Author or maintainer entity." },
        "tags": { "type": "array", "items": { "type": "string" }, "description": "Categorization tags for filtering in FoldHer UI." }
      }
    },
    "variables": {
      "type": "object",
      "description": "Dictionary of configurable template variables.",
      "additionalProperties": {
        "type": "object",
        "required": ["type", "description"],
        "properties": {
          "type": { "type": "string", "enum": ["string", "boolean", "integer", "number", "choice"] },
          "description": { "type": "string" },
          "default": { "type": ["string", "boolean", "number", "integer", "null"] },
          "choices": { "type": "array", "items": { "type": "string" } },
          "pattern": { "type": "string", "description": "Validation regular expression for string variables." },
          "secret": { "type": "boolean", "default": false, "description": "Marks sensitive values hidden from logs." }
        }
      }
    },
    "features": {
      "type": "object",
      "description": "Dynamic feature flag definitions used to toggle subtrees.",
      "additionalProperties": {
        "type": "object",
        "required": ["name", "description", "default"],
        "properties": {
          "name": { "type": "string" },
          "description": { "type": "string" },
          "default": { "type": "boolean" },
          "category": { "type": "string", "enum": ["core", "tooling", "docs", "infra", "testing", "embedded"] }
        }
      }
    },
    "presets": {
      "type": "object",
      "description": "Preconfigured bundles of feature flags and default variable values.",
      "additionalProperties": {
        "type": "object",
        "required": ["name", "description", "feature_overrides"],
        "properties": {
          "name": { "type": "string" },
          "description": { "type": "string" },
          "feature_overrides": { "type": "object", "additionalProperties": { "type": "boolean" } },
          "variable_defaults": { "type": "object", "additionalProperties": { "type": ["string", "boolean", "number"] } }
        }
      }
    },
    "tree": {
      "type": "array",
      "description": "Top-level array of filesystem nodes forming the root project directory.",
      "items": { "$ref": "#/$defs/node" }
    },
    "hooks": {
      "type": "object",
      "properties": {
        "pre_init": { "type": "array", "items": { "type": "string" } },
        "post_init": { "type": "array", "items": { "type": "string" } }
      }
    }
  },
  "$defs": {
    "node": {
      "type": "object",
      "required": ["name", "type"],
      "properties": {
        "name": { "type": "string", "description": "Filename or directory name. Supports Jinja2 parameter interpolation." },
        "type": { "type": "string", "enum": ["directory", "file", "symlink"], "description": "Filesystem node entity type." },
        "when": { "type": "string", "description": "Boolean expression evaluated against feature flags and variables." },
        "permissions": { "type": "string", "pattern": "^0[0-7]{3}$", "description": "POSIX mode octal string (e.g. '0755', '0644')." },
        "description": { "type": "string" },
        "children": { "type": "array", "items": { "$ref": "#/$defs/node" } },
        "git_keep": { "type": "boolean", "default": false, "description": "Injects .gitkeep if directory has no active files." },
        "clean_empty": { "type": "boolean", "default": false, "description": "Prunes directory if all children are toggled off." },
        "template_type": { "type": "string", "enum": ["raw", "jinja2", "mustache"], "default": "raw" },
        "source": { "type": "string", "description": "Relative path to external template asset in template repository." },
        "content": { "type": "string", "description": "Inline text content for the file." },
        "executable": { "type": "boolean", "default": false, "description": "Enforces POSIX 0755 permissions." },
        "overwrite_behavior": { "type": "string", "enum": ["overwrite", "skip", "error"], "default": "error" },
        "target": { "type": "string", "description": "Link destination path. Required when type is 'symlink'." },
        "metadata": { "type": "object" }
      }
    }
  }
}
```

### 4.3 Dynamic Feature-Flag Matrix & AST Condition Evaluator
FoldHer standardizes project subtrees around modular capability flags:

| Feature Flag Key | Category | Default | Target Path Scaffolding | Purpose & System Invariant |
| :--- | :--- | :--- | :--- | :--- |
| `features.docs` | `docs` | `true` | `docs/`, `mkdocs.yml`, `docs/version/` | Lyra Versioned Documentation Pipeline: unreleased dev specs, pdoc3 markdown, and versioned snapshots. |
| `features.api` | `core` | `false` | `src/api/` or `backend/`, OpenAPI spec | FastAPI + Pydantic backend scaffolding, routing tables, and API data models. |
| `features.frontend` | `core` | `false` | `frontend/`, `src/routes/`, `vite.config` | SvelteKit 5 + Tailwind CSS web client scaffolding. |
| `features.tests` | `testing` | `true` | `tests/unit/`, `tests/integration/`, `e2e/` | Automated testing harness with `pytest`, `pytest-asyncio`, and test coverage configuration. |
| `features.docker` | `infra` | `false` | `Dockerfile`, `docker-compose.yml` | Containerization definitions adhering to Komodo naming conventions (`[server]_[port]_[service]`). |
| `features.ci` | `infra` | `true` | `.github/workflows/`, Cloudflare Pages | CI/CD automation pipelines for linting (`ruff`, `mypy`), testing, and static documentation publishing. |
| `features.hardware` | `embedded` | `false` | `hardware/`, `platformio.ini`, `cad/` | Cyberdeck / Maker hardware builds: PlatformIO configuration, wiring pinouts, and 3D model Python reproduction logs. |
| `features.agent` | `tooling` | `true` | `.agents/`, `scripts/ai/`, `AGENTS.md` | AI Agent workspace hygiene: persistent scripts in `scripts/ai/`, git-ignored `scripts/ai/tmp/`, and agent interaction rules. |
| `features.just` | `tooling` | `true` | `justfile`, `dev/scripts/` | Task automation runner commands (`just lint`, `just test`, `just docs`, `just bump`). |

- **Condition AST Evaluator:** Evaluates `when` expressions strictly using an Abstract Syntax Tree (AST) evaluator restricted to boolean logic (`and`, `or`, `not`), comparisons (`==`, `!=`, `<`, `>`), and membership tests (`in`). Arbitrary Python/JS `eval()` is strictly prohibited.
- **Subtree Pruning Rules:**
  1. *Inherited Discard:* If a parent directory evaluates `when: false`, the entire subtree is pruned immediately.
  2. *Dynamic Pruning (`clean_empty: true`):* If all child nodes are pruned, the parent directory is pruned.
  3. *Git Hygiene (`git_keep: true`):* Retained empty directories receive an empty `.gitkeep` with mode `0644`.

### 4.4 Headless Execution Contract for `lyra project init`
The CLI command `lyra project init` provides deterministic, non-interactive execution for humans and AI agents:

1. **Phase 1: Pre-flight Audit:** Inspect stdin (non-interactive `/dev/null` redirection). Validate answers against `foldher.schema.json`. Verify target write permissions and clean status. Audit external dependencies (`git`, `uv`, `copier`). Fail fast with exit code 2 if validation fails.
2. **Phase 2: Virtual Generation & Staging:** Evaluate feature flags and prune inactive subtrees. Render Jinja2 file templates into temporary scratchpad (`temp/foldher-<uuid>/`). Compute cryptographic checksums of all rendered files.
3. **Phase 3: Atomic Commitment & Journaling:** Open transaction journal (`transaction.journal`). Move staged files to target path (atomic rename `os.replace` on POSIX, or journaled copy). Enforce explicit POSIX permissions (`chmod 0755` executable, `0644` standard) and symlinks.
4. **Phase 4: Non-Interactive Post-Hooks:** Run `git init` (if requested). Run `uv sync` (with strict timeout). Stage explicit initial paths (NEVER `git add -A` or `git add .`).
5. **Atomic Rollback Protocol:** Any error in Phase 3 or Phase 4 halts execution, reads `transaction.journal` in reverse, unlinks all created files and directories, restores backed-up originals, and purges scratchpads. Zero partial writes remain.
6. **Standard Exit Code Matrix:**
   - `0`: `SUCCESS` (Scaffolding complete).
   - `1`: `INTERNAL_ERROR` (Engine failure; rollback executed cleanly).
   - `2`: `VALIDATION_FAILED` (Missing required variables or regex mismatch in batch mode).
   - `3`: `TARGET_CONFLICT` (Target directory exists and is non-empty without `--overwrite`).
   - `4`: `HOOK_FAILED` (Pre-init or post-init hook failed; rollback executed cleanly).

### 4.5 Bounded Verification Test Cases
- **TC-SCHEMA-01 (Strict Schema Compliance):** Validates valid and malformed templates against `foldher.schema.json`. Malformed permissions, missing fields, or cyclic links must fail deterministically.
- **TC-PRUNE-02 (Deterministic Feature Flag Pruning):** Validates matrix of feature flags (`docs`, `hardware`, `api`). Confirms disabled feature subtrees leave zero orphaned files or empty untracked folders.
- **TC-GITKEEP-03 (Git Hygiene Automation):** Verifies that empty directories retained after pruning automatically receive `.gitkeep` with mode `0644`.
- **TC-BATCH-04 (Zero-Babysitting Non-Interactive CLI):** Invokes `lyra project init --batch` with `/dev/null` redirected into stdin. Verifies missing variables immediately exit with code 2 without hanging.
- **TC-ROLLBACK-05 (Atomic Transaction Reversibility):** Injects synthetic failure during file rendering. Verifies atomic rollback cleanly removes all staged files and returns directory to initial state.
- **TC-PERM-06 (POSIX Permission Preservation):** Verifies executable scripts retain `0755` permissions and standard files retain `0644`.

---

## 5. Obsidian Markdown Source of Truth & Memory Invariants (`REQ-MEM-01`, `REQ-MEM-05`)

1. **Markdown Local-First Source of Truth (`REQ-MEM-01`):**
   - The authoritative knowledge base consists strictly of human-readable Markdown files stored in the local Obsidian vault (`P01d` / `P01 Lyra Personal Index`).
   - All relational tables, full-text virtual indices (SQLite FTS5), and vector embeddings (Qdrant) are strictly ephemeral, downstream read-only caches. Any cache corruption or data loss must be 100% repairable by replaying the Markdown source files from disk.
   - Frontmatter metadata adheres to the canonical Johnny.Decimal device-keyed schema (`contracts/whiskerdex-p01-frontmatter-v1.md`).
2. **Immutable Append-Only Memory Logs & Errata Quarantine (`REQ-MEM-05`):**
   - Approved AI memories are stored as immutable, timestamped append-only Markdown logs in `00.05 AI/13 memory-logs/`.
   - Notes invalidated by human operators or identified as hallucinations must never be permanently deleted silently; instead, they are relocated to `00.05 AI/14 file-of-shame/` (or `memory/errata/file-of-shame.md`) with explicit tombstones documenting why they were superseded.
   - The indexing pipeline strictly excludes `14 file-of-shame` from vector embedding and lexical search indexing to prevent recurrence of discarded beliefs.
