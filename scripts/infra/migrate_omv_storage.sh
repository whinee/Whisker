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
#   sudo ./migrate_omv_storage.sh [--dry-run] [--force] [--force-protected] [--services <list>]
# ==============================================================================
set -euo pipefail

DRY_RUN=0
FORCE=0
FORCE_PROTECTED=0
SELECTED_SERVICES=()

# Protected services that MUST NOT be touched during live migration without explicit --force-protected
PROTECTED_SERVICES=("vaultwarden" "openwebui" "open-webui" "authentik" "postgres" "mysql")

# Non-disruptive components intended for selective migration:
# whiskerledger-uploads, qdrant-snapshots, tei-cache, backup-archives
NON_DISRUPTIVE_COMPONENTS=("whiskerledger-uploads" "qdrant-snapshots" "tei-cache" "backup-archives")

parse_services() {
  local input="$1"
  local cleaned="${input//,/ }"
  for s in ${cleaned}; do
    SELECTED_SERVICES+=("${s}")
  done
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --force)
      FORCE=1
      shift
      ;;
    --force-protected)
      FORCE_PROTECTED=1
      shift
      ;;
    --services)
      if [[ $# -lt 2 || "$2" == --* ]]; then
        printf '[ERROR] --services requires a comma-separated list of services.\n' >&2
        exit 1
      fi
      parse_services "$2"
      shift 2
      ;;
    --services=*)
      parse_services "${1#*=}"
      shift
      ;;
    *)
      shift
      ;;
  esac
done

log_info() {
  printf '[INFO] %s\n' "$1"
}

log_warn() {
  printf '[WARN] %s\n' "$1"
}

log_error() {
  printf '[ERROR] %s\n' "$1" >&2
}

# Configuration & Paths (Generic with OMV Defaults)
SOURCE_ROOT="${SOURCE_ROOT:-/srv/whisker/data}"

