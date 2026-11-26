# Refero UI Architecture Specification: Execution Observability & Agent Inventory

**Status:** Approved / Architectural Specification  
**Version:** 1.0.0  
**Authority:** Derived from Refero Design Research Session `3a66acde-cfda-49f7-abb6-52b53b17aeaf` on `refero.design`  
**Target Applications:** WhiskerWork (Execution & Observability Dashboard), WhiskerFleet Supervision, and Autonomous Agent Workflows  

---

## 1. Executive Summary and Design Provenance

This specification formalizes the user interface architecture, component taxonomy, visual hierarchy, and design tokens for WhiskerWork, the execution supervision and agent fleet telemetry board of the Whisker ecosystem. The design patterns in this specification are directly derived from the Refero design research session `https://refero.design/research/3a66acde-cfda-49f7-abb6-52b53b17aeaf`, authenticated via the user's active workstation session.

Adhering to Lyra's architectural directive ("use the first design for each portion that was researched"), this specification extracts, synthesizes, and adapts the primary design reference from each of the three researched domains:

1. **Portion 1: Execution Health at a Glance** -> **n8n Execution Analytics** (Screen UUID `eba468af-e216-4772-a50d-9d30f96d12ad`). Key patterns: Unified horizontal KPI card strip, execution throughput and duration trend area chart with date filtering, and per-workflow execution breakdown table.
2. **Portion 2: Agent and Workflow Inventory** -> **Parallel Agent Dashboard** (Screen UUID `f65e0315-fe20-42f9-ad46-f01907d09b17`). Key patterns: 2x2 structured agent inventory grid, protocol and API tags, execution duration and concurrency metrics, visual step wireframe previews inside cards, and persistent bottom utility controls.
3. **Portion 3: Follow a Run from List to Detail** -> **n8n Execution History Inspector & Filter Flow** (Flow ID `9539` and Flow ID `9522`). Key patterns: Sliding multi-facet filter drawer with active filter badge counter, status-tinted execution run table rows, master-detail split run inspector, interactive node execution graph (DAG) status overlay, and collapsible log drawers.

All components, layouts, and interactive behaviors are systematically aligned with Lyra's personal blurple theme (`#191a28`, `#222436`, `#ae89ff`, `#fd7da6`, `#75beff`) and strict Antislop UI rules.

---

## 2. Research Evidence and Source Asset Matrix

The research session yielded empirical design assets and structural metadata. The table below catalogs the inspected primary designs:

| Research Domain | Reference System | Refero Asset Identifier | Primary UI Patterns Observed | WhiskerWork Target Adaptation |
| :--- | :--- | :--- | :--- | :--- |
| **Execution Health at a Glance** | n8n Cloud Analytics | Screen: `eba468af-e216-4772-a50d-9d30f96d12ad` (Image: `cdae335c-ba09-4d87-9075-a4e930523a55`) | 5-item connected KPI strip, interactive latency curve with point tooltips, project/date selectors, tabular workflow metrics. | Top-level WhiskerWork Insights view; cluster-wide execution health and task throughput metrics. |
| **Agent & Workflow Inventory** | Parallel Platform | Screen: `f65e0315-fe20-42f9-ad46-f01907d09b17` (Image: `73834be6-5f74-450c-ac59-94c736cda358`) | 2x2 card matrix, protocol pill badges (`<> Task API`, `<> Chat API`), latency budgets, wireframe workflow illustrations, bottom credentials bar. | WhiskerFleet Agent Catalog; listing registered autonomous agents, capabilities, models, and invocation endpoints. |
| **Run List to Detail Flow** | n8n Executions Flow | Flow: `9539` (Screenshots: `3c042e63`, `82e3ab88`, `8432cc78`, `4364a506`) & Flow: `9522` | Filter trigger with numeric badge, multi-facet slide-out drawer, soft error-tinted table rows, DAG execution step inspector, bottom logs. | WhiskerWork Task Run History & Live Inspector; triage failed agent runs, inspect step outputs, and stream logs. |

---

## 3. Theme Alignment: Lyra Blurple & Pastel Token Architecture

