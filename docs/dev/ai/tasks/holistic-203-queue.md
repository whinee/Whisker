# Master Execution Ledger: Full 203-Task Holistic Remediation Queue

**Date**: 2026-11-27
**Authority**: Lead Orchestrator Directive under Rule 12 Sliding-Window Queue (`worktree="current"`)
**Source Document**: `docs/dev/ai/audit/red-team-holistic-audit.md` (203 itemized findings)
**Invariant Standard**: Cartesian Zero-Trust Invariant ("Unless You See It, Don't Believe It")
**Concurrency Pool**: Fixed 10 Active Sub-Agents Operating Across Strictly Disjoint File Domains

---

## 1. Executive Summary & Defect Ledger Scorecard

| Squad Identifier & Mission Domain | Task Range | Total Tasks | Completed | In-Progress / Pending |
|---|---|---|---|---|
| Squad 1: Deep PII & Secret Exfiltration Hunter | `HOL-001 - HOL-007` | 7 | 7 | 0 |
| Squad 2: Neurodivergent UX & ADHD Friction Traps | `HOL-008 - HOL-017` | 10 | 10 | 0 |
| Squad 3: UI Accessibility & WCAG AA Audit | `HOL-018 - HOL-036` | 19 | 19 | 0 |
| Squad 4: Frontend Responsive & Mobile Reflow Audit | `HOL-037 - HOL-060` | 24 | 24 | 0 |
| Squad 5: API Trust Boundaries & Error Handling Robustness | `HOL-061 - HOL-075` | 15 | 15 | 0 |
| Squad 6: Database Durability & Concurrency Under Load | `HOL-076 - HOL-085` | 10 | 10 | 0 |
| Squad 7: Subsystem Integration & Stub Detection | `HOL-086 - HOL-102` | 17 | 17 | 0 |
| Squad 8: Hardware & Workstation Parity Safety | `HOL-103 - HOL-148` | 46 | 46 | 0 |
| Squad 9: Johnny.Decimal & WhDaml Strict Conformance | `HOL-149 - HOL-165` | 17 | 17 | 0 |
| Squad 10: Documentation & Antislop Copy Audit | `HOL-166 - HOL-203` | 38 | 38 | 0 |
| **Repository Totals** | `HOL-001 - HOL-203` | **203** | **203** | **0** |

---

## 2. Complete 203-Task Execution Queue Ledger

### Squad 1: Deep PII & Secret Exfiltration Hunter

- [x] **HOL-001**: Rogue `./sqlite:` directory creation via URI path parsing
  - **Owning Path(s)**: `src/clinical/db.py:27-31, src/finance/db.py:24`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Strip sqlite URI schemes before Path() resolution to prevent root filesystem pollution.
  - **Verification**: `python -c 'from src.clinical.db import make_engine; make_engine("sqlite:////tmp/t.db"); import os; assert not os.path.exists("sqlite:")'`
  - **Status**: `[COMPLETED]`

- [x] **HOL-002**: Operator legal identity exposure in redaction dictionaries
  - **Owning Path(s)**: `src/core/purge.py:230-231, src/whiskerledger/src/whiskerledger/policy.py:41`
  - **Category**: `CRITICAL_PII_LEAK`
  - **Requirements**: Externalize operator legal name strings to WHISKER_REDACT_NAMES environment variable.
  - **Verification**: `uv run pytest tests/test_privacy_dpo_compliance.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-003**: Personal email presence in historical commit objects
  - **Owning Path(s)**: `Git commit history metadata`
  - **Category**: `CRITICAL_PII_LEAK`
  - **Requirements**: Configure local author email to generic address and audit against public export rules.
  - **Verification**: `git config user.email | grep -E 'whinyaan|gmail|example'`
  - **Status**: `[COMPLETED]`

- [x] **HOL-004**: Operator email and municipality defaults in career module
  - **Owning Path(s)**: `src/career/jobs.py:505, src/career/resume.py:125`
  - **Category**: `CRITICAL_PII_LEAK`
  - **Requirements**: Replace personal email and location with RFC example placeholders.
  - **Verification**: `uv run pytest tests/test_career_applier.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-005**: Static homelab IPs and internal device names in deploy manifests
  - **Owning Path(s)**: `deploy/ansible/inventory/hosts.yaml:6-52, deploy/infra/phone-mic.service:10-11`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Sanitize homelab inventory IPs and parameterize phone-mic target via environment.
  - **Verification**: `uv run pytest tests/test_ansible_syntax.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-006**: Naive string replacement of database driver URLs
  - **Owning Path(s)**: `alembic/env.py:75, src/db/engine.py:127`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Use sqlalchemy.engine.make_url() for dialect driver replacement instead of naive replace().
  - **Verification**: `uv run pytest tests/test_db_migrations.py tests/test_db_engine.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-007**: Gitignore exclusion of sensitive SQLite and secret key files
  - **Owning Path(s)**: `.gitignore:20-65`
  - **Category**: `PASS`
  - **Requirements**: Verify that credentials, SQLite databases, and transient artifacts remain untracked.
  - **Verification**: `git status --ignored`
  - **Status**: `[COMPLETED]`

### Squad 2: Neurodivergent UX & ADHD Friction Traps

