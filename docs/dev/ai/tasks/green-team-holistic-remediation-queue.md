# Green Team Holistic Remediation Queue: 32 Priority Engineering Tasks

**Date**: 2026-11-27
**Authority**: Master Remediation Directive under Rule 12 Sliding-Window Queue (`worktree="current"`)
**Source Document**: `docs/dev/ai/audit/red-team-holistic-audit.md` (203 findings audited)
**Invariant Protocol**: Cartesian Zero-Trust Invariant ("Unless You See It, Don't Believe It")
**Target Concurrency**: Up to 10 active sub-agents operating on disjoint file domains

---

## Queue Summary

| Batch Identifier | Domain Description | Task Count | Status |
|---|---|---|---|
| Batch A | Critical PII & Secret Scrubbing | 6 tasks (A01 - A06) | Completed |
| Batch B | API Security & Boundary Interception | 9 tasks (B01 - B09) | Completed |
| Batch C | UI Accessibility & WCAG AA Compliance | 9 tasks (C01 - C09) | Completed |
| Batch D | Neurodivergent Anti-Guilt UX | 6 tasks (D01 - D06) | Completed |
| Batch E | Database & Concurrency Robustness | 6 tasks (E01 - E06) | Completed |
| **Total Queue** | **Holistic Red Team Remediation** | **32 tasks** | **100% Completed** |

---

## Batch A: Critical PII & Secret Scrubbing

### Task A01: Strip `sqlite:` URI Scheme in Database Path Resolution
- **Target Files**: `src/clinical/db.py:27`, `src/finance/db.py:24`, `src/core/database.py:170`
- **Objective**: Prevent URI schemes (`sqlite:///` or `sqlite+aiosqlite:///`) from creating spurious `./sqlite:` directories in repository root when wrapped with `Path()`.
- **Remediation**: Strip URI prefixes before `Path` instantiation and directory creation.
- **Verification**: `python -c "from src.clinical.db import make_engine; make_engine('sqlite:////tmp/clean_test.db')"` and check that `./sqlite:` is never created.
- **Status**: [COMPLETED]

### Task A02: Externalize Redacted Legal Names to Environment Variable
- **Target Files**: `src/core/purge.py:228-235`, `src/whiskerledger/src/whiskerledger/policy.py:41-45`
- **Objective**: Remove hardcoded operator legal name strings from core codebase and policies; load redaction targets dynamically from `os.environ.get("WHISKER_REDACT_NAMES")`.
- **Remediation**: Use generic defaults (`Lyra Phasma`, `Jane Doe`, `John Doe`) and combine with comma-separated names from `WHISKER_REDACT_NAMES`.
- **Verification**: `uv run pytest tests/test_privacy_dpo_compliance.py`
- **Status**: [COMPLETED]

### Task A03: Replace Operator Email and Location Defaults in Career Modules
- **Target Files**: `src/career/jobs.py:505`, `src/career/resume.py:125`
- **Objective**: Clean residual personal email (`whinyaan@disroot.org`) and municipality location (`Dasmariñas, PH`) from career models.
- **Remediation**: Replace with RFC placeholder `applicant@example.com | github.com/example`.
- **Verification**: `uv run pytest tests/test_career_applier.py`
- **Status**: [COMPLETED]

### Task A04: Sanitize Unauthenticated `/healthz` Error Messages
- **Target Files**: `src/core/app.py:1225-1260`
- **Objective**: Prevent leakage of internal database filepaths and SQL exceptions to unauthenticated clients visiting `/healthz`.
- **Remediation**: Return static `"unhealthy"` string in HTTP response model and log detailed exception server-side only.
- **Verification**: `uv run pytest tests/test_api_core.py`
- **Status**: [COMPLETED]

### Task A05: Secure Cryptographic Export Passphrase via Request Body
- **Target Files**: `src/clinical/routes.py:908-925`
- **Objective**: Prevent cryptographic passphrase exposure in reverse proxy access logs and URL query parameters.
- **Remediation**: Accept passphrase via request body model `EncryptedExportRequest` while maintaining backward-compatible query parameter fallback.
- **Verification**: `uv run pytest tests/test_clinical_api.py`
- **Status**: [COMPLETED]

