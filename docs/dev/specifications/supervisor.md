# WhiskerWork Supervisor Specification

WhiskerWork is the deterministic supervisor loop and finite state machine task orchestration engine for managing multi-agent tasks across Whisker workstations and nodes.

## 1. 5-Stage Task State Machine

Tasks progress through an explicit, auditable lifecycle:
- **`backlog`:** Raw tasks scheduled for upcoming sprints or operational cycles.
- **`blocked`:** Tasks halted due to missing prerequisites, failed upstream dependencies, or decision ambiguity requiring human triage.
- **`staged`:** Tasks approved for execution with validated inputs, clear test criteria, and assigned execution agents.
- **`in_progress`:** Active tasks currently executing within dedicated agent worktrees or background workers.
- **`done`:** Tasks verified complete.

## 2. Zero Self-Certification Invariant

To prevent premature task closure or automated self-approval:
- An agent is strictly prohibited from marking its own assigned task as `done`.
- Transitions to `done` require automated test execution passing with exit code 0, observed firsthand and logged with execution timestamps.
- Any task failing automated verification is transitioned to `blocked` for operator review.

## 3. Question Bubbling Tray for Ambiguity Resolution

When an agent encounters ambiguous requirements during autonomous execution:
- If calculated decision confidence drops below 75% (or ambiguity exceeds 25%), execution on that branch suspends immediately.
- The supervisor bubbles a structured decision card into the operator tray containing concrete options, pros/cons, and an optional 120-second decision timer.
- Operator choices are committed to the execution journal before the task resumes.

## 4. Cognitive Energy Pacing Modes

The supervisor loop adjusts notification density and task sequencing based on operator energy:
- **`steady`:** Standard pacing with regular status cards and balanced task distribution.
- **`high-dopamine`:** Surfaces brief, bounded tasks offering immediate verification feedback and quick wins.
- **`low-energy`:** Defers high-friction architectural tasks, surfaces low-cognitive-load maintenance items, and suppresses non-critical alerts.