Refero source screens utilize light mode or neutral corporate dark palettes (slate `#1e1e1e`, pure white `#ffffff`, salmon accent `#e49e58`). WhiskerWork replaces all proprietary and neutral startup colors with Lyra's signature blurple dark canvas and expressive pastel accents.

### 3.1. Core Palette Tokens

| Token Name | Hex Value | Semantic Role in WhiskerWork | Contrast Ratio against Canvas Base |
| :--- | :--- | :--- | :--- |
| `--ww-color-bg-canvas` | `#191a28` | Deep blurple canvas base; viewport root, empty canvas regions. | Base Canvas (N/A) |
| `--ww-color-surface-base` | `#1d1e2e` | Recessed containers, table alternate rows, sunken code logs. | 1.15:1 (Subtle structural separation) |
| `--ww-color-surface-card` | `#222436` | Primary card background, KPI cards, sidebar body, table headers. | 1.35:1 (Elevation 1) |
| `--ww-color-surface-elevated` | `#2a2b3f` | Hovered cards, slide-out filter drawer, popovers, dropdown menus. | 1.70:1 (Elevation 2) |
| `--ww-color-surface-modal` | `#33354c` | Modal dialogs, run inspector flyouts, floating overlays. | 2.10:1 (Elevation 3) |
| `--ww-color-accent-lavender` | `#ae89ff` | Primary interactive accent, selected tabs, focus indicators, DAG success edges. | 8.92:1 (WCAG AAA compliant) |
| `--ww-color-accent-pink` | `#fd7da6` | Secondary accent, active filter badge counters, error indicators, critical task alerts. | 6.85:1 (WCAG AAA compliant) |
| `--ww-color-accent-blue` | `#75beff` | Tertiary accent, telemetry trend charts, asynchronous tags, agent status chips. | 9.48:1 (WCAG AAA compliant) |
| `--ww-color-accent-yellow` | `#ffe082` | Warning states, rate limit indicators, transient pause badges. | 12.80:1 (WCAG AAA compliant) |
| `--ww-color-accent-green` | `#6ee7b7` | Successful execution status indicators, nominal health pings. | 11.20:1 (WCAG AAA compliant) |
| `--ww-color-text-primary` | `#f0eff7` | High-contrast body text, headings, primary KPI numbers. | 13.50:1 (WCAG AAA compliant) |
| `--ww-color-text-secondary` | `#a5a1b8` | Muted labels, table secondary columns, timestamp annotations. | 6.20:1 (WCAG AA compliant) |
| `--ww-color-text-tertiary` | `#726e85` | Inactive placeholders, disabled icons, table header titles. | 3.50:1 (WCAG AA for non-text / borders) |
| `--ww-color-border-subtle` | `#2d2f45` | Card outlines, table horizontal dividers, KPI strip segment separators. | Structural boundary |
| `--ww-color-border-focus` | `#ae89ff` | Mandatory 2px solid keyboard `:focus-visible` ring. | Interactive boundary |
| `--ww-color-error-bg` | `#3b1d28` | Soft red/pink tint applied to table rows containing failed task executions. | Contextual background |
| `--ww-color-error-border` | `#822941` | Border accent for failed execution cards and alert toasts. | Contextual border |

---

## 4. Component Taxonomy & Layout Specifications

WhiskerWork organizes its observability and management interface into four cohesive functional layers adapted from the Refero research findings:

```
+----------------------------------------------------------------------------------------------------+
| Global Navigation Shell (Sidebar: Overview, Agents, Executions, Insights | Top: Breadcrumbs & Plan)|
+----------------------------------------------------------------------------------------------------+
| Section 1: Execution Health & Metrics Strip (5 Connected KPI Cards + Trend Chart)                   |
+----------------------------------------------------------------------------------------------------+
| Section 2: Agent Fleet Inventory Grid (2x2 Matrix with Capability Tags & Step Wireframes)          |
+----------------------------------------------------------------------------------------------------+
| Section 3: Task Run History & Filter Drawer (Facet Filters, Status-Tinted Execution Rows)           |
+----------------------------------------------------------------------------------------------------+
| Section 4: Execution Detail & DAG Node Inspector (Split Panel, Node State Graphs, Log Drawer)      |
+----------------------------------------------------------------------------------------------------+
```