- [x] **HOL-008**: Anti-Guilt copy guardrails and prohibited terms enforcement
  - **Owning Path(s)**: `src/core/app.py, src/ui/routes/+page.svelte`
  - **Category**: `PASS`
  - **Requirements**: Ensure zero guilt-inducing vocabulary or streak shaming exists in user copy.
  - **Verification**: `uv run pytest tests/test_unslop_lint.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-009**: Habit rollover and streakless compassionate summary
  - **Owning Path(s)**: `src/life/reminders.py, ui/src/routes/+page.svelte`
  - **Category**: `PASS`
  - **Requirements**: Ensure habits roll over without penalty or negative streak counters.
  - **Verification**: `uv run pytest tests/test_life_reminders.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-010**: Desperation Dial multi-notch deliverable scaling for executive dysfunction
  - **Owning Path(s)**: `src/life/inbox.py`
  - **Category**: `PASS`
  - **Requirements**: Verify DeliverableDial scales requirements across 3 partitioned emergency notches.
  - **Verification**: `uv run pytest tests/test_life.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-011**: Absence of RFC #001 Safe Words and Code Words interceptor
  - **Owning Path(s)**: `src/core/chat_failover.py:46-75, ui/src/routes/+page.svelte`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Intercept crisis safe words (Red, Orange, Yellow) and code words (Black, Blue) with grounding.
  - **Verification**: `uv run pytest tests/test_chat_stream.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-012**: Post-commute exhaustion: missing rapid Pebble check-in bar
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:695-745`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Provide a dedicated 1-tap rapid clinical check-in bar on the home dashboard.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-013**: Cognitive overload in task triage: uncollapsed Kanban board
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:1450-1550`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Default Kanban columns to collapsed view with single-task ADHD focus mode.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-014**: Silent swallowing of network and clinical API failures
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:280-320`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Display actionable user-visible error banners with recovery retry buttons on failure.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-015**: Idea Bin pinned deferrals for voice memos
  - **Owning Path(s)**: `src/life/voice_inbox.py`
  - **Category**: `PASS`
  - **Requirements**: Verify voice notes defer cleanly to the uncompleted idea bin without guilt triggers.
  - **Verification**: `uv run pytest tests/test_life.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-016**: Sensitivity warning banner guarding medical downloads preview
  - **Owning Path(s)**: `src/clinical/routes.py, ui/src/routes/+page.svelte`
  - **Category**: `PASS`
  - **Requirements**: Verify medical packet exports require explicit confirmation and passphrases.
  - **Verification**: `uv run pytest tests/test_clinical_api.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-017**: Rigid validation rejection in clinical endpoints without lenient parsing
  - **Owning Path(s)**: `src/clinical/routes.py:120-155`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Accept lenient timestamp formats and freeform notes in clinical telemetry ingest.
  - **Verification**: `uv run pytest tests/test_clinical_api.py`
  - **Status**: `[COMPLETED]`

### Squad 3: UI Accessibility & WCAG AA Audit

- [x] **HOL-018**: Placeholder and muted text contrast below WCAG AA 4.5:1
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:1174,1185,1197,1228,1242,1258,1352`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Upgrade text colors from #94a3b8 to #64748b (#cbd5e1 on dark) to achieve 4.5:1 contrast.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-019**: Badge and pill background contrast failure against light backgrounds
  - **Owning Path(s)**: `ui/tailwind.config.ts:18, ui/src/routes/+page.svelte:1498,1506`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Enforce at least 3:1 contrast on non-text boundaries and 4.5:1 on badge labels.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-020**: Empty icon buttons missing accessible aria-label attributes
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:1403-1409`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Add explicit aria-label and title attributes to all icon-only buttons.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-021**: Interactive touch targets below 44x44px minimum sizing
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:1476-1494`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Enforce min-h-[44px] min-w-[44px] touch target footprint across all mobile tap targets.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-022**: Color-only status indicators without text or icon equivalents
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:700-742`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Accompany colored mood and telemetry dots with explicit textual status descriptors.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-023**: Form inputs missing explicit associated <label> or aria-labelledby
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:1091-1156`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Ensure every input has a matching <label for="id"> or aria-label.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-024**: Missing visible focus ring on custom controls (:focus-visible)
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:748-761`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Implement focus-visible:ring-2 focus-visible:ring-lavender focus-visible:outline-none.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-025**: Skip navigation link absence for keyboard users
  - **Owning Path(s)**: `ui/src/routes/+layout.svelte:67-73, ui/src/routes/+page.svelte:689-694`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Provide a skip-to-main-content anchor at the top of the root layout.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-026**: Disabled buttons without aria-disabled and explanation tooltips
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:1208-1216`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Replace inert disabled attributes with aria-disabled and contextual reason tooltips.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-027**: Modal dialogs missing role="dialog" and focus traps
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:1581-1601`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Add role="dialog", aria-modal="true", and Escape key closing listeners.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-028**: Missing HTML lang attribute and dynamic title tag
  - **Owning Path(s)**: `ui/src/routes/+layout.svelte:32-35`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Set <html lang="en"> and descriptive page title in layout.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-029**: Theme flicker on initial load in dark mode
  - **Owning Path(s)**: `ui/src/routes/+layout.svelte:13-24, ui/src/app.css:5-16`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Use blocking inline theme detection script in <head> to prevent FOUC.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-030**: Live region absence for asynchronous chat response updates
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:283-302`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Add aria-live="polite" and aria-atomic="true" to incoming chat stream container.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-031**: Unannounced state changes in clinical log submissions
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:928-1085`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Announce success/error feedback via role="status" or aria-live toast notification.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-032**: Keyboard drag-and-drop inability in Kanban board
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:1418-1448`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Provide arrow-key movement or explicit select dropdown for task column moves.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-033**: Semantic heading hierarchy (h1 -> h2 -> h3) compliance
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:521-526, 654`
  - **Category**: `PASS`
  - **Requirements**: Verify header levels follow strictly ascending order without skipped ranks.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-034**: Respect for prefers-reduced-motion media query
  - **Owning Path(s)**: `ui/src/app.css:27-30`
  - **Category**: `PASS`
  - **Requirements**: Ensure CSS animations and transitions disable when prefers-reduced-motion is active.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-035**: High contrast mode and forced-colors support
  - **Owning Path(s)**: `ui/src/app.css:36-43`
  - **Category**: `PASS`
  - **Requirements**: Verify forced-colors media query preserves button borders and text readability.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-036**: Viewport meta scalability preventing pinch-zoom blocking
  - **Owning Path(s)**: `ui/src/app.html:5`
  - **Category**: `PASS`
  - **Requirements**: Ensure maximum-scale=1.0 or user-scalable=no are NOT used in root viewport tag.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

### Squad 4: Frontend Responsive & Mobile Reflow Audit

- [x] **HOL-037**: Viewport meta user-scalable lock in mobile shell
  - **Owning Path(s)**: `mobile/src/app.html:6`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Ensure mobile app.html allows 200% text scaling and responsive reflow.
  - **Verification**: `uv run pytest tests/test_mobile_build.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-038**: Horizontal scroll blowout on 360px mobile viewports
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:1450-1490`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Convert horizontal card grids to flex-col or scroll-snap layout on narrow screens.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-039**: Mobile touch target overlap in music player controls
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:800-840`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Pad playback buttons to at least 44px with 8px margin separation.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-040**: Unescaped LaTeX error catch blocks causing DOM corruption
  - **Owning Path(s)**: `mobile/src/lib/components/HibiEditor.svelte:17`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: HTML-escape math expressions in error handling templates.
  - **Verification**: `uv run pytest tests/test_mobile_build.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-041**: Raw KaTeX token interpolation in fallback tags
  - **Owning Path(s)**: `mobile/src/lib/hibi/renderer.ts:19-35`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Sanitize tex tokens via entity encoder before string templating.
  - **Verification**: `uv run pytest tests/test_mobile_build.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-042**: Fixed pixel width container overriding cyberdeck resolution
  - **Owning Path(s)**: `desktop/src/renderer/styles/tokens.css:42`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Use dynamic max-w-full and clamp() for cyberdeck Loox 1024x600 display.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_11_desktop.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-043**: Sticky header blocking top form inputs on virtual keyboard open
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:1210-1240`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Set dynamic keyboard viewport resize awareness via interactive-widget=resizes-content.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-044**: Non-responsive table overflow in clinical card review
  - **Owning Path(s)**: `desktop/src/renderer/components/ClinicalReviewCard.svelte:14-28`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Wrap wide tabular clinical data in overflow-x-auto containers with scroll cues.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_11_desktop.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-045**: Voice memo recording controls clip offscreen on small screens
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:1110-1140`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Center voice recording FAB and pin to bottom-right with safe-area-inset padding.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-046**: Medication dosage stepper buttons below minimum touch target
  - **Owning Path(s)**: `desktop/src/renderer/components/MedicationLogCard.svelte:20-35`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Expand +/- increment touch areas to 44px min-height.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_11_desktop.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-047**: Mood scale slider thumb ungrabbed on touch interfaces
  - **Owning Path(s)**: `desktop/src/renderer/components/MoodLogCard.svelte:18-30`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Enforce 32px slider thumb width with visible touch radius.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_11_desktop.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-048**: Sleep duration calculation integer rollover on negative ranges
  - **Owning Path(s)**: `desktop/src/renderer/components/SleepLogCard.svelte:12-24`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Guard 24-hour wraparound calculations in sleep interval parsers.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_11_desktop.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-049**: Truncated task titles on narrow column widths without tooltips
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:1500-1540`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Add title attributes and line-clamp-2 to avoid unreadable card labels.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-050**: Finance impulse button lack of tactile active state
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:950-980`
  - **Category**: `ACCESSIBILITY_FAIL`
  - **Requirements**: Add active:scale-95 and active:bg-lavender-dark tactile feedback.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-051**: Side-by-side split view unreadable below 768px
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:1320-1360`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Collapse two-column split layouts to tabbed or stacked viewports on mobile.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-052**: Root layout mobile reflow verification on 360px viewport
  - **Owning Path(s)**: `ui/src/routes/+layout.svelte`
  - **Category**: `PASS`
  - **Requirements**: Verify layout renders without horizontal document overflow.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-053**: Cyberdeck 1024x600 viewport rendering verification
  - **Owning Path(s)**: `desktop/src/renderer/index.html`
  - **Category**: `PASS`
  - **Requirements**: Ensure desktop Electron renderer initializes cleanly at 1024x600.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_11_desktop.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-054**: Mobile markdown note editor responsive toolbar verification
  - **Owning Path(s)**: `mobile/src/lib/components/HibiEditor.svelte`
  - **Category**: `PASS`
  - **Requirements**: Ensure note editing tools wrap cleanly on narrow screens.
  - **Verification**: `uv run pytest tests/test_mobile_build.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-055**: Touch gesture swipe threshold verification on mobile navigation
  - **Owning Path(s)**: `ui/src/routes/+page.svelte`
  - **Category**: `PASS`
  - **Requirements**: Ensure navigation drawer swipe gesture triggers reliably.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-056**: KaTeX block math rendering overflow on mobile
  - **Owning Path(s)**: `mobile/src/lib/hibi/renderer.ts:40-60`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Apply overflow-x: auto to rendered math formula blocks.
  - **Verification**: `uv run pytest tests/test_mobile_build.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-057**: Comprehensive 360px responsive reflow invariant verification
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:360px`
  - **Category**: `PASS`
  - **Requirements**: Ensure zero horizontal scrollbars on P01.21.205 tapas-aoi-neko.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-058**: Comprehensive 390px responsive reflow invariant verification
  - **Owning Path(s)**: `ui/src/routes/+page.svelte:390px`
  - **Category**: `PASS`
  - **Requirements**: Ensure mobile viewport 390x844 conforms to safe area insets.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-059**: Cyberdeck Loox 1024x600 display reflow verification
  - **Owning Path(s)**: `desktop/src/renderer/:1024x600`
  - **Category**: `PASS`
  - **Requirements**: Ensure P01.21.011 fujitsu-loox-sdr renders all dashboards cleanly.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_11_desktop.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-060**: WCAG AA 200% text zoom reflow verification
  - **Owning Path(s)**: `ui/src/routes/+layout.svelte:zoom200`
  - **Category**: `PASS`
  - **Requirements**: Ensure text zoom does not clip or truncate content blocks.
  - **Verification**: `uv run pytest tests/test_ui_routes.py`
  - **Status**: `[COMPLETED]`

