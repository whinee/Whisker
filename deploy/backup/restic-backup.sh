#!/usr/bin/env bash
# Client-side encrypted restic backup for one repository.
# Usage: restic-backup.sh <repo-name> <absolute-source-dir>
# Required env (see backup.env.example): RESTIC_REPO_BASE, RESTIC_PASSWORD_FILE, MANIFEST_DIR.
set -euo pipefail

: "${RESTIC_REPO_BASE:?set RESTIC_REPO_BASE in the env file}"
: "${RESTIC_PASSWORD_FILE:?set RESTIC_PASSWORD_FILE to a key file outside the repo}"
: "${MANIFEST_DIR:?set MANIFEST_DIR for SHA-256 manifests}"

if [[ $# -ne 2 ]]; then
  echo "usage: $0 <repo-name> <absolute-source-dir>" >&2
  exit 2
fi

name="$1"
src="$2"

if [[ "$src" != /* || ! -d "$src" ]]; then
  echo "source must be an existing absolute directory: $src" >&2
  exit 2
fi

export RESTIC_REPOSITORY="${RESTIC_REPO_BASE}/${name}"

# Init only when the repo config is unreadable. An existing repo with a
# transient network error then fails on init instead of being overwritten.
if ! restic cat config >/dev/null 2>&1; then
  restic init
fi

restic backup --tag "$name" --exclude-caches "$src"

# Manifest of source hashes for the canary restore check. Kept outside the repo.
mkdir -p "$MANIFEST_DIR"
find "$src" -type f -print0 | sort -z | xargs -0 sha256sum > "${MANIFEST_DIR}/${name}.sha256.tmp"
mv "${MANIFEST_DIR}/${name}.sha256.tmp" "${MANIFEST_DIR}/${name}.sha256"
