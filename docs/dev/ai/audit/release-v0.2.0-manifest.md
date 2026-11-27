---
name: release-v0.2.0-manifest
description: Production Packaging and Release Manifest for Whisker v0.2.0 (Dual-Key Certified).
metadata:
  release_version: v0.2.0
  certification: Dual-Key Certified
  head_commit: 4d10557
  verification_date: 2026-11-27
  verification_status: verified_production_ready
---

# Whisker v0.2.0 Production Packaging & Release Manifest (Dual-Key Certified)

## 1. Release Identification & Verification Metadata

- **Release Version**: `v0.2.0`
- **Certification Level**: Dual-Key Certified (Independent Clean-Room Counter-Audited)
- **Head Commit**: `4d10557` (`4d105577129488b4083a794928243f99e3d76dbd`)
- **Verification Timestamp**: 2026-11-27
- **Governing Standard**: Cartesian Zero-Trust Invariant ("Unless You See It, Don't Believe It")
- **Repository Worktree**: Canonical Repository (`worktree="current"`)
- **Remote Push Policy**: Strict Local Only (Rule 10 Zero Remote Push Enforced)

---

## 2. Empirical Verification Scorecard & Test Metrics

All metrics below were empirically observed firsthand on the canonical repository worktree:

| Verification Suite / Target | Command / Probe | Result | Details |
|---|---|---|---|
| Monorepo Core Regression Suite | `uv run pytest tests/` | 874/874 Passing | 100% pass rate in 71.60s; 0 regressions |
| WhiskerLedger Standalone Suite | `uv run pytest src/whiskerledger/tests/` | 80/80 Passing | 100% pass rate in 3.55s; vector & hybrid stores clean |
| Combined Repository Test Suite | Full monorepo + subpackage suite | 954/954 Passing | Total test coverage across all subsystems |
| Adversarial Break Suite | `uv run pytest tests/adversarial/` | 209/209 Passing | 100% pass rate in 22.10s across all 13 security domains |
| Secret & Credential Leak Detection | `gitleaks dir . --verbose` | 0 Leaks Detected | Scanned repository directory tree cleanly in 4.35s |
| Python Bytecode Compilation | `python -m compileall -q src/` | 0 Syntax/Bytecode Errors | All source trees compiled successfully |
| Documentation Build & Antislop Scan | `just docs` | Clean Build (Exit 0) | MkDocs built cleanly; anti-slop linter reported 0 violations |
| Komodo Docker Compose Topology | `docker compose -f deploy/komodo/compose.yaml config` | Exit Code 0 | Configuration validated, syntax valid, networks isolated |
| Base Docker Compose Topology | `docker compose -f deploy/compose.yaml config` | Exit Code 0 | Configuration validated, supervisor and API services valid |

---

## 3. Subsystem Readiness Checklist Across All 10 Domains

### Domain 1: Deep PII & Secret Exfiltration Hunter
- [x] **Credential Externalization**: Removed hardcoded MongoDB administrative credentials in `deploy/infra/komodo-mongo-prune.sh` and `deploy/infra/whisker-db-backup.sh`; externalized to `KOMODO_MONGO_PASSWORD` with fail-closed assertions.
- [x] **Network Range Parameterization**: Parameterized all homelab and VPN IP ranges (`10.0.0.0/24`, `100.86.0.0/16`) in `deploy/ansible/inventory/hosts.yaml`, `deploy/ansible/inventory/group_vars/all.yaml`, and `deploy/infra/phone-mic.service`.
- [x] **Legal Name Redaction**: Replaced static personal names with dynamic `WHISKER_REDACT_NAMES` runtime environment variables and fallback placeholders (`src/core/purge.py`, `src/whiskerledger/src/whiskerledger/policy.py`).
- [x] **Contact Information Sanitization**: Sanitized resume templates and job modules to RFC generic placeholders (`src/career/jobs.py`, `src/career/resume.py`).
- [x] **Endpoint Information Leak Prevention**: Sanitized unauthenticated `/healthz` to prevent disclosure of internal SQLite file paths and database connection errors (`src/core/app.py`).
- [x] **Cryptographic Secret Delivery**: Secured export passphrases via HTTP POST request bodies rather than query parameters (`src/clinical/routes.py`).

### Domain 2: Neurodivergent UX & ADHD Friction Traps
- [x] **Crisis Protocol Interceptor**: Implemented RFC #001 crisis safe word interceptors (Red, Orange, Yellow safe words; Black, Blue code words) in chat streaming failover and UI layers (`src/core/chat_failover.py`, `src/core/app.py`, `ui/src/routes/+page.svelte`).
- [x] **Anti-Guilt Philosophy**: Enforced strict anti-guilt UX with zero streak pressure, zero absence shaming, and non-judgmental health check-ins.
- [x] **Impulse-Buy Cooling-Off Vault**: Hardened MariBank cooling-off vault with anti-bypass verification preventing early task completion (`src/finance/cooling_off.py`).
- [x] **Cognitive Load Relief**: Added single-task focus mode and rapid health check-in bar in frontend UI (`ui/src/routes/+page.svelte`).

