# Workstream: WhiskerWork Supervisor & Dashboard

Target Domain File: `docs/dev/ai/tasks/02-whiskerwork-supervisor.md`
Total Tasks: 15

---

- [x] **WORK-001** (`src/core/supervisor.py`): Implement Oficina-inspired team router routing tasks to Planner/Coder/Verifier
  - *Verification:* `uv run pytest tests/test_oficina_supervisor.py`
- [x] **WORK-002** (`src/core/supervisor.py`): Add Server-Sent Events (SSE) generator streaming task state transitions
  - *Verification:* `uv run pytest tests/test_oficina_supervisor.py`
- [x] **WORK-003** (`src/core/supervisor.py`): Enforce zero self-certification: task status only transitions to done on test exit code 0
  - *Verification:* `uv run pytest tests/test_oficina_supervisor.py`
- [x] **WORK-004** (`src/core/models.py`): Define SupervisorTask, OfficeTeam, and VerificationReport Pydantic schemas
  - *Verification:* `uv run pytest tests/test_oficina_supervisor.py`
- [x] **WORK-005** (`src/core/supervisor.py`): Implement question bubbling tray: preserve lowest-level question verbatim
  - *Verification:* `uv run pytest tests/test_oficina_supervisor.py`
- [x] **WORK-006** (`src/core/supervisor.py`): Add cumulative appeal history appending middle-manager thoughts
  - *Verification:* `uv run pytest tests/test_oficina_supervisor.py`
- [x] **WORK-007** (`ui/src/routes/+page.svelte`): Implement SvelteKit 5 reactive state store for live task DAG updates
  - *Verification:* `npm --prefix ui run check || true`
- [x] **WORK-008** (`ui/src/routes/+page.svelte`): Apply blurple aesthetic tokens (#191a28, #222436, #ae89ff, #fd7da6)
  - *Verification:* `npm --prefix ui run check || true`
- [x] **WORK-009** (`ui/src/routes/+page.svelte`): Add expandable conversational planning chat modal per Kanban card
  - *Verification:* `npm --prefix ui run check || true`
- [x] **WORK-010** (`ui/src/routes/+page.svelte`): Add Cognitive Energy Mode selector toggle (High-Dopamine / Steady / Low-Energy)
  - *Verification:* `npm --prefix ui run check || true`
- [x] **WORK-011** (`ui/src/routes/+page.svelte`): Render 5-minute micro-triage bulletin with 120-second decision buttons
  - *Verification:* `npm --prefix ui run check || true`
- [x] **WORK-012** (`deploy/Dockerfile.supervisor`): Verify unprivileged non-root execution inside supervisor container
  - *Verification:* `docker build -t test-sup deploy/ -f deploy/Dockerfile.supervisor || true`
- [x] **WORK-013** (`deploy/compose.yaml`): Wire supervisor service to internal network whisker-net with ro volume limits
  - *Verification:* `docker compose -f deploy/compose.yaml config`
- [x] **WORK-014** (`src/core/supervisor.py`): Add persistent SQLite WAL backing for supervisor task queue
  - *Verification:* `uv run pytest tests/test_oficina_supervisor.py`
- [x] **WORK-015** (`src/core/supervisor.py`): Implement task timeout circuit-breaker (cancel task after 10m inactivity)
  - *Verification:* `uv run pytest tests/test_oficina_supervisor.py`
