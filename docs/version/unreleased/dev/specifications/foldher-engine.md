# Specification: FoldHer Declarative Folder Hierarchy Engine

- **Status:** Ratified / Binding
- **Author:** Antigravity (foldher-architect / Sub-Agent 3)
- **Governing Sources:** Canonical Project Structure & Versioned Documentation (`~/.config/lyra/CONTEXT.md`, `~/.config/lyra/AGENTS.md`), Johnny Decimal Conventions (`16.81 File Naming Conventions.md`), Product Requirements (`docs/version/unreleased/dev/specifications/product-requirements.md`), and System Architecture (`docs/version/unreleased/dev/specifications/architecture.md`)
- **Target Systems:** FoldHer Web Service (`41.39 FoldHer`), Lyra Development Automation Tooling (`41.38 lyra_dev_tools` / `lyra project init`), and Whisker Scaffolding
- **Target Release:** Unreleased (Phase 1 Specification -> Phase 2 Core Engine Implementation)
- **Version:** 1.0.0-unreleased

---

## 1. Engine Overview and Strategic Purpose

### 1.1 Problem Statement and Context
Across the software ecosystem of personal systems (`P01`), client production infrastructures (`K11 Klik-A-Snap`), and business platforms (`R41 Raizen Systems`), maintaining structural compliance across dozens of repositories presents severe operational friction. Every first-party repository authored by Lyra Phasma requires strict structural invariance:
1. Versioned documentation pipelines (`docs/version/unreleased/dev/`, `docs/version/unreleased/api/`, `site/version/unreleased/api/`, `docs/version/<version>/`, `site/version/<version>/`).
2. Directory index documentation (mandatory `README.md` in every subfolder under `docs/` except `docs/dev/ai/`).
3. Standardized AI agent workspaces (`.agents/`, `scripts/ai/`, git-ignored `scripts/ai/tmp/`, and root `AGENTS.md`).
4. Strict non-interactive automation tools (`justfile`, `uv`-managed `.venv`, `.envrc` layout uv, `.gitignore`, and gitleaks compliance).

Historically, scaffolding new repositories or reconciling existing directories relied on manual folder creation, custom ad-hoc shell scripts, or fragile copy-pasting. This manual workflow introduces documentation drift, missing index files, broken relative links, forgotten `.gitkeep` markers, inconsistent permission bits, and elevated cognitive fatigue for neurodivergent developers (ADHD / Bipolar I).

### 1.2 Core Identity: FoldHer
**FoldHer** is a declarative, portable folder hierarchy templating engine and interactive visual design system. It codifies complete repository folder trees, file templates, POSIX permissions, symlinks, git hygiene markers, and metadata into a standardized, machine-readable JSON Schema specification (`foldher.schema.json`).

FoldHer operates as a dual-surface architecture:
1. **FoldHer Web Builder (`41.39 FoldHer`):** A SvelteKit 5 + FastAPI web application providing an interactive canvas where users graphically design folder hierarchies, inspect subtree profiles, toggle dynamic feature flags, and export portable JSON definitions or downloadable repository archives.
2. **Headless Execution CLI (`lyra project init`):** A strictly non-interactive, deterministic CLI command integrated with the Copier templating engine. The CLI parses a FoldHer schema file or preset, applies user configuration non-interactively via structured JSON answers, performs pre-flight permission and collision audits, and atomically scaffolds the project directory with comprehensive rollback guarantees.