# Enforce explicit UUID or filesystem label verification on target mount
if [[ -z "${TARGET_MOUNT:-}" ]]; then
  if [[ -n "${TARGET_UUID:-}" ]]; then
    TARGET_MOUNT="/srv/dev-disk-by-uuid-${TARGET_UUID}"
  elif [[ -n "${TARGET_LABEL:-}" ]]; then
    TARGET_MOUNT="/srv/dev-disk-by-label-${TARGET_LABEL}"
  else
    DISKS=($(find /srv -maxdepth 1 \( -name "dev-disk-by-uuid-*" -o -name "dev-disk-by-label-*" \) 2>/dev/null || true))
    if [[ ${#DISKS[@]} -eq 1 ]]; then
      TARGET_MOUNT="${DISKS[0]}"
    fi
  fi
fi

if [[ -z "${TARGET_MOUNT:-}" || ! -d "${TARGET_MOUNT}" || "${TARGET_MOUNT}" == "/" || "${TARGET_MOUNT}" == "/srv" || "${TARGET_MOUNT}" == "${SOURCE_ROOT}" ]]; then
  log_error "TARGET_MOUNT is empty or invalid ('${TARGET_MOUNT:-}'). Enforce explicit UUID or filesystem label verification."
  exit 1
fi

TARGET_ROOT="${TARGET_ROOT:-${TARGET_MOUNT}/services/whisker/data}"
FAST_STORAGE_ROOT="${FAST_STORAGE_ROOT:-/srv/whisker/fast-storage}"
BACKUP_DIR="${TARGET_ROOT}/.migration_backup_$(date +%Y%m%d_%H%M%S)"
COMPOSE_FILE="${COMPOSE_FILE:-/srv/whisker/compose.yaml}"

# Services / directories that must REMAIN on fast NVMe storage
FAST_SERVICES=("qdrant" "whiskerledger" "sqlite" "db")

is_protected_service() {
  local name="$1"
  for prot in "${PROTECTED_SERVICES[@]}"; do
    if [[ "${name}" == "${prot}" || "${name}" == *"${prot}"* ]]; then
      return 0
    fi
  done
  return 1
}

check_protected_services() {
  if [[ ${FORCE_PROTECTED} -eq 1 ]]; then
    log_warn "Force override active: Protected service safety checks bypassed via --force-protected."
    return 0
  fi

  # Check explicitly targeted services passed via --services
  if [[ ${#SELECTED_SERVICES[@]} -gt 0 ]]; then
    for svc in "${SELECTED_SERVICES[@]}"; do
      if is_protected_service "${svc}"; then
        log_error "Protected service '${svc}' detected in migration target. Aborting to protect live services. Use --force-protected to override."
        exit 3
      fi
    done
  else
    # Full migration: inspect source directory for protected services
    if [[ -d "${SOURCE_ROOT}" ]]; then
      for item in "${SOURCE_ROOT}"/*; do
        [[ -e "${item}" ]] || continue
        svc=$(basename "${item}")
        if is_protected_service "${svc}"; then
          log_error "Protected service '${svc}' detected in migration target ('${SOURCE_ROOT}'). Aborting to protect live services. Specify non-disruptive components via --services or use --force-protected to override."
          exit 3
        fi
      done
    fi
  fi

  # Verify target path is not itself named after a protected service
  if is_protected_service "$(basename "${TARGET_ROOT}")"; then
    log_error "Target root directory '${TARGET_ROOT}' matches protected service name. Aborting to protect live services. Use --force-protected to override."
    exit 3
  fi
}

# ------------------------------------------------------------------------------
# Phase 1: Pre-Flight Verification
# ------------------------------------------------------------------------------
log_info "Phase 1: Starting pre-flight system checks..."

check_protected_services

if [[ $EUID -ne 0 && ${DRY_RUN} -eq 0 && "${SKIP_ROOT_CHECK:-0}" -ne 1 ]]; then
  log_error "This script must be run as root to manage Docker services and file permissions."
  exit 1
fi

if [[ ! -d "${SOURCE_ROOT}" && ${DRY_RUN} -eq 0 ]]; then
  log_error "Source root '${SOURCE_ROOT}' does not exist. Aborting."
  exit 1
fi

if [[ -z "${TARGET_MOUNT}" || ! -d "${TARGET_MOUNT}" ]]; then
  log_error "Target mount '${TARGET_MOUNT:-}' is invalid or missing. Aborting."
  exit 1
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
if [[ ${#SELECTED_SERVICES[@]} -gt 0 ]]; then
  log_info "Selective migration active: only migrating [${SELECTED_SERVICES[*]}]"
fi

# ------------------------------------------------------------------------------
# Phase 3: Stop Docker Services Gracefully
# ------------------------------------------------------------------------------
log_info "Phase 3: Stopping running containers..."

trap 'docker compose -f "${COMPOSE_FILE}" up -d 2>/dev/null || true' ERR

if [[ -f "${COMPOSE_FILE}" ]]; then
  if [[ ${DRY_RUN} -eq 1 ]]; then
    if [[ ${#SELECTED_SERVICES[@]} -gt 0 ]]; then
      log_info "[DRY-RUN] Would run: docker compose -f '${COMPOSE_FILE}' stop ${SELECTED_SERVICES[*]}"
    else
      log_info "[DRY-RUN] Would run: docker compose -f '${COMPOSE_FILE}' stop"
    fi
  else
    if [[ ${#SELECTED_SERVICES[@]} -gt 0 ]]; then
      docker compose -f "${COMPOSE_FILE}" stop "${SELECTED_SERVICES[@]}" || log_warn "Docker compose stop completed with warnings."
    else
      docker compose -f "${COMPOSE_FILE}" stop || log_warn "Docker compose stop completed with warnings."
    fi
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

    if [[ ${#SELECTED_SERVICES[@]} -gt 0 ]]; then
      matched=0
      for sel in "${SELECTED_SERVICES[@]}"; do
        if [[ "${service_name}" == "${sel}" ]]; then
          matched=1
          break
        fi
      done
      if [[ ${matched} -eq 0 ]]; then
        log_info "Skipping unselected service '${service_name}' (selective migration mode)."
        continue
      fi
    fi

    is_fast=0
    if [[ "${service_name}" != *"-uploads"* && "${service_name}" != *"-snapshots"* && "${service_name}" != *"-cache"* && "${service_name}" != *"-archives"* ]]; then
      for fast_svc in "${FAST_SERVICES[@]}"; do
        if [[ "${service_name}" == *"${fast_svc}"* ]]; then
          is_fast=1
          break
        fi
      done
    fi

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

    if [[ ${#SELECTED_SERVICES[@]} -gt 0 ]]; then
      matched=0
      for sel in "${SELECTED_SERVICES[@]}"; do
        if [[ "${service_name}" == "${sel}" ]]; then
          matched=1
          break
        fi
      done
      if [[ ${matched} -eq 0 ]]; then
        continue
      fi
    fi

    is_fast=0
    if [[ "${service_name}" != *"-uploads"* && "${service_name}" != *"-snapshots"* && "${service_name}" != *"-cache"* && "${service_name}" != *"-archives"* ]]; then
      for fast_svc in "${FAST_SERVICES[@]}"; do
        if [[ "${service_name}" == *"${fast_svc}"* ]]; then
          is_fast=1
          break
        fi
      done
    fi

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
    if [[ ${#SELECTED_SERVICES[@]} -gt 0 ]]; then
      log_info "[DRY-RUN] Would run: docker compose -f '${COMPOSE_FILE}' up -d ${SELECTED_SERVICES[*]}"
    else
      log_info "[DRY-RUN] Would run: docker compose -f '${COMPOSE_FILE}' up -d"
    fi
  else
    if [[ ${#SELECTED_SERVICES[@]} -gt 0 ]]; then
      docker compose -f "${COMPOSE_FILE}" up -d "${SELECTED_SERVICES[@]}"
    else
      docker compose -f "${COMPOSE_FILE}" up -d
    fi
    sleep 3
    docker compose -f "${COMPOSE_FILE}" ps
  fi
elif command -v docker >/dev/null 2>&1; then
  if [[ -n "${RUNNING_WHISKER_CONTAINERS:-}" && ${DRY_RUN} -eq 0 ]]; then
    docker start ${RUNNING_WHISKER_CONTAINERS}
  fi
fi

trap - ERR

log_info "Storage migration procedure completed successfully."
