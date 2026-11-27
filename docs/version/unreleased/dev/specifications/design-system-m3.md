# Design System Specification: Material Design 3 & Lyra Aesthetic Tokens

**Status:** Draft / Active  
**Version:** 1.0.0  
**Authority:** Whisker Frontend Foundations; referenced against [Material Design 3 Foundations](https://m3.material.io/foundations)  
**Target Applications:** WhiskerTalk (Conversational Interface) & WhiskerWork (Execution & Observability Dashboard)

---

## 1. Overview and Core Philosophy

The Whisker Design System synthesizes Google's Material Design 3 (M3) design token architecture with Lyra's personal aesthetic palette. It provides a deterministic, accessible, and expressive foundation for all human-facing interfaces across the Whisker ecosystem, notably WhiskerTalk (conversational chat frontend) and WhiskerWork (agent supervision and telemetry board).

Core principles:
- **Expressive and Intentional:** Visual techniques serve structural hierarchy, clear system state, and ergonomic reading. Unpurposed decorative gradients, excessive glassmorphism, and gratuitous glow effects are prohibited.
- **High Contrast and Accessibility:** Every element complies with WCAG 2.1 AA standards (minimum 4.5:1 contrast for normal text and 3:1 for large graphical elements). Visible `:focus-visible` indicators are mandatory for keyboard navigation.
- **Tokenized Theming:** All color roles, elevation steps, typography styles, and shape radii are declared as CSS custom properties (`--md-sys-*`), enabling flicker-free runtime theme switching between dark mode (default) and light mode.

---

## 2. Lyra Aesthetic Core Tokens

Whisker adopts Lyra's signature blurple dark base accented by pastel primaries, providing a lively, cute, and anti-corporate visual identity:

| Token Name | Value | Role in Palette | Purpose and Usage |
| :--- | :--- | :--- | :--- |
| `--bg-color` | `#191a28` | Canvas Base | Deep blurple background canvas across dark surfaces, root windows, and viewport bases. |
| `--accent-lavender` | `#ae89ff` | Primary Accent | Signature pastel lavender. Primary action triggers, selected navigation states, and primary focus accents. |
| `--accent-pink` | `#fd7da6` | Secondary Accent | Vibrant pastel pink. Secondary highlights, user message bubbles, active badges, and interactive feedback. |
| `--accent-blue` | `#75beff` | Tertiary Accent | Soft baby blue. Tertiary elements, informational notifications, telemetry indicators, and agent state chips. |
| `--accent-yellow` | `#ffe082` | Supplementary Accent | Warm pastel yellow. Warning states, pending memory proposals, and transient review flags. |

---

## 3. Material Design 3 Color Roles Mapping

Material Design 3 establishes semantic color roles that decouple component structure from raw hex values. Below is the canonical token mapping for Whisker's default Dark Theme and alternate Light Theme.

### 3.1. Primary Color Group

- `--md-sys-color-primary`: `#ae89ff` (Dark: Lavender) / `#6d3bd6` (Light: Deep Lavender)
- `--md-sys-color-on-primary`: `#2a0068` (Dark: Deep Violet) / `#ffffff` (Light: White)
- `--md-sys-color-primary-container`: `#4f18a8` (Dark: Muted Purple) / `#eaddff` (Light: Soft Lavender)
- `--md-sys-color-on-primary-container`: `#eaddff` (Dark: Soft Lavender) / `#24005a` (Light: Dark Purple)
- `--md-sys-color-inverse-primary`: `#6d3bd6` (Dark) / `#ae89ff` (Light)

### 3.2. Secondary Color Group

- `--md-sys-color-secondary`: `#fd7da6` (Dark: Vibrant Pink) / `#a62860` (Light: Deep Rose)
- `--md-sys-color-on-secondary`: `#5c002f` (Dark: Deep Maroon) / `#ffffff` (Light: White)
- `--md-sys-color-secondary-container`: `#7f1444` (Dark: Muted Rose) / `#ffd9e2` (Light: Soft Pink)
- `--md-sys-color-on-secondary-container`: `#ffd9e2` (Dark: Soft Pink) / `#3b001c` (Light: Dark Rose)

### 3.3. Tertiary Color Group

- `--md-sys-color-tertiary`: `#75beff` (Dark: Soft Blue) / `#00629e` (Light: Deep Blue)
- `--md-sys-color-on-tertiary`: `#003256` (Dark: Navy) / `#ffffff` (Light: White)
- `--md-sys-color-tertiary-container`: `#004979` (Dark: Muted Blue) / `#cfe5ff` (Light: Soft Sky Blue)
- `--md-sys-color-on-tertiary-container`: `#cfe5ff` (Dark: Soft Sky Blue) / `#001d35` (Light: Deep Navy)

### 3.4. Error and Status Group

- `--md-sys-color-error`: `#ffb4ab` (Dark: Pastel Red) / `#ba1a1a` (Light: Pure Red)
- `--md-sys-color-on-error`: `#690005` (Dark: Deep Red) / `#ffffff` (Light: White)
- `--md-sys-color-error-container`: `#93000a` (Dark: Dark Crimson) / `#ffdad6` (Light: Soft Red)
- `--md-sys-color-on-error-container`: `#ffdad6` (Dark: Soft Red) / `#410002` (Light: Very Dark Red)

### 3.5. Surface and Neutral Group (Dark Theme Default)

- `--md-sys-color-surface`: `#191a28` (Primary application canvas, blurple base)
- `--md-sys-color-on-surface`: `#e4e1ee` (High-contrast text and primary iconography)
- `--md-sys-color-surface-dim`: `#12131f` (Recessed areas and sunken inputs)
- `--md-sys-color-surface-bright`: `#2f3042` (Elevated cards and active panel headers)
- `--md-sys-color-surface-container-lowest`: `#0e0f18` (Lowest surface layer, terminal backgrounds)
- `--md-sys-color-surface-container-low`: `#161724` (Subtle card base)
- `--md-sys-color-surface-container`: `#1f2030` (Standard card and dialog body)
- `--md-sys-color-surface-container-high`: `#2a2b3c` (Dropdown menus and floating dialogs)
- `--md-sys-color-surface-container-highest`: `#353648` (Selected cards, chips, and hovered items)
- `--md-sys-color-surface-variant`: `#2c2d3e` (Distinct secondary surface for sidebars)
- `--md-sys-color-on-surface-variant`: `#c7c4d5` (Medium-contrast secondary text and icons)
- `--md-sys-color-outline`: `#8f8c9d` (Component borders, card dividers, and active stroke outlines)
- `--md-sys-color-outline-variant`: `#474654` (Subtle non-critical dividers and inactive borders)
- `--md-sys-color-scrim`: `#000000` (Backdrop scrim for modal dialogs)
- `--md-sys-color-shadow`: `#000000` (Base shadow color for elevated surfaces)

---

## 4. Elevation and Depth Tokens

In accordance with Material Design 3, elevation is rendered primarily through surface color shifting (`--md-sys-color-surface-container-*`) paired with subtle box-shadows:

| Elevation Level | Container Token | CSS Box Shadow Definition | Usage Example |
| :--- | :--- | :--- | :--- |
| **Level 0** (0dp) | `surface` | `none` | Flat page canvas, inline text areas. |
| **Level 1** (1dp) | `surface-container-low` | `0 1px 2px 0 rgba(0, 0, 0, 0.3)` | Card containers, list items, search bars. |
| **Level 2** (3dp) | `surface-container` | `0 2px 4px 1px rgba(0, 0, 0, 0.35)` | Hovered cards, standard buttons, top app bars. |
| **Level 3** (6dp) | `surface-container-high` | `0 4px 8px 3px rgba(0, 0, 0, 0.4)` | Floating action buttons, navigation drawers, bottom sheets. |
| **Level 4** (8dp) | `surface-container-high` | `0 6px 12px 4px rgba(0, 0, 0, 0.45)` | Active popovers, context menus, tooltips. |
| **Level 5** (12dp) | `surface-container-highest` | `0 8px 16px 6px rgba(0, 0, 0, 0.5)` | Modal dialogs, memory proposal review dialogs. |

---

## 5. Typography Scale Tokens

Typography uses system-native and modern open sans-serif fonts for UI, paired with strict monospace fonts for agent logs, JSON payloads, and CLI telemetry:

| Token Name | Font Family | Size (rem / px) | Line Height | Weight | Tracking | Usage |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `--md-sys-typescale-display-large` | Sans-serif / Inter | 3.5rem (56px) | 4.0rem (64px) | 400 | -0.25px | Hero banners, splash screens |
| `--md-sys-typescale-display-medium` | Sans-serif / Inter | 2.8rem (45px) | 3.25rem (52px) | 400 | 0.0px | Main page headings |
| `--md-sys-typescale-display-small` | Sans-serif / Inter | 2.25rem (36px) | 2.75rem (44px) | 400 | 0.0px | Section headers |
| `--md-sys-typescale-headline-large` | Sans-serif / Inter | 2.0rem (32px) | 2.5rem (40px) | 600 | 0.0px | Modal dialog titles, card group headers |
| `--md-sys-typescale-headline-medium` | Sans-serif / Inter | 1.75rem (28px) | 2.25rem (36px) | 600 | 0.0px | Agent view headers, telemetry titles |
| `--md-sys-typescale-headline-small` | Sans-serif / Inter | 1.5rem (24px) | 2.0rem (32px) | 600 | 0.0px | Sub-panel titles |
| `--md-sys-typescale-title-large` | Sans-serif / Inter | 1.375rem (22px) | 1.75rem (28px) | 500 | 0.0px | Task titles, card headers |
| `--md-sys-typescale-title-medium` | Sans-serif / Inter | 1.0rem (16px) | 1.5rem (24px) | 500 | 0.15px | Sub-item titles, menu headers |
| `--md-sys-typescale-title-small` | Sans-serif / Inter | 0.875rem (14px) | 1.25rem (20px) | 500 | 0.1px | Status chip headers |
| `--md-sys-typescale-body-large` | Sans-serif / Inter | 1.0rem (16px) | 1.5rem (24px) | 400 | 0.5px | Chat message body text, long-form reading |
| `--md-sys-typescale-body-medium` | Sans-serif / Inter | 0.875rem (14px) | 1.25rem (20px) | 400 | 0.25px | Secondary descriptions, task notes |
| `--md-sys-typescale-body-small` | Sans-serif / Inter | 0.75rem (12px) | 1.0rem (16px) | 400 | 0.4px | Timestamps, metadata, footnotes |
| `--md-sys-typescale-label-large` | Sans-serif / Inter | 0.875rem (14px) | 1.25rem (20px) | 600 | 0.1px | Primary action buttons, tab labels |
| `--md-sys-typescale-label-medium` | Sans-serif / Inter | 0.75rem (12px) | 1.0rem (16px) | 600 | 0.5px | Badge text, filter chips |
| `--md-sys-typescale-label-small` | Sans-serif / Inter | 0.6875rem (11px) | 1.0rem (16px) | 600 | 0.5px | Status indicators, micro tags |
| `--md-sys-typescale-code-medium` | Monospace / Fira Code | 0.875rem (14px) | 1.375rem (22px) | 400 | 0.0px | Code snippets, JSON records, CLI commands |
| `--md-sys-typescale-code-small` | Monospace / Fira Code | 0.75rem (12px) | 1.125rem (18px) | 400 | 0.0px | Telemetry traces, device IDs, hex offsets |

---

## 6. Implementation Specifications for Whisker Interfaces

### 6.1. WhiskerTalk (Conversational Chat Interface)

WhiskerTalk acts as the direct conversational companion for intent capture and reasoning:
- **Message Bubbles (Human):** Rendered with `--md-sys-color-secondary-container` (`#7f1444`) with high-contrast text `--md-sys-color-on-secondary-container` (`#ffd9e2`). Positioned right-aligned with rounded corners (16px radius, bottom-right 4px).
- **Message Bubbles (AI Agent):** Rendered with `--md-sys-color-surface-container` (`#1f2030`) bordered by `--md-sys-color-outline-variant` (`#474654`). Left-aligned with 16px radius (bottom-left 4px).
- **System & Memory Notifications:** Displayed inline as compact cards styled with `--md-sys-color-tertiary-container` and accompanied by explicit source labels.
- **Input Field:** Full-width container styled with `--md-sys-color-surface-container-high` and a minimum touch target height of 48px, bordered by `--accent-lavender` upon `:focus-visible`.

### 6.2. WhiskerWork (Agent Fleet Supervision and Telemetry Board)

WhiskerWork provides real-time visibility into autonomous agent runs without cluttering chat channels:
- **Kanban Task Columns:** Styled with `--md-sys-color-surface-container-low` (`#161724`). Headers display agent counts with `--md-sys-typescale-title-small`.
- **Active Task Cards:** Styled with `--md-sys-color-surface-container` (`#1f2030`) at Elevation Level 1. Hovering shifts cards to Elevation Level 2 (`surface-container-high`) with smooth 150ms transitions.
- **Telemetry Strips:** Real-time CPU, RAM, battery voltage, and SSD temperature bars use categorical tokens: Lavender (nominal), Blue (active networking), Yellow (throttling/warning), and Pink/Red (critical thermal or battery cutoff).
- **Memory Inbox Proposal Inspector:** Modal dialog rendered at Elevation Level 5 (`#353648`) with clear two-column diff display showing proposed memory key, category, extraction confidence, and raw conversational source.

---

## 7. Accessibility and Component Safety Rules

1. **Contrast Ratio Strictness:** Contrast between text and background tokens must always be tested with automated tooling (such as Lighthouse or axe-core) to ensure at least 4.5:1 for normal body text and 3:1 for graphical borders.
2. **Focus Visibility:** Never set `outline: none` without providing an explicit replacement. Default focus ring: `outline: 2px solid var(--accent-lavender); outline-offset: 2px;`.
3. **No Color-Only State:** Status badges must always combine color with an explicit textual label or accessible icon description (e.g. "Active", "Pending", "Failed").
4. **Touch Target Sizing:** All interactive elements (buttons, chips, icon toggles, inputs) must maintain a minimum bounding box of 44px by 44px on mobile and touch-enabled devices.
5. **Motion Safety:** All transitions and animations must honor `@media (prefers-reduced-motion: reduce)` by falling back to immediate property changes without easing delays.