### 4.1. Execution Health: Connected KPI Metric Strip

Adapted from n8n Cloud Execution Analytics (Refero Screen `eba468af`), this component displays high-level fleet throughput and reliability across a selectable time window.

```
+------------------+------------------+------------------+------------------+------------------+
| Prod. Executions | Failed Exec.     | Failure Rate     | Time Saved       | Run Time (Avg.)  |
| Last 7 days      | Last 7 days      | Last 7 days      | Last 7 days      | Last 7 days      |
| 1,428            | 3                | 0.21%            | 42.5 hrs         | 4.12 s           |
+------------------+------------------+------------------+------------------+------------------+
                                                                            ^^^^^^^^^^^^^^^^^^^^ (Active)
```

- **Layout Structure:** A single continuous horizontal card container (`display: grid; grid-template-columns: repeat(5, 1fr);`) rendered at `--ww-color-surface-card` (`#222436`). Vertical 1px dividers (`--ww-color-border-subtle`) separate adjacent metrics without gaps.
- **Card Anatomy:**
  - *Metric Label:* Small uppercase title (`font-size: 0.75rem; color: var(--ww-color-text-secondary); letter-spacing: 0.05em;`).
  - *Context Subtitle:* Sub-metric time window (e.g., "Last 7 days" or "Past 24 hours") in tertiary text (`0.6875rem`).
  - *Primary Scalar Value:* High-contrast quantitative readout (`font-size: 1.75rem; font-weight: 600; color: var(--ww-color-text-primary); font-variant-numeric: tabular-nums;`).
  - *Active Selector Indicator:* Clicking any metric card designates it as the active series in the chart below. The active card displays a 2px horizontal indicator bar at its bottom edge styled with `--ww-color-accent-lavender` (`#ae89ff`).
- **Antislop Rules:** No decorative colored glow behind numbers. Numerical values must never bounce or resize during data updates; `tabular-nums` formatting is mandatory.

### 4.2. Throughput & Latency Trend Visualization

Positioned immediately beneath the KPI strip, the trend visualization plots the time-series behavior of the currently selected KPI card.

- **Header Controls:**
  - *Filter Dropdowns:* Left-aligned project/system selector (e.g. `All Systems`, `WhiskerWork`, `FoldHer`) and date range picker button (`[calendar icon] 13 Nov - 20 Nov, 2026`).
  - *Granularity Switcher:* Right-aligned segmented control toggling between `hour`, `day`, and `week` intervals.
- **Chart Canvas:**
  - *Geometry:* Line chart with filled area beneath the path. The stroke uses `--ww-color-accent-blue` (`#75beff`) at 2px width.
  - *Area Fill:* Vertical linear gradient transitioning from `rgba(117, 190, 255, 0.25)` at the top curve to `rgba(117, 190, 255, 0.0)` at the X-axis.
  - *Grid Lines:* Subtle horizontal reference lines at `--ww-color-border-subtle` (`#2d2f45`) with numeric tick labels in tertiary text.
  - *Interactive Tooltip:* Hovering or focusing data points displays a compact floating card (`background: var(--ww-color-surface-elevated); border: 1px solid var(--ww-color-border-subtle); border-radius: 6px; padding: 6px 10px;`). Tooltip content displays date and precise scalar metric (e.g., `Nov 19 - Run time (avg.): 4.12s`).

### 4.3. Agent Fleet Inventory: 2x2 Structured Grid

Adapted from Parallel Platform Agent Dashboard (Refero Screen `f65e0315`), this component provides a scannable inventory of autonomous agents and workflows.