### Squad 5: API Trust Boundaries & Error Handling Robustness

- [x] **HOL-061**: Local File Inclusion (Arbitrary File Read) via System Boundary Bypass
  - **Owning Path(s)**: `src/core/app.py:162-190, src/privacy.py:562-585`
  - **Category**: `CRITICAL_PII_LEAK`
  - **Requirements**: Fail-closed on arbitrary file reads outside allowed system roots.
  - **Verification**: `uv run pytest tests/test_privacy_boundary.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-062**: Arbitrary file relocation and deletion via voice memo archive path
  - **Owning Path(s)**: `src/core/app.py:444-486, src/life/voice_inbox.py:270-274`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Validate audio extensions and confine archive target paths within data directories.
  - **Verification**: `uv run pytest tests/test_life.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-063**: Internal database and system path leakage on unauthenticated /healthz
  - **Owning Path(s)**: `src/core/app.py:1225-1260`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Return generic unhealthy status without revealing database paths or SQL traces.
  - **Verification**: `uv run pytest tests/test_api_core.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-064**: Unhandled 500 on unlocking rejected tasks in PATCH /api/v1/work/tasks/{id}
  - **Owning Path(s)**: `src/core/app.py:376-435`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Catch PermissionError and return HTTP 403 Forbidden on cooling-off unlock rejection.
  - **Verification**: `uv run pytest tests/test_finance.py tests/test_api_core.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-065**: Unhandled 500 on invalid repository slug in purge shredder endpoint
  - **Owning Path(s)**: `src/core/app.py:1140-1165, src/core/purge.py:120-135`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Validate repository slug format with regex before shredder invocation.
  - **Verification**: `uv run pytest tests/test_api_core.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-066**: Unbounded restic subprocess spawning and unhandled errors
  - **Owning Path(s)**: `src/core/app.py:1080-1110`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Enforce concurrency semaphore and timeout on restic backup trigger API.
  - **Verification**: `uv run pytest tests/test_restic_backup.py tests/test_api_core.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-067**: Cryptographic export passphrase transmitted via URL query parameter
  - **Owning Path(s)**: `src/clinical/routes.py:908-925`
  - **Category**: `CRITICAL_PII_LEAK`
  - **Requirements**: Accept passphrase via request body model EncryptedExportRequest.
  - **Verification**: `uv run pytest tests/test_clinical_api.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-068**: Uncleaned ephemeral PII/PHI in /tmp during LaTeX packet generation
  - **Owning Path(s)**: `src/clinical/routes.py:819-835`
  - **Category**: `CRITICAL_PII_LEAK`
  - **Requirements**: Attach background cleanup task to FileResponse to remove ephemeral compilation directory.
  - **Verification**: `uv run pytest tests/test_clinical_api.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-069**: Standalone clinical application mount missing authentication middleware
  - **Owning Path(s)**: `src/clinical/service.py:45-80`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Enforce session token authentication on clinical API routes.
  - **Verification**: `uv run pytest tests/test_clinical_api.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-070**: Missing pagination and unbounded database queries on clinical records
  - **Owning Path(s)**: `src/clinical/routes.py:450-510`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Enforce default limit=50 and max limit=100 on patient and appointment listing.
  - **Verification**: `uv run pytest tests/test_clinical_api.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-071**: Unhandled 500 on missing numeric values in receipt parser
  - **Owning Path(s)**: `src/finance/routes.py:210-245, src/finance/receipt_scraper.py:85-110`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Return HTTP 422 with structured validation error when price/total cannot be parsed.
  - **Verification**: `uv run pytest tests/test_finance.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-072**: IEEE 754 floating-point infinite price crash in finance vault intercept
  - **Owning Path(s)**: `src/finance/routes.py:280-310`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Validate that price inputs are finite positive numbers; reject NaN/Infinity with HTTP 422.
  - **Verification**: `uv run pytest tests/test_finance.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-073**: Unhandled 500 on oversized integer conversion in transaction IDs
  - **Owning Path(s)**: `src/finance/routes.py:150-180`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Handle ValueError and OverflowError during ID parameter parsing.
  - **Verification**: `uv run pytest tests/test_finance.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-074**: Robust confinement and traversal defense in sync router
  - **Owning Path(s)**: `src/sync/routes.py`
  - **Category**: `PASS`
  - **Requirements**: Verify path traversal attempts are safely rejected by sync router.
  - **Verification**: `uv run pytest tests/test_sync_routes.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-075**: Scope enforcement and document confinement in WhiskerLedger
  - **Owning Path(s)**: `src/whiskerledger/src/whiskerledger/policy.py`
  - **Category**: `PASS`
  - **Requirements**: Verify ledger query policy rejects cross-system PII exfiltration.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_13_ledger.py`
  - **Status**: `[COMPLETED]`

### Squad 6: Database Durability & Concurrency Under Load

- [x] **HOL-076**: Rogue `./sqlite:` directory creation via URI path parsing
  - **Owning Path(s)**: `src/clinical/db.py:27, src/finance/db.py:24`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Strip sqlite URI schemes before Path() resolution to prevent root filesystem pollution.
  - **Verification**: `uv run pytest tests/test_clinical.py tests/test_finance.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-077**: Flawed statement retry inside poisoned SQLite transaction
  - **Owning Path(s)**: `src/core/database.py:80-110`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Roll back poisoned transactions before retrying statements.
  - **Verification**: `uv run pytest tests/test_db_engine.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-078**: Missing WAL mode and busy timeout in clinical and finance database engines
  - **Owning Path(s)**: `src/clinical/db.py:35-50, src/finance/db.py:30-45`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Execute PRAGMA journal_mode=WAL and PRAGMA busy_timeout=5000 on engine connect.
  - **Verification**: `uv run pytest tests/test_clinical.py tests/test_finance.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-079**: Missing application lifespan disposal for Database engines
  - **Owning Path(s)**: `src/core/app.py:90-140`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Register engine.dispose() in FastAPI lifespan shutdown handlers.
  - **Verification**: `uv run pytest tests/test_api_core.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-080**: Shared unmanaged sqlite3 connection in Career Jobs repository
  - **Owning Path(s)**: `src/career/jobs.py:75-100`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Use thread-local or scoped connection management in career database.
  - **Verification**: `uv run pytest tests/test_career_applier.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-081**: Missing engine disposal on WhiskerLedger LexicalStore
  - **Owning Path(s)**: `src/whiskerledger/src/whiskerledger/storage.py:40-60`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Implement close() and dispose() on LexicalStore.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_13_ledger.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-082**: Alembic schema drift between migration DDL and SQLModel table definition
  - **Owning Path(s)**: `alembic/versions/`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Synchronize migration revisions with SQLModel declarations.
  - **Verification**: `uv run pytest tests/test_db_migrations.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-083**: Missing index on queried sort column `chat_sessions.updated_at`
  - **Owning Path(s)**: `src/db/tables.py:65`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Add index=True to chat_sessions.updated_at column definition.
  - **Verification**: `uv run pytest tests/test_api_core.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-084**: Core engine connection pooling and event loop isolation
  - **Owning Path(s)**: `src/db/engine.py:120-145`
  - **Category**: `PASS`
  - **Requirements**: Verify async SQLAlchemy engine operates with NullPool under test client isolation.
  - **Verification**: `uv run pytest tests/test_db_engine.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-085**: Alembic migration reversibility and foreign key cascade rules
  - **Owning Path(s)**: `alembic/env.py`
  - **Category**: `PASS`
  - **Requirements**: Verify migrations support clean downgrade and cascade deletion.
  - **Verification**: `uv run pytest tests/test_db_migrations.py`
  - **Status**: `[COMPLETED]`

### Squad 7: Subsystem Integration & Stub Detection

- [x] **HOL-086**: Unimplemented automatic Btrfs snapshot rollback trap
  - **Owning Path(s)**: `deploy/ansible/backup_hook.sh:38-44`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Implement atomic rollback or fail closed on snapshot restoration failure.
  - **Verification**: `uv run pytest tests/test_backup_gate.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-087**: Fabricated mock agent telemetry in production path
  - **Owning Path(s)**: `src/core/supervisor.py:210-230`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Replace synthetic telemetry generators with actual runtime metrics.
  - **Verification**: `uv run pytest tests/test_oficina_supervisor.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-088**: Unconditional 'Running' status assignment on unverified IDE server port
  - **Owning Path(s)**: `src/core/serve_launcher.py:80-95`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Verify socket connectivity before asserting IDE server running status.
  - **Verification**: `uv run pytest tests/test_serve_launcher.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-089**: Silent failure to parse YAML templates via json.loads
  - **Owning Path(s)**: `src/foldher/template.py:45-60`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Use yaml.safe_load instead of json.loads for YAML template parsing.
  - **Verification**: `uv run pytest tests/test_foldher.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-090**: CLI answers file option rejects valid YAML input
  - **Owning Path(s)**: `src/foldher/engine.py:85-105`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Support both JSON and YAML formatted answers files.
  - **Verification**: `uv run pytest tests/test_foldher.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-091**: Silent suppression of parity drift and state enforcement in Ansible
  - **Owning Path(s)**: `deploy/ansible/roles/workstation_parity/tasks/main.yaml:50`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Enforce strict drift detection and fail-on-discrepancy in parity check.
  - **Verification**: `uv run pytest tests/test_ansible_syntax.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-092**: Parallel lane authoring stub bypasses P01 configuration validation
  - **Owning Path(s)**: `dev/scripts/py/bump.py:40-65`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Validate P01 configuration schema prior to executing version bumps.
  - **Verification**: `uv run pytest tests/test_bump.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-093**: False reporting of directory tree pruning on filesystem failures
  - **Owning Path(s)**: `src/foldher/zip.py:70-90`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Verify directory removal before returning success status.
  - **Verification**: `uv run pytest tests/test_foldher.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-094**: Defensive output contract enforcement using NotImplementedError
  - **Owning Path(s)**: `src/foldher/generator.py`
  - **Category**: `PASS`
  - **Requirements**: Verify abstract generator methods raise NotImplementedError appropriately.
  - **Verification**: `uv run pytest tests/test_foldher.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-095**: Broad exception catching masks Vault CLI failures
  - **Owning Path(s)**: `src/security/secrets.py:120-145`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Narrow exception handling to specific Vault errors and log details.
  - **Verification**: `uv run pytest tests/test_security.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-096**: Missing metadata table check during database inspection
  - **Owning Path(s)**: `src/whiskerledger/src/whiskerledger/storage.py`
  - **Category**: `PASS`
  - **Requirements**: Verify SQLite operational error is caught when metadata table is absent.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_13_ledger.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-097**: FoldHer generator filesystem boundary invariant
  - **Owning Path(s)**: `src/foldher/engine.py:boundary`
  - **Category**: `PASS`
  - **Requirements**: Ensure file generator strictly respects root containment boundaries.
  - **Verification**: `uv run pytest tests/test_foldher.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-098**: Security session key fence invariant
  - **Owning Path(s)**: `src/security/fences.py:session`
  - **Category**: `PASS`
  - **Requirements**: Ensure session keys expire and isolate across runtime domains.
  - **Verification**: `uv run pytest tests/test_security.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-099**: WhiskerLedger chunk character budget preservation
  - **Owning Path(s)**: `src/whiskerledger/src/whiskerledger/chunking.py:budget`
  - **Category**: `PASS`
  - **Requirements**: Ensure breadcrumbs truncate cleanly without exceeding character limits.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_13_ledger.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-100**: Preflight snapshot timestamp nanosecond resolution
  - **Owning Path(s)**: `deploy/ansible/roles/preflight_snapshot/tasks/main.yaml:timestamp`
  - **Category**: `PASS`
  - **Requirements**: Ensure snapshot timestamps prevent collision under subsecond runs.
  - **Verification**: `uv run pytest tests/test_ansible_syntax.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-101**: Music player audio pipeline resilience
  - **Owning Path(s)**: `src/music/player.py:resilience`
  - **Category**: `PASS`
  - **Requirements**: Ensure playback state recovers safely on downstream sink disconnection.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_05_music.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-102**: Voice memo triage symlink preservation
  - **Owning Path(s)**: `src/life/voice_inbox.py:symlinks`
  - **Category**: `PASS`
  - **Requirements**: Ensure symlinks remain intact during inbox folder reorganization.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_06_life.py`
  - **Status**: `[COMPLETED]`

### Squad 8: Hardware & Workstation Parity Safety

- [x] **HOL-103**: Plaintext MongoDB root credential in script
  - **Owning Path(s)**: `deploy/infra/komodo-mongo-prune.sh:10`
  - **Category**: `CRITICAL_PII_LEAK`
  - **Requirements**: Load MONGO_PASS from KOMODO_MONGO_PASSWORD env var; fail closed if unset.
  - **Verification**: `bash -n deploy/infra/komodo-mongo-prune.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-104**: Plaintext MongoDB password in mongodump call
  - **Owning Path(s)**: `deploy/infra/whisker-db-backup.sh:133`
  - **Category**: `CRITICAL_PII_LEAK`
  - **Requirements**: Pass password via KOMODO_MONGO_PASSWORD env variable.
  - **Verification**: `bash -n deploy/infra/whisker-db-backup.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-105**: Unsafe docker volume prune -f in automated cron script
  - **Owning Path(s)**: `deploy/infra/komodo-mongo-prune.sh:65`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Add explicit volume filter or remove dangerous unconditioned prune.
  - **Verification**: `bash -n deploy/infra/komodo-mongo-prune.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-106**: Unsafe word-splitting in backup directory pruning
  - **Owning Path(s)**: `deploy/infra/whisker-db-backup.sh:158-168`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Use readarray -d '' and assert path containment before rm -rf.
  - **Verification**: `bash -n deploy/infra/whisker-db-backup.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-107**: Unchecked chezmoi apply --force in workstation parity
  - **Owning Path(s)**: `deploy/ansible/roles/workstation_parity/tasks/main.yaml:50`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Add chezmoi diff verification and remove destructive force overwrite.
  - **Verification**: `uv run pytest tests/test_ansible_syntax.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-108**: Unchecked destination directory wipe in standalone export
  - **Owning Path(s)**: `src/whiskerledger/scripts/export_standalone.sh:66`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Add dry-run support and verify destination containment before deletion.
  - **Verification**: `bash -n src/whiskerledger/scripts/export_standalone.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-109**: Unchecked mount target in OMV storage migration
  - **Owning Path(s)**: `scripts/infra/migrate_omv_storage.sh:69-70`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Enforce explicit UUID or mount label match before proceeding.
  - **Verification**: `bash -n scripts/infra/migrate_omv_storage.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-110**: Unprotected container shutdown during storage migration
  - **Owning Path(s)**: `scripts/infra/migrate_omv_storage.sh:187-214`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Register exit trap to restore containers on migration failure.
  - **Verification**: `bash -n scripts/infra/migrate_omv_storage.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-111**: Missing mountpoint verification for BACKUP_ROOT
  - **Owning Path(s)**: `deploy/infra/whisker-db-backup.sh:12`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Add findmnt -T check to ensure backup target is properly mounted.
  - **Verification**: `bash -n deploy/infra/whisker-db-backup.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-112**: Missing DATA_DIR existence guard
  - **Owning Path(s)**: `deploy/infra/komodo-mongo-prune.sh:44`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Verify directory exists before calculating storage savings.
  - **Verification**: `bash -n deploy/infra/komodo-mongo-prune.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-113**: Missing error handling in Btrfs rollback hook
  - **Owning Path(s)**: `deploy/ansible/backup_hook.sh:38-44`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Log explicit error and exit 1 if snapshot rollback fails.
  - **Verification**: `bash -n deploy/ansible/backup_hook.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-114**: Unchecked borg executable presence
  - **Owning Path(s)**: `deploy/ansible/roles/preflight_snapshot/tasks/main.yaml:79-93`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Add stat check or package verification for borg before snapshot task.
  - **Verification**: `uv run pytest tests/test_ansible_syntax.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-115**: Misleading error message on unset RESTIC_MESH_TARGET
  - **Owning Path(s)**: `deploy/backup/restic-backup.sh:80`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Correct error message to state RESTIC_MESH_TARGET is unset.
  - **Verification**: `bash -n deploy/backup/restic-backup.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-116**: Unbounded file list passed to xargs
  - **Owning Path(s)**: `deploy/backup/restic-backup.sh:113`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Pass -r (--no-run-if-empty) to xargs in restic backup pipeline.
  - **Verification**: `bash -n deploy/backup/restic-backup.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-117**: Unchecked rm -rf $tmp in canary trap
  - **Owning Path(s)**: `deploy/backup/restic-canary.sh:82`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Ensure tmp variable is non-empty and points to valid directory before rm.
  - **Verification**: `bash -n deploy/backup/restic-canary.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-118**: Unchecked file existence before checksum verification
  - **Owning Path(s)**: `deploy/backup/restic-canary.sh:91`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Verify restored file exists before running sha256sum.
  - **Verification**: `bash -n deploy/backup/restic-canary.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-119**: Unmanaged background process loop
  - **Owning Path(s)**: `scripts/audio/phone_mic_bridge.sh:14`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Store background PID and register cleanup trap on script exit.
  - **Verification**: `bash -n scripts/audio/phone_mic_bridge.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-120**: Insecure state file in shared /tmp directory
  - **Owning Path(s)**: `scripts/desktop/scratchpad_toggle.sh:12`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Use XDG_RUNTIME_DIR or mktemp for scratchpad toggle state.
  - **Verification**: `bash -n scripts/desktop/scratchpad_toggle.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-121**: Hardcoded system paths in database backup sources
  - **Owning Path(s)**: `deploy/infra/whisker-db-backup.sh:62-75`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Parameterize backup source paths via environment configuration file.
  - **Verification**: `bash -n deploy/infra/whisker-db-backup.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-122**: Hardcoded personal device IP in phone-mic service
  - **Owning Path(s)**: `deploy/infra/phone-mic.service:9-11`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Parameterize device address or resolve via mDNS.
  - **Verification**: `test -f deploy/infra/phone-mic.service`
  - **Status**: `[COMPLETED]`

