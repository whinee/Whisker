#!/usr/bin/env bash
# export_standalone.sh — Export WhiskerLedger as a standalone repository
#
# Copies only the whiskerledger package subtree to a target directory,
# omitting git metadata, environment files, local databases, and caches.
#
# Usage:
#   ./scripts/export_standalone.sh [--dry-run] /path/to/destination_directory

set -euo pipefail

DRY_RUN=0
DEST_DIR=""

for arg in "$@"; do
    case "$arg" in
        --dry-run)
            DRY_RUN=1
            ;;
        -*)
            echo "Error: Unknown option: $arg" >&2
            echo "Usage: $0 [--dry-run] <destination_directory>" >&2
            exit 1
            ;;
        *)
            if [ -n "${DEST_DIR}" ]; then
                echo "Error: Multiple destination directories specified." >&2
                echo "Usage: $0 [--dry-run] <destination_directory>" >&2
                exit 1
            fi
            DEST_DIR="$arg"
            ;;
    esac
done

if [ -z "${DEST_DIR}" ]; then
    echo "Usage: $0 [--dry-run] <destination_directory>" >&2
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PACKAGE_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REPO_ROOT="$(cd "${PACKAGE_DIR}/../.." && pwd)"

# Verify DEST_DIR is non-empty and points inside expected safe path
if [ -z "${DEST_DIR}" ] || [ "${DEST_DIR}" = "/" ] || [ "${DEST_DIR}" = "${HOME:-}" ] || [ "${DEST_DIR}" = "/home" ] || [ "${DEST_DIR}" = "/root" ]; then
    echo "Error: Refusing to export to empty, root, or home directory: '${DEST_DIR}'" >&2
    exit 1
fi

DEST_DIR="$(realpath -m "${DEST_DIR}")"

if [ "${DEST_DIR}" = "/" ] || [ "${DEST_DIR}" = "${HOME:-}" ] || [ "${DEST_DIR}" = "/home" ] || [ "${DEST_DIR}" = "/root" ]; then
    echo "Error: Refusing to export to root or home directory: '${DEST_DIR}'" >&2
    exit 1
fi

if [ "${PACKAGE_DIR}" = "${DEST_DIR}" ]; then
    echo "Error: Destination cannot be the same as the package source directory." >&2
    exit 1
fi

if [ "${REPO_ROOT}" = "${DEST_DIR}" ]; then
    echo "Error: Refusing to export directly onto the repository root: ${DEST_DIR}" >&2
    exit 1
fi

echo "Exporting WhiskerLedger package..."
echo "Source:      ${PACKAGE_DIR}"
echo "Destination: ${DEST_DIR}"
if [ "${DRY_RUN}" -eq 1 ]; then
    echo "Mode:        DRY RUN (no modifications)"
fi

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

# Verify destination directory state before deletion
if [ -d "${DEST_DIR}" ] && [ -n "$(ls -A "${DEST_DIR}" 2>/dev/null)" ]; then
    if [ ! -f "${DEST_DIR}/.whiskerledger-target" ]; then
        if [ "${DRY_RUN}" -eq 1 ]; then
            echo "[DRY-RUN] Notice: Destination '${DEST_DIR}' is non-empty and lacks .whiskerledger-target marker."
        elif [ -t 0 ]; then
            read -r -p "Warning: Destination '${DEST_DIR}' is non-empty and lacks .whiskerledger-target marker. Files will be wiped by --delete. Continue? [y/N] " confirm
            if [[ ! "${confirm}" =~ ^[Yy]$ ]]; then
                echo "Aborted by user." >&2
                exit 1
            fi
        else
            echo "Error: Destination '${DEST_DIR}' is non-empty and lacks .whiskerledger-target marker. Refusing to wipe non-interactively (fail closed)." >&2
            exit 1
        fi
    fi
fi

if [ "${DRY_RUN}" -eq 1 ]; then
    echo "[DRY-RUN] Would synchronize package subtree to ${DEST_DIR} with rsync --delete"
    rsync -an --delete "${EXCLUDES[@]}" "${PACKAGE_DIR}/" "${DEST_DIR}/"
    echo "[DRY-RUN] Export dry-run completed successfully."
    exit 0
fi

# Ensure destination exists before export
mkdir -p "${DEST_DIR}"

# Use rsync to perform clean export
rsync -a --delete "${EXCLUDES[@]}" "${PACKAGE_DIR}/" "${DEST_DIR}/"
touch "${DEST_DIR}/.whiskerledger-target"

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