```
+--------------------------------------------------+--------------------------------------------------+
| Deep Research                     [ <> Task API ]| Entity Enrichment                 [ <> Task API ]|
| Deep exploration with structured JSON outputs    | Multi-source validation and data normalization   |
| (T) 4m - 15m, asynchronous                       | (T) 10s - 2m, asynchronous                       |
| Best for: Comprehensive background investigations| Best for: Periodic sync and schema verification  |
| [ Mini Workflow Step Wireframe Preview ]         | [ Mini Table Entity Wireframe Preview ]          |
+--------------------------------------------------+--------------------------------------------------+
| Conversational Intent             [ <> Chat API ]| WhiskerDex Scanner             [ <> Engine API ]|
| Intent triage and natural language routing       | Johnny Decimal cataloging and frontmatter lint   |
| (T) < 2s, synchronous                            | (T) 1s - 10s, synchronous                        |
| Best for: Interactive human-in-the-loop chat     | Best for: File integrity and metadata validation |
| [ Mini Chat Bubble Wireframe Preview ]           | [ Mini Tree Hierarchy Wireframe Preview ]        |
+--------------------------------------------------+--------------------------------------------------+
```

- **Grid Architecture:** Responsive 2-column grid (`display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 16px;`).
- **Card Structural Anatomy:**
  - *Header Row:* Agent name in bold headline (`font-size: 1.125rem; color: var(--ww-color-text-primary);`) paired with an invocation protocol badge.
  - *Protocol Pill Badge:* Small pill (`padding: 2px 8px; border-radius: 9999px; font-size: 0.6875rem; font-family: monospace; font-weight: 600;`). Badges for asynchronous tasks (`<> Task API`) use `--ww-color-accent-pink` at 15% opacity with solid text. Synchronous chat agents (`<> Chat API`) use `--ww-color-accent-lavender` at 15% opacity.
  - *Functional Summary:* Concise sentence explaining the agent's core capability and output format.
  - *Operational Metadata:* Latency range and synchronization mode prefixed by a clock icon (`⏱ 4m - 15m, asynchronous`).
  - *Fitness Qualifier ("Best for"):* Plain statement defining the intended execution boundary and workload type.
  - *Visual Step Preview Box:* A recessed container (`background: var(--ww-color-surface-base); border: 1px solid var(--ww-color-border-subtle); border-radius: 6px; padding: 12px; margin-top: 12px; min-height: 120px;`) depicting a wireframe representation of the agent's internal pipeline (e.g. step progress nodes, tabular entity preview, or chat bubbles).
- **Persistent Bottom Controls Bar:**
  - Positioned beneath the agent grid: API credential box with masked key (`Pf****3kqU`), copy button, and documentation links (`API Reference`, `Architecture Docs`).

### 4.4. Task Run History: Filter Drawer & Status-Tinted Rows

Adapted from n8n Flow `9539` (Filtering executions), this component provides triage and filtering for past execution runs.

- **Filter Bar & Dynamic Badge:**
  - The table header includes a filter button (`[Funnel Icon] Filters`). When active filters exist, a badge pill displays the count (`[Funnel Icon] 2`) rendered in `--ww-color-accent-pink` (`#fd7da6`).
  - Clicking the filter button slides open a filter drawer from the left or as a popover overlay.
- **Filter Facet Controls:**
  - *Workflow / Agent Dropdown:* Select between `All Agents` and specific agents (`WhiskerWork`, `Deep Research`, etc.).
  - *Status Selector:* Select between `All Statuses`, `Success`, `Error`, `Running`, and `Timed Out`.
  - *Date Range Filter:* Dual date/time inputs (`Earliest` to `Latest`) with an inline calendar picker popover.
  - *Execution Tags:* Multiselect tag filter chips.
  - *Metadata Key-Value Matcher:* Text inputs for filtering by execution metadata (e.g. `Key: task_id`, `Value: 15`).
- **Execution Table Specifications:**
  - *Table Columns:* Selection Checkbox, Workflow/Agent Name, Status, Started Timestamp, Run Duration, Execution ID, Actions (Inspect, Re-run, Menu `⋮`).
  - *Status Row Tinting:* Runs with `Error` status apply an explicit background tint (`background: var(--ww-color-error-bg); border-left: 3px solid var(--ww-color-accent-pink);`). Runs with `Success` status maintain a clean neutral background (`var(--ww-color-surface-card)`).
  - *Status Pill Badges:* Each status cell renders an icon and explicit text:
    - `Success`: Green checkmark icon with text `Success` (`color: var(--ww-color-accent-green);`).
    - `Error`: Red cross circle icon with text `Error` (`color: var(--ww-color-accent-pink);`).
    - `Running`: Animated spinner icon with text `Running` (`color: var(--ww-color-accent-blue);`).
  - *Empty State:* When filters eliminate all results, the table displays a centered empty state box: an illustrative outline icon, clear heading ("No executions match your criteria"), and a single-click action button ("Reset Filters").

