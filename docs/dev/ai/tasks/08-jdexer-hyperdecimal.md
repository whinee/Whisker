# Workstream: Knowledge Management & JDexer

Target Domain File: `docs/dev/ai/tasks/08-jdexer-hyperdecimal.md`
Total Tasks: 15

---

- [x] **JDEX-001** (`jdaml/grammar.py`): Implement Hyperdecimal (JHDS) grammar supporting arbitrary depth beyond 2 digits
  - *Verification:* `uv run pytest tests/test_whdaml_cli.py`
- [x] **JDEX-002** (`jdaml/validator.py`): Enforce standard 2-digit Johnny.Decimal default when --hyperdecimal is omitted
  - *Verification:* `uv run pytest tests/test_whdaml_cli.py`
- [x] **JDEX-003** (`jdaml/validator.py`): Emit anti-labyrinth warning when directory tree depth exceeds 5 levels
  - *Verification:* `uv run pytest tests/test_whdaml_cli.py`
- [x] **JDEX-004** (`jdaml/schema.py`): Implement .private.schema.yaml overlay merger overriding public system schema
  - *Verification:* `uv run pytest tests/test_whdaml_cli.py`
- [x] **JDEX-005** (`jdaml/lint.py`): Implement Johnny.Decimal filename linter enforcing 16.81 File Naming Conventions
  - *Verification:* `uv run pytest tests/test_whdaml_cli.py`
- [x] **JDEX-006** (`skills/jdaml/SKILL.md`): Author Agent Skill specification exposing jdaml CLI validate and lint commands
  - *Verification:* `test -f skills/jdaml/SKILL.md`
- [x] **JDEX-007** (`jdaml/safety.py`): Add invariant check asserting zero /home/lyra paths exist in public schema files
  - *Verification:* `uv run pytest tests/test_whdaml_cli.py`
- [x] **JDEX-008** (`jdaml/generator.py`): Implement Johnny.Decimal master index Markdown generator outputting tree views
  - *Verification:* `uv run pytest tests/test_whdaml_cli.py`
- [x] **JDEX-009** (`jdaml/references.py`): Implement cross-system reference validator asserting links between P01, K11, R41
  - *Verification:* `uv run pytest tests/test_whdaml_cli.py`
- [x] **JDEX-010** (`src/sync/notes.py`): Implement Hibi.garden / Obsidian Markdown note two-way sync adapter
  - *Verification:* `uv run pytest tests/test_sync.py`
- [x] **JDEX-011** (`jdaml/cli.py`): Add jdaml inspect command outputting JSON summary of system ID and category metadata
  - *Verification:* `uv run pytest tests/test_whdaml_cli.py`
- [x] **JDEX-012** (`jdaml/schema.py`): Add P01 schema validation against backup_tiers.yaml and data_buckets.yaml
  - *Verification:* `uv run pytest tests/test_whdaml_cli.py`
- [x] **JDEX-013** (`jdaml/tree.py`): Add directory prune command removing empty unindexed leaf directories
  - *Verification:* `uv run pytest tests/test_whdaml_cli.py`
- [x] **JDEX-014** (`jdaml/lint.py`): Implement kebab-case validator for all documentation and project filenames
  - *Verification:* `uv run pytest tests/test_whdaml_cli.py`
- [x] **JDEX-015** (`jdaml/export.py`): Add JSON/YAML export of system tree structure for external tool consumption
  - *Verification:* `uv run pytest tests/test_whdaml_cli.py`