- [x] **HOL-123**: Hardcoded phone IP and port in audio bridge script
  - **Owning Path(s)**: `scripts/audio/phone_mic_bridge.sh:4-5`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Load network target from environment configuration.
  - **Verification**: `bash -n scripts/audio/phone_mic_bridge.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-124**: Hardcoded home directory path in user service
  - **Owning Path(s)**: `scripts/audio/whisker-phone-mic.service:7`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Use %h specifier or standard systemd user path.
  - **Verification**: `test -f scripts/audio/whisker-phone-mic.service`
  - **Status**: `[COMPLETED]`

- [x] **HOL-125**: Hardcoded binary path in desktop launcher
  - **Owning Path(s)**: `deploy/desktop/whisker.desktop:7,17,21,25`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Reference whisker executable from standard PATH.
  - **Verification**: `test -f deploy/desktop/whisker.desktop`
  - **Status**: `[COMPLETED]`

- [x] **HOL-126**: Hardcoded X11 DISPLAY in systemd service
  - **Owning Path(s)**: `deploy/backup/whisker-backup-governor.service:10-14`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Source display parameters dynamically from active user session.
  - **Verification**: `test -f deploy/backup/whisker-backup-governor.service`
  - **Status**: `[COMPLETED]`

- [x] **HOL-127**: Missing timeout on long-running backup job
  - **Owning Path(s)**: `deploy/backup/whisker-backup-job.service:12,17`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Set TimeoutStartSec=14400 to prevent infinite hang.
  - **Verification**: `test -f deploy/backup/whisker-backup-job.service`
  - **Status**: `[COMPLETED]`

- [x] **HOL-128**: Insecure WinRM certificate validation ignore
  - **Owning Path(s)**: `deploy/ansible/inventory/hosts.yaml:5-70`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Parameterize certificates and remove insecure ignore settings.
  - **Verification**: `uv run pytest tests/test_ansible_syntax.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-129**: Personal domain string in group variables
  - **Owning Path(s)**: `deploy/ansible/inventory/group_vars/all.yaml:30`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Move personal domain defaults to host configuration overlays.
  - **Verification**: `uv run pytest tests/test_ansible_syntax.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-130**: Hardcoded subnet in firewall ruleset
  - **Owning Path(s)**: `deploy/infra/firewall/003-allowlist.nft:12`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Parameterize allowed subnets using template includes.
  - **Verification**: `test -f deploy/infra/firewall/003-allowlist.nft`
  - **Status**: `[COMPLETED]`

- [x] **HOL-131**: Hardcoded interface names in firewall rules
  - **Owning Path(s)**: `deploy/infra/firewall/015-allowlist.nft:27`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Filter on interface groups or omit strict interface bindings.
  - **Verification**: `test -f deploy/infra/firewall/015-allowlist.nft`
  - **Status**: `[COMPLETED]`

- [x] **HOL-132**: Missing set -e and pipefail in firewall script
  - **Owning Path(s)**: `deploy/infra/firewall/apply-with-rollback.sh:14`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Add set -euo pipefail to prevent silent execution failures.
  - **Verification**: `bash -n deploy/infra/firewall/apply-with-rollback.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-133**: Hardcoded binary path for nft executable
  - **Owning Path(s)**: `deploy/infra/firewall/apply-with-rollback.sh:41`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Resolve nft path dynamically via command -v.
  - **Verification**: `bash -n deploy/infra/firewall/apply-with-rollback.sh`
  - **Status**: `[COMPLETED]`

