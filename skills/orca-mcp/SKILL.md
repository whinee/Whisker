---
name: orca-mcp
description: Orchestrate multi-agent workflows via the orca-csn MCP bridge; covers non-blocking agent dispatch, await loops, worker Q&A, and terminal lifecycle management.
---

# Orca MCP Coordinator Orchestration Skill

This skill teaches AI coordinators (such as Gemini Connected Apps, Claude Desktop, Open WebUI, or local models connecting over Model Context Protocol) how to orchestrate multi-agent workflows using the `orca-csn` MCP bridge. It defines the operational lifecycle, non-blocking background job mechanics, mailbox polling loops, question-and-answer routing, failure mode mitigations, and worker terminal lifecycle management.

## 1. When to Invoke & Operational Boundaries

### When to Invoke
- An AI model acts as a remote or local Layer 1 Coordinator connected to the `orca-csn` MCP server (via Streamable HTTP, SSE, or stdio).
- The coordinator receives an engineering task, audit, refactoring request, or test mandate that requires repository modifications, terminal operations, or code generation.
- Tasks require delegation to Orca worker sub-agents across isolated git worktrees or terminal sessions.
- The coordinator needs to monitor worker execution, answer blocking worker questions, process escalations, inspect terminal outputs, or clean up settled worker terminals.

