#!/usr/bin/env bash
# Canary restore: restore a random sample from the latest snapshot and verify SHA-256.
# Usage: restic-canary.sh <repo-name> <sample-size>
# Required env: RESTIC_REPO_BASE, RESTIC_PASSWORD_FILE, MANIFEST_DIR.
set -euo pipefail

: "${RESTIC_REPO_BASE:?set RESTIC_REPO_BASE in the env file}"
: "${RESTIC_PASSWORD_FILE:?set RESTIC_PASSWORD_FILE}"
: "${MANIFEST_DIR:?set MANIFEST_DIR}"

if [[ $# -ne 2 ]]; then
  echo "usage: $0 <repo-name> <sample-size>" >&2
  exit 2
fi

name="$1"
n="$2"
manifest="${MANIFEST_DIR}/${name}.sha256"
[[ -r "$manifest" ]] || { echo "missing manifest: $manifest" >&2; exit 1; }

export RESTIC_REPOSITORY="${RESTIC_REPO_BASE}/${name}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

# sha256sum lines are "<64 hex>  <absolute path>", so the path starts at column 67.
sample="$(shuf -n "$n" "$manifest")"

includes=()
while IFS= read -r line; do
  includes+=(--include "${line:66}")
done <<< "$sample"

restic restore latest --target "$tmp/out" "${includes[@]}"

fail=0
checked=0
while IFS= read -r line; do
  expected="${line:0:64}"
  path="${line:66}"
  got="$(sha256sum "$tmp/out$path" | cut -c1-64)"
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