### 1.3 Architectural Axioms
- **Axiom 1: Declarative Invariance.** A repository's directory layout and standard boilerplate must be expressed as pure declarative data (JSON/YAML), never as opaque procedural scripts. Any consumer can parse, inspect, validate, and simulate the tree without executing arbitrary code.
- **Axiom 2: Generics First, Specifics Second.** All schemas, templates, and presets must be generic by default. System identifiers (`P01`, `K11`, `R41`), personal network IP ranges (`100.86.0.0/16`), specific user paths, and credentials belong strictly in local answers, parameter overlays, or environment files. The engine logic and baseline schemas must remain 100% portable and distributable.
- **Axiom 3: Zero-Babysitting & Zero-Hanging Terminals.** In headless environments or AI agent execution loops, `lyra project init` must never hang waiting on interactive stdin readline prompts. Missing parameters must trigger immediate, structured validation failures.
- **Axiom 4: Atomic Transactions & Zero Partial Writes.** Project initialization must be transactional. If any template rendering fails, any permission is denied, or any post-init hook errors out, the engine executes an atomic rollback, returning the filesystem to its pristine pre-execution state.
- **Axiom 5: Absolute Separation of Concerns.** The schema defines *what* the directory structure and files are; Copier and Jinja2 define *how* file content is interpolated; and the FoldHer engine runtime governs *when* nodes are included, validated, and materialized.

---

## 2. JSON Schema Specification: `foldher-v1`

The FoldHer schema defines the complete declarative representation of a project hierarchy. Below is the formal JSON Schema specification adhering to Draft 2020-12 standards.

