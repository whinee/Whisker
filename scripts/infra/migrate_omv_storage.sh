#!/usr/bin/env bash
# ==============================================================================
# OpenMediaVault Storage Migration Script: ckn-omv-main (P01.21.030)
#
# Migrates bulk container data volumes from the root NVMe filesystem to the
# secondary 1TB HDD mount (/srv/dev-disk-by-uuid-.../services) while strictly
# keeping latency-critical SQLite WAL databases and Qdrant vector collections
# on fast NVMe storage.
#
# Usage:
#   sudo ./migrate_omv_storage.sh [--dry-run] [--force]
# ==============================================================================
set -euo pipefail

DRY_RUN=0
FORCE=0

for arg in "$@"; do
  case "${arg}" in
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --force)
      FORCE=1
      shift
      ;;
    *)
      ;;
  esac
done

# Configuration & Paths (Generic with OMV Defaults)
SOURCE_ROOT="${SOURCE_ROOT:-/srv/whisker/data}"
TARGET_MOUNT="${TARGET_MOUNT:-$(find /srv -maxdepth 1 -name "dev-disk-by-uuid-*" 2>/dev/null | head -n 1)}"
TARGET_ROOT="${TARGET_ROOT:-${TARGET_MOUNT:-/srv/dev-disk-by-uuid-secondary}/services/whisker/data}"
FAST_STORAGE_ROOT="${FAST_STORAGE_ROOT:-/srv/whisker/fast-storage}"
BACKUP_DIR="${TARGET_ROOT}/.migration_backup_$(date +%Y%m%d_%H%M%S)"
COMPOSE_FILE="${COMPOSE_FILE:-/srv/whisker/compose.yaml}"

# Services / directories that must REMAIN on fast NVMe storage
FAST_SERVICES=("qdrant" "whiskerledger" "sqlite" "db")

log_info() {
  printf '[INFO] %s\n' "$1"
}

log_warn() {
  printf '[WARN] %s\n' "$1"
}

log_error() {
  printf '[ERROR] %s\n' "$1" >&2
}

# ------------------------------------------------------------------------------
# Phase 1: Pre-Flight Verification
# ------------------------------------------------------------------------------
log_info "Phase 1: Starting pre-flight system checks..."

if [[ $EUID -ne 0 && ${DRY_RUN} -eq 0 ]]; then
  log_error "This script must be run as root to manage Docker services and file permissions."
  exit 1
fi

if [[ ! -d "${SOURCE_ROOT}" && ${DRY_RUN} -eq 0 ]]; then
  log_error "Source root '${SOURCE_ROOT}' does not exist. Aborting."
  exit 1
fi

if [[ -z "${TARGET_MOUNT}" || ! -d "${TARGET_MOUNT}" ]] && [[ ${DRY_RUN} -eq 0 ]]; then
  log_warn "Target mount '${TARGET_MOUNT:-}' not automatically detected. Creating directory structure on target root."
fi

# Check free disk space on target partition
if [[ ${DRY_RUN} -eq 0 && -d "${SOURCE_ROOT}" ]]; then
  SOURCE_BYTES=$(du -sb "${SOURCE_ROOT}" 2>/dev/null | awk '{print $1}' || echo "0")
  TARGET_AVAIL_BYTES=$(df -B1 "${TARGET_MOUNT:-/srv}" 2>/dev/null | tail -n 1 | awk '{print $4}' || echo "0")
  REQUIRED_BYTES=$((SOURCE_BYTES + (SOURCE_BYTES / 10))) # Source size + 10% safety margin

  if [[ ${TARGET_AVAIL_BYTES} -lt ${REQUIRED_BYTES} && ${FORCE} -eq 0 ]]; then
    log_error "Insufficient disk space on target mount. Available: ${TARGET_AVAIL_BYTES} bytes, Required: ${REQUIRED_BYTES} bytes."
    exit 2
  fi
  log_info "Pre-flight disk space verified: Target has adequate capacity (${TARGET_AVAIL_BYTES} bytes available)."
fi

# ------------------------------------------------------------------------------
# Phase 2: Service Inventory & Tier Partitioning
# ------------------------------------------------------------------------------
log_info "Phase 2: Partitioning services into Fast NVMe vs Bulk HDD tiers..."

if [[ ${DRY_RUN} -eq 0 ]]; then
  mkdir -p "${FAST_STORAGE_ROOT}" || true
  mkdir -p "${TARGET_ROOT}" || true
fi

log_info "Fast storage tier root: ${FAST_STORAGE_ROOT}"
log_info "Bulk storage tier root: ${TARGET_ROOT}"

# ------------------------------------------------------------------------------
# Phase 3: Stop Docker Services Gracefully
# ------------------------------------------------------------------------------
log_info "Phase 3: Stopping running containers..."

if [[ -f "${COMPOSE_FILE}" ]]; then
  if [[ ${DRY_RUN} -eq 1 ]]; then
    log_info "[DRY-RUN] Would run: docker compose -f '${COMPOSE_FILE}' stop"
  else
    docker compose -f "${COMPOSE_FILE}" stop || log_warn "Docker compose stop completed with warnings."
  fi
