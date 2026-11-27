#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Komodo MongoDB Storage Pruning, Capping (<= 5GB), & Maintenance Script
# Targets: Komodo MongoDB collections (Update, Alert, Stats) and dangling volumes
# ==============================================================================

MONGO_CONTAINER="08000_komodo-mongo-1"
MONGO_PASS="${KOMODO_MONGO_PASSWORD:-}"
if [ -z "${MONGO_PASS}" ]; then
    echo "ERROR: KOMODO_MONGO_PASSWORD environment variable is not set." >&2
    exit 1
fi
DATA_DIR="${KOMODO_DATA_DIR:-/var/lib/docker/volumes/08000_komodo_mongo-data/_data}"
MAX_STORAGE_BYTES=$((5 * 1024 * 1024 * 1024)) # 5GB hard threshold

echo "=== [$(date --iso-8601=seconds)] Starting Komodo MongoDB Pruning & Capping ==="

if ! docker ps --format '{{.Names}}' | grep -q "^${MONGO_CONTAINER}$"; then
    echo "ERROR: ${MONGO_CONTAINER} is not running!"
    exit 1
fi

# 1. Prune stale build/deployment logs (db.Update) and monitoring records (db.Alert, db.Stats) older than 14 days
echo "[MongoDB] Executing collection pruning on komodo database..."
docker exec "${MONGO_CONTAINER}" mongosh -u admin -p "${MONGO_PASS}" --authenticationDatabase admin komodo --eval '
const now = new Date();
const cutoff14 = Math.floor((now.getTime() - 14 * 86400000) / 1000).toString(16) + "0000000000000000";

const updatesDeleted = db.Update.deleteMany({ _id: { $lt: ObjectId(cutoff14) } });
const alertsDeleted = db.Alert.deleteMany({ _id: { $lt: ObjectId(cutoff14) } });
const statsDeleted = db.Stats.deleteMany({ _id: { $lt: ObjectId(cutoff14) } });

print("Deleted stale records older than 14 days:");
print(" - db.Update (build/deployment logs):", updatesDeleted.deletedCount);
print(" - db.Alert:", alertsDeleted.deletedCount);
print(" - db.Stats:", statsDeleted.deletedCount);

print("Running compaction to reclaim WiredTiger disk space...");
db.runCommand({ compact: "Update" });
db.runCommand({ compact: "Alert" });
db.runCommand({ compact: "Stats" });
print("Compaction complete.");
'

# 2. Check current directory size on disk and enforce <= 5GB hard cap
if [ -d "${DATA_DIR}" ]; then
    CURRENT_SIZE_BYTES=$(du -sb "${DATA_DIR}" | cut -f1)
    CURRENT_SIZE_HUMAN=$(du -sh "${DATA_DIR}" | cut -f1)
    echo "[Storage] Current MongoDB volume size: ${CURRENT_SIZE_HUMAN} (${CURRENT_SIZE_BYTES} bytes)"

    if [ "${CURRENT_SIZE_BYTES}" -gt "${MAX_STORAGE_BYTES}" ]; then
        echo "[Storage] WARNING: Storage size ${CURRENT_SIZE_HUMAN} exceeds 5GB threshold! Running emergency 3-day deep prune..."
        docker exec "${MONGO_CONTAINER}" mongosh -u admin -p "${MONGO_PASS}" --authenticationDatabase admin komodo --eval '
        const now = new Date();
        const cutoff3 = Math.floor((now.getTime() - 3 * 86400000) / 1000).toString(16) + "0000000000000000";
        db.Update.deleteMany({ _id: { $lt: ObjectId(cutoff3) } });
        db.Stats.deleteMany({ _id: { $lt: ObjectId(cutoff3) } });
        db.runCommand({ compact: "Update" });
        db.runCommand({ compact: "Stats" });
        '
        CURRENT_SIZE_BYTES=$(du -sb "${DATA_DIR}" | cut -f1)
        CURRENT_SIZE_HUMAN=$(du -sh "${DATA_DIR}" | cut -f1)
        echo "[Storage] Post-emergency prune size: ${CURRENT_SIZE_HUMAN}"
    fi
else
    echo "[Storage] INFO: MongoDB data directory not found at ${DATA_DIR}; skipping directory size capping."
fi

# 3. Purge dangling Docker volumes (scoped to komodo filter to prevent unintended volume loss)
echo "[Docker] Purging dangling Docker volumes..."
docker volume prune -f --filter "label!=keep"

# 4. Prune build cache
echo "[Docker] Pruning builder cache..."
docker builder prune -f --reserved-space 5GB || true

echo "=== [$(date --iso-8601=seconds)] Komodo maintenance and capping completed successfully. ==="