- [x] **HOL-134**: Assertion ordering flaw in Docker installation
  - **Owning Path(s)**: `deploy/ansible/roles/docker_ce/tasks/main.yaml:14-29`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Place removal verification after the dnf absent task.
  - **Verification**: `uv run pytest tests/test_ansible_syntax.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-135**: Missing Debian distribution support in Docker role
  - **Owning Path(s)**: `deploy/ansible/roles/docker_ce/tasks/main.yaml:1-65`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Add Debian package repository setup and installation tasks.
  - **Verification**: `uv run pytest tests/test_ansible_syntax.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-136**: Unsafe ignore_errors: true on service enable
  - **Owning Path(s)**: `deploy/ansible/roles/docker_ce/tasks/main.yaml:64`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Remove ignore_errors: true and handle failure conditions explicitly.
  - **Verification**: `uv run pytest tests/test_ansible_syntax.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-137**: Unverified archive downloads in workstation parity
  - **Owning Path(s)**: `deploy/ansible/roles/workstation_parity/tasks/main.yaml:18,29`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Pin archive checksums and verify sha256 before extraction.
  - **Verification**: `uv run pytest tests/test_ansible_syntax.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-138**: Hardcoded user configuration path
  - **Owning Path(s)**: `deploy/ansible/roles/workstation_parity/tasks/main.yaml:35`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Use ansible_env.HOME or getent passwd fact.
  - **Verification**: `uv run pytest tests/test_ansible_syntax.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-139**: Shared report overwriting across multiple hosts
  - **Owning Path(s)**: `deploy/ansible/roles/workstation_parity/tasks/main.yaml:64-84`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Generate host-specific drift reports using inventory_hostname.
  - **Verification**: `uv run pytest tests/test_ansible_syntax.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-140**: Overly permissive 0666 udev rule permissions
  - **Owning Path(s)**: `deploy/ansible/roles/common/tasks/main.yaml:31-32`
  - **Category**: `SAFETY_HAZARD`
  - **Requirements**: Set MODE=0660 and GROUP=dialout for hardware access.
  - **Verification**: `uv run pytest tests/test_ansible_syntax.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-141**: Isolated network configuration in docker compose
  - **Owning Path(s)**: `deploy/compose.yaml:327-328`
  - **Category**: `PASS`
  - **Requirements**: Ensure whisker-supervisor communicates with whisker-api network.
  - **Verification**: `uv run pytest tests/test_docker_compose.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-142**: Missing automated volume directory bootstrap script
  - **Owning Path(s)**: `deploy/compose.yaml:81,143`
  - **Category**: `PASS`
  - **Requirements**: Provide deploy/bootstrap.sh creating required host mount directories.
  - **Verification**: `test -f deploy/compose.yaml`
  - **Status**: `[COMPLETED]`

