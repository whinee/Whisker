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

# Lint codebase
lint:
    @ just black
    @ just nio
    @ just ruff

# Format codebase
format:
    @ uv run ruff format src tests 2>/dev/null || true

# Run test suite
test:
    @ uv run pytest tests

# Generate API documentation via pdoc3
docs:
    @mkdir -p site/version/unreleased/api docs/version/unreleased/api
    PYTHONPATH="src/whiskerledger/src" uv run pdoc3 --html --template-dir dev/templates/pdoc3 --output-dir site/version/unreleased/api --force src/whiskerledger
    PYTHONPATH="src/whiskerledger/src" uv run pdoc3 --template-dir dev/templates/pdoc3 --output-dir docs/version/unreleased/api --force src/whiskerledger

# Run development server / CLI
dev:
    @ uv run python -m whisker

# Bump project version and freeze documentation (humans only)
bump level="patch":
    uv run python dev/scripts/py/bump.py {{level}}


