# WhDaml & WhiskerDex Design (Lane C — Phase 0)

- **Date:** 2026-10-30
- **Architect:** Layer 1 Orchestrator
- **Subject:** WhDaml (YAML Structure Parser) & WhiskerDex (Johnny Decimal Tooling)
- **Governing Brief:** `docs/dev/ai/condom/layer-1/001/004.md`

---

## 1. Existing Codebase Reuse Survey (C0)

### 1.1 `41.29 JDexer`
- **Location:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer`
- **Capabilities:** Uses Python >= 3.12, `pydantic>=2.12.5`, `alltheutils>=4.0.0`. Ingests Johnny Decimal specifications from YAML (`P01.yaml`) and exports Mermaid (`.mmd`), Graphviz (`.dot`), and text outlines.
- **Assessment:** Excellent foundation for graph generation and category tree representation; will be adapted and modernized for WhiskerDex.

### 1.2 `SnapID` Paths Architecture
- **Location:** `K11 Klik-A-Snap/.../42.24.12 Backend/workspace/K11_9023_NNHS_ID_2026/config/paths.yaml`
- **Capabilities:** High-level declarative schema defining `jd_meta`, `roots` (different machines/mounts), `areas`, `categories`, `items`, and parameterized `instances` (regex format matching).
- **Assessment:** Directly inspires the declarative grammar of WhDaml.

### 1.3 Real-World ID Formats Discovered on Disk
- Standard JD: `21.204` (Category.Item)
- Prefixed 3-tier: `P01.21.204` (System.Category.Item)
- Deep 3-tier: `42.24.12` (Category.Item.SubItem)
- Extended 4-digit portfolio IDs: `9008 Cyberdeck`, `9023 NNHS ID`
- System-scoped IDs: `K11_9023_NNHS_ID_2026`
- **Requirement:** WhiskerDex schema must parse all existing variant formats without lossy coercion.

---

## 2. WhDaml Architecture & Specifications (C1)

### 2.1 Core Responsibilities
1. Parse declarative YAML tree definitions.
2. Apply feature flags (e.g. `interfaces.web: true`, `interfaces.gui: false`) to toggle nodes conditionally.
3. Validate directory trees against filesystem reality or emit scaffolding plans.
4. Output strict Pydantic model tree with line-number-aware error diagnostics.

### 2.2 Schema Example
```yaml
schema_version: "1.0.0"
flags:
  interfaces:
    cli: true
    web: false
    gui: false
nodes:
  - path: "dev/values/constants/text/cli"
    type: "dir"
    required: true
  - path: "dev/values/constants/text/web"
    type: "dir"
    condition: "flags.interfaces.web"
  - path: "dev/values/constants/text/gui"
    type: "dir"
    condition: "flags.interfaces.gui"
```

---

## 3. WhiskerDex / WDex Tooling Roadmap

1. **Validator / Linter:** Checks Markdown index files against Johnny Decimal formatting invariants.
2. **Generator:** Compiles markdown JDex nodes into navigation indexes, Mermaid graphs, and JSON feeds.
3. **Agent Feed (Phase 2):** Exposes clean, structured Johnny Decimal hierarchy to AI agent prompts to replace fragmented manual context files.