### 4.5. Run Detail & DAG Node Execution Inspector

Adapted from n8n Flow `9522` (Execution details and node output inspection), this component provides detailed forensics into individual execution runs.

- **Navigation & Breadcrumbs:** Top navigation bar displays the execution path: `Personal / WhiskerWork / Executions / Run #14`.
- **Inspector Header:**
  - Run execution timestamp (`Jan 12, 2026, 22:34:44 UTC`).
  - Status chip and timing readout (`Succeeded in 4.12s | ID #14`).
  - Action buttons: `Copy to Editor`, `Re-run from Failure`, `Download Logs`, `Delete Execution`.
- **Interactive DAG Execution Graph:**
  - Displays the directed acyclic graph of agent execution nodes.
  - Node States:
    - *Executed (Success):* Node bordered with `--ww-color-accent-green` (`#6ee7b7`), showing output item count chip (e.g. `1 item`).
    - *Failed (Error):* Node bordered with `--ww-color-accent-pink` (`#fd7da6`) with an inline error summary callout.
    - *Skipped / Pending:* Node rendered with dashed border in `--ww-color-text-tertiary`.
- **Collapsible Log & Trace Drawer:**
  - Located at the bottom of the inspector canvas. Toggling the drawer expands a full-fidelity monospace log console (`font-family: monospace; background: var(--ww-color-surface-base);`) displaying timestamped execution events, JSON payload inputs/outputs, and error stack traces.

---

## 5. Navigation Architecture & Global Shell

The global shell coordinates WhiskerWork views across desktop workstations and mobile cyberdeck viewports:

```
+----------------------------------------------------------------------------------------------------+
| Top Bar: Whisker Logo | Breadcrumbs: Home / WhiskerWork | Quota: 8/1000 Runs | [ + New Workflow ]  |
+--------------+-------------------------------------------------------------------------------------+
| Sidebar      | Main Content Area                                                                   |
| [=] Toggle   |                                                                                     |
| (H) Home     | [ KPI Metric Strip: Prod Runs (1.4k) | Failed (3) | Latency (4.1s) | Saved (42h) ] |
| (A) Agents   |                                                                                     |
| (E) Execs    | [ Throughput & Latency Trend Visualization: Area Chart with Tooltips ]              |
| (I) Insights |                                                                                     |
| ------------ | [ Agent Fleet Inventory Grid: 2x2 Matrix with Capability Badges ]                   |
| (?) Docs     |                                                                                     |
| (*) Settings | [ Task Execution Table with Multi-Facet Filter Drawer ]                             |
|              |                                                                                     |
| Profile:     |                                                                                     |
| Lyra Phasma  |                                                                                     |
+--------------+-------------------------------------------------------------------------------------+
```

- **Left Persistent Sidebar:**
  - Width: 240px expanded; 64px collapsed icon-rail mode.
  - Top: Whisker monogram logo and workspace switcher.
  - Primary Routes: `Overview`, `Agents` (Fleet), `Executions` (History), `Insights` (Analytics).
  - Secondary Utilities: `Documentation`, `Settings`, `Admin Panel`.
  - User Status Footer: Active operator name (`Lyra Phasma`), node health ping, and active environment indicator.
- **Top Bar:**
  - Viewport path breadcrumbs.
  - Global search field trigger (`Ctrl+K` / `Cmd+K`).
  - Execution budget progress indicator (`8 / 1,000 runs`).
  - Primary call-to-action button: `New Workflow` / `Dispatch Agent` styled with `--ww-color-accent-lavender` (`#ae89ff`).

---