### 2.1 Formal JSON Schema Definition (`foldher.schema.json`)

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
        "name": {
          "type": "string",
          "description": "Human-readable name of the project template."
        },
        "slug": {
          "type": "string",
          "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$",
          "description": "Kebab-case identifier for the template."
        },
        "description": {
          "type": "string",
          "description": "Detailed explanation of the template scope and target application."
        },
        "version": {
          "type": "string",
          "pattern": "^(0|[1-9]\\d*)\\.(0|[1-9]\\d*)\\.(0|[1-9]\\d*)(?:-((?:0|[1-9]\\d*|\\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\\.(?:0|[1-9]\\d*|\\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?(?:\\+([0-9a-zA-Z-]+(?:\\.[0-9a-zA-Z-]+)*))?$",
          "description": "SemVer 2.0.0 version of this template."
        },
        "author": {
          "type": "string",
          "description": "Author or maintainer entity."
        },
        "tags": {
          "type": "array",
          "items": { "type": "string" },
          "description": "Categorization tags for filtering in the FoldHer UI."
        }
      }
    },
    "variables": {
      "type": "object",
      "description": "Dictionary of configurable template variables.",
      "additionalProperties": {
        "type": "object",
        "required": ["type", "description"],
        "properties": {
          "type": {
            "type": "string",
            "enum": ["string", "boolean", "integer", "number", "choice"]
          },
          "description": { "type": "string" },
          "default": {
            "type": ["string", "boolean", "number", "integer", "null"]
          },
          "choices": {
            "type": "array",
            "items": { "type": "string" },
            "description": "Allowed values when type is 'choice'."
          },
          "pattern": {
            "type": "string",
            "description": "Validation regular expression for string variables."
          },
          "secret": {
            "type": "boolean",
            "default": false,
            "description": "Marks sensitive values that must not be echoed to logs."
          }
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
          "category": {
            "type": "string",
            "enum": ["core", "tooling", "docs", "infra", "testing", "embedded"]
          }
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
          "feature_overrides": {
            "type": "object",
            "additionalProperties": { "type": "boolean" }
          },
          "variable_defaults": {
            "type": "object",
            "additionalProperties": { "type": ["string", "boolean", "number"] }
          }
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
        "pre_init": {
          "type": "array",
          "items": { "type": "string" },
          "description": "Commands to execute non-interactively before scaffolding begins."
        },
        "post_init": {
          "type": "array",
          "items": { "type": "string" },
          "description": "Commands to execute non-interactively after files are rendered."
        }
      }
    }
  },
  "$defs": {
    "node": {
      "type": "object",
      "required": ["name", "type"],
      "properties": {
        "name": {
          "type": "string",
          "description": "Filename or directory name. Supports Jinja2 parameter interpolation (e.g. {{ project_slug }})."
        },
        "type": {
          "type": "string",
          "enum": ["directory", "file", "symlink"],
          "description": "Filesystem node entity type."
        },
        "when": {
          "type": "string",
          "description": "Boolean expression evaluated against feature flags and variables. Node is pruned if false."
        },
        "permissions": {
          "type": "string",
          "pattern": "^0[0-7]{3}$",
          "description": "POSIX mode octal string (e.g. '0755', '0644'). Defaults to 0755 for dirs, 0644 for files."
        },
        "description": {
          "type": "string",
          "description": "Human documentation of this node's role within the architecture."
        },
        "children": {
          "type": "array",
          "items": { "$ref": "#/$defs/node" },
          "description": "Subordinate nodes. Only valid when type is 'directory'."
        },
        "git_keep": {
          "type": "boolean",
          "default": false,
          "description": "Automatically generates an empty .gitkeep file if the directory has no active files."
        },
        "clean_empty": {
          "type": "boolean",
          "default": false,
          "description": "Prunes the directory entirely if all child files are toggled off by feature flags."
        },
        "template_type": {
          "type": "string",
          "enum": ["raw", "jinja2", "mustache"],
          "default": "raw",
          "description": "Interpolation engine for file content. Only valid when type is 'file'."
        },
        "source": {
          "type": "string",
          "description": "Relative path to external template asset in template repository."
        },
        "content": {
          "type": "string",
          "description": "Inline text content for the file. Mutually exclusive with 'source'."
        },
        "executable": {
          "type": "boolean",
          "default": false,
          "description": "Shorthand to enforce POSIX 0755 executable permissions."
        },
        "overwrite_behavior": {
          "type": "string",
          "enum": ["overwrite", "skip", "error"],
          "default": "error",
          "description": "Action when target file already exists in output directory."
        },
        "target": {
          "type": "string",
          "description": "Link destination path. Required when type is 'symlink'."
        },
        "metadata": {
          "type": "object",
          "description": "Arbitrary key-value metadata tags (e.g. Johnny Decimal area, category)."
        }
      }
    }
  }
}
```

### 2.2 Canonical Node Model Semantics
Each node in the FoldHer tree represents an atomic filesystem entity. The engine enforces the following semantics:
- **`directory`**: Represents a folder. Must contain `children` array or have `git_keep: true`. If `clean_empty: true` and all children evaluate to inactive under the current feature flags, the directory is completely omitted from the generated filesystem.
- **`file`**: Represents a physical file. Content is sourced either from inline `content` (ideal for small configuration files like `.gitignore`, `README.md`, `.gitkeep`) or external `source` file paths within the template bundle. If `template_type` is `"jinja2"`, variables from the user configuration are rendered into the file.
- **`symlink`**: Represents a POSIX symbolic link pointing to `target`. Symlink targets can use relative paths within the project or reference absolute system tools. Relative symlinks are resolved against the symlink's containing directory.

---

## 3. Dynamic Feature-Flag Toggles

### 3.1 Standard Feature Flag Matrix
FoldHer standardizes project subtrees around modular capability flags. Rather than requiring distinct, divergent templates for every project variety, a single unified template dynamically adapts to the selected project profile:

| Feature Flag Key | Category | Default | Target Path Scaffolding | Purpose & System Invariant |
| :--- | :--- | :--- | :--- | :--- |
| `features.docs` | `docs` | `true` | `docs/`, `mkdocs.yml`, `docs/version/` | Lyra Versioned Documentation Pipeline: generates unreleased dev specifications, pdoc3 markdown output targets, and versioned snapshots. |
| `features.api` | `core` | `false` | `src/api/` or `backend/`, OpenAPI spec | FastAPI + Pydantic backend scaffolding, routing tables, and API data models. |
| `features.frontend`| `core` | `false` | `frontend/`, `src/routes/`, `vite.config`| SvelteKit 5 + Tailwind CSS v4 web client scaffolding. |
| `features.tests` | `testing` | `true` | `tests/unit/`, `tests/integration/`, `e2e/`| Automated testing harness with `pytest`, `pytest-asyncio`, and test coverage configuration. |
| `features.docker`| `infra` | `false` | `Dockerfile`, `docker-compose.yml` | Containerization definitions adhering to Komodo naming conventions (`[server]_[port]_[service]`). |
| `features.ci` | `infra` | `true` | `.github/workflows/`, Cloudflare Pages | CI/CD automation pipelines for linting (`ruff`, `mypy`), testing, and static documentation publishing. |
| `features.hardware`| `embedded`| `false` | `hardware/`, `platformio.ini`, `cad/` | Cyberdeck / Maker hardware builds: PlatformIO configuration, wiring pinouts, and 3D model Python reproduction logs. |
| `features.agent` | `tooling` | `true` | `.agents/`, `scripts/ai/`, `AGENTS.md` | AI Agent workspace hygiene: persistent scripts in `scripts/ai/`, git-ignored `scripts/ai/tmp/`, and agent interaction rules. |
| `features.just` | `tooling` | `true` | `justfile`, `dev/scripts/` | Task automation runner commands (`just lint`, `just test`, `just docs`, `just bump`). |

### 3.2 Evaluation Engine and Syntax
The `when` property on any node is evaluated against the resolved variables and feature flags. The expression syntax supports:
- Boolean literals: `true`, `false`
- Direct flag references: `features.docs`, `features.hardware`
- Variable equality and inequality: `backend_framework == "fastapi"`, `database_type != "none"`
- Logical operators: `and`, `or`, `not`
- Membership testing: `target_arch in ["x86_64", "aarch64"]`
- Grouping: `(features.api or features.frontend) and not features.hardware`

**Security Invariant:** The condition evaluation engine uses an Abstract Syntax Tree (AST) evaluator restricted strictly to boolean and comparison operations. No arbitrary Python or JavaScript `eval()` is ever permitted.

### 3.3 Subtree Pruning and Cascade Rules
1. **Inherited Discard:** If a directory node evaluates `when: false`, the entire subtree is immediately pruned from the generation tree. No evaluation of child expressions is performed.
2. **Dynamic Pruning (`clean_empty: true`):** If a directory evaluates `when: true`, but every child node inside it is pruned due to their own `when` conditions, the directory itself is pruned if `clean_empty` is set to `true`.
3. **Automatic Git Hygiene (`git_keep: true`):** Git does not track empty directories. If a directory remains empty after feature-flag pruning, and `git_keep: true`, the engine automatically injects an empty `.gitkeep` file (permissions `0644`) to guarantee the directory is tracked in Git.
4. **Isolated Nodes (`isolated: true`):** In advanced scenarios where a specific child file must survive even if its parent's standard contents are toggled off, the parent directory remains as a skeleton envelope.

### 3.4 Predefined Standard Presets
FoldHer templates define standard presets combining feature flags for rapid selection:
- **`lyra-python-service`**: `features.docs: true`, `features.api: true`, `features.tests: true`, `features.docker: true`, `features.ci: true`, `features.agent: true`, `features.just: true`, `features.hardware: false`.
- **`lyra-cyberdeck-firmware`**: `features.docs: true`, `features.hardware: true`, `features.agent: true`, `features.just: true`, `features.api: false`, `features.frontend: false`, `features.docker: false`.
- **`lyra-academic-latex`**: `features.docs: false`, `features.agent: true`, `features.just: true`, `latex_engine: "xelatex"`.
- **`lyra-cli-tool`**: `features.docs: true`, `features.tests: true`, `features.ci: true`, `features.agent: true`, `features.just: true`, `features.api: false`.

---

## 4. Headless Execution Contract for `lyra project init`

### 4.1 Non-Interactive Contract Principles
The command `lyra project init` serves as the primary automation interface for both human terminal usage and automated AI agent orchestration. To guarantee zero human babysitting and eliminate frozen agent sessions, the command adheres to the following execution contract:

```
+-----------------------------------------------------------------------------+
|                               CLI Invocation                                |
|  lyra project init --name <slug> --preset <id> --answers <file> --batch     |
+-----------------------------------------------------------------------------+
                                      |
                                      v
