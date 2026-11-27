#!/usr/bin/env bash
# ==============================================================================
# Btrfs Subvolume Pre-Execution Snapshot Wrapper
# Governed by REQ-HW-04: Automated Pre-Execution Safety Backups
#
# Takes an automated read-only Btrfs snapshot of the root subvolume before
# executing state mutations (e.g. Ansible playbooks). If snapshot creation fails,
# enforces an immediate zero-prompt abort.
#
# Usage:
#   ./backup_hook.sh [--dry-run] [command...]
# ==============================================================================
set -euo pipefail

DRY_RUN=0
if [[ $# -gt 0 && ("$1" == "--dry-run" || "$1" == "-n") ]]; then
  DRY_RUN=1
  shift
fi

BTRFS_TARGET_DIR="${BTRFS_TARGET_DIR:-/}"
BTRFS_ROOT_SUBVOL="${BTRFS_ROOT_SUBVOL:-/}"
BTRFS_SNAPSHOT_DIR="${BTRFS_SNAPSHOT_DIR:-/.snapshots}"
SNAPSHOT_NAME="preflight-$(date +%Y%m%d-%H%M%S-%N)-$$"
SNAPSHOT_PATH="${BTRFS_SNAPSHOT_DIR}/${SNAPSHOT_NAME}"

# Detect filesystem type using findmnt
ROOT_FSTYPE="$(findmnt -n -o FSTYPE "$BTRFS_TARGET_DIR" 2>/dev/null || echo "unknown")"

log_info() {
  printf '[INFO] %s\n' "$1"
}

log_error() {
  printf '[ERROR] %s\n' "$1" >&2
}

rollback_snapshot() {
  log_error "Command failed during state mutation. Initiating automatic Btrfs snapshot rollback..."
  if [[ -d "$SNAPSHOT_PATH" ]]; then
    log_info "Rolling back state using prior snapshot: ${SNAPSHOT_PATH}"
    if [[ $DRY_RUN -eq 1 ]]; then
      log_info "[DRY-RUN] Would rollback subvolume: btrfs subvolume set-default ${SNAPSHOT_PATH}"
    else
      if ! btrfs subvolume set-default "$SNAPSHOT_PATH" 2>/dev/null; then
        log_error "CRITICAL: Btrfs snapshot rollback failed to restore default subvolume to ${SNAPSHOT_PATH}. Zero-prompt abort enforced per REQ-HW-04."
        exit 1
      fi
      log_info "Btrfs snapshot rollback successfully restored default subvolume to ${SNAPSHOT_PATH}."
    fi
  else
    log_error "CRITICAL: Btrfs snapshot directory ${SNAPSHOT_PATH} missing. Cannot perform rollback. Zero-prompt abort enforced per REQ-HW-04."
    exit 1
  fi
  exit 1
}
trap rollback_snapshot ERR

if [[ "$ROOT_FSTYPE" == "btrfs" ]]; then
  log_info "Detected Btrfs filesystem on ${BTRFS_TARGET_DIR}. Creating pre-execution safety snapshot..."

  if [[ $DRY_RUN -eq 1 ]]; then
    log_info "[DRY-RUN] Would create directory: ${BTRFS_SNAPSHOT_DIR}"
    log_info "[DRY-RUN] Would execute: btrfs subvolume snapshot -r ${BTRFS_ROOT_SUBVOL} ${SNAPSHOT_PATH}"
  else
    if ! mkdir -p "$BTRFS_SNAPSHOT_DIR"; then
      log_error "CRITICAL: Failed to create snapshot directory ${BTRFS_SNAPSHOT_DIR}. Zero-prompt abort enforced per REQ-HW-04."
      exit 1
    fi

    if ! btrfs subvolume snapshot -r "$BTRFS_ROOT_SUBVOL" "$SNAPSHOT_PATH"; then
      log_error "CRITICAL: Automated pre-flight Btrfs snapshot failed. Zero-prompt abort enforced per REQ-HW-04."
      exit 1
    fi
    log_info "Pre-flight Btrfs snapshot successfully created: ${SNAPSHOT_PATH}"
  fi
else
  log_info "Root filesystem type is '${ROOT_FSTYPE}' (non-Btrfs). Btrfs snapshot hook bypassed."
fi

# Execute wrapped command if arguments were provided
if [[ $# -gt 0 ]]; then
  log_info "Executing wrapped state mutation command: $*"
  "$@"
fi
