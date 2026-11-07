# Skill: Graphify Knowledge Graph Generation

## When to use

Use for architectural mapping, AST call-graph extraction, and relationship indexing across personal codebases.

## Prerequisites

Installed via pinned `pipx` command (Gate G1 approval required):
```bash
pipx install graphifyy==0.9.101
```

## How to invoke

1. Local deterministic AST extraction (default, zero egress, no LLM):
   ```bash
   graphify <path-to-repo> --no-llm
   ```

2. Query knowledge graph:
   ```bash
   graphify query "<question>"
   ```

3. Headless MCP server:
   ```bash
   graphify-mcp
   ```

## Where outputs go

- Directory: `<repo-root>/graphify-out/`
- Contains: `graph.json`, `graph.html`, `wiki/`
- Git policy: must be added to repository `.gitignore` if not already present.
- Clean rollback:
  ```bash
  rm -rf <repo-root>/graphify-out/
  ```

## Strict prohibitions and constraints

- NEVER run on commercial client or confidential work repositories as defined in global personal context (SKILLS.md).
- NEVER run on collaborator or hackathon repositories without separate written authorization.
- NEVER run on repositories containing unencrypted secrets or credentials.
- NEVER execute `graphify install` (prohibited: mutates `~/.claude/` and user shell configs).
- NEVER invoke external LLM providers or pass API keys for proprietary/personal code without explicit written approval.
- Scope: personal non-client repositories only (e.g., `41.29 JDexer`).