### Task A06: Auto-Clean Ephemeral LaTeX Compilation Directories
- **Target Files**: `src/clinical/routes.py:819-835`
- **Objective**: Ensure temporary directories created during LaTeX compilation in `/tmp` are removed after response delivery.
- **Remediation**: Attach `starlette.background.BackgroundTask(shutil.rmtree, out_dir, ignore_errors=True)` to `FileResponse`.
- **Verification**: `uv run pytest tests/test_clinical_api.py`
- **Status**: [COMPLETED]

---

## Batch B: API Security & Boundary Interception

### Task B01: Fail-Closed System Boundary Check on Arbitrary File Reads
- **Target Files**: `src/core/app.py:162-190`, `src/privacy.py:562-585`
- **Objective**: Block unauthorized host file exfiltration (`/etc/passwd`, `~/.ssh/id_rsa`) via `/api/v1/system/file-read`.
- **Remediation**: Reject access to sensitive system directories and paths outside allowed system scopes.
- **Verification**: `uv run pytest tests/test_privacy_boundary.py tests/test_privacy_dpo_compliance.py`
- **Status**: [COMPLETED]

### Task B02: Validate and Confine Voice Memo Audio and Archive Paths
- **Target Files**: `src/core/app.py:444-486`, `src/life/voice_inbox.py:270-274`
- **Objective**: Prevent arbitrary file relocation or deletion through unvalidated `audio_path` and `archive_dir` parameters.
- **Remediation**: Enforce audio extension whitelisting (`.wav`, `.mp3`, `.ogg`, `.flac`, `.m4a`) and resolve containment before processing.
- **Verification**: `uv run pytest tests/test_life.py`
- **Status**: [COMPLETED]

### Task B03: Implement RFC #001 Safe Words and Code Words Interceptor in Chat Failover
- **Target Files**: `src/core/chat_failover.py:46-75`
- **Objective**: Immediately intercept RFC #001 Safe Words (`Red`, `Orange`, `Yellow`) and Code Words (`Black`, `Blue`) and deliver crisis grounding responses without routing to external LLM providers.
- **Remediation**: Add crisis cue check before provider iteration yielding dedicated grounding events.
- **Verification**: `uv run pytest tests/test_chat_stream.py`
- **Status**: [COMPLETED]

### Task B04: Handle Cooling-Off Unlock PermissionError in Kanban Task Updates
- **Target Files**: `src/core/app.py:376-435`
- **Objective**: Catch `PermissionError` when attempting to unlock rejected cooling-off items and return HTTP 403 Forbidden instead of unhandled 500.
- **Remediation**: Add `except (KeyError, PermissionError)` block mapping to HTTP 403.
- **Verification**: `uv run pytest tests/test_finance.py tests/test_api_core.py`
- **Status**: [COMPLETED]

### Task B05: Catch Slug Validation Errors in Purge Shredder Endpoint
- **Target Files**: `src/core/app.py:950-994`
- **Objective**: Prevent unhandled 500 Internal Server Error when an invalid or malicious repository slug is processed for purging.
- **Remediation**: Catch `ValueError` from `validate_repo_slug` and map to HTTP 400 Bad Request.
- **Verification**: `uv run pytest tests/test_client_review_scan.py`
- **Status**: [COMPLETED]

### Task B06: Constrain Review Scan Repo Count and Handle Subprocess Errors
- **Target Files**: `src/core/app.py:1025-1070`
- **Objective**: Guard against DoS via unbounded repository lists and unhandled `CalledProcessError` during restic snapshot scans.
- **Remediation**: Constrain `repo_names` to max 50 items and catch subprocess execution exceptions safely.
- **Verification**: `uv run pytest tests/test_client_review_scan.py`
- **Status**: [COMPLETED]

