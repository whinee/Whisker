#!/usr/bin/env bash
# ==============================================================================
# Whisker Constellation Host Volume Directory Bootstrap (deploy/bootstrap.sh)
#
# Pre-flight provisioning script that idempotently creates all host directory
# paths required by deploy/compose.yaml bind mounts with correct permissions
# and unprivileged UID/GID ownership.
#
# Resolves HOL-142: Missing automated volume directory bootstrap script.
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Source .env file if available in script directory or current working directory
if [[ -f "${SCRIPT_DIR}/.env" ]]; then
    # shellcheck disable=SC1091
    set -a
    source "${SCRIPT_DIR}/.env"
    set +a
elif [[ -f "${PWD}/.env" ]]; then
    # shellcheck disable=SC1091
    set -a
    source "${PWD}/.env"
    set +a
fi

WHISKER_UID="${WHISKER_UID:-1000}"
WHISKER_GID="${WHISKER_GID:-1000}"

DATA_DIR="${DATA_DIR:-/srv/whisker/data}"
JDEX_PATH="${JDEX_PATH:-/srv/whisker/knowledge/jdex}"

# Host volume mount directory paths referenced in deploy/compose.yaml
DATA_DIR_API="${DATA_DIR_API:-${DATA_DIR}/api}"
DATA_DIR_MEMORY="${DATA_DIR_MEMORY:-${DATA_DIR}/memory}"
DATA_DIR_WHISKERLEDGER="${DATA_DIR_WHISKERLEDGER:-${DATA_DIR}/whiskerledger}"
DATA_DIR_QDRANT_STORAGE="${DATA_DIR_QDRANT_STORAGE:-${DATA_DIR}/qdrant/storage}"
DATA_DIR_QDRANT_SNAPSHOTS="${DATA_DIR_QDRANT_SNAPSHOTS:-${DATA_DIR}/qdrant/snapshots}"
DATA_DIR_TEI="${DATA_DIR_TEI:-${DATA_DIR}/tei}"
DATA_DIR_POSTGRES="${DATA_DIR_POSTGRES:-${DATA_DIR}/postgres}"

DIRECTORIES=(
    "${JDEX_PATH}"
    "${DATA_DIR_API}"
    "${DATA_DIR_API}/ai"
    "${DATA_DIR_MEMORY}"
    "${DATA_DIR_WHISKERLEDGER}"
    "${DATA_DIR_QDRANT_STORAGE}"
    "${DATA_DIR_QDRANT_SNAPSHOTS}"
    "${DATA_DIR_TEI}"
    "${DATA_DIR_POSTGRES}"
)

echo "Bootstrapping Whisker host volume mount directories..."
echo "  Target UID:GID : ${WHISKER_UID}:${WHISKER_GID}"
echo "  Base DATA_DIR  : ${DATA_DIR}"
echo "  JDex Path      : ${JDEX_PATH}"

for dir in "${DIRECTORIES[@]}"; do
    if [[ ! -d "${dir}" ]]; then
        if ! mkdir -p "${dir}" 2>/dev/null; then
            if command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then
                sudo mkdir -p "${dir}"
            else
                echo "ERROR: Failed to create directory '${dir}'. Re-run with sudo or check parent directory permissions." >&2
                exit 1
            fi
        fi
        echo "Created: ${dir}"
    else
        echo "Already exists: ${dir}"
    fi

    # Configure directory permissions (0755 for jdex read-only vault, 0777 for postgres container initialization, 0750 for internal services)
    if [[ "${dir}" == "${JDEX_PATH}" ]]; then
        chmod 0755 "${dir}" 2>/dev/null || (command -v sudo >/dev/null 2>&1 && sudo chmod 0755 "${dir}" 2>/dev/null) || true
    elif [[ "${dir}" == "${DATA_DIR_POSTGRES}" ]]; then
        chmod 0777 "${dir}" 2>/dev/null || (command -v sudo >/dev/null 2>&1 && sudo chmod 0777 "${dir}" 2>/dev/null) || true
    else
        chmod 0750 "${dir}" 2>/dev/null || (command -v sudo >/dev/null 2>&1 && sudo chmod 0750 "${dir}" 2>/dev/null) || true
    fi

    # Set ownership to target unprivileged UID:GID
    if [[ "$(id -u)" -eq 0 ]]; then
        chown "${WHISKER_UID}:${WHISKER_GID}" "${dir}" 2>/dev/null || true
    elif command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then
        sudo chown "${WHISKER_UID}:${WHISKER_GID}" "${dir}" 2>/dev/null || true
    else
        chown "${WHISKER_UID}:${WHISKER_GID}" "${dir}" 2>/dev/null || true
    fi
done

echo "Whisker host volume bootstrap complete."