### When NOT to Invoke & Prohibited Actions
- Do NOT invoke for direct, single-turn conversational questions that require no codebase investigation or tool execution.
- NEVER execute tools directly on the host to perform heavy manual work, code edits, or package installations when operating in coordinator mode. The coordinator delegates all execution to Orca worker sub-agents.
- NEVER run blocking synchronous actions that exceed 45 to 60 seconds (specifically `action="dispatch"` or `waitMs > 45000` via synchronous `orca_action`), as this triggers upstream HTTP client timeouts (such as Gemini's strict 60-second deadline).
- NEVER release a worker terminal on a transient empty polling window or timeout while the worker is actively computing.
- NEVER treat a template or unverified `worker_done` as successful completion without checking modified files or test results on disk.
- NEVER create or spawn new git worktrees (`worktree="new-top-level"`) unless the human operator explicitly requests it. Coordinators must default to dispatching workers into the primary repository worktree (`worktree="existing"` or direct target path).
- When the operator requests consolidation, reconcile all worktrees into main gracefully: commit in-flight work on worktree branches, merge cleanly into `main`, remove extra worktrees (`git worktree remove --force`), and prune merged branches.

## 2. Core Orchestration Philosophy & Tier Separation

Modern agentic orchestration operates across a strict three-tier hierarchy:

1. **Layer 0: Human Operator / Principal**: Defines high-level intent, security boundaries, and architectural oversight. Evaluates PRs and handoff reports.
2. **Layer 1: Remote MCP Coordinator (`orca-mcp` client)**: Conducts the orchestration wave. Translates Layer 0 goals into worker briefs, launches background jobs, polls mailbox events, routes answers to worker queries, verifies completion claims, and settles terminals. The coordinator is a conductor, not a builder.
3. **Layer 2+: Local Lead Workers & Swarms (Claude Code / OMP)**: Dispatched into isolated git worktrees or terminals. Perform file audits, code edits, test runs, and git operations. May spawn Layer 3 sub-agents for parallel subtasks. Communicate with Layer 1 exclusively through the Orca orchestration mailbox CLI.

### Cartesian Zero-Trust Principle
Every coordinator must enforce the Cartesian Zero-Trust invariant: treat all completion claims, handoff summaries, and status flags as unverified until verified against disk artifacts, git status/diff outputs, and reproducible test exit codes. Never accept a worker's self-reported success at face value.

## 3. Bridge Tool Namespace Reference

Depending on client configuration, tools may appear with or without the server prefix (for example, `orca-csn_dispatch_agent_job` vs `dispatch_agent_job`). Both forms map to the same underlying bridge handlers:

| Canonical Tool Name | Namespaced Tool Name (`orca-csn`) | Mode | Purpose |
|---|---|---|---|
| `orca_health` | `orca-csn_orca_health` | Read-only | Verify Orca runtime, daemon, and bridge connectivity. |
| `orca_guide` | `orca-csn_orca_guide` | Read-only | Retrieve coordinator doctrine, brief templates, and operational rules. |
| `dispatch_agent_job` | `orca-csn_dispatch_agent_job` | Mutating (Async) | Launch an Orca worker agent in background; returns `job_id` immediately. |
| `dispatch_cli_job` | `orca-csn_dispatch_cli_job` | Mutating (Async) | Execute an `orca` CLI command in background; returns `job_id` immediately. |
| `poll_job` | `orca-csn_poll_job` | Read-only | Query status (`pending`, `running`, `completed`, `failed`) and result of a background job. |
| `list_jobs` | `orca-csn_list_jobs` | Read-only | List recent background jobs and their execution states. |
| `cancel_job` | `orca-csn_cancel_job` | Mutating | Cancel a running background job by `job_id`. |
| `orca_action` | `orca-csn_orca_action` | Mutating / Read | Execute direct actions against the bridge (`await`, `check`, `cli`, `dispatch`, `health`, `guide`, `release`). |
| `orca_check` | `orca-csn_orca_check` | Read-only | Non-blocking inspection of the coordinator mailbox without waiting. |
| `orca_release` | `orca-csn_orca_release` | Mutating | Settle worker lifecycle and close worker terminal by `dispatch_id` and `terminal_handle`. |

## 4. The Core Orca Lifecycle

The standard coordinator wave follows five sequential phases:

```text
[1. Health/Guide] -> [2. Dispatch Job] -> [3. Await Loop] -> [4. Q&A / Reply] -> [5. Verify & Release]
```

### Phase 1: Health & Guide Discovery (Optional / Diagnostic)
Before initiating a complex wave, or when recovering from connection resets, verify bridge readiness:
- Call `orca_health(verbose=False)` to verify `versionOk`, `statusProbe.ok`, and `defaultRepo`.
- Call `orca_guide()` to inspect runtime coordinator doctrine and worker brief contract specifications.

### Phase 2: Non-Blocking Worker Dispatch
Never call synchronous dispatch directly for agent launches. Synchronous agent setup and worktree initialization can exceed 30 to 60 seconds, which aborts the connection on Gemini and other HTTP-based LLM clients.

Instead, invoke `dispatch_agent_job`:
```json
{
  "spec": "Goal: Refactor auth middleware to validate Bearer tokens.\nDefinition of Done: Tests in tests/test_auth.py pass with exit code 0.\nNon-goals: Do not touch database migrations.",
  "agent": "claude",
  "worktree": "existing",  # Invariant: do not create new worktrees unless operator asks

  "name": "auth-refactor",
  "repo": "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.45 orca-mcp"
}
```

This returns immediately:
```json
{
  "job_id": "job_a1b2c3d4e5f6",
  "status": "pending",
  "message": "Orca worker agent dispatch initiated in background. Call poll_job(job_id) to inspect progress.",
  "poll_hint": "poll_job(job_id='job_a1b2c3d4e5f6')"
}
```

Poll with `poll_job(job_id="job_a1b2c3d4e5f6")` until `status` becomes `"completed"`. The job payload contains:
- `taskId`: Unique identifier for the assigned task.
- `dispatchId`: Context identifier (`ctx_...`) for routing mailbox communication.
- `terminalHandle`: Worker terminal identifier (e.g. `term_7eed4181-0f07-4ed9-b206-322b3ee04f10`). Store this in the active keep-list.
- `runId`: Active wave identifier. Use this for subsequent `await` calls.
- `worktree`: Path to the isolated git worktree created for the worker.

### Phase 3: Polling & The Await Loop
Once the worker is running, monitor its progress by calling `orca_action` with `action="await"`. Always clamp `waitMs` to at most `45000` (45 seconds) so that the call completes safely within standard HTTP gateway timeouts:

```json
{
  "action": "await",
  "payload": {
    "runId": "run_9876543210",
    "waitMs": 45000
  }
}
```

Process the returned `summary.status` according to the following decision matrix:

| `summary.status` | Meaning | Required Coordinator Action |
|---|---|---|
| `empty` / timeout (`active` or `idle`) | Worker is still processing; mailbox has no new events. | Re-call `await` with same `runId`. Track `emptyWindowsConsecutive` and `liveness`. |
| `empty` + `liveness="stalled"` | Worker has been inactive for >= 8 empty windows (~8 minutes). | Stop-condition triggered. Inspect worker terminal buffer via CLI peek; ping or release if hung. |
| `question` | Worker called `orca orchestration ask` and is blocked awaiting guidance. | Read question text; reply using CLI `orchestration reply`, then resume `await` with `ack`. |
| `escalation` | Worker reported a critical blocker via `orca orchestration send --type escalation`. | Formulate solution; reply via CLI `orchestration reply`, then resume `await` with `ack`. |
| `worker_done` | Worker reported task completion with status and summary. | Inspect `summary.worker_done`. Verify artifacts on disk before releasing. |
| `fake_worker_done` | Worker emitted an unmodified template (e.g. `<short status>`, `<3-sentence summary>`). | Reject completion. Inspect terminal buffer; instruct worker to finish work properly. |
| `rejected_worker_done` | Orca runtime rejected the completion payload (`_orcaLifecycleRejection`). | Reject completion. Investigate worker errors; do not release as success. |

### Phase 4: Answering Worker Questions and Escalations
When `summary.status` is `"question"` or `"escalation"`, the worker is blocked. The mailbox event contains the `message_id` and the question text.

To unblock the worker:
1. Formulate a precise, direct answer that resolves the ambiguity or provides the required decision.
2. Execute the reply command via `dispatch_cli_job` (or synchronous `orca_action(action="cli")`):
   ```json
   {
     "args": [
       "orchestration",
       "reply",
       "--id", "<message_id>",
       "--body", "Use the existing TableAllocator service in src/app/Services/TableAllocator.php and inject it via constructor.",
       "--json"
     ]
   }
   ```
3. Re-enter the await loop, passing the `ack` parameter set to the handled message ID so the bridge acknowledges receipt:
   ```json
   {
     "action": "await",
     "payload": {
       "runId": "run_9876543210",
       "ack": "<message_id>",
       "waitMs": 45000
     }
   }
   ```

### Phase 5: Verification & Worker Release
When `summary.status` is `"worker_done"`, do NOT release immediately without verification.

1. **Verify Outcome**: Check `summary.worker_done.outcome` (`succeeded` or `failed`).
2. **Verify Modified Files**: Review `summary.worker_done.filesModified`. Use read-only CLI calls or file inspections to verify that files actually exist and were modified as expected.
3. **Verify Test Status**: Verify that the worker executed test suites and that tests passed cleanly.
4. **Release Worker Terminal**: Call `orca_release` (or `orca-csn_orca_release`) using the worker's `dispatch_id` and `terminal_handle`:
   ```json
   {
     "dispatch_id": "ctx_1b1c10ae9adb",
     "terminal_handle": "term_7eed4181-0f07-4ed9-b206-322b3ee04f10"
   }
   ```
   Note: Always supply the **worker's** `terminal_handle` captured during dispatch, NEVER the coordinator's own sender terminal handle.

## 5. Non-Blocking CLI Job Execution

When the coordinator needs to inspect repository state, read terminal buffers, or send CLI commands, it uses `dispatch_cli_job` + `poll_job`.

### Invocation Protocol
```json
{
  "args": ["git", "status", "--short"],
  "cwd": "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.45 orca-mcp",
  "timeout_ms": 15000
}
```

Poll with `poll_job(job_id=...)` until completed. The result object contains `stdout`, `stderr`, and `exit_code`.

### When Raw CLI Execution is Permitted
- Replying to worker questions: `["orchestration", "reply", "--id", "<id>", "--body", "<answer>", "--json"]`
- Inspecting repository state in worker worktrees: `["git", "status"]`, `["git", "diff", "--stat"]`, `["git", "log", "-n", "3"]`
- Checking Orca status and inventory: `["status", "--json"]`, `["worktree", "list", "--json"]`
- Inspecting worker terminal screen buffer: `["terminal", "read", "--terminal", "<worker_terminal_handle>", "--limit", "100"]`
- Sending non-destructive wake-up or enter keys to stuck worker terminals: `["terminal", "send", "--terminal", "<worker_terminal_handle>", "--text", "", "--enter"]`

### Prohibited CLI Actions
- NEVER run `worktree create --agent --prompt ...` via raw CLI. This bypasses the orchestration lifecycle and leaves the worker untracked by the bridge.
- NEVER run destructive git commands (such as `git reset --hard`, `git push`, or `git clean -fdx`) on the coordinator's main branch.
- NEVER close foreign terminals that do not belong to your active dispatch keep-list.

## 6. Critical Failure Modes & Recovery Strategies

### 1. Gemini 60-Second Timeout Prevention
- **Cause**: Upstream HTTP reverse proxies and Gemini Connected App infrastructure terminate MCP tool requests that remain open longer than 60 seconds.
- **Rule**: Never call long synchronous operations. Always use `dispatch_agent_job` and `dispatch_cli_job` for operations whose duration is non-trivial.
- **Rule**: When invoking `orca_action(action="await")`, enforce a hard ceiling of `waitMs: 45000` (45 seconds). Never pass `waitMs >= 60000`.

### 2. False or Template `worker_done`
- **Cause**: An inexperienced worker agent may emit template text verbatim from the prompt (such as `--subject "<short status>" --body "<3-sentence summary: what you did, what you found, what's left>"`), or send `worker_done` without implementing the requested code changes.
- **Mitigation**:
  1. The bridge detects common template placeholders and flags them as `fake_worker_done`.
  2. If `summary.status` is `fake_worker_done` or `rejected_worker_done`, do NOT release the worker as successful.
  3. Inspect the worker's worktree using `dispatch_cli_job` with `git status` or `git diff`. If no changes exist, send a correction to the worker terminal using `terminal send` or re-dispatch with a clarified brief.

### 3. Terminal Handle Tracking & Sender Pin Protection
- **Rule**: Maintain a strict keep-list mapping each active task: `{taskId, dispatchId, terminalHandle, worktreePath}`.
- **Warning**: The `orca_health` response contains the coordinator's own persistent sender terminal handle. NEVER pass the coordinator's sender handle to `orca_release` or `terminal close`. Only pass the worker's `terminalHandle` obtained from `dispatch_agent_job`.
- **Note**: The bridge binds each OAuth client to a persistent sender pin (`~/.orca-bridge-sender-pins.json`) so multi-coordinator setups do not overwrite each other's mailbox pins.

### 4. Stalled Worker Detection & Circuit Breaking
- **Symptom**: `summary.status` remains `empty` across multiple polling cycles and `liveness` indicates `"stalled"` (typically >= 8 consecutive empty windows, or ~8 to 15 minutes of silence).
- **Diagnostics**:
  1. Call `dispatch_cli_job` with `["terminal", "read", "--terminal", "<worker_terminal_handle>", "--limit", "80"]`.
  2. Inspect the Claude Code TUI state markers:
     - Verb spinner (`· Seasoning…`, `✶ Frolicking…`): Worker is actively computing or waiting on a long tool call. Allow additional time.
     - Tool invocation bullet (`● Running 1 shell command`): Worker command is executing. Check for command hangs.
     - Plain prompt (`❯`): Worker finished turn but forgot to emit `worker_done`.
     - Confirmation prompt (`[y/N]` or permission dialog): Worker is blocked on interactive prompt.
  3. If the worker is blocked on an interactive prompt or idle without finishing:
     - Send enter or interrupt via `terminal send --terminal <handle> --text "Please finalize your work and emit worker_done." --enter`.
     - If non-responsive after two recovery attempts, call `orca_release` to terminate the session, then report the blocker to Layer 0.

## 7. Practical End-to-End Orchestration Walkthroughs

### Walkthrough A: Dispatching a Code Refactoring Worker

#### Step 1: Launch background agent job
Tool: `orca-csn_dispatch_agent_job` (or `dispatch_agent_job`)
```json
{
  "spec": "Goal: Add structured logging to bridge/bridge.py using Python logging module.\nDefinition of Done: All logger calls output JSON format. Existing tests pass.\nNon-goals: Do not modify auth.py or mint_token.py.",
  "agent": "claude",
  "worktree": "existing",  # Invariant: do not create new worktrees unless operator asks

  "name": "logging-refactor",
  "repo": "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.45 orca-mcp"
}
```
Response:
```json
{
  "job_id": "job_01j7x4k8m9pq",
  "status": "pending"
}
```

#### Step 2: Poll job until completed
Tool: `orca-csn_poll_job` (or `poll_job`)
```json
{
  "job_id": "job_01j7x4k8m9pq"
}
```
Response:
```json
{
  "ok": true,
  "job": {
    "job_id": "job_01j7x4k8m9pq",
    "status": "completed",
    "result": {
      "taskId": "task_48a91c2f",
      "dispatchId": "ctx_9812bcfe",
      "terminalHandle": "term_3a4b5c6d-7e8f-9a0b-1c2d-3e4f5a6b7c8d",
      "runId": "run_01928374",
      "worktree": "/home/lyra/orca/workspaces/41.45 orca-mcp/logging-refactor"
    }
  }
}
```

#### Step 3: Enter the await loop
Tool: `orca-csn_orca_action` (or `orca_action`)
```json
{
  "action": "await",
  "payload": {
    "runId": "run_01928374",
    "waitMs": 45000
  }
}
```
Response:
```json
{
  "summary": {
    "status": "empty",
    "liveness": "active",
    "emptyWindowsConsecutive": 1
  }
}
```
Continue calling `await` until `summary.status` transitions to `worker_done`.

#### Step 4: Verify completion and artifacts
Response from `await` when worker finishes:
```json
{
  "summary": {
    "status": "worker_done",
    "worker_done": {
      "outcome": "succeeded",
      "subject": "Structured logging added to bridge",
      "body": "Added JSON formatter to bridge logging handlers. Verified bridge startup and inspected logs. All existing unit tests pass with exit code 0.",
      "filesModified": ["bridge/bridge.py", "bridge/tests/test_bridge.py"]
    }
  }
}
```

Verify changes via non-blocking CLI:
Tool: `orca-csn_dispatch_cli_job`
```json
{
  "args": ["git", "-C", "/home/lyra/orca/workspaces/41.45 orca-mcp/logging-refactor", "diff", "--stat"]
}
```

#### Step 5: Release worker terminal
Tool: `orca-csn_orca_release` (or `orca_release`)
```json
{
  "dispatch_id": "ctx_9812bcfe",
  "terminal_handle": "term_3a4b5c6d-7e8f-9a0b-1c2d-3e4f5a6b7c8d"
}
```
Response:
```json
{
  "ok": true,
  "message": "Worker terminal term_3a4b5c6d-7e8f-9a0b-1c2d-3e4f5a6b7c8d closed and dispatch settled."
}
```

### Walkthrough B: Handling a Worker Question

1. `await` returns `summary.status: "question"`:
```json
{
  "summary": {
    "status": "question",
    "question": {
      "id": "msg_5544332211",
      "sender": "term_3a4b5c6d-7e8f-9a0b-1c2d-3e4f5a6b7c8d",
      "text": "Should the JSON log formatter output timestamps in ISO8601 UTC or local timezone?"
    }
  }
}
```

2. Send reply via `dispatch_cli_job`:
```json
{
  "args": [
    "orchestration",
    "reply",
    "--id", "msg_5544332211",
    "--body", "Use ISO8601 UTC with explicit 'Z' suffix (e.g. datetime.datetime.now(datetime.timezone.utc).isoformat()).",
    "--json"
  ]
}
```

3. Poll CLI job until completed, then re-enter `await` with `ack`:
```json
{
  "action": "await",
  "payload": {
    "runId": "run_01928374",
    "ack": "msg_5544332211",
    "waitMs": 45000
  }
}
```

Worker resumes execution without dropping context. Coordinator continues standard `await` loop until final `worker_done`.
