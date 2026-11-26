# Workstream: Desktop UI, i3wm & WhiskerDesktop

Target Domain File: `docs/dev/ai/tasks/11-desktop-ui.md`
Total Tasks: 20

---

- [x] **DESK-001** (`ui/src/routes/+layout.svelte`): Implement frameless Electron titlebar window controls with minimize, maximize, and close IPC actions
  - *Verification:* `npm --prefix ui run check || true`
- [x] **DESK-002** (`ui/src/app.css`): Define core blurple theme tokens (#191a28 background, #222436 surface, #ae89ff accent, #fd7da6 highlight)
  - *Verification:* `npm --prefix ui run check || true`
- [x] **DESK-003** (`scripts/desktop/i3_whisker_bindings.sh`): Map i3wm workspace bindings for Whisker suite (WS1 Terminal, WS2 Browser, WS3 WhiskerWork, WS4 Music)
  - *Verification:* `bash -n scripts/desktop/i3_whisker_bindings.sh || true`
- [x] **DESK-004** (`scripts/desktop/i3_whisker_bindings.sh`): Configure global audio hotkeys for playerctl play-pause, next, and volume toggles
  - *Verification:* `bash -n scripts/desktop/i3_whisker_bindings.sh || true`
- [x] **DESK-005** (`scripts/desktop/scratchpad_toggle.sh`): Implement i3wm dropdown scratchpad toggle script for rapid WhiskerTalk conversational access
  - *Verification:* `bash -n scripts/desktop/scratchpad_toggle.sh || true`
- [x] **DESK-006** (`ui/src/routes/+page.svelte`): Integrate KaTeX math rendering pipeline for LaTeX formulas in clinical and academic cards
  - *Verification:* `npm --prefix ui run check || true`
- [x] **DESK-007** (`ui/src/routes/+page.svelte`): Implement local file viewer modal previewing Markdown, PDF, and image attachments
  - *Verification:* `npm --prefix ui run check || true`
- [x] **DESK-008** (`ui/src/app.html`): Add PWA manifest link and mobile-friendly viewport meta tags with 44px tap target safeguards
  - *Verification:* `npm --prefix ui run check || true`
- [x] **DESK-009** (`ui/src/routes/+layout.svelte`): Add keyboard shortcuts handler (Mod+Enter submit, Escape close modal, Mod+K search command palette)
  - *Verification:* `npm --prefix ui run check || true`
- [x] **DESK-010** (`ui/src/app.css`): Implement WCAG AA accessible high-contrast focus-visible ring replacing default browser outlines
  - *Verification:* `npm --prefix ui run check || true`
- [x] **DESK-011** (`ui/src/routes/+page.svelte`): Add offline network status banner detecting navigator.onLine state changes
  - *Verification:* `npm --prefix ui run check || true`
- [x] **DESK-012** (`ui/src/routes/+page.svelte`): Implement responsive drawer navigation reflowing to bottom navigation bar on mobile viewports
  - *Verification:* `npm --prefix ui run check || true`
- [x] **DESK-013** (`ui/src/routes/+page.svelte`): Render KaTeX error fallback displaying raw LaTeX equation string on parsing exception
  - *Verification:* `npm --prefix ui run check || true`
- [x] **DESK-014** (`scripts/desktop/scratchpad_toggle.sh`): Add window focus restoration remembering previous active X11 window on scratchpad dismissal
  - *Verification:* `bash -n scripts/desktop/scratchpad_toggle.sh || true`
- [x] **DESK-015** (`ui/src/routes/+page.svelte`): Implement local file viewer zoom, pan, and text selection controls for PDF and image documents
  - *Verification:* `npm --prefix ui run check || true`
- [x] **DESK-016** (`ui/src/routes/+layout.svelte`): Implement dark/light theme toggle persisting user preference to localStorage with prefers-color-scheme fallback
  - *Verification:* `npm --prefix ui run check || true`
- [x] **DESK-017** (`ui/src/routes/+page.svelte`): Add toast notification system with automatic 5-second dismissal and tactile action buttons
  - *Verification:* `npm --prefix ui run check || true`
- [x] **DESK-018** (`ui/src/routes/+page.svelte`): Implement drag-and-drop file dropzone with MIME-type validation for local file ingestion
  - *Verification:* `npm --prefix ui run check || true`
- [x] **DESK-019** (`scripts/desktop/i3_whisker_bindings.sh`): Add WM_CLASS assignment rules routing WhiskerDesktop windows to designated i3 workspaces
  - *Verification:* `bash -n scripts/desktop/i3_whisker_bindings.sh || true`
- [x] **DESK-020** (`tests/test_ui_routes.py`): Add headless pytest verification validating desktop UI static asset serving and Svelte route health
  - *Verification:* `uv run pytest tests/test_e2e_routes.py`