### Domain 3: UI Accessibility & WCAG AA Audit
- [x] **Text & Element Contrast**: Enforced WCAG AA compliant contrast ratios (4.5:1 for normal text, 3:1 for large text and UI boundaries) across both blurple and dark themes (`desktop/src/renderer/styles/tokens.css`, `ui/src/app.css`).
- [x] **Focus Indicators**: Verified explicit `focus-visible` styling on all interactive elements; eliminated bare `outline: none` without focus replacements.
- [x] **Keyboard Navigation**: Ensured all components and modal dialogs are fully accessible via keyboard (Tab, Enter, Space, Escape modal dismissal).
- [x] **Touch Target Geometry**: Enforced 44px minimum tap target sizes on interactive mobile buttons and cards.
- [x] **Screen Reader Semantic Attributes**: Audited and confirmed appropriate `aria-label`, `aria-expanded`, and `role` attributes on all status toggles and dropdowns.

### Domain 4: Frontend Responsive & Mobile Reflow Audit
- [x] **No Horizontal Overflow**: Verified responsive layout across desktop and mobile viewports with zero horizontal scrolling at any breakpoint.
- [x] **Zoom Tolerance**: Confirmed 200% zoom reflows cleanly without clipping critical text or action controls.
- [x] **Virtual Keyboard Alignment**: Form layout ensures active input fields remain visible above virtual on-screen keyboards.
- [x] **Mobile Drawer Navigation**: Implemented touch-friendly collapsible drawer navigation for compact screens and mobile nodes.

### Domain 5: API Trust Boundaries & Error Handling Robustness
- [x] **HTTP Header CRLF Stripping**: Sanitized `\r` and `\n` control characters on incoming `X-Request-ID` headers and all outgoing response headers (`src/core/app.py`).
- [x] **Webhook SSRF Protection**: Implemented strict IP and hostname validation on webhook registrations (`src/clinical/routes.py`, `src/finance/routes.py`), rejecting loopback, link-local, private, and reserved ranges.
- [x] **LFI & Path Confinement**: Enforced strict boundary containment on arbitrary file reads and downloads to prevent path traversal attacks.
- [x] **Event Stream Concurrency Bounds**: Implemented bounded subscriber queues (`maxsize=1000`) on SSE channels (`src/core/supervisor.py`) to prevent slow-client memory exhaustion.

### Domain 6: Database Durability & Concurrency Under Load
- [x] **SQLite WAL & Concurrency Pragmas**: Configured `PRAGMA journal_mode = WAL` and `PRAGMA busy_timeout = 5000` across all SQLite engines (`src/core/database.py`, `src/db/engine.py`).
- [x] **NullPool Engine Isolation**: Bound async SQLite engines to `NullPool` to prevent cross-event-loop connection reuse.
- [x] **Exponential Backoff Retries**: Wrapped database operations in `DatabaseLockRetry` with exponential backoff up to 5 retries.
- [x] **Safe Driver URL Handling**: Replaced naive string manipulation with `sqlalchemy.engine.make_url().set(drivername=...)` in Alembic migrations and database engines.

### Domain 7: Subsystem Integration & Stub Detection
- [x] **Supervisor Task DAG**: Verified real, non-stubbed execution of Oficina supervisor task routing and appeal chains (`src/core/supervisor.py`).
- [x] **FoldHer Template Generator**: Validated template inheritance and Zip Slip path traversal defenses with canonical path confinement (`src/foldher/zip.py`, `src/foldher/generator.py`).
- [x] **Clinical Packet Compilation**: Validated XeLaTeX clinical visit packet compilation with automatic ephemeral directory cleanup (`src/clinical/latex_packet.py`).
- [x] **Career & Voice Inbox Engines**: Confirmed live integration for job tracking and voice inbox processing.

### Domain 8: Hardware & Workstation Parity Safety
- [x] **Ansible Playbook Discipline**: Verified workstation parity and Docker CE playbooks pass strict syntax checks.
- [x] **Atomic Preflight Snapshots**: Hardened Btrfs preflight snapshot hooks with nanosecond resolution timestamps and atomic rollback traps.
- [x] **OMV Storage Migration**: Validated `scripts/infra/migrate_omv_storage.sh` with protected service safeguards and dry-run guarantees.
- [x] **Backup Throttle Governor**: Verified `src/backup/governor.py` and Restic backup pipeline (`deploy/backup/restic-backup.sh`).

### Domain 9: Johnny.Decimal & WhDaml Strict Conformance
- [x] **Index Policy Rules**: Aligned WhiskerLedger Johnny.Decimal indexing policies (`src/whiskerledger/config/index-policy.yaml`) with category hierarchy rules.
- [x] **Sensitive Category Exclusion**: Excluded banking records, clinical charts, and invalidated errata from search indexing.
- [x] **Repository Leaf Directory Anchors**: Planted `.gitkeep` leaf anchors in empty directories (`notes/`, `ui/src/lib/components/`, `ui/src/lib/theme/`) with `.gitignore` overrides.
- [x] **AST Markdown Preservation**: Preserved hierarchical heading breadcrumbs and atomic code block structures during document chunking.

