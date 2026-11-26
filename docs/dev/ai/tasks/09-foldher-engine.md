# Workstream: FoldHer Declarative Folder Engine

Target Domain File: `docs/dev/ai/tasks/09-foldher-engine.md`
Total Tasks: 15

---

- [x] **FOLD-001** (`src/foldher/schema.py`): Validate templates against foldher.schema.json Draft-07 specification
  - *Verification:* `uv run pytest tests/test_foldher.py`
- [x] **FOLD-002** (`src/foldher/cli.py`): Implement headless CLI lyra project init <template> <destination>
  - *Verification:* `uv run pytest tests/test_foldher.py`
- [x] **FOLD-003** (`src/foldher/parser.py`): Implement dynamic feature-flag subtree parser enabling/disabling optional dirs
  - *Verification:* `uv run pytest tests/test_foldher.py`
- [x] **FOLD-004** (`src/foldher/generator.py`): Preserve dotfiles and generate .gitkeep leaf anchors in all empty directories
  - *Verification:* `uv run pytest tests/test_foldher.py`
- [x] **FOLD-005** (`src/foldher/zip.py`): Implement client-side in-memory zip archive packager outputting valid .zip bytes
  - *Verification:* `uv run pytest tests/test_foldher.py`
- [x] **FOLD-006** (`src/foldher/export.py`): Implement export format compatibility translating FoldHer trees to JDaml YAML
  - *Verification:* `uv run pytest tests/test_foldher.py`
- [x] **FOLD-007** (`src/foldher/collision.py`): Implement pre-flight collision detector preventing overwrites of existing paths
  - *Verification:* `uv run pytest tests/test_foldher.py`
- [x] **FOLD-008** (`src/foldher/template.py`): Implement template inheritance engine allowing children templates to extend parents
  - *Verification:* `uv run pytest tests/test_foldher.py`
- [x] **FOLD-009** (`src/foldher/cli.py`): Add --dry-run flag to lyra project init displaying tree structure without writing
  - *Verification:* `uv run pytest tests/test_foldher.py`
- [x] **FOLD-010** (`src/foldher/generator.py`): Add template variable interpolation replacing {{project_name}} and {{slug}}
  - *Verification:* `uv run pytest tests/test_foldher.py`
- [x] **FOLD-011** (`src/foldher/schema.py`): Add schema validation asserting all directory names match kebab-case regex
  - *Verification:* `uv run pytest tests/test_foldher.py`
- [x] **FOLD-012** (`src/foldher/export.py`): Add import parser reading existing folder structures into FoldHer JSON schema
  - *Verification:* `uv run pytest tests/test_foldher.py`
- [x] **FOLD-013** (`src/foldher/zip.py`): Add streaming decompression verification asserting zero archive corruption
  - *Verification:* `uv run pytest tests/test_foldher.py`
- [x] **FOLD-014** (`src/foldher/cli.py`): Add list-templates command discovering available templates in dev/templates/
  - *Verification:* `uv run pytest tests/test_foldher.py`
- [x] **FOLD-015** (`tests/test_foldher.py`): Comprehensive test suite verifying directory generation, flags, and error codes
  - *Verification:* `uv run pytest tests/test_foldher.py`
