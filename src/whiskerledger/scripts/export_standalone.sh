#!/usr/bin/env bash
# export_standalone.sh — Export WhiskerLedger as a standalone repository
#
# Copies only the whiskerledger package subtree to a target directory,
# omitting git metadata, environment files, local databases, and caches.
#
# Usage:
#   ./scripts/export_standalone.sh /path/to/destination_directory

set -euo pipefail

if [ "$#" -ne 1 ]; then
    echo "Usage: $0 <destination_directory>" >&2
    exit 1
fi

DEST_DIR="$1"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PACKAGE_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

# Resolve destination path
mkdir -p "${DEST_DIR}"
DEST_DIR="$(cd "${DEST_DIR}" && pwd)"

if [ "${PACKAGE_DIR}" = "${DEST_DIR}" ]; then
    echo "Error: Destination cannot be the same as the package source directory." >&2
    exit 1
fi

echo "Exporting WhiskerLedger package..."
echo "Source:      ${PACKAGE_DIR}"
echo "Destination: ${DEST_DIR}"

# Synchronization using rsync with strict exclusions
EXCLUDES=(
    "--exclude=.git"
    "--exclude=.git/"
    "--include=.env.example"
    "--exclude=.env"
    "--exclude=.env.*"
    "--exclude=.venv"
    "--exclude=.venv/"
    "--exclude=venv"
    "--exclude=venv/"
    "--exclude=__pycache__"
    "--exclude=__pycache__/"
    "--exclude=*.py[cod]"
    "--exclude=.pytest_cache"
    "--exclude=.pytest_cache/"
    "--exclude=.ruff_cache"
    "--exclude=.ruff_cache/"
    "--exclude=*.sqlite3*"
    "--exclude=data"
    "--exclude=data/"
    "--exclude=dist"
    "--exclude=dist/"
    "--exclude=build"
    "--exclude=build/"
    "--exclude=*.egg-info"
    "--exclude=*.egg-info/"
    "--exclude=.DS_Store"
    "--exclude=compose.fragment.yaml"
)

# Use rsync to perform clean export
rsync -a --delete "${EXCLUDES[@]}" "${PACKAGE_DIR}/" "${DEST_DIR}/"

# Re-copy .gitignore explicitly if it was excluded by the blanket pattern
if [ -f "${PACKAGE_DIR}/.gitignore" ]; then
    cp "${PACKAGE_DIR}/.gitignore" "${DEST_DIR}/.gitignore"
fi

# Verification checks
echo "Verifying export hygiene..."

if [ -f "${DEST_DIR}/.env" ]; then
    echo "Hygiene error: .env found in destination!" >&2
    exit 1
fi

if [ -d "${DEST_DIR}/.git" ]; then
    echo "Hygiene error: .git directory found in destination!" >&2
    exit 1
fi

if [ ! -f "${DEST_DIR}/.env.example" ]; then
    echo "Hygiene error: .env.example missing from destination!" >&2
    exit 1
fi

if [ ! -f "${DEST_DIR}/compose.yaml" ]; then
    echo "Hygiene error: compose.yaml missing from destination!" >&2
    exit 1
fi

if [ ! -f "${DEST_DIR}/pyproject.toml" ]; then
    echo "Hygiene error: pyproject.toml missing from destination!" >&2
    exit 1
fi

echo "Export complete: ${DEST_DIR}"
echo "Ready for: cd ${DEST_DIR} && git init && git add . && git commit -m 'feat: initial release'"