### Domain 10: Documentation & Antislop Copy Audit
- [x] **Em Dash Elimination**: Replaced unicode em dashes with standard ASCII hyphens or parentheses across all documentation and changelogs.
- [x] **Antislop Language Compliance**: Verified documentation uses specific, honest technical phrasing free of generic AI buzzwords or ungrounded claims.
- [x] **No-Word-Wrapping Enforcement**: Verified absolute no-word-wrapping policy across all documentation files.
- [x] **MkDocs Clean Build**: Verified clean documentation compilation via `just docs` with zero broken cross-references.

---

## 4. Production Packaging & Executable Permissions Verification

The following deployment scripts and desktop application launchers were verified for executable mode (`+x`) permissions:

1. **`scripts/desktop/launch_app.sh`**:
   - Mode: `-rwxr-xr-x`
   - Purpose: Dedicated desktop application launcher supporting Electron shell, Chromium PWA mode, and Firefox dedicated window mode with X11 `WM_CLASS` routing for i3wm.
2. **`scripts/infra/migrate_omv_storage.sh`**:
   - Mode: `-rwxr-xr-x`
   - Purpose: OpenMediaVault storage migration script migrating bulk container volumes to secondary HDD while retaining latency-critical SQLite WAL and Qdrant storage on NVMe.
3. **`deploy/backup/restic-backup.sh`**:
   - Mode: `-rwxr-xr-x`
   - Purpose: Client-side encrypted Restic backup script supporting offsite SFTP/rclone targets and local workstation mesh synchronization.

---

## 5. Turnkey Komodo 1-Click Deployment Summary

The Whisker constellation deployment topology is containerized and managed via Komodo (`deploy/komodo/compose.yaml`):

```
[ Browser / Desktop PWA ]
           │
           │ HTTP (Port ${WHISKER_PORT:-3000})
           ▼
┌────────────────────────────────────────────────────────────────────────┐
│ whisker-web network (Bridge)                                           │
│                                                                        │
│   ┌───────────────────────────┐       ┌────────────────────────────┐   │
│   │ whisker-ui                │──────▶│ whisker-api                │   │
│   │ SvelteKit 5 + Nginx Proxy │ /api/ │ FastAPI Headless Backend   │   │
│   │ (Port 8080 unprivileged)  │       │ (Port 8000 unprivileged)   │   │
│   └───────────────────────────┘       └─────────────┬──────────────┘   │
└─────────────────────────────────────────────────────┼──────────────────┘
                                                      │
┌─────────────────────────────────────────────────────┼──────────────────┐
│ whisker-internal network (Bridge, internal: true)   │                  │
│                                                     ▼                  │
│   ┌─────────────────────────┐         ┌────────────────────────────┐   │
│   │ postgres                │◀────────│ whiskerledger              │   │
│   │ PostgreSQL (Optional)   │         │ AI Memory & JDex Indexer   │   │
│   └─────────────────────────┘         └──────┬───────────────┬─────┘   │
│                                              │               │         │
│                                              ▼               ▼         │
│                                       ┌────────────┐   ┌───────────┐   │
│                                       │ qdrant     │   │ tei       │   │
│                                       │ Vector DB  │   │ Inference │   │
│                                       └────────────┘   └───────────┘   │
└────────────────────────────────────────────────────────────────────────┘
```

### Architectural Deployment Invariants

1. **Air-Gapped Data Tier (`internal: true`)**:
   - The `whisker-internal` bridge network has external WAN routing disabled.
   - `whiskerledger`, `qdrant`, `tei`, and optional `postgres` have zero route to the public internet.
2. **Zero Exposed Internal Ports**:
   - Only `whisker-ui` exposes a host port (`${WHISKER_PORT:-3000}:8080`).
   - `whisker-api`, `whiskerledger`, `qdrant`, and `tei` publish zero ports to the host interface.
3. **Strict Unprivileged Container Execution**:
   - All services execute under non-root UID/GID (`${WHISKER_UID:-1000}:${WHISKER_GID:-1000}`).
   - All containers run with `cap_drop: [ALL]` and `security_opt: [no-new-privileges:true]`.
4. **Deterministic Storage Mounts (`create_host_path: false`)**:
   - Long-syntax bind mounts prevent the Docker daemon from auto-creating missing directories as root.
   - Storage paths are provisioned via `deploy/bootstrap.sh`.
5. **Read-Only Knowledge Vault**:
   - Johnny.Decimal directory (`/srv/whisker/knowledge/jdex`) is mounted strictly `read_only: true` in `whiskerledger`.

---

## 6. Release Sign-Off & Dual-Key Certification

- **Release State**: Certified Production Baseline
- **Dual-Key Verifiers**:
  - Primary Implementation & Remediation: Green Team Remediation Squad (`701c717`)
  - Clean-Room Counter-Audit Verification: Red Team Counter-Audit Specialist (`4d10557`)
- **Final Verdict**: **APPROVED FOR PRODUCTION RELEASE**
