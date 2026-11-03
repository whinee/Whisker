---
trigger: always_on
glob: "*"
description: "Timestamped AI handoff and recovery protocol"
---

# AI Handoff and Recovery Protocol

Agents have short lifespans and may lose context. Preserve session state in timestamped, self-contained Markdown files so a fresh agent can resume without asking the user to repeat decisions.

## Canonical locations

- **Handoffs:** `docs/dev/ai/handoff/y-MM-dd_H-m-s.md`
- **Recovery notes:** `docs/dev/ai/recovery/y-MM-dd_H-m-s.md`
- **Audits:** `docs/dev/ai/audit/y-MM-dd_H-m-s_<purpose>.md` (purpose is kebab-case)

Use the real system clock to generate filenames. Do not invent, round, or reuse timestamps. The legacy `docs/dev/ai-agent-handoff.md` is historical; do not add new entries there unless the user explicitly directs you to.

## When to write

- Create a handoff at the start of a substantial session as a stub, update it at each major milestone, and finalize it before stopping.
- Write a handoff at lane/workstream boundaries and before changing orchestrators.
- Write a recovery note when the user says stop, context/credits are running low, a tool/session crashes, work is interrupted, or a risky action is about to begin.
- Write an audit for findings, verification, release/security review, or any work requiring evidence-based status.

## Required handoff sections

1. **Goal and scope** — user objective, exact scope, safety tier, parent prompt/task.
2. **What I did** — files created/changed, commands run, current Git state, and verification results.
3. **Current problem/blocker** — exact error/output and what has/hasn't been tried; write `None` if clear.
4. **Remaining work** — ordered, self-contained checklist with stable IDs, file paths, dependencies, and completion criteria.
5. **User decisions/actions** — every question, instruction, approval gate, and manual action requested, with status (`answered`, `pending`, or `unknown`).
6. **Next action** — the single safest next step a cold agent should take.

## Required recovery sections

- current state and last verified result;
- exact interruption/blocker;
- files touched and Git status;
- commands run and meaningful output;
- changes that may be incomplete or unsafe;
- rollback/recovery procedure;
- ordered next steps and approval gates.

## Rules

- A handoff is session state, not an architecture decision record. Put durable technical decisions in the appropriate decision/specification docs as required by the project.
- Never include secrets, tokens, private keys, or unredacted credentials. Redact sensitive personal/client data.
- Count human interventions honestly; do not invent thresholds or classify the user as failing a metric.
- Do not claim a test, agent, deployment, or command ran unless there is direct evidence.
- Do not reset, clean, overwrite, or discard user work to make a handoff look tidy.
- A fresh agent must read the latest handoff and any relevant recovery note before acting, but must not re-ask decisions already answered there.
