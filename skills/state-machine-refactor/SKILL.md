---
name: state-machine-refactor
description: Refactor boolean soup flags into deterministic, type-safe finite state machines (FSM) across frontend and backend codebases.
---

# State Machine Refactoring Skill (FSM Migration Protocol)

## 1. When to Invoke

Invoke this skill whenever:
- A codebase exhibits "boolean soup" state tracking: multiple intersecting boolean flags such as `isLoading`, `isError`, `isStreaming`, `isRetrying`, `isSuccess`, or `isIdle`.
- Components or services suffer from impossible state collisions (e.g. `isLoading && isError` both true).
- Async workflows require explicit state transition guards, deterministic error recovery, or telemetry observability.

Do NOT invoke this skill for:
- Simple binary flags with no dependencies or lifecycle transitions (e.g. `is_active: bool`).
- Stateless pure functions or immutable transforms.

## 2. Core Architectural Invariants

- **Strict Enum States**: Represent distinct machine states as Python `StrEnum` (or TypeScript string union / `enum`).
- **Forbidden Impossible States**: Replace combinations of booleans with a single discriminated `state` property or state machine instance.
- **Explicit Transitions**: Every state change must pass through an explicit transition map or method. Undefined transitions raise `InvalidStateTransitionError`.
- **Backwards Compatibility**: In Phase 2, provide computed boolean property getters (e.g. `@property def is_loading(self) -> bool: return self.state == State.LOADING`) so existing callers do not break during incremental rollout.

## 3. Three-Phase Refactoring Protocol

### Phase 1: Read-Only Inventory Matrix & Mermaid Diagram
1. Search and inventory all intersecting boolean flags in the target module.
2. Construct an inventory matrix detailing current flags, valid runtime combinations, and discovered impossible state bugs.
3. Model the system as a Mermaid `stateDiagram-v2` diagram illustrating all valid states, incoming events, and transitions.

### Phase 2: Backwards-Compatible FSM Implementation
1. Define the state enum (`StrEnum` in Python or discriminated union in TypeScript).
2. Define the transition contract and event payload models.
3. Implement the transition handler with explicit validation:
   - Verify current state allows the requested transition.
   - Execute side effects or entry/exit hooks.
   - Transition to new state.
   - Raise `InvalidStateTransitionError` on illegal transition attempts.
4. Expose read-only compatibility getters for legacy boolean properties to ensure zero regression for downstream consumers.

### Phase 3: Exhaustive Unit Testing
1. Test every valid transition in the state diagram (happy paths).
2. Test every invalid transition and assert `InvalidStateTransitionError` (or equivalent exception) is raised.
3. Verify legacy boolean helper properties reflect state correctly across all lifecycle stages.
4. Run project test suites (`uv run pytest` / `npm test`) and linters to verify clean execution.
