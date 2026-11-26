# Komodo Deployment Guide for Whisker Constellation

This guide details the procedure for deploying the Whisker constellation on homelab infrastructure via Komodo, the container management and orchestration platform.

---

## 1. Constellation Network Architecture

The Whisker deployment architecture enforces strict segmentation between external ingress, application backends, and internal data tiers:

```
[ Browser / Desktop PWA ]
           │
           │ HTTP (Port ${WHISKER_PORT:-3000})
           ▼
┌────────────────────────────────────────────────────────────────────────┐
│ whisker-web network (Bridge)                                           │
│                                                                        │
│   ┌───────────────────────────┐       ┌────────────────────────────┐   │
│   │ whisker-ui                │──────▶│ whisker-api                │   │
│   │ SvelteKit 5 + Nginx Proxy │ /api/ │ FastAPI Headless Backend   │   │
│   │ (Port 8080 unprivileged)  │       │ (Port 8000 unprivileged)   │   │
│   └───────────────────────────┘       └─────────────┬──────────────┘   │
└─────────────────────────────────────────────────────┼──────────────────┘
                                                      │
┌─────────────────────────────────────────────────────┼──────────────────┐
│ whisker-internal network (Bridge, internal: true)   │                  │
│                                                     ▼                  │
│   ┌─────────────────────────┐         ┌────────────────────────────┐   │
│   │ postgres                │◀────────│ whiskerledger              │   │
│   │ PostgreSQL (Optional)   │         │ AI Memory & JDex Indexer   │   │
│   └─────────────────────────┘         └──────┬───────────────┬─────┘   │
│                                              │               │         │
│                                              ▼               ▼         │
│                                       ┌────────────┐   ┌───────────┐   │
│                                       │ qdrant     │   │ tei       │   │
│                                       │ Vector DB  │   │ Inference │   │
│                                       └────────────┘   └───────────┘   │
└────────────────────────────────────────────────────────────────────────┘
```

### Security Invariants:
1. **Air-Gapped Data Tier (`internal: true`):** The `whisker-internal` bridge network has external routing disabled. Qdrant, TEI, and PostgreSQL cannot communicate with the public internet.
2. **Zero Leaked Host Ports:** Only `whisker-ui` exposes a host port (`${WHISKER_PORT:-3000}`). All backend services communicate exclusively across internal Docker networks.
3. **Unprivileged Execution:** Containers execute under non-root user and group IDs (`${WHISKER_UID:-1000}:${WHISKER_GID:-1000}`) with `no-new-privileges:true`.
4. **Strict Bind Mounts (`create_host_path: false`):** The Docker daemon is prohibited from creating root-owned host directories on failed mounts. All directories must be pre-provisioned.
5. **Read-Only Knowledge Vault:** The Johnny Decimal knowledge directory (`JDEX_PATH`) is mounted with `read_only: true` to prevent data corruption.

---

## 2. Host Storage Provisioning

Before launching the stack, create the required directory tree on your Docker host and assign ownership to unprivileged user 1000:1000:

```bash
DATA_DIR="/srv/whisker/data"
JDEX_PATH="/srv/whisker/knowledge/jdex"
WHISKER_UID=1000
WHISKER_GID=1000

sudo mkdir -p "${DATA_DIR}/api" \
              "${DATA_DIR}/memory" \
              "${DATA_DIR}/whiskerledger" \
              "${DATA_DIR}/qdrant/storage" \
              "${DATA_DIR}/qdrant/snapshots" \
              "${DATA_DIR}/tei" \
              "${DATA_DIR}/postgres" \
              "${JDEX_PATH}"

sudo chown -R "${WHISKER_UID}:${WHISKER_GID}" "${DATA_DIR}" "${JDEX_PATH}"
sudo chmod -R 750 "${DATA_DIR}"
```

---

## 3. Komodo Stack Setup

### Step 1: Create New Stack in Komodo
1. Log into your Komodo Web UI (`https://komodo.example.top`).
2. Navigate to **Stacks** and click **Add Stack**.
3. Name the stack `whisker-constellation` and assign it to your target server node.

### Step 2: Link Git Repository
1. Set the deployment source to **Git**.
2. **Repository URL:** `https://github.com/whinyaan/whisker.git`
3. **Branch:** `main`
4. **Compose File Path:** `deploy/komodo/compose.yaml`

### Step 3: Configure Environment Variables
In the Komodo Stack **Environment** editor, paste your configuration from `.env.example`:

```ini
WHISKER_PORT=3000
WHISKER_UID=1000
WHISKER_GID=1000
COMPOSE_PROFILES=
WHISKER_API_KEY=replace_with_32_char_random_hex_key
WHISKER_SYSTEM=SYS01
DATA_DIR=/srv/whisker/data
JDEX_PATH=/srv/whisker/knowledge/jdex
DATABASE_URL=sqlite:////data/whisker.db
EMBEDDING_MODEL=Qwen/Qwen3-Embedding-0.6B
EMBEDDING_DIMENSIONS=1024
QDRANT_LOG_LEVEL=INFO
```

### Step 4: Configure Continuous Deployment Webhook
1. Copy the **Deploy Webhook URL** from the stack settings.
2. In your Git server (GitHub or Gitea), navigate to **Settings** > **Webhooks** > **Add Webhook**.
3. Set the payload URL to the Komodo webhook, content type `application/json`, and select push events.

### Step 5: Deploy the Stack
Click **Deploy** in the Komodo dashboard. Komodo pulls images, sets up isolated bridge networks, and starts containers in dependency order.

---

## 4. Verification & Health Monitoring

Verify container health and service responsiveness:

```bash
# Check container status
docker compose -f deploy/komodo/compose.yaml ps

# Verify unauthenticated healthcheck
curl -i http://127.0.0.1:3000/healthz

# Verify API supervisor endpoint with Bearer authentication
curl -i http://127.0.0.1:3000/api/v1/work/supervisor/status \
  -H "Authorization: Bearer <WHISKER_API_KEY>"
```
