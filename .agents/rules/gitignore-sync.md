---
trigger: when_files_change
glob: "{pyproject.toml,package.json,Cargo.toml,go.mod}"
description: Keep .gitignore synchronized with gitignore.io templates for project languages and tools.
---

# Gitignore Synchronization

This rule directs agents to maintain `.gitignore` using the gitignore.io fetcher (`dev/scripts/py/fetch_gitignore.py`).

## Core Invariants

1. **Section Isolation**:
   - `USER-DEFINED`: User-specific local overrides.
   - `TEMPLATE`: Core repository ignores.
   - `GITIGNORE.IO`: Upstream templates managed via `fetch_gitignore.py`.
2. **The `**/t*` Prevention Rule**:
   - MUST NOT contain `**/t*`.
   - MUST use `**/t` (single scratch file) and `**/t.*` (scratch test file with extension).
   - Wildcard `**/t*` is strictly forbidden because it ignores `tests/`, `templates/`, `tasks.md`, and `translation-stats/`.
3. **Cache & TTL**:
   - Fetcher caches templates in `~/.config/gitignore_cache/` with 7-day TTL.
   - Offline fallback enabled via `combine` command.