+-----------------------------------------------------------------------------+
|                         Phase 1: Pre-flight Audit                            |
|  - Check stdin (non-interactive / redirect /dev/null)                       |
|  - Validate answers against foldher.schema.json                             |
|  - Verify target directory write permissions and clean status               |
|  - Audit external dependencies (git, uv, copier)                            |
+-----------------------------------------------------------------------------+
                                      | Pass (Fail -> Exit 2 with JSON diagnostics)
                                      v
+-----------------------------------------------------------------------------+
|                      Phase 2: Virtual Generation & Staging                   |
|  - Evaluate feature flags and prune inactive subtrees                       |
|  - Render Jinja2 file templates into temporary scratchdir:                  |
|    temp/foldher-<transaction_id>/                                           |
|  - Compute cryptographic checksums of all rendered files                    |
+-----------------------------------------------------------------------------+
                                      | Pass (Fail -> Discard temp & Exit 1)
                                      v
+-----------------------------------------------------------------------------+
|                     Phase 3: Atomic Commitment & Journaling                 |
|  - Open transaction journal                                                 |
|  - Move staged files to target path (atomic rename or journaled copy)       |
|  - Enforce explicit POSIX permissions (chmod) and symlinks                  |
+-----------------------------------------------------------------------------+
                                      | Error -> Trigger Atomic Rollback
                                      v
