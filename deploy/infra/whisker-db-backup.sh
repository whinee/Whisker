#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Whisker Unified Database Hot Backup Script
# Targets: SQLite (whisker, vaultwarden, openwebui), PostgreSQL (authentik, gitea),
#          MariaDB (if active), and MongoDB (komodo via mongodump --archive --gzip).
# Storage: 1TB HDD 1 (/export/1tb-hdd-1/backups/whisker-db-backup)
# Retention: 3 rolling daily dump sets
# ==============================================================================

BACKUP_ROOT="${BACKUP_ROOT:-/export/1tb-hdd-1/backups/whisker-db-backup}"
RETENTION_SETS="${RETENTION_SETS:-3}"
TIMESTAMP="$(date +%Y-%m-%d_%H-%M-%S)"
BACKUP_DIR="${BACKUP_ROOT}/${TIMESTAMP}"
LATEST_LINK="${BACKUP_ROOT}/latest"

# Verify backup target mountpoint or create path safely
if command -v findmnt >/dev/null 2>&1; then
    if ! findmnt -T "${BACKUP_ROOT}" >/dev/null 2>&1 && [ ! -d "${BACKUP_ROOT}" ]; then
        echo "ERROR: Backup root target ${BACKUP_ROOT} is neither mounted nor an accessible directory!" >&2
        exit 1
    fi
fi

echo "=== [$(date --iso-8601=seconds)] Starting Whisker Unified Database Backup ==="
echo "Target directory: ${BACKUP_DIR}"

mkdir -p "${BACKUP_DIR}/sqlite" "${BACKUP_DIR}/postgres" "${BACKUP_DIR}/mariadb" "${BACKUP_DIR}/mongodb"

# ------------------------------------------------------------------------------
# 1. SQLite Hot Dumps (Atomic online backup via Python sqlite3 backup API)
# ------------------------------------------------------------------------------
hot_backup_sqlite() {
    local src="$1"
    local dest="$2"
    local label="$3"

    if [ ! -f "${src}" ]; then
        echo "[SQLite] SKIP: ${label} source file not found at ${src}"
        return 0
    fi

    echo "[SQLite] Backing up ${label} from ${src} to ${dest}.bak.gz..."
    python3 - "${src}" "${dest}.bak" << 'EOF'
import sys
import sqlite3

src_path = sys.argv[1]
dst_path = sys.argv[2]

try:
    src_conn = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True)
    dst_conn = sqlite3.connect(dst_path)
    with dst_conn:
        src_conn.backup(dst_conn, pages=250)
    dst_conn.close()
    src_conn.close()
    print(f"SUCCESS: {src_path} -> {dst_path}")
except Exception as e:
    print(f"ERROR: Failed backing up {src_path}: {e}", file=sys.stderr)
    sys.exit(1)
EOF

    gzip -9 -f "${dest}.bak"
    echo "[SQLite] Completed ${label}: ${dest}.bak.gz ($(du -h "${dest}.bak.gz" | cut -f1))"
}

# 1.1 Vaultwarden SQLite
VW_SRC="${VW_SRC:-/srv/vaultwarden/data/db.sqlite3}"
hot_backup_sqlite "${VW_SRC}" "${BACKUP_DIR}/sqlite/vaultwarden.db" "Vaultwarden"

# 1.2 OpenWebUI SQLite
OW_SRC="${OW_SRC:-/srv/open-webui/data/webui.db}"
hot_backup_sqlite "${OW_SRC}" "${BACKUP_DIR}/sqlite/openwebui.db" "OpenWebUI"

# 1.3 Whisker SQLite (Search standard paths or create registry)
WHISKER_SRC=""
for cand in \
    "/var/lib/whisker/whisker.db" \
    "/export/1tb-hdd-1/P01 Lyra Personal/90-99 Portfolio of Outputs/9008 Cyberdeck/whisker.db" \
    "/root/whisker/whisker.db" \
    "/export/1tb-hdd-1/P01 Lyra Personal/90-99 Portfolio of Outputs/9008 Cyberdeck/whiskerframe/whisker.db"; do
    if [ -f "${cand}" ]; then
        WHISKER_SRC="${cand}"
        break
    fi
done

if [ -n "${WHISKER_SRC}" ]; then
    hot_backup_sqlite "${WHISKER_SRC}" "${BACKUP_DIR}/sqlite/whisker.db" "Whisker"
else
    echo "[SQLite] INFO: Whisker SQLite database not yet instantiated on 030; recording manifest note."
    echo "Whisker DB not present on 030 at backup time" > "${BACKUP_DIR}/sqlite/whisker.status.txt"
fi

# ------------------------------------------------------------------------------
# 2. PostgreSQL Hot Dumps
# ------------------------------------------------------------------------------
# 2.1 Authentik PostgreSQL
AUTH_CONTAINER="ckn-omv-main_08012_authentik-postgresql-1"
if docker ps --format '{{.Names}}' | grep -q "^${AUTH_CONTAINER}$"; then
    echo "[PostgreSQL] Backing up Authentik from container ${AUTH_CONTAINER}..."
    docker exec "${AUTH_CONTAINER}" pg_dump -U authentik authentik | gzip -9 > "${BACKUP_DIR}/postgres/authentik.sql.gz"
    echo "[PostgreSQL] Completed Authentik: ${BACKUP_DIR}/postgres/authentik.sql.gz ($(du -h "${BACKUP_DIR}/postgres/authentik.sql.gz" | cut -f1))"
