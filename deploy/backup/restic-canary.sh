#!/usr/bin/env bash
# Canary restore: restore a random sample from the latest snapshot and verify SHA-256.
# Usage: restic-canary.sh [--dry-run|-n] [--target <offsite|mesh>] <repo-name> <sample-size>
# Required env: RESTIC_OFFSITE_TARGET (or RESTIC_REPO_BASE) or RESTIC_MESH_TARGET, RESTIC_PASSWORD_FILE, MANIFEST_DIR.
set -euo pipefail

dry_run=0
target_mode="offsite"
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
      echo "usage: $0 [--dry-run|-n] [--target <offsite|mesh>] <repo-name> <sample-size>"
      exit 0
      ;;
    *)
      positional+=("$1")
      shift
      ;;
  esac
done

if [[ ${#positional[@]} -ne 2 ]]; then
  echo "usage: $0 [--dry-run|-n] [--target <offsite|mesh>] <repo-name> <sample-size>" >&2
  exit 2
fi

name="${positional[0]}"
n="${positional[1]}"

: "${RESTIC_PASSWORD_FILE:?set RESTIC_PASSWORD_FILE}"
: "${MANIFEST_DIR:?set MANIFEST_DIR}"

offsite_base="${RESTIC_OFFSITE_TARGET:-${RESTIC_REPO_BASE:-}}"
mesh_base="${RESTIC_MESH_TARGET:-${RESTIC_LOCAL_REPO_BASE:-}}"

if [[ "$target_mode" == "mesh" ]]; then
  repo_base="${mesh_base:-}"
else
  repo_base="${offsite_base:-}"
fi

if [[ -z "$repo_base" ]]; then
  echo "repository base for target '$target_mode' is unset" >&2
  exit 2
fi

manifest="${MANIFEST_DIR}/${name}.sha256"
[[ -r "$manifest" ]] || { echo "missing manifest: $manifest" >&2; exit 1; }

export RESTIC_REPOSITORY="${repo_base}/${name}"

# sha256sum lines are "<64 hex>  <absolute path>", so the path starts at column 67.
sample="$(shuf -n "$n" "$manifest")"

includes=()
while IFS= read -r line; do
  includes+=(--include "${line:66}")
done <<< "$sample"

if [[ $dry_run -eq 1 ]]; then
  echo "[DRY-RUN] Canary restore simulation for repo=${name} target=${target_mode} sample_size=${n}"
  echo "[DRY-RUN] Would execute: restic restore latest --target <tmp> ${includes[*]}"
  echo "[DRY-RUN] Canary manifest verified: $manifest ($(wc -l < "$manifest") entries)"
  exit 0
fi

tmp="$(mktemp -d)"
trap '[[ -n "${tmp:-}" && -d "${tmp}" ]] && rm -rf "${tmp}"' EXIT

restic restore latest --target "$tmp/out" "${includes[@]}"

fail=0
checked=0
while IFS= read -r line; do
  expected="${line:0:64}"
  path="${line:66}"
  if [[ -f "$tmp/out$path" ]]; then
    got="$(sha256sum "$tmp/out$path" | awk '{print $1}')"
  else
    echo "FAIL: Restored file missing: $tmp/out$path" >&2
    exit 1
  fi
  checked=$((checked + 1))
  if [[ "$got" != "$expected" ]]; then
    echo "SHA-256 MISMATCH repo=${name} path=${path}" >&2
    fail=1
  fi
done <<< "$sample"

if [[ "$fail" -ne 0 ]]; then
  exit 1
fi
echo "canary ok repo=${name} checked=${checked}"
