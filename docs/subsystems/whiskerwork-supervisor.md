# WhiskerWork Supervisor & Dashboard

WhiskerWork is the asynchronous operational supervision and fleet orchestration subsystem of Whisker. It provides real-time observability over autonomous AI agent task execution, manages human-in-the-loop decision triage, and enforces strict verification invariants to eliminate hallucinated progress.

---

## 1. Architectural Philosophy & Zero Self-Certification

WhiskerWork separates conversational reasoning (handled by WhiskerTalk) from execution telemetry. Autonomous coding agents are strictly prohibited from self-certifying task completion.

### Zero Self-Certification Invariant
A task managed by the supervisor cannot transition to `done` based solely on an agent's conversational claim. Status transitions to `done` require deterministic external proof:
1. Automated test suite execution passing with `exit code 0` (e.g., `uv run pytest`).
2. Static analysis and linting passing cleanly (e.g., `ruff check`, `mypy`).
3. Gitleaks scan reporting zero leaked credentials or secret tokens.

If an agent reports task completion but tests fail or have not executed, the supervisor rejects the status update and flags the task for verification failure.

---

## 2. Oficina-Inspired Team Router

WhiskerWork incorporates an Oficina-inspired multi-agent delegation model where tasks are assigned across specialized functional roles:

- **Planner:** Analyzes human requirements, decomposes objectives into bounded DAG tasks, and verifies dependency ordering.
- **Coder:** Implements minimal functional code changes adhering to repository hygiene and style invariants.
- **Verifier:** Independently runs test suites, benchmarks, and security linters without sharing memory context with the Coder agent.

The supervisor coordinates state transitions and records audit trails across all three roles.

---

## 3. Real-Time Streaming & State Machine

Task transitions are published in real time to the SvelteKit frontend over Server-Sent Events (SSE):

- **Endpoint:** `GET /api/v1/work/supervisor/events`
- **Payload Schema:** `SupervisorEvent(task_id, previous_state, new_state, team_role, timestamp, verification_report)`
- **Event Types:** `task_queued`, `task_started`, `state_transition`, `question_bubbled`, `circuit_tripped`, `task_verified`.

### Persistence Layer
The supervisor state machine is backed by an SQLite database (`whisker.db`) operating with Write-Ahead Logging (WAL) enabled (`PRAGMA journal_mode = WAL`). State changes are written atomically within transactions before broadcasting SSE events.

---

## 4. Question Bubbling Tray & Ambiguity Escalation

Autonomous agents must never guess when encountering ambiguous requirements.

### Ambiguity Threshold Gate
When an executing agent evaluates decision ambiguity to exceed **25%** (`ambiguity_score >= 0.25`):
1. Autonomous execution on that task branch immediately halts.
2. The agent constructs a structured question card and bubbled payload.
3. The card surfaces in the WhiskerWork Question Bubbling Tray on the user's dashboard.

### Bubbled Card Structure:
- **Verbatim Root Question:** The original, unedited ambiguity from the lowest execution worker is preserved word-for-word. Summaries that discard context are banned.
- **Manager Appeal Thoughts:** Middle-manager agent thoughts and rationale are appended to a visible, immutable audit trail.
- **Concrete Options:** 2 to 3 discrete options with an explicit recommended default.
- **120-Second Decision Timer:** A compact UI element allowing instant single-click resolution by the human operator.

---

## 5. Cognitive Energy Modes

WhiskerWork adapts its presentation and triage tempo to the operator's cognitive capacity:

- **Steady Mode (Default):** Standard operational pace. Displays balanced task cards, routine background telemetry, and standard review queues.
- **High-Dopamine Mode:** Prioritizes rapid, bounded micro-tasks (under 5 minutes) with immediate visual feedback, celebrating quick verification wins to build momentum.
- **Low-Energy Mode:** Suppresses non-critical notifications, collapses verbose telemetry, and surfaces only essential, low-cognitive triage decisions to prevent overwhelm.

Toggled via `PUT /api/v1/work/cognitive-mode` or the UI dashboard switch.

---

## 6. Circuit Breaker & Timeout Safeguards

To prevent infinite agent retry loops and runaway resource consumption:
- **Max Circuit Failures:** If a task fails verification twice consecutively (`MAX_CIRCUIT_FAILURES=2`), the circuit breaker trips, pausing the task branch and bubbling an escalation card.
- **Inactivity Timeout:** If an assigned worker emits zero telemetry or test execution for 10 minutes, the supervisor terminates the task process and marks it as timed out.