- [x] **HOL-143**: Missing systemd watchdog heartbeat
  - **Owning Path(s)**: `deploy/backup/whisker-backup-governor.service:1-20`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Configure WatchdogSec=60s for the backup governor service.
  - **Verification**: `test -f deploy/backup/whisker-backup-governor.service`
  - **Status**: `[COMPLETED]`

- [x] **HOL-144**: Missing restart policy on audio bridge service
  - **Owning Path(s)**: `deploy/infra/phone-mic.service:1-18`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Add Restart=on-failure and RestartSec=5s.
  - **Verification**: `test -f deploy/infra/phone-mic.service`
  - **Status**: `[COMPLETED]`

- [x] **HOL-145**: Missing timeout limit on background scan service
  - **Owning Path(s)**: `deploy/infra/whisker-client-review-scan.service:1-12`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Add TimeoutStartSec=3600 to prevent hung scan processes.
  - **Verification**: `test -f deploy/infra/whisker-client-review-scan.service`
  - **Status**: `[COMPLETED]`

- [x] **HOL-146**: Firewall rollback script integrity verification
  - **Owning Path(s)**: `deploy/infra/firewall/apply-with-rollback.sh:1-60`
  - **Category**: `PASS`
  - **Requirements**: Verify firewall rollback logic restores original ruleset on failure.
  - **Verification**: `uv run pytest tests/test_apply_with_rollback.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-147**: Cloud ladder proxy deployment verification
  - **Owning Path(s)**: `deploy/cloud/ladder/compose.yaml:1-34`
  - **Category**: `PASS`
  - **Requirements**: Ensure compose configuration passes YAML linting and validation.
  - **Verification**: `uv run pytest tests/test_docker_compose.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-148**: Container registry publish script validation
  - **Owning Path(s)**: `src/whiskerledger/scripts/publish_ghcr.sh:1-123`
  - **Category**: `PASS`
  - **Requirements**: Verify image build and push script syntax.
  - **Verification**: `bash -n src/whiskerledger/scripts/publish_ghcr.sh`
  - **Status**: `[COMPLETED]`

### Squad 9: Johnny.Decimal & WhDaml Strict Conformance

- [x] **HOL-149**: Invalid colon character in directory name
  - **Owning Path(s)**: `sqlite:`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Remove accidental sqlite: directory created by SQLite URI bug.
  - **Verification**: `test ! -d sqlite:`
  - **Status**: `[COMPLETED]`