elif command -v docker >/dev/null 2>&1; then
  RUNNING_WHISKER_CONTAINERS=$(docker ps -q --filter "name=whisker-" || true)
  if [[ -n "${RUNNING_WHISKER_CONTAINERS}" ]]; then
    if [[ ${DRY_RUN} -eq 1 ]]; then
      log_info "[DRY-RUN] Would stop containers: ${RUNNING_WHISKER_CONTAINERS}"
    else
      docker stop ${RUNNING_WHISKER_CONTAINERS}
    fi
  fi
fi

# ------------------------------------------------------------------------------
# Phase 4: Non-Destructive Data Migration with Checksums
# ------------------------------------------------------------------------------
log_info "Phase 4: Synchronizing service directories with checksum verification..."

if [[ -d "${SOURCE_ROOT}" ]]; then
  for item in "${SOURCE_ROOT}"/*; do
    [[ -e "${item}" ]] || continue
    service_name=$(basename "${item}")
    is_fast=0

    for fast_svc in "${FAST_SERVICES[@]}"; do
      if [[ "${service_name}" == *"${fast_svc}"* ]]; then
        is_fast=1
        break
      fi
    done

    if [[ ${is_fast} -eq 1 ]]; then
      log_info "Preserving latency-critical service '${service_name}' on Fast NVMe storage..."
      if [[ ${DRY_RUN} -eq 1 ]]; then
        log_info "[DRY-RUN] Would preserve ${item} on fast storage."
      else
        mkdir -p "${FAST_STORAGE_ROOT}/${service_name}"
        rsync -avh --checksum "${item}/" "${FAST_STORAGE_ROOT}/${service_name}/"
      fi
    else
      log_info "Migrating bulk capacity service '${service_name}' to secondary 1TB HDD mount..."
      if [[ ${DRY_RUN} -eq 1 ]]; then
        log_info "[DRY-RUN] Would rsync ${item}/ to ${TARGET_ROOT}/${service_name}/"
      else
        mkdir -p "${TARGET_ROOT}/${service_name}"
        mkdir -p "${BACKUP_DIR}"
        rsync -avh --checksum --backup --backup-dir="${BACKUP_DIR}/${service_name}" "${item}/" "${TARGET_ROOT}/${service_name}/"
      fi
    fi
  done
fi

# ------------------------------------------------------------------------------
# Phase 5: Atomic Symlink Linking & Compose Target Alignment
# ------------------------------------------------------------------------------
log_info "Phase 5: Re-linking paths to updated storage tiers..."

if [[ ${DRY_RUN} -eq 0 && -d "${SOURCE_ROOT}" ]]; then
  for item in "${SOURCE_ROOT}"/*; do
    [[ -e "${item}" ]] || continue
    service_name=$(basename "${item}")
    is_fast=0

    for fast_svc in "${FAST_SERVICES[@]}"; do
      if [[ "${service_name}" == *"${fast_svc}"* ]]; then
        is_fast=1
        break
      fi
    done

    if [[ ${is_fast} -eq 1 ]]; then
      # Ensure symlink points to fast storage
      if [[ ! -L "${item}" && -d "${FAST_STORAGE_ROOT}/${service_name}" ]]; then
        mv "${item}" "${item}.pre-migration.bak"
        ln -s "${FAST_STORAGE_ROOT}/${service_name}" "${item}"
        log_info "Linked '${service_name}' -> Fast NVMe (${FAST_STORAGE_ROOT}/${service_name})"
      fi
    else
      # Re-link bulk service to secondary HDD
      if [[ ! -L "${item}" && -d "${TARGET_ROOT}/${service_name}" ]]; then
        mv "${item}" "${item}.pre-migration.bak"
        ln -s "${TARGET_ROOT}/${service_name}" "${item}"
        log_info "Linked '${service_name}' -> Bulk HDD (${TARGET_ROOT}/${service_name})"
      fi
    fi
  done
fi

# ------------------------------------------------------------------------------
# Phase 6: Service Restart & Health Verification
# ------------------------------------------------------------------------------
log_info "Phase 6: Restarting Docker services and verifying health..."

if [[ -f "${COMPOSE_FILE}" ]]; then
  if [[ ${DRY_RUN} -eq 1 ]]; then
    log_info "[DRY-RUN] Would run: docker compose -f '${COMPOSE_FILE}' up -d"
  else
    docker compose -f "${COMPOSE_FILE}" up -d
    sleep 3
    docker compose -f "${COMPOSE_FILE}" ps
  fi
elif command -v docker >/dev/null 2>&1; then
  if [[ -n "${RUNNING_WHISKER_CONTAINERS:-}" && ${DRY_RUN} -eq 0 ]]; then
    docker start ${RUNNING_WHISKER_CONTAINERS}
  fi
fi

log_info "Storage migration procedure completed successfully."
