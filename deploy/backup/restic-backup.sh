#!/usr/bin/env bash
# Client-side encrypted restic backup supporting Pulsed Media 2TB Eternal Väinämöinen offsite target and local workstation mesh sync.
# Usage: restic-backup.sh [--dry-run|-n] [--target <offsite|mesh|all>] <repo-name> <absolute-source-dir>
# Environment variables:
#   RESTIC_OFFSITE_TARGET   Pulsed Media 2TB Eternal Väinämöinen offsite SFTP/rclone target (e.g. sftp:PULSED_USER@PULSED_HOST:/restic).
#   RESTIC_MESH_TARGET      Local workstation mesh sync repository base (e.g. /mnt/backup-mesh/restic or sftp:mesh-node:/restic).
#   RESTIC_REPO_BASE        Fallback offsite target base if RESTIC_OFFSITE_TARGET is unset.
#   RESTIC_PASSWORD_FILE    Path to restic repository password/key file.
#   MANIFEST_DIR            Directory where SHA-256 source file manifests are maintained.
set -euo pipefail

dry_run=0
target_mode="all"
positional=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run|-n)
      dry_run=1
      shift
      ;;
    --target)
      target_mode="$2"
      shift 2
      ;;
    --target=*)
      target_mode="${1#*=}"
      shift
      ;;
    -h|--help)
      echo "usage: $0 [--dry-run|-n] [--target <offsite|mesh|all>] <repo-name> <absolute-source-dir>"
      exit 0
      ;;
    *)
      positional+=("$1")
      shift
      ;;
  esac
done

if [[ ${#positional[@]} -ne 2 ]]; then
  echo "usage: $0 [--dry-run|-n] [--target <offsite|mesh|all>] <repo-name> <absolute-source-dir>" >&2
  exit 2
fi

name="${positional[0]}"
src="${positional[1]}"

if [[ "$src" != /* || ! -d "$src" ]]; then
  echo "source must be an existing absolute directory: $src" >&2
  exit 2
fi

: "${RESTIC_PASSWORD_FILE:?set RESTIC_PASSWORD_FILE to a key file outside the repo}"
: "${MANIFEST_DIR:?set MANIFEST_DIR for SHA-256 manifests}"

offsite_base="${RESTIC_OFFSITE_TARGET:-${RESTIC_REPO_BASE:-}}"
mesh_base="${RESTIC_MESH_TARGET:-${RESTIC_LOCAL_REPO_BASE:-}}"

if [[ -z "$offsite_base" && -z "$mesh_base" ]]; then
  echo "neither RESTIC_OFFSITE_TARGET (or RESTIC_REPO_BASE) nor RESTIC_MESH_TARGET is configured" >&2
  exit 2
fi

targets=()

if [[ "$target_mode" == "offsite" || "$target_mode" == "all" ]]; then
  if [[ -n "$offsite_base" ]]; then
    targets+=("offsite:${offsite_base}/${name}")
  elif [[ "$target_mode" == "offsite" ]]; then
    echo "target 'offsite' requested but neither RESTIC_OFFSITE_TARGET nor RESTIC_REPO_BASE is set" >&2
    exit 2
  fi
fi

if [[ "$target_mode" == "mesh" || "$target_mode" == "all" ]]; then
  if [[ -n "$mesh_base" ]]; then
    targets+=("mesh:${mesh_base}/${name}")
  elif [[ "$target_mode" == "mesh" ]]; then
    echo "target 'mesh' requested but RESTIC_MESH_TARGET is set" >&2
    exit 2
  fi
fi

if [[ ${#targets[@]} -eq 0 ]]; then
  echo "no active backup targets selected for mode: $target_mode" >&2
  exit 2
fi

for entry in "${targets[@]}"; do
  target_kind="${entry%%:*}"
  repo_url="${entry#*:}"
  export RESTIC_REPOSITORY="$repo_url"

  if [[ $dry_run -eq 1 ]]; then
    echo "[DRY-RUN] Validating backup target ($target_kind): $RESTIC_REPOSITORY"
    restic backup --dry-run --tag "$name" --exclude-caches "$src"
  else
    # Init only when the repo config is unreadable. An existing repo with a
    # transient network error then fails on init instead of being overwritten.
    if ! restic cat config >/dev/null 2>&1; then
      restic init
    fi
    restic backup --tag "$name" --exclude-caches "$src"
  fi
done

# Manifest of source hashes for the canary restore check.
if [[ $dry_run -eq 1 ]]; then
  echo "[DRY-RUN] Manifest would be written to ${MANIFEST_DIR}/${name}.sha256"
else
  mkdir -p "$MANIFEST_DIR"
  find "$src" -type f -print0 | sort -z | xargs -0 sha256sum > "${MANIFEST_DIR}/${name}.sha256.tmp"
  mv "${MANIFEST_DIR}/${name}.sha256.tmp" "${MANIFEST_DIR}/${name}.sha256"
fi