+-----------------------------------------------------------------------------+
|                    Phase 4: Non-Interactive Post-Hooks                     |
|  - Run git init (if requested)                                              |
|  - Run uv sync (if requested, with strict timeout)                          |
|  - Stage explicit initial paths (NEVER git add -A or git add .)             |
+-----------------------------------------------------------------------------+
                                      |
                                      v
+-----------------------------------------------------------------------------+
|                           Structured Output Emit                            |
|  STDOUT: Pure JSON manifest payload                                         |
|  STDERR: Structured diagnostic logs                                         |
|  Exit Code: 0 (Success), 1 (Error), 2 (Validation), 3 (Conflict), 4 (Hook) |
+-----------------------------------------------------------------------------+
```

### 4.2 CLI Invocation Matrix and Options
```bash
# Standard Non-Interactive Batch Invocation
lyra project init \
  --name "whisker-frame" \
  --preset "lyra-cyberdeck-firmware" \
  --answers-file "/path/to/answers.json" \
  --target-dir "/home/lyra/systems/P01/hardware/whisker-frame" \
  --non-interactive \
  --output-format json

# Dry-run Simulation Invocation (no filesystem mutation)
lyra project init \
  --name "whisker-frame" \
  --preset "lyra-cyberdeck-firmware" \
  --answers-file "/path/to/answers.json" \
  --dry-run \
  --output-format json
