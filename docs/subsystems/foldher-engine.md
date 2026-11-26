# FoldHer Template & Scaffolding Engine

FoldHer is the declarative project scaffolding, Johnny Decimal directory tree generator, and filesystem contract linter within Whisker. It enforces structural invariance, canonical naming conventions, and privacy redaction across the personal knowledge repository and software projects.

---

## 1. Architectural Purpose

Maintaining order across thousands of Johnny Decimal documentation directories requires automated structural enforcement rather than manual diligence. FoldHer provides:

1. **Declarative Tree Generation:** Transforms structured YAML schema definitions into deterministic folder structures and standard template files.
2. **Structural Invariance Linting:** Scans existing filesystem hierarchies to flag rogue files, non-standard naming patterns, and missing index files.
3. **Frontmatter Validation:** Asserts that all markdown documents contain valid YAML frontmatter conforming to Pydantic schemas.
4. **Privacy Export Overlays:** Strips personal system identifiers, internal IP ranges, and private notes when exporting templates for public or team sharing.

---

## 2. Johnny Decimal Structure & Formatting Contracts

FoldHer enforces strict formatting rules for Johnny Decimal categories and item numbers:

### 2.1 Category Format (`AC-BC`)
- **Range:** `00` to `99`, partitioned into 10 major areas.
- **Naming Rule:** Exactly two digits, a space, and a human-readable title in title case.
- **Example:** `40-49 Hardware and Software/41 Software Projects`

### 2.2 Item Format (`AC.BC`)
- **Notation:** Category number, a literal dot, and a two-digit item sequence.
- **Example:** `41.42 Whisker`

### 2.3 Directory Tree Scaffolding Schema
FoldHer schemas are defined in YAML manifests:

```yaml
version: "1.0"
category: "41"
title: "Software Projects"
items:
  - id: "41.42"
    name: "Whisker"
    subfolders:
      - "docs"
      - "docs/dev"
      - "docs/guides"
      - "docs/subsystems"
      - "deploy"
      - "scripts"
      - "tests"
    required_files:
      - path: "README.md"
        template: "project-readme.md.j2"
      - path: "AGENTS.md"
        template: "agents-rule.md.j2"
      - path: "mkdocs.yml"
        template: "mkdocs.yml.j2"
```

---

## 3. Markdown Frontmatter Validation

Every markdown specification managed by FoldHer must begin with a structured YAML frontmatter block:

```yaml
---
title: "FoldHer Template & Scaffolding Engine"
description: "Declarative project scaffolding and Johnny Decimal directory tree generator."
system_id: "SYS01"
jdex_category: "41.42"
created_at: "2026-11-20"
updated_at: "2026-11-26"
privacy_scope: "internal"
tags:
  - scaffolding
  - johnny-decimal
  - linting
---
```

### Frontmatter Schema Rules:
- `title`: Short string (under 80 characters).
- `description`: Single sentence summary.
- `system_id`: Generic or tenant system identifier.
- `jdex_category`: Matching the parent Johnny Decimal numbering.
- `privacy_scope`: Enum (`public`, `internal`, `confidential`, `private`).

---

## 4. Privacy Overlays & Redaction Pipeline

When sharing a Johnny Decimal category or exporting project templates to public repositories, FoldHer runs an automated privacy filter:

1. **System ID Anonymization:** Replaces personal identifiers (e.g. `P01`) with generic placeholders (`SYS01`).
2. **Network Sanitization:** Masks private RFC 1918 subnets (e.g. `10.0.0.x`) and Tailscale mesh subnets (`100.86.0.0/16`) with documentation CIDR blocks (`192.0.2.0/24`).
3. **Private File Stripping:** Drops files marked with frontmatter `privacy_scope: private` or matching `.private.*` file patterns.

---

## 5. Command-Line Interface (CLI) Usage

FoldHer is invoked directly via the `whisker` CLI binary:

```bash
# Scaffold a new Johnny Decimal project item from a schema:
whisker foldher scaffold --manifest schemas/software-project.yaml --target-dir "/srv/whisker/knowledge/41.43"

# Lint an existing directory tree for structural conformance:
whisker foldher lint /srv/whisker/knowledge/41.42

# Export a sanitized template with privacy overlays applied:
whisker foldher export --source /srv/whisker/knowledge/41.42 --output /tmp/whisker-template --sanitize
```
