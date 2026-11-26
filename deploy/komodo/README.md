# Turnkey Komodo Deployment Architecture & Onboarding Guide

This guide details the procedure for deploying the Whisker constellation on homelab infrastructure via Komodo, the container management and orchestration platform.

## Architecture Overview

The Whisker constellation architecture separates public ingress, application logic, and data tier services across isolated bridge networks:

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

### Security Invariants

1. **Air-Gapped Data Tier (`internal: true`)**: The `whisker-internal` bridge network has external WAN routing disabled. Qdrant, TEI, and PostgreSQL cannot communicate directly with the public internet or external networks.
2. **Zero Leaked Host Ports**: Only `whisker-ui` exposes a host port (`${WHISKER_PORT:-3000}`). `whisker-api`, `whiskerledger`, `qdrant`, `tei`, and `postgres` expose zero ports to the host network.
3. **Unprivileged Execution**: All application containers execute under non-root UID/GID (`${WHISKER_UID:-1000}:${WHISKER_GID:-1000}`) with `no-new-privileges:true`.
4. **Strict Bind Mounts (`create_host_path: false`)**: Docker daemon is forbidden from creating root-owned host directories on missed mounts. All host directories must be explicitly provisioned by the operator prior to launch.
5. **Read-Only Knowledge Vault**: The Johnny Decimal knowledge directory (`JDEX_PATH`) is mounted strictly read-only (`read_only: true`).

---

## Host Preparation & Directory Provisioning

On your target Docker host (e.g., your homelab server), create the host storage layout and assign ownership to the unprivileged UID:

```bash
# Set base data directory and JDex knowledge path
DATA_DIR="/srv/whisker/data"
JDEX_PATH="/srv/whisker/knowledge/jdex"
WHISKER_UID=1000
WHISKER_GID=1000

# Create required persistent storage paths
sudo mkdir -p "${DATA_DIR}/api" \
              "${DATA_DIR}/memory" \
              "${DATA_DIR}/whiskerledger" \
              "${DATA_DIR}/qdrant/storage" \
              "${DATA_DIR}/qdrant/snapshots" \
              "${DATA_DIR}/tei" \
              "${DATA_DIR}/postgres" \
              "${JDEX_PATH}"

# Ensure correct permissions for unprivileged execution
sudo chown -R "${WHISKER_UID}:${WHISKER_GID}" "${DATA_DIR}"
sudo chmod -R 750 "${DATA_DIR}"
```

---

## Step-by-Step Komodo Onboarding

### Step 1: Create a Stack in Komodo

1. Log into your Komodo Web UI (e.g., `https://komodo.example.top`).
2. Navigate to **Stacks** in the left sidebar and click **Add Stack**.
3. Fill in the Stack metadata:
   - **Name**: `whisker-constellation`
   - **Server**: Select your homelab target server (e.g., `ckn-omv-main` or designated node).

### Step 2: Link the Git Repository

1. In the Stack configuration, set the deployment source to **Git**:
   - **Repository URL**: `https://github.com/whinyaan/whisker.git`
   - **Branch**: `main`
   - **Compose File Path**: `deploy/komodo/compose.yaml`
2. If using a private repository, select your configured Git credential in Komodo.

### Step 3: Configure Environment Variables

1. Open the **Environment** tab inside your Komodo Stack editor.
2. Copy the contents of `deploy/komodo/.env.example`.
3. Customize the mandatory variables:
   - `WHISKER_API_KEY`: Generate a 32+ character hex key with `openssl rand -hex 32`.
   - `WHISKER_PORT`: The host port for the frontend gateway (default: `3000`).
   - `DATA_DIR`: Base storage path on the host (e.g., `/srv/whisker/data`).
   - `JDEX_PATH`: Path to your notes vault (e.g., `/srv/whisker/knowledge/jdex`).
4. Select your Database Mode:
   - **Mode A (SQLite WAL, Default)**: Keep `COMPOSE_PROFILES=` empty and `DATABASE_URL=sqlite:////data/whisker.db`.
   - **Mode B (PostgreSQL)**: Set `COMPOSE_PROFILES=postgres` and `DATABASE_URL=postgresql+asyncpg://whisker:<POSTGRES_PASSWORD>@whisker-postgres:5432/whisker`.
5. Save the configuration.

### Step 4: Configure Automatic Redeployment on Git Push

1. In Komodo, navigate to the **Webhooks** section of your new `whisker-constellation` Stack.
2. Copy the **Deploy Webhook URL**.
3. Open your Git repository settings (GitHub or Gitea):
   - Navigate to **Settings** > **Webhooks** > **Add Webhook**.
   - **Payload URL**: Paste the Komodo Webhook URL.
   - **Content type**: `application/json`.
   - **Trigger Events**: `Just the push event`.
4. Test the webhook to confirm that Komodo receives the payload.

### Step 5: Deploy the Stack

1. Click **Deploy** in the Komodo Stack action bar.
2. Komodo pulls required container images (or builds them from source using the provided Dockerfiles), constructs networks, and starts all containers in order according to their health dependencies.

---

## Healthcheck Verification & Validation

Once deployment finishes, verify that each service reaches a healthy status:

```bash
# Inspect container status and health states on the host
docker compose -f deploy/komodo/compose.yaml ps

# Verify unauthenticated healthcheck of whisker-ui reverse proxy
curl -i http://127.0.0.1:3000/healthz

# Verify API backend health through the reverse proxy
curl -i http://127.0.0.1:3000/api/v1/work/supervisor/status \
  -H "Authorization: Bearer <YOUR_WHISKER_API_KEY>"
```

Expected output for `/healthz`:
```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 3

OK
```

### Accessing the Dashboard

Open your web browser and navigate to:
`http://<SERVER_IP>:3000`

The Oficina Supervisor dashboard will load with live KPI telemetry, task cards, and ambiguity decision evaluation.