```

#### CLI Flag Definitions:
- `--name <slug>`: Required. Project kebab-case name/slug. Must match regex `^[a-z0-9]+(-[a-z0-9]+)*$`.
- `--preset <preset_id>`: Optional. Predefined profile ID.
- `--answers-file <path>`: Path to a JSON or YAML file providing explicit answers to template variables and feature flags.
- `--answers-json <json_string>`: Raw JSON string providing inline answers.
- `--target-dir <path>`: Target destination directory. Defaults to `./<name>`.
- `--non-interactive` / `--batch`: Strictly disables interactive prompts. Closes stdin. If a required variable lacks a value or default, fails immediately with exit code 2.
- `--dry-run`: Runs full validation, flag evaluation, and virtual template rendering without writing any files to the target directory. Emits the generated file manifest to stdout.
- `--overwrite`: Explicitly permits overwriting existing files in target directory if node `overwrite_behavior` is `"overwrite"`. Default is strict failure on pre-existing files.
- `--output-format <text|json>`: When `json` is specified, stdout receives strictly valid JSON data. All human logs go to stderr.

### 4.3 Copier Engine Integration
FoldHer integrates with **Copier** to leverage its battle-tested Jinja2 template rendering, lifecycle hooks, and `.copier-answers.yml` state persistence for downstream template updates (`copier update`).

To enforce the non-interactive contract, the engine wraps Copier execution using the following parameters:
- `copier.run_copy(..., data=answers, defaults=True, overwrite=True, quiet=True, vcs_ref="HEAD")`
- Terminal stdin is disconnected (`sys.stdin = open(os.devnull)` during invocation) to guarantee that any unresolved Copier question triggers a deterministic `copier.errors.AnswersProviderError` rather than hanging a TTY prompt.
- Staged execution: FoldHer compiles its `foldher.schema.json` and selected feature toggles into an ephemeral Copier template overlay in `temp/foldher-copier-<uuid>/` before delegating rendering to Copier.

### 4.4 Parameter Validation and Pre-Flight Checks
Before any file mutation or template rendering, the pre-flight verification pipeline executes:
1. **Schema Integrity:** The FoldHer schema file itself is validated against `foldher.schema.json`.
2. **Answer Completeness:** Every variable declared in `variables` must have an answer provided via CLI flags, answers file, preset defaults, or variable defaults. Missing required variables halt execution immediately:
   ```json
   {
     "status": "error",
     "error_code": "MISSING_REQUIRED_VARIABLES",
     "missing_variables": ["author_email", "database_password"],
     "message": "Required variables missing in non-interactive batch mode."
   }
   ```
3. **Regex Constraint Validation:** Every variable answering a string type is validated against its `pattern` regex.
4. **Collision Audit:** If `--target-dir` exists and is non-empty, and `--overwrite` is not passed, the audit halts with exit code 3 (`TARGET_DIRECTORY_NOT_EMPTY`).
5. **Toolchain Availability:** If hooks require external tools (`git`, `uv`, `docker`), the engine checks their presence in `$PATH` before starting generation.

### 4.5 Atomic Transaction Protocol and Rollback Engine
Filesystem scaffolding involves creating dozens of folders and files. A failure halfway through (e.g., Jinja syntax error, disk space exhaustion, POSIX permission rejection) leaves a corrupted, half-initialized directory that confuses build tools and agents.

FoldHer implements a **Four-Phase Transactional Rollback Engine**:
1. **Scratchpad Staging:** All rendering occurs in an isolated scratchpad directory: `/tmp/foldher-txn-<uuid>/` (or project root `temp/foldher-txn-<uuid>/`).
2. **Transaction Journaling:** An append-only journal (`transaction.journal`) records every intended filesystem mutation:
   - `MKDIR <path> <mode>`
   - `WRITE <path> <mode> <checksum>`
   - `SYMLINK <path> -> <target>`
3. **Commit Stage:** Once all files render cleanly in scratchpad, the engine performs atomic deployment:
   - If the destination directory does not exist, `os.replace` (atomic rename) moves the scratchpad root directly to target destination on POSIX filesystems.
   - If cross-device filesystem boundaries prevent atomic rename, the engine executes journaled file copies.
4. **Rollback Trigger:** If any unhandled exception occurs during Phase 3 or during post-init hooks:
   - The engine halts forward progress immediately.
   - The rollback handler reads `transaction.journal` in reverse order.
   - All written files and created directories are unlinked and removed.
   - Any previously existing files that were backed up are restored.
   - Temporary scratchpad directories are purged.
   - A structured rollback failure summary is emitted to stderr.
   - Zero partial debris remains on disk.

### 4.6 Non-Interactive Structured Output
In `--output-format json` mode, stdout produces strictly machine-parseable JSON:

```json
{
  "status": "success",
  "project_name": "whisker-frame",
  "target_directory": "/home/lyra/systems/P01/hardware/whisker-frame",
  "preset_applied": "lyra-cyberdeck-firmware",
  "duration_ms": 284,
  "stats": {
    "directories_created": 14,
    "files_written": 29,
    "symlinks_created": 2,
    "git_keep_files_injected": 3
  },
  "manifest": [
    { "path": "docs/version/unreleased/dev/README.md", "type": "file", "permissions": "0644", "bytes": 1420 },
    { "path": "hardware/platformio.ini", "type": "file", "permissions": "0644", "bytes": 850 },
    { "path": "scripts/ai/tmp", "type": "directory", "permissions": "0755" },
    { "path": "scripts/ai/tmp/.gitkeep", "type": "file", "permissions": "0644", "bytes": 0 }
  ]
}
```

### 4.7 Standard Exit Code Matrix
| Exit Code | Identifier | Semantic Reason |
| :---: | :--- | :--- |
| `0` | `SUCCESS` | Project initialized successfully with full post-hook completion. |
| `1` | `INTERNAL_ERROR` | Unhandled internal engine failure; atomic rollback executed cleanly. |
| `2` | `VALIDATION_FAILED` | Answers missing required fields or failing regex patterns in batch mode. |
| `3` | `TARGET_CONFLICT` | Target directory exists and is non-empty without `--overwrite`. |
| `4` | `HOOK_FAILED` | Pre-init or post-init hook failed; atomic rollback executed cleanly. |

---

## 5. Web Application Interface Contract: `41.39 FoldHer`

The FoldHer Web Builder (`41.39 FoldHer`) provides a visual design interface built with **SvelteKit 5** (utilizing Svelte 5 runes `$state`, `$derived`, `$effect`) backed by a **FastAPI** backend runtime.

### 5.1 Web Application Architecture
```
+-----------------------------------------------------------------------------+
|                          FoldHer Web Client (SvelteKit 5)                   |
|  - Hierarchy Tree Canvas (drag-and-drop node reordering)                    |
|  - Feature Flag Control Panel (live toggles: docs, tests, docker, etc.)     |
|  - Node Property Inspector (permissions, template type, inline editor)      |
|  - Real-time Visual Tree Preview ($derived rune updates instantly)          |
|  - Export Modal (Download .zip, copy foldher.schema.json, copy CLI command) |
+-----------------------------------------------------------------------------+
                                      | HTTP REST / WebSocket
                                      v
