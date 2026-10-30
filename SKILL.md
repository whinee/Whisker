---
name: gitignore-sync
description: Sync, update, or combine gitignore.io rules when project languages, tools, or dependencies change.
triggers:
  - pyproject.toml
  - package.json
  - Cargo.toml
  - go.mod
  - pom.xml
  - build.gradle
---

# Gitignore Sync Skill

## Purpose

Maintain and synchronize the `GITIGNORE.IO` section of `.gitignore` with tools, SDKs, and languages detected in the project repository. Queries `https://www.toptal.com/developers/gitignore/api/$TARGETS` or uses local cache (`~/.config/gitignore_cache/`) respecting a 7-day TTL.

## Trigger Conditions

Run this skill whenever:
1. A new language, framework, or runtime is introduced (e.g., adding `package.json` for Node, `Cargo.toml` for Rust, `pyproject.toml` for Python, etc.).
2. Development tools or IDE configurations change (e.g., VSCode, JetBrains).
3. The user or CI indicates gitignore staleness or untracked cache leakage.

## Canonical Command

```bash
# Refresh and update project .gitignore in-place
python3 dev/scripts/py/fetch_gitignore.py fetch <targets...> --update-file .gitignore

# Offline combine from cache
python3 dev/scripts/py/fetch_gitignore.py combine <targets...> --update-file .gitignore

# Check cache freshness
python3 dev/scripts/py/fetch_gitignore.py check

# Force refresh cache from network
python3 dev/scripts/py/fetch_gitignore.py refresh <targets...>
```

## Gitignore Section Structure Standard

`.gitignore` files must preserve three canonical sections:

1. `USER-DEFINED`: User-specific ignores (empty by default).
2. `TEMPLATE`: Canonical repository ignores (includes `**/t` and `**/t.*`, NEVER `**/t*`).
3. `GITIGNORE.IO`: Automated section generated from gitignore.io templates with clean `### <Name> ###` headers.

## Safety Rules

- **Never use `**/t*`**: Wildcard `**/t*` erroneously matches canonical directories (`tests/`, `templates/`, `tasks.md`, `translation-stats/`). Always strictly use `**/t` and `**/t.*`.
- **Preserve custom ignores**: Updating the `GITIGNORE.IO` section must never overwrite or delete entries in `USER-DEFINED` or `TEMPLATE` sections.
- **Offline resilience**: If network is unavailable or blocked, fall back to cached templates without crashing.