### Task B07: Guard Transaction Lookup Against Oversized Integer String Conversion
- **Target Files**: `src/finance/routes.py:398-410`
- **Objective**: Prevent Python 3.11+ `ValueError: Exceeds the limit (4300 digits) for integer string conversion` on transaction lookup.
- **Remediation**: Enforce length check (`len(transaction_id) <= 32`) prior to `int(transaction_id)` conversion.
- **Verification**: `uv run pytest tests/test_finance.py`
- **Status**: [COMPLETED]

### Task B08: Reject Non-Finite and Infinite Prices in Finance Vault Intercept
- **Target Files**: `src/finance/routes.py:298-305, 592-620`
- **Objective**: Prevent unhandled 500 server crashes when IEEE 754 `Infinity` or `NaN` is sent to `/api/v1/finance/vault/intercept`.
- **Remediation**: Add `allow_inf_nan=False`, bounds `ge=0.0, le=100_000_000.0`, and catch `ValueError`.
- **Verification**: `uv run pytest tests/test_finance.py`
- **Status**: [COMPLETED]

### Task B09: Handle Missing Numerical Values in Receipt Parser
- **Target Files**: `src/finance/routes.py:418-435`
- **Objective**: Catch `ValueError` raised by `parse_amount_and_currency` when an email receipt lacks numerical price data.
- **Remediation**: Map `ValueError` to HTTP 422 Unprocessable Entity instead of bubbling unhandled 500 error.
- **Verification**: `uv run pytest tests/test_finance.py`
- **Status**: [COMPLETED]

---

## Batch C: UI Accessibility & WCAG AA Compliance

### Task C01: Enhance Form Input Border Contrast (WCAG 1.4.11)
- **Target Files**: `ui/src/routes/+page.svelte:1174, 1185, 1197, 1228, 1242, 1258, 1352`
- **Objective**: Fix form input borders failing the 3:1 non-text contrast threshold against dark backgrounds.
- **Remediation**: Update input border token from `#353648` (1.45:1) to `#72748e` (3.77:1).
- **Verification**: `npm run check` in `ui/` or AST/syntax verification.
- **Status**: [COMPLETED]

### Task C02: Lighten Muted Text for 4.5:1 AA Contrast (WCAG 1.4.3)
- **Target Files**: `ui/tailwind.config.ts:18`, `ui/src/routes/+page.svelte`
- **Objective**: Elevate muted text color contrast from 4.24:1 / 3.61:1 to exceed 4.5:1 on elevated and hover surfaces.
- **Remediation**: Update muted color token to `#a6a3b8` (yielding 5.80:1 contrast).
- **Verification**: Color contrast calculation verification.
- **Status**: [COMPLETED]

### Task C03: Restore Keyboard Accessibility to File Upload Input (WCAG 2.1.1)
- **Target Files**: `ui/src/routes/+page.svelte:1403-1409`
- **Objective**: Ensure keyboard-only operators can focus and activate file upload controls.
- **Remediation**: Replace `class="hidden"` with `class="sr-only focus:not-sr-only"`.
- **Verification**: Element inspection in template.
- **Status**: [COMPLETED]

### Task C04: Add Explicit ARIA Labels to Bare Symbol Controls (WCAG 4.1.2)
- **Target Files**: `ui/src/routes/+page.svelte:1476-1494`
- **Objective**: Provide accessible names for zoom in (`+`), zoom out (`−`), and modal dismiss buttons.
- **Remediation**: Add `aria-label="Zoom out"` and `aria-label="Zoom in"` attributes.
- **Verification**: Template attribute inspection.
- **Status**: [COMPLETED]

### Task C05: Expose Toggle and Exclusive State via ARIA Attributes (WCAG 4.1.2)
- **Target Files**: `ui/src/routes/+page.svelte:700-720, 736-742, 1503-1510`
- **Objective**: Communicate active state of cognitive mode selector, auto-refresh, and text selection to assistive technology.
- **Remediation**: Add `aria-pressed` attributes matching boolean state expressions.
- **Verification**: Template attribute inspection.
- **Status**: [COMPLETED]