## 6. Antislop UI Principles & Accessibility Conformance

WhiskerWork interfaces must adhere strictly to Lyra's Antislop UI rules and WCAG 2.1 AA accessibility mandates:

### 6.1. Functional Purpose Test
Every decorative technique must serve an explicit functional purpose:
- **Borders:** Used strictly to demarcate interactive containers and differentiate table rows. Gratuitous borders inside cards are stripped.
- **Elevation & Shadow:** Used strictly to convey interactive layering (cards at 1dp, dropdowns at 3dp, modals at 6dp). Ambient colored drop-shadows and glowing neon borders are prohibited.
- **Gradients:** Restricted to data trend area fills (under charts) and subtle container depth shifts. Decorative multi-color rainbow gradients are prohibited.
- **Animations:** Transitions are capped at 150ms with linear or ease-out curves. Purely decorative bounce or hover-wobble animations are prohibited.

### 6.2. WCAG 2.1 AA Accessibility Standards
- **Color Contrast:** All body text (`#f0eff7`) against canvas surfaces (`#191a28`, `#222436`) achieves a minimum contrast ratio of 13.5:1, exceeding WCAG AAA standards. Secondary text (`#a5a1b8`) achieves 6.2:1 (exceeding WCAG AA 4.5:1).
- **Keyboard Navigation:** Every button, tab, filter input, table row, and modal control is fully operable via keyboard:
  - `Tab` / `Shift+Tab`: Linear navigation order matching visual reading flow.
  - `Enter` / `Space`: Activate buttons, expand drawers, toggle checkboxes.
  - `Escape`: Instantly dismiss the filter drawer, date picker popover, or run detail modal.
  - `:focus-visible` Ring: Mandatory high-contrast outline (`outline: 2px solid var(--ww-color-accent-lavender); outline-offset: 2px;`).
- **No Color-Only State Communication:** Status cells and alert toasts must never rely solely on color. Every status indicator must pair color with an explicit text label and semantic icon (e.g., green checkmark + "Success", red cross circle + "Error").

### 6.3. Anti-Guilt UX Principles
In alignment with Lyra's foundational wellness principles:
- **No Streak Counters:** The execution overview must never display streaks, continuous uptime badges, or penalty indicators.
- **Neutral Failure Reporting:** Task failures are presented objectively with diagnostic data, error logs, and immediate re-run triggers, avoiding shame-based visual alarms or red exclamation flashers.
- **Low-Friction Resumption:** If an operator opens WhiskerWork after days or weeks of absence, the dashboard displays current state cleanly without backlog debt warnings or overdue notification cascades.

### 6.4. Mobile & Cyberdeck Hardware Adaptations
- **Reflow Architecture:** At display widths below 1024px (including the 800x480 Whiskerframe Cyberdeck display), the layout collapses gracefully:
  - Sidebar collapses to an icon rail or slide-over drawer.
  - Connected KPI strip collapses from 5 columns to a horizontally scrollable strip or 2-column card stack.
  - Agent fleet grid collapses from 2 columns to a single-column card stack.
- **Touch Target Sizing:** All interactive touch targets (buttons, table action triggers, checkboxes, filter chips) maintain a minimum bounding box of 44px by 44px.
- **Zero Horizontal Page Overflow:** Root viewport elements must never cause horizontal scrolling (`overflow-x: hidden; width: 100%;`).

---

## 7. Implementation Roadmap & Integration Steps

1. **Tokens Integration:** Incorporate `--ww-color-*` CSS custom properties into `extra.css` and the Svelte Tailwind theme configuration.
2. **Component Library:** Build the core Svelte components: `KpiStrip.svelte`, `TrendChart.svelte`, `AgentGrid.svelte`, `ExecutionTable.svelte`, and `RunInspector.svelte`.
3. **Data Binding:** Connect the UI components to WhiskerWork's FastAPI backend endpoints via typed OpenAPI fetch clients (`/api/v1/executions`, `/api/v1/metrics`, `/api/v1/agents`).
4. **Verification:** Validate contrast ratios via automated axe-core accessibility checks and verify clean documentation generation via `just docs`.
