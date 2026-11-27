---
name: jdaml
description: Validate Johnny.Decimal directory trees and Markdown frontmatter against JDaml specifications using the external jdaml CLI tool.
metadata:
  author: Lyra Phasma
  version: 1.0.0
  tags:
    - jdaml
    - validation
    - johnny-decimal
---

# JDaml Johnny.Decimal Validation Skill

This skill details how Whisker agents invoke `jdaml` as an external CLI tool when Johnny.Decimal validation or structure linting is requested. Whisker remains completely decoupled from JDaml; zero Python code from JDaml or WhDaml lives in `whisker/src/`.

## Architecture & Decoupling Invariant

- **Strict Decoupling**: Whisker maintains zero runtime dependency on JDaml/WhDaml and embeds no JDaml Python packages. Whisker interacts with JDaml exclusively as a standalone external CLI tool or subprocess.
- **External Package Authority**: The `jdaml` tool is maintained and provided by the JDexer package (`/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer`).
- **No In-Tree Python Modules**: Never create, import, or vendor JDaml or WhDaml parser/validator Python modules inside `whisker/src/`.

## Invocation Discipline

When Johnny.Decimal validation, linting, or structural verification is requested within Whisker workflows:

### 1. Direct CLI Invocation (via PATH or uv tool)
If `jdaml` is installed in the environment or exposed on `PATH`:
```bash
jdaml validate --spec <path-to-spec-or-system-dir> [--target <target-directory>]
```

### 2. Execution via JDexer Project Environment
When running from the development workspace or referencing the canonical JDexer toolchain:
```bash
uv run --project "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer" jdaml validate --spec <path-to-spec> [--target <target-directory>]
```
Or via module execution:
```bash
uv run --project "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer" python -m jdaml validate --spec <path-to-spec> [--target <target-directory>]
```

### 3. Backward Compatibility
The legacy alias `whdaml` remains available as an entry point and module alias:
```bash
whdaml validate --spec <path-to-spec>
```

## Validation Arguments

- `--spec`, `-s`: Path to the YAML specification file (e.g. `P01.yaml`) or modular split system directory (e.g. `systems/P01`).
- `--target`, `-t`: Target directory to validate (defaults to the current working directory).
- Subcommands: `validate` and `lint` are interchangeable aliases.

## Exit Codes & Diagnostic Interpretation

- **Exit Code 0**: Validation passed cleanly (zero errors; warnings may be present for non-fatal conventions).
- **Exit Code 1**: Validation failed due to one or more errors (e.g., unauthorized file extensions, forbidden files, invalid device paths).
- **Diagnostics**:
  - `[ERROR]` indicates hard structural violations (unauthorized extensions, missing required fields).
  - `[WARNING]` indicates convention advisories (e.g., zero-padding violations like `21.30` vs `21.030`, 16.81 naming mismatches, stored derived fields in frontmatter).