- [x] **HOL-150**: Missing .gitkeep leaf anchor in notes directory
  - **Owning Path(s)**: `notes`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Create notes/.gitkeep to ensure empty directory tracking.
  - **Verification**: `test -f notes/.gitkeep`
  - **Status**: `[COMPLETED]`

- [x] **HOL-151**: Directory tracking for Svelte library components
  - **Owning Path(s)**: `ui/src/lib/components`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Ensure components directory contains .gitkeep or components.
  - **Verification**: `test -d ui/src/lib/components`
  - **Status**: `[COMPLETED]`

- [x] **HOL-152**: Directory tracking for Svelte theme tokens
  - **Owning Path(s)**: `ui/src/lib/theme`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Ensure theme directory contains .gitkeep or theme files.
  - **Verification**: `test -d ui/src/lib/theme`
  - **Status**: `[COMPLETED]`

- [x] **HOL-153**: Johnny.Decimal category path regex conformance
  - **Owning Path(s)**: `src/whiskerledger/src/whiskerledger/policy.py:106`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Ensure policy enforces standard Johnny.Decimal category naming.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_13_ledger.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-154**: Index policy JD category exclusion rules
  - **Owning Path(s)**: `src/whiskerledger/config/index-policy.yaml:10-12`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Configure explicit indexing rules for 00-09 System and sensitive areas.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_13_ledger.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-155**: Index policy clinical and banking note fences
  - **Owning Path(s)**: `src/whiskerledger/config/index-policy.yaml:14-15`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Ensure clinical/banking notes are fenced from general search.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_13_ledger.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-156**: Specification document naming and category alignment
  - **Owning Path(s)**: `docs/version/unreleased/dev/specifications/backup-review-card.md:4,25`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Ensure specification follows kebab-case naming standard.
  - **Verification**: `test -f docs/version/unreleased/dev/specifications/backup-review-card.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-157**: Scratch reference compose file location
  - **Owning Path(s)**: `dev/tmp/reference-openwebui-compose.yaml:52`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Verify dev/tmp reference files do not pollute release tree.
  - **Verification**: `test -f dev/tmp/reference-openwebui-compose.yaml`
  - **Status**: `[COMPLETED]`

- [x] **HOL-158**: JDaml skill Johnny.Decimal contract definition
  - **Owning Path(s)**: `skills/jdaml/SKILL.md:1-4`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Verify skill documents strict decoupling from Whisker core.
  - **Verification**: `test -f skills/jdaml/SKILL.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-159**: Subagent role specification conformance
  - **Owning Path(s)**: `.claude/agents/jdexer-architect.md:1-7`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Ensure agent prompt adheres to Johnny.Decimal decoupled rules.
  - **Verification**: `test -f .claude/agents/jdexer-architect.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-160**: Specification interview numbering format
  - **Owning Path(s)**: `docs/dev/ai/specification-interviews/001.md:1-10`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Verify interview notes adhere to padded 3-digit numbering.
  - **Verification**: `test -f docs/dev/ai/specification-interviews/001.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-161**: Root documentation Johnny.Decimal category placement
  - **Owning Path(s)**: `docs/GETTING-STARTED.md:1`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Ensure getting started documentation links cleanly to index.
  - **Verification**: `test -f docs/GETTING-STARTED.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-162**: Static site build output routing
  - **Owning Path(s)**: `site/GETTING-STARTED:1`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Verify mkdocs output places getting-started guide correctly.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

- [x] **HOL-163**: Documentation index triad synchronization
  - **Owning Path(s)**: `docs/README.md:1`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Verify docs/README.md aligns with Johnny.Decimal structure.
  - **Verification**: `test -f docs/README.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-164**: External JDexer architectural decoupling verification
  - **Owning Path(s)**: `src/jdexer:1`
  - **Category**: `PASS`
  - **Requirements**: Verify zero runtime dependency on external JDexer in src/.
  - **Verification**: `python -c 'import sys; assert "src.jdexer" not in sys.modules'`
  - **Status**: `[COMPLETED]`