+-----------------------------------------------------------------------------+
|                            FoldHer Backend (FastAPI)                        |
|  - POST /api/v1/schema/validate : Validates candidate template schemas      |
|  - POST /api/v1/tree/preview    : Simulates pruning against active flags    |
|  - POST /api/v1/bundle/generate : Renders files & streams ZIP archive        |
|  - GET  /api/v1/presets         : Lists canonical Lyra project presets      |
+-----------------------------------------------------------------------------+
```

### 5.2 API Data Contracts

#### 5.2.1 Schema Validation: `POST /api/v1/schema/validate`
- **Request Body:** Candidate FoldHer JSON object.
- **Response `200 OK`:**
  ```json
  {
    "valid": true,
    "warnings": [],
    "summary": { "nodes_count": 42, "variables_count": 5, "features_count": 8 }
  }
  ```
- **Response `422 Unprocessable Entity`:**
  ```json
  {
    "valid": false,
    "errors": [
      { "path": "tree[2].permissions", "message": "Invalid POSIX octal format. Expected '0[0-7]{3}'." }
    ]
  }
  ```

#### 5.2.2 Tree Preview: `POST /api/v1/tree/preview`
- **Request Body:**
  ```json
  {
    "schema": { ... },
    "active_features": {
      "features.docs": true,
      "features.api": true,
      "features.hardware": false
    },
    "variables": {
      "project_slug": "whisker-frame",
      "author_name": "Lyra Phasma"
    }
  }
  ```
- **Response `200 OK`:** Returns pruned and interpolated node tree ready for visualization in the SvelteKit canvas, with metadata indicating which nodes were pruned and why.

#### 5.2.3 Archive Generation: `POST /api/v1/bundle/generate`
- **Request Body:** Full valid schema + active feature flags + answers.
- **Response `200 OK`:** Binary stream (`application/zip`) containing the fully rendered project skeleton, complete with `.gitkeep` files, correct POSIX file mode bits in ZIP headers, and populated files.

### 5.3 UI/UX Design System Alignment
The FoldHer frontend adheres to Lyra's Personal Design System tokens:
- **Canvas Base:** Blurple background (`#191a28`).
- **Elevated Surfaces:** Card and node containers (`#222436`).
- **Primary Accents:** Lavender (`#ae89ff`) for active selection, focus rings, and primary action buttons.
- **Secondary Accents:** Baby pink (`#fd7da6`) for user action badges, baby blue (`#75beff`) for file nodes, and muted pastel yellow (`#ffe082`) for directory nodes.
- **Accessibility:** Strict WCAG AAA compliance on text contrast (12.4:1), minimum 44px touch targets, explicit `:focus-visible` styling, and zero un-outlined focus states.

