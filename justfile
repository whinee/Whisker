set windows-shell := ['pwsh.exe', '-CommandWithArgs']
set positional-arguments
set dotenv-load

default:
    @ just -l

# Ensure symlink [project_slug] -> src exists
symlink:
    @ ln -sfn src whisker

[private]
black:
    @ uv run black -q src tests > /dev/null 2>&1 || true

[private]
nio:
    @ uv run no-implicit-optional src tests 2>/dev/null || true

[private]
ruff:
    @ uv run ruff check --fix --exit-zero src tests 2>/dev/null || true

[private]
unslop:
    @ uv run python scripts/ai/unslop_lint.py docs/version/unreleased docs/dev/specifications 2>/dev/null || true

# Gate agent skills: SkillSpector scan + SkillEvaluator score >= 80 (exit 1 on flag, quarantine to docs/dev/ai/suggestions)
audit-skills *args:
    uv run python scripts/ai/audit_skills.py --skills-dir skills --check --quarantine {{args}}

# Lint codebase
lint:
    @ just black
    @ just nio
    @ just ruff
    @ just unslop

# Format codebase
format:
    @ uv run ruff format src tests 2>/dev/null || true

# Run test suite
test:
    @ uv run pytest tests

# Generate documentation site via pdoc3 and MkDocs
docs:
    @mkdir -p docs/version/unreleased/api docs/version/unreleased/dev/whiskerledger
    PYTHONPATH="src/whiskerledger/src" uv run pdoc3 --template-dir dev/templates/pdoc3 --output-dir docs/version/unreleased/api --force src/whiskerledger
    @if [ -f docs/version/unreleased/api/whiskerledger/index.md ]; then mv -f docs/version/unreleased/api/whiskerledger/index.md docs/version/unreleased/api/whiskerledger/README.md; fi
    cp src/whiskerledger/README.md docs/version/unreleased/dev/whiskerledger/README.md
    uv run mkdocs build -d site/
    @mkdir -p site/stylesheets
    cp dev/templates/mkdocs/stylesheets/extra.css site/stylesheets/extra.css
    @ just unslop

# Run development server / CLI
dev:
    @ uv run python -m whisker

# Bump project version and freeze documentation (humans only)
bump level="patch":
    uv run python dev/scripts/py/bump.py {{level}}

# Compile modular specs into MASTER-SPEC.md (alias: compile-specs)
specs *args:
    @ uv run python dev/scripts/py/compile_specs.py

alias compile-specs := specs

# Typecheck and validate WhiskerMobile
mobile-check:
    cd mobile && npm run check

# Build WhiskerMobile static bundle
mobile-build:
    cd mobile && npm run build

# Test WhiskerDesktop electron shell and IPC
desktop-test:
    node --test desktop/tests/test_desktop_config.js desktop/tests/test_desktop_ipc.js