### Task C06: Enforce 44x44px Minimum Touch Target Sizes (WCAG 2.5.8)
- **Target Files**: `ui/src/routes/+layout.svelte:67-73`, `ui/src/routes/+page.svelte:689, 1109, 1476, 1567, 1580`
- **Objective**: Prevent touch target failures on cyberdeck touchscreens and mobile displays.
- **Remediation**: Add `min-h-[44px] min-w-[44px] flex items-center justify-center` to interactive buttons and links.
- **Verification**: Style rule verification.
- **Status**: [COMPLETED]

### Task C07: Announce Alerts and Status Updates via ARIA Live Regions (WCAG 4.1.3)
- **Target Files**: `ui/src/routes/+page.svelte:748-761, 1552-1577`
- **Objective**: Enable screen readers to announce supervisor error banners and toast notifications.
- **Remediation**: Add `role="alert"` on error banners and `role="status" aria-live="polite"` on notification containers.
- **Verification**: Template attribute inspection.
- **Status**: [COMPLETED]

### Task C08: Enforce Responsive Width on Modal PDF Viewer (WCAG 1.4.10)
- **Target Files**: `ui/src/routes/+page.svelte:1538`
- **Objective**: Eliminate horizontal layout blowout and content clipping on mobile viewports (<600px).
- **Remediation**: Replace fixed `w-[600px]` with responsive `w-full max-w-[600px] h-[55vh] min-h-[300px]`.
- **Verification**: Template class verification.
- **Status**: [COMPLETED]

### Task C09: Enable Text Scaling and Pinch-to-Zoom in Mobile Viewport (WCAG 1.4.4)
- **Target Files**: `mobile/src/app.html:6`
- **Objective**: Remove zoom restrictions so mobile operators on `tapas-aoi-neko` can zoom up to 200%.
- **Remediation**: Remove `maximum-scale=1.0, user-scalable=no` from viewport meta tag.
- **Verification**: Viewport meta tag inspection.
- **Status**: [COMPLETED]

---

## Batch D: Neurodivergent Anti-Guilt UX

### Task D01: Implement RFC #001 Safe Word Interceptor in UI Chat
- **Target Files**: `ui/src/routes/+page.svelte:528-552`
- **Objective**: Intercept safe words (`Red`, `Orange`, `Yellow`, `Black`, `Blue`) immediately in client-side chat to halt simulation and show compassionate grounding copy.
- **Remediation**: Add cue detector in `sendPlanningMessage()` pausing tasks and rendering immediate distress grounding.
- **Verification**: Component logic verification.
- **Status**: [COMPLETED]

### Task D02: Add Top-Level Rapid Health Bar for Low-Energy Check-Ins
- **Target Files**: `ui/src/routes/+page.svelte:760-800`
- **Objective**: Meet the 2-click / 2-minute post-commute exhaustion threshold with rapid medication and mood logging buttons.
- **Remediation**: Add compact "Rapid Health Bar" with 1-click evening meds confirmation and 4-quadrant mood check-in.
- **Verification**: Component markup verification.
- **Status**: [COMPLETED]

### Task D03: Implement Single Task Focus Mode for ADHD Cognitive Load
- **Target Files**: `ui/src/routes/+page.svelte:664-700`
- **Objective**: Mitigate choice paralysis and working memory overload by collapsing 6-column Kanban board to single active task.
- **Remediation**: Add "Single Task Focus" toggle that hides inactive columns and emphasizes active In-Progress task.
- **Verification**: Component state and markup verification.
- **Status**: [COMPLETED]

### Task D04: Replace Fabricated Supervisor Triage Fallback with Empty State Card
- **Target Files**: `ui/src/routes/+page.svelte:283-302, 484-498`
- **Objective**: Comply with Antislop Rule "No fabricated statistics / Never invent facts" by removing fake `triage-default` mock question.
- **Remediation**: Render peaceful empty state card ("All supervisor queries resolved. No pending adjudications.") when queries list is empty.
- **Verification**: Component logic verification.
- **Status**: [COMPLETED]