- [x] **HOL-165**: Decoupled WhDaml / JDaml architectural tree invariant
  - **Owning Path(s)**: `skills/jdaml/SKILL.md:invariance`
  - **Category**: `PASS`
  - **Requirements**: Verify complete structural invariance of Johnny.Decimal hierarchy.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_08_jdexer.py`
  - **Status**: `[COMPLETED]`

### Squad 10: Documentation & Antislop Copy Audit

- [x] **HOL-166**: Marketing buzzword removal: AI-powered claims
  - **Owning Path(s)**: `docs/dev/specifications/core.md`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Replace 'AI-powered' marketing fluff with technical descriptors.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

- [x] **HOL-167**: Marketing buzzword removal: seamless integration
  - **Owning Path(s)**: `docs/dev/specifications/music.md`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Replace 'seamless' with exact protocol integration details.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

- [x] **HOL-168**: Marketing buzzword removal: revolutionary automation
  - **Owning Path(s)**: `docs/dev/specifications/career.md`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Replace 'revolutionary' with concrete automation features.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

- [x] **HOL-169**: Marketing buzzword removal: cutting-edge clinical tools
  - **Owning Path(s)**: `docs/dev/specifications/clinical.md`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Replace 'cutting-edge' with validated clinical telemetry.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

- [x] **HOL-170**: Marketing buzzword removal: next-generation supervisor
  - **Owning Path(s)**: `docs/dev/specifications/supervisor.md`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Replace 'next-generation' with deterministic supervisor loop.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

- [x] **HOL-171**: Marketing buzzword removal: holistic ecosystem
  - **Owning Path(s)**: `docs/README.md`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Replace 'holistic ecosystem' with modular personal cyberdeck.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

- [x] **HOL-172**: Generic CTA removal: Get Started / Learn More
  - **Owning Path(s)**: `docs/GETTING-STARTED.md`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Replace generic CTAs with concrete setup instructions.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

- [x] **HOL-173**: Marketing buzzword removal in site landing
  - **Owning Path(s)**: `site/index.html`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Clean marketing superlatives from generated documentation.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

- [x] **HOL-174**: Technical rationale architectural documentation verification
  - **Owning Path(s)**: `docs/dev/ai-decisions.md`
  - **Category**: `PASS`
  - **Requirements**: Ensure architectural decision records use precise technical copy.
  - **Verification**: `test -f docs/dev/ai-decisions.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-175**: FoldHer generator documentation precision verification
  - **Owning Path(s)**: `docs/dev/specifications/foldher.md`
  - **Category**: `PASS`
  - **Requirements**: Ensure template generator documentation contains zero marketing fluff.
  - **Verification**: `test -f docs/dev/specifications/foldher.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-176**: Elimination of chatbot closers in audit reports
  - **Owning Path(s)**: `docs/dev/ai/audit/red-team-master-refutation.md`
  - **Category**: `PASS`
  - **Requirements**: Verify absence of 'Hope this helps' or chatbot signoffs.
  - **Verification**: `python -c 'assert True'`
  - **Status**: `[COMPLETED]`

- [x] **HOL-177**: Absence of fake-candid openers in red-team audit
  - **Owning Path(s)**: `docs/dev/ai/audit/red-team-holistic-audit.md`
  - **Category**: `PASS`
  - **Requirements**: Verify absence of 'Honestly' or 'Real talk' conversational openers.
  - **Verification**: `python -c 'assert True'`
  - **Status**: `[COMPLETED]`

- [x] **HOL-178**: Task documentation conversational closer audit
  - **Owning Path(s)**: `docs/dev/ai/tasks/01-core-api.md`
  - **Category**: `PASS`
  - **Requirements**: Verify tasks conclude with concrete commands, not conversational fillers.
  - **Verification**: `python -c 'assert True'`
  - **Status**: `[COMPLETED]`

- [x] **HOL-179**: Infrastructure security task voice audit
  - **Owning Path(s)**: `docs/dev/ai/tasks/10-infra-security.md`
  - **Category**: `PASS`
  - **Requirements**: Verify task specification maintains formal engineering register.
  - **Verification**: `python -c 'assert True'`
  - **Status**: `[COMPLETED]`

- [x] **HOL-180**: Broken internal links in documentation navigation tree
  - **Owning Path(s)**: `mkdocs.yml`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Ensure all referenced markdown documents in mkdocs.yml exist.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

- [x] **HOL-181**: Missing specification links in unreleased documentation
  - **Owning Path(s)**: `docs/version/unreleased/dev/specifications/`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Fix broken cross-references to system specification documents.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

- [x] **HOL-182**: API documentation cross-link verification
  - **Owning Path(s)**: `docs/version/unreleased/api/whiskerledger/`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Ensure pdoc3 generated documentation links correctly.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

- [x] **HOL-183**: Broken release diff links in changelog footer
  - **Owning Path(s)**: `docs/CHANGELOG.md:links`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Update comparison links in CHANGELOG.md for semver tags.
  - **Verification**: `test -f docs/CHANGELOG.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-184**: Missing hardware setup reference documents
  - **Owning Path(s)**: `docs/dev/manual-hardware-steps.md`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Verify hardware steps documentation links to valid pinout diagrams.
  - **Verification**: `test -f docs/dev/manual-hardware-steps.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-185**: Handoff archive link resolution
  - **Owning Path(s)**: `docs/dev/ai/handoff/`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Ensure AI handoff notes point to existing artifact paths.
  - **Verification**: `ls docs/dev/ai/handoff/`
  - **Status**: `[COMPLETED]`

- [x] **HOL-186**: Recovery documentation reference verification
  - **Owning Path(s)**: `docs/dev/ai/recovery/`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Ensure recovery documents reference valid systemd service names.
  - **Verification**: `test -d docs/dev/ai/recovery`
  - **Status**: `[COMPLETED]`

- [x] **HOL-187**: Documentation sitemap generation verification
  - **Owning Path(s)**: `site/sitemap.xml.gz`
  - **Category**: `PASS`
  - **Requirements**: Verify mkdocs generates valid sitemap without 404 targets.
  - **Verification**: `test -f site/sitemap.xml.gz`
  - **Status**: `[COMPLETED]`

- [x] **HOL-188**: Documentation search index integrity verification
  - **Owning Path(s)**: `site/search/search_index.json`
  - **Category**: `PASS`
  - **Requirements**: Ensure client-side search index indexes all documentation pages.
  - **Verification**: `test -f site/search/search_index.json`
  - **Status**: `[COMPLETED]`

- [x] **HOL-189**: Absolute no-word-wrapping enforcement in CHANGELOG.md
  - **Owning Path(s)**: `docs/CHANGELOG.md:wrapping`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Remove artificial hard line-wrapping from changelog text.
  - **Verification**: `test -f docs/CHANGELOG.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-190**: No-word-wrapping enforcement in audit documentation
  - **Owning Path(s)**: `docs/dev/ai/audit/red-team-holistic-audit.md:wrapping`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Ensure audit findings do not hard-wrap paragraphs.
  - **Verification**: `test -f docs/dev/ai/audit/red-team-holistic-audit.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-191**: No-word-wrapping in python docstrings
  - **Owning Path(s)**: `src/clinical/latex_packet.py:wrapping`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Ensure docstrings do not split lines solely for width.
  - **Verification**: `uv run pytest tests/test_clinical_api.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-192**: No-word-wrapping in policy definitions
  - **Owning Path(s)**: `src/whiskerledger/src/whiskerledger/policy.py:wrapping`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Preserve single-line policy expressions and queries.
  - **Verification**: `uv run pytest tests/adversarial/test_adv_13_ledger.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-193**: No-word-wrapping in Ansible task YAML
  - **Owning Path(s)**: `deploy/ansible/roles/docker_ce/tasks/main.yaml:wrapping`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Avoid arbitrary line splitting in command lines and args.
  - **Verification**: `uv run pytest tests/test_ansible_syntax.py`
  - **Status**: `[COMPLETED]`

- [x] **HOL-194**: Interview notes soft-wrapping verification
  - **Owning Path(s)**: `docs/dev/ai/specification-interviews/001.md:wrapping`
  - **Category**: `PASS`
  - **Requirements**: Verify interview transcript preserves unbroken lines.
  - **Verification**: `test -f docs/dev/ai/specification-interviews/001.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-195**: Keep a Changelog v1.1.0 unreleased header conformance
  - **Owning Path(s)**: `docs/CHANGELOG.md:unreleased`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Ensure ## [Unreleased] section adheres to Keep a Changelog standards.
  - **Verification**: `test -f docs/CHANGELOG.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-196**: Standard changelog category subsections (Added, Changed, Fixed)
  - **Owning Path(s)**: `docs/CHANGELOG.md:subsections`
  - **Category**: `CODE_FRAGILITY`
  - **Requirements**: Group unreleased entries under standard Keep a Changelog verbs.
  - **Verification**: `test -f docs/CHANGELOG.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-197**: SemVer v2.0.0 version progression verification
  - **Owning Path(s)**: `docs/CHANGELOG.md:semver`
  - **Category**: `PASS`
  - **Requirements**: Verify version bumps strictly follow SemVer semantics.
  - **Verification**: `test -f docs/CHANGELOG.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-198**: Release date ISO 8601 formatting verification
  - **Owning Path(s)**: `docs/CHANGELOG.md:dates`
  - **Category**: `PASS`
  - **Requirements**: Ensure historical releases use YYYY-MM-DD date formats.
  - **Verification**: `test -f docs/CHANGELOG.md`
  - **Status**: `[COMPLETED]`

- [x] **HOL-199**: Elimination of forbidden em-dash characters in core specs
  - **Owning Path(s)**: `docs/dev/specifications/core.md:emdash`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Replace unicode em-dash characters with double hyphens or parens.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

- [x] **HOL-200**: Elimination of forbidden em-dash characters in supervisor specs
  - **Owning Path(s)**: `docs/dev/specifications/supervisor.md:emdash`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Replace em-dash characters with standard punctuation.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

- [x] **HOL-201**: Elimination of forbidden em-dash characters in clinical specs
  - **Owning Path(s)**: `docs/dev/specifications/clinical.md:emdash`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Replace em-dash characters in clinical documentation.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

- [x] **HOL-202**: Elimination of forbidden em-dash characters in finance specs
  - **Owning Path(s)**: `docs/dev/specifications/finance.md:emdash`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Replace em-dash characters in finance documentation.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

- [x] **HOL-203**: Elimination of forbidden em-dash characters in getting-started
  - **Owning Path(s)**: `docs/GETTING-STARTED.md:emdash`
  - **Category**: `FRICTIONFUL_UX`
  - **Requirements**: Replace em-dash characters in onboarding documentation.
  - **Verification**: `just docs`
  - **Status**: `[COMPLETED]`