---

## 6. Implementation Roadmap and Verification Matrix

### 6.1 Phase Traceability
- **Phase 1 (Specification Architecture - Current):** Author comprehensive FoldHer Engine specification, ratify JSON schema contract, integrate into Whisker developer documentation and navigation.
- **Phase 2 (FastAPI Core Engine & Schema Validator):** Implement Pydantic models for `foldher-v1`, AST boolean condition evaluator, and headless non-interactive generation runner in `lyra_dev_tools`.
- **Phase 3 (Copier Adapter & Atomic Rollback):** Implement ephemeral Copier template overlay generator, transactional file copy journal, and rollback recovery handlers.
- **Phase 4 (SvelteKit 5 Visual Canvas):** Build tree builder interface, dynamic rune-based preview pane, and ZIP export stream in `41.39 FoldHer`.
- **Phase 5 (CLI Integration `lyra project init`):** Wire CLI entry point, batch mode verification, and golden sample regression test suites.

### 6.2 Bounded Verification Test Cases
The FoldHer engine implementation must satisfy the following automated verification suite:

1. **TC-SCHEMA-01 (Strict Schema Compliance):** Validates valid and malformed template definitions against `foldher.schema.json`. Malformed permissions, missing required fields, or cyclic symlinks must fail with deterministic validation errors.
2. **TC-PRUNE-02 (Deterministic Feature Flag Pruning):** Tests matrix of feature flag toggles (`docs`, `hardware`, `api`). Confirms that disabled feature subtrees leave zero orphaned files or empty untracked folders.
3. **TC-GITKEEP-03 (Git Hygiene Automation):** Verifies that empty directories retained after pruning automatically receive `.gitkeep` with mode `0644`.
4. **TC-BATCH-04 (Zero-Babysitting Non-Interactive CLI):** Invokes `lyra project init --batch` with `/dev/null` redirected into stdin. Verifies that missing variables immediately exit with code 2 without hanging.
5. **TC-ROLLBACK-05 (Atomic Transaction Reversibility):** Injects synthetic failure during file rendering (e.g., read-only destination directory or invalid Jinja syntax mid-scaffold). Verifies that the atomic rollback cleanly removes all staged files and returns directory to initial state.
6. **TC-PERM-06 (POSIX Permission Preservation):** Verifies that generated executable scripts (e.g. `scripts/deploy.sh`, `justfile`) retain `0755` permissions, while standard files retain `0644`.