### Task D05: Add Skeleton Loaders and Empty State Cards to Avoid Layout Flash
- **Target Files**: `ui/src/routes/+page.svelte:928-1085, 1418-1448`
- **Objective**: Prevent layout flashes by displaying pulse skeletons during loading and clear empty states for local files.
- **Remediation**: Render skeleton task cards while `loading` and add `{:else}` empty prompt in file viewer grid.
- **Verification**: Template branch inspection.
- **Status**: [COMPLETED]

### Task D06: Implement Forgiving Input Fallbacks in Clinical Endpoints
- **Target Files**: `src/clinical/routes.py:168-200, 302-312`
- **Objective**: Mitigate operator frustration by defaulting missing timestamps to UTC now, clamping valence/arousal to [-1.0, 1.0], and allowing case-insensitive medication name matching.
- **Remediation**: Add lenient normalization in clinical route handlers before persistence.
- **Verification**: `uv run pytest tests/test_clinical_api.py`
- **Status**: [COMPLETED]

---

## Batch E: Database & Concurrency Robustness

### Task E01: Fix Transaction Retries in Core Database Driver
- **Target Files**: `src/core/database.py:112-135`
- **Objective**: Prevent retrying individual SQL statements inside poisoned SQLite transactions.
- **Remediation**: Delegate transaction management to outer `DatabaseLockRetry` handler without inner statement monkey-patching.
- **Verification**: `uv run pytest tests/test_api_core.py`
- **Status**: [COMPLETED]

### Task E02: Enforce WAL Mode, Busy Timeout, and Foreign Keys Across SQLite Engines
- **Target Files**: `src/clinical/db.py:21-39`, `src/finance/db.py:16-28`
- **Objective**: Prevent `sqlite3.OperationalError: database is locked` on concurrent reads and writes in clinical and finance modules.
- **Remediation**: Configure `PRAGMA journal_mode = WAL`, `PRAGMA busy_timeout = 5000`, and `PRAGMA foreign_keys = ON`.
- **Verification**: `uv run pytest tests/test_clinical.py tests/test_finance.py`
- **Status**: [COMPLETED]

### Task E03: Add FastAPI Lifespan Context Manager for Database Engine Disposal
- **Target Files**: `src/core/app.py:1145, 1173-1187`
- **Objective**: Await `.dispose()` and `.close()` on SQLite and PostgreSQL engines on app shutdown or worker reload.
- **Remediation**: Implement async `lifespan(app: FastAPI)` context manager closing `app.state.db` and `app.state.clinical_service.db`.
- **Verification**: `uv run pytest tests/test_api_core.py`
- **Status**: [COMPLETED]

### Task E04: Thread-Safe Connection Management and WAL Configuration in JobRepository
- **Target Files**: `src/career/jobs.py:773-805`
- **Objective**: Protect shared SQLite connection against multi-thread corruption and set WAL mode with busy timeout.
- **Remediation**: Add `threading.Lock()` mutex guarding queries and enable `PRAGMA journal_mode = WAL` and `PRAGMA busy_timeout = 5000`.
- **Verification**: `uv run pytest tests/test_career_applier.py`
- **Status**: [COMPLETED]

### Task E05: Add Engine Disposal Lifecycle Methods to LexicalStore
- **Target Files**: `src/whiskerledger/src/whiskerledger/storage.py:74-85`
- **Objective**: Prevent dangling `aiosqlite` threads by adding explicit `a_close()` and `close()` methods to `LexicalStore`.
- **Remediation**: Implement `async def a_close(self) -> None: await self._engine.dispose()` and synchronous wrapper.
- **Verification**: `uv run pytest tests/adversarial/test_adv_13_ledger.py`
- **Status**: [COMPLETED]

### Task E06: Align SQLModel Schema with Migration Contracts and Add Missing Index
- **Target Files**: `src/db/tables.py:28, 138-139`
- **Objective**: Fix Alembic autogenerate schema drift on `SupervisorTaskRow` (`Text` vs `String`) and add `index=True` on `ChatSessionRow.updated_at`.
- **Remediation**: Use `Column(Text, ...)` on dependencies/verification_report and set `updated_at: str = Field(index=True)`.
- **Verification**: `uv run pytest tests/test_db_migrations.py`
- **Status**: [COMPLETED]