else
    echo "[PostgreSQL] WARNING: Container ${AUTH_CONTAINER} not running; skipping."
fi

# 2.2 Gitea PostgreSQL (if running)
GITEA_DB_CONTAINER="ckn-omv-main_08004_gitea-db-1"
if docker ps --format '{{.Names}}' | grep -q "^${GITEA_DB_CONTAINER}$"; then
    echo "[PostgreSQL] Backing up Gitea from container ${GITEA_DB_CONTAINER}..."
    docker exec "${GITEA_DB_CONTAINER}" pg_dump -U gitea gitea | gzip -9 > "${BACKUP_DIR}/postgres/gitea.sql.gz"
    echo "[PostgreSQL] Completed Gitea: ${BACKUP_DIR}/postgres/gitea.sql.gz ($(du -h "${BACKUP_DIR}/postgres/gitea.sql.gz" | cut -f1))"
fi

# ------------------------------------------------------------------------------
# 3. MariaDB Hot Dumps (Automatic detection of active MariaDB/MySQL containers)
# ------------------------------------------------------------------------------
MARIA_CONTAINERS="$(docker ps --format '{{.Names}}' | grep -iE 'maria|mysql' || true)"
if [ -n "${MARIA_CONTAINERS}" ]; then
    for mc in ${MARIA_CONTAINERS}; do
        echo "[MariaDB] Backing up container ${mc}..."
        docker exec "${mc}" mariadb-dump --all-databases | gzip -9 > "${BACKUP_DIR}/mariadb/${mc}.sql.gz" || \
        docker exec "${mc}" mysqldump --all-databases | gzip -9 > "${BACKUP_DIR}/mariadb/${mc}.sql.gz"
        echo "[MariaDB] Completed ${mc}."
    done
else
    echo "[MariaDB] INFO: No active MariaDB/MySQL containers running on 030; writing status note."
    echo "No active MariaDB container running on 030 at backup time" > "${BACKUP_DIR}/mariadb/mariadb.status.txt"
fi

# ------------------------------------------------------------------------------
# 4. MongoDB Hot Dump (Komodo via mongodump --archive --gzip)
# ------------------------------------------------------------------------------
KOMODO_MONGO_CONTAINER="08000_komodo-mongo-1"
if docker ps --format '{{.Names}}' | grep -q "^${KOMODO_MONGO_CONTAINER}$"; then
    echo "[MongoDB] Backing up Komodo MongoDB from container ${KOMODO_MONGO_CONTAINER}..."
    KOMODO_PASS="${KOMODO_MONGO_PASSWORD:-}"
    if [ -z "${KOMODO_PASS}" ]; then
        echo "ERROR: KOMODO_MONGO_PASSWORD environment variable is not set." >&2
        exit 1
    fi
    docker exec "${KOMODO_MONGO_CONTAINER}" mongodump \
        -u admin -p "${KOMODO_PASS}" \
        --authenticationDatabase admin \
        --db komodo \
        --archive --gzip > "${BACKUP_DIR}/mongodb/komodo-mongo.archive.gz"
    echo "[MongoDB] Completed Komodo: ${BACKUP_DIR}/mongodb/komodo-mongo.archive.gz ($(du -h "${BACKUP_DIR}/mongodb/komodo-mongo.archive.gz" | cut -f1))"
else
    echo "[MongoDB] ERROR: Container ${KOMODO_MONGO_CONTAINER} not running!"
    exit 1
fi

# ------------------------------------------------------------------------------
# 5. Manifest & Checksums
# ------------------------------------------------------------------------------
echo "[Manifest] Calculating SHA-256 checksums..."
(
    cd "${BACKUP_DIR}"
    find . -type f ! -name "SHA256SUMS" -exec sha256sum {} + > SHA256SUMS
)

ln -sfn "${BACKUP_DIR}" "${LATEST_LINK}"

# ------------------------------------------------------------------------------
# 6. Retention Pruning: Retain the last 3 rolling daily dump sets locally
# ------------------------------------------------------------------------------
echo "[Retention] Enforcing rolling retention of ${RETENTION_SETS} sets in ${BACKUP_ROOT}..."
readarray -d '' CURRENT_SETS < <(find "${BACKUP_ROOT}" -mindepth 1 -maxdepth 1 -type d ! -name "latest" -print0 | sort -z)
TOTAL_SETS="${#CURRENT_SETS[@]}"

if [ "${TOTAL_SETS}" -gt "${RETENTION_SETS}" ]; then
    EXCESS=$((TOTAL_SETS - RETENTION_SETS))
    echo "[Retention] Total sets: ${TOTAL_SETS}, pruning ${EXCESS} older set(s)..."
    for ((i=0; i<EXCESS; i++)); do
        OLD_SET="${CURRENT_SETS[$i]}"
        if [[ -n "${OLD_SET}" && "${OLD_SET}" == "${BACKUP_ROOT}"/* ]]; then
            echo "[Retention] Pruning old dump set: ${OLD_SET}"
            rm -rf "${OLD_SET}"
        fi
    done
else
    echo "[Retention] Currently ${TOTAL_SETS} sets exist (<= limit ${RETENTION_SETS}); no pruning required."
fi

echo "=== [$(date --iso-8601=seconds)] Backup run completed successfully. ==="
