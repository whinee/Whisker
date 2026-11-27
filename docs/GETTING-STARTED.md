# Whisker Setup and Deployment Guide

Whisker is a modular personal cyberdeck and life automation management system designed to reduce cognitive overhead, coordinate self-hosted computing infrastructure across homelab and workstation nodes, and supervise autonomous agent workflows with structural safety guarantees.

This guide details host prerequisites, three quickstart deployment methods (Docker Compose, 1-click Komodo, and desktop standalone), and an architectural overview of all Whisker subsystems.

---

## 1. Prerequisites & Host Requirements

Before deploying Whisker, verify that your host environment meets the following specifications:

- **Operating System:** Linux x86_64 or aarch64 (Fedora 39+, Ubuntu 22.04 LTS+, Debian 12+, or Arch Linux).
- **Container Runtime:** Docker Engine 24.0+ with Docker Compose v2.20+ (Compose file format v2 with long-syntax bind mounts and `create_host_path: false`).
- **Python Environment:** Python 3.12 or 3.13 with Astral `uv` (`curl -LsSf https://astral.sh/uv/install.sh | sh`) and Casey Rodarmor's `just` command runner.
- **Desktop Runtime (for WhiskerDesktop):** Node.js 20+ LTS, npm, and Castlabs Electron (with Widevine CDM support for DRM media streams).
- **Audio & Peripheral Utilities (Optional):** PipeWire audio daemon, `pipewire-pulseaudio` or `pulseaudio-utils` (`pactl`), `scrcpy`, and `android-tools` (`adb`) for mobile phone audio loopback.

---

## 2. Quickstart: Docker Compose Server-Backed Deployment

The Docker Compose constellation deploys the full server stack including the FastAPI core backend, WhiskerWork supervisor daemon, OpenWebUI chat interface, WhiskerLedger memory indexer, Qdrant vector database, Text Embeddings Inference (TEI), SearXNG search, and Apache Tika document extraction.

### Step 1: Clone Repository and Enter Directory

```bash
git clone https://github.com/whinyaan/whisker.git
cd whisker
```

### Step 2: Provision Host Storage Directories

Under strict bind mounting (`create_host_path: false`), the Docker daemon will refuse to create directories automatically. Create the storage tree on your host and set permissions for unprivileged UID/GID 1000:1000:

```bash
DATA_DIR="/srv/whisker/data"
JDEX_PATH="/srv/whisker/knowledge/jdex"
WHISKER_UID=1000
WHISKER_GID=1000

sudo mkdir -p "${DATA_DIR}/core" \
              "${DATA_DIR}/open-webui" \
              "${DATA_DIR}/searxng" \
              "${DATA_DIR}/tei" \
              "${DATA_DIR}/qdrant/storage" \
              "${DATA_DIR}/qdrant/snapshots" \
              "${DATA_DIR}/whiskerledger" \
              "${DATA_DIR}/postgres" \
              "${DATA_DIR}/ai" \
              "${JDEX_PATH}"

sudo chown -R "${WHISKER_UID}:${WHISKER_GID}" "${DATA_DIR}" "${JDEX_PATH}"
sudo chmod -R 750 "${DATA_DIR}"
```

### Step 3: Configure Environment Variables

Copy the master environment configuration template:

```bash
cp .env.example .env
```

Open `.env` and set the mandatory variables:
- `WHISKER_API_KEY`: Generate a 32+ character hex key with `openssl rand -hex 32`.
- `WEBUI_SECRET_KEY`: Generate a base64 key with `openssl rand -base64 32`.
- `MEMORY_API_KEY`: Generate another hex key for WhiskerLedger.
- Review `DATA_DIR` and `JDEX_PATH` to ensure they match your host paths.

### Step 4: Launch the Constellation

Start the services in detached mode:

```bash
docker compose -f deploy/compose.yaml up -d
```

### Step 5: Verify Deployment Health

Check the status of all running containers:

```bash
docker compose -f deploy/compose.yaml ps
```

Verify backend healthcheck:

```bash
curl -i http://127.0.0.1:8000/healthz
```

Expected HTTP response:
```http
HTTP/1.1 200 OK
content-type: application/json

{"status":"ok"}
```

Access the interfaces:
- **Whisker Core API:** `http://127.0.0.1:8000/docs` (Swagger UI)
- **OpenWebUI Gateway:** `http://127.0.0.1:8019`
- **SearXNG Search:** `http://127.0.0.1:8020`

---

## 3. Quickstart: 1-Click Komodo Stack Deployment

For homelab environments managed by the Komodo container platform, deployment is managed declaratively via Git sync and webhooks.

### Step 1: Create a Stack in Komodo

1. Log into your Komodo Web UI (e.g. `https://komodo.example.top`).
2. Navigate to **Stacks** in the left sidebar and click **Add Stack**.
3. Name the stack `whisker-constellation` and assign it to your target homelab server node.

### Step 2: Configure Git Source

1. Under the Stack configuration, set **Deployment Type** to **Git**.
2. Set the repository URL to `https://github.com/whinyaan/whisker.git` on branch `main`.
3. Set the Compose file path to `deploy/komodo/compose.yaml`.

### Step 3: Populate Environment Variables

In the Komodo Stack **Environment** editor, paste your customized configuration based on `.env.example`:
- Ensure `WHISKER_API_KEY`, `DATA_DIR`, `JDEX_PATH`, and `WHISKER_PORT` are configured.
- Select your database mode:
  - **SQLite WAL Mode (Default):** Leave `COMPOSE_PROFILES=` empty and set `DATABASE_URL=sqlite:////data/whisker.db`.
  - **PostgreSQL Mode:** Set `COMPOSE_PROFILES=postgres` and configure `DATABASE_URL=postgresql+asyncpg://whisker:<POSTGRES_PASSWORD>@whisker-postgres:5432/whisker`.

### Step 4: Configure Automatic Redeployment Webhook

1. Copy the **Deploy Webhook URL** provided in the Komodo Stack Webhooks section.
2. In your Git server (GitHub or Gitea), navigate to **Settings** > **Webhooks** > **Add Webhook**.
3. Set the Payload URL to the Komodo webhook, content type to `application/json`, and trigger on push events. Every push to `main` will trigger a rolling redeployment.

### Step 5: Deploy and Verify

Click **Deploy** in the Komodo interface. Komodo orchestrates network creation, image retrieval, and dependency-ordered container startups. Once deployed, verify:

```bash
curl -i http://<KOMODO_SERVER_IP>:3000/healthz
```

---

## 4. Quickstart: Desktop Standalone Single-Host Setup

You can run Whisker entirely on a single Linux workstation without Docker containers.

### Step 1: Install Dependencies with uv

Initialize the virtual environment and install all Python dependencies:

```bash
uv venv
source .venv/bin/activate
uv sync
```

### Step 2: Initialize Database and Schema Migrations

Run database migrations to initialize tables in `whisker.db` and enable SQLite Write-Ahead Logging (WAL) mode:

```bash
uv run alembic upgrade head
```

### Step 3: Configure Local API Key

Whisker requires a high-entropy API key stored in a local configuration file with strict permissions (chmod 600):

```bash
mkdir -p ~/.config/whisker
openssl rand -hex 32 > ~/.config/whisker/api-key
chmod 600 ~/.config/whisker/api-key
```

### Step 4: Start the Whisker Backend Server

Run the backend via the `just` task runner or the CLI:

```bash
just dev
# Or directly via the CLI runner:
uv run whisker serve
```

The API server will listen on `127.0.0.1:8000`.

### Step 5: Launch WhiskerDesktop Shell

In a separate terminal, install desktop dependencies and launch the Castlabs Electron shell:

```bash
cd desktop
npm install
npm start
```

Alternatively, use the system CLI wrapper to specify your pane layout mode:

```bash
whisker desktop --mode split-horizontal
```

Available layout modes: `split-horizontal`, `split-vertical`, `single-work`, `single-code`, `single-chat`.

---

## 5. Subsystem Architecture Overview

Whisker is divided into bounded, cohesive subsystems:

```
┌────────────────────────────────────────────────────────────────────────┐
│ Whisker Architecture Subsystems                                        │
│                                                                        │
│   ┌────────────────────┐    ┌────────────────────┐    ┌────────────┐   │
│   │ WhiskerTalk        │    │ WhiskerWork        │    │ WhiskerCode│   │
│   │ Chat & Streaming   │    │ Kanban & Supervisor│    │ VSCode IDE │   │
│   └─────────┬──────────┘    └─────────┬──────────┘    └─────┬──────┘   │
│             │                         │                     │          │
│   ┌─────────▼─────────────────────────▼─────────────────────▼──────┐   │
│   │ Whisker Core Backend (FastAPI, SQLite WAL / PostgreSQL)        │   │
│   └─────────┬─────────────────────────┬─────────────────────┬──────┘   │
│             │                         │                     │          │
│   ┌─────────▼──────────┐    ┌─────────▼──────────┐    ┌─────▼──────┐   │
│   │ WhiskerLedger      │    │ FoldHer Engine     │    │ Clinical   │   │
│   │ Memory & Vector DB │    │ Project Scaffolding│    │ Anti-Guilt │   │
│   └────────────────────┘    └────────────────────┘    └────────────┘   │
│             │                         │                     │          │
│   ┌─────────▼──────────┐    ┌─────────▼──────────┐    ┌─────▼──────┐   │
│   │ WhiskerMusic       │    │ Finance Vault      │    │ Fleet & Sec│   │
│   │ FLAC Auto-Download │    │ Impulse Cooling    │    │ PenTester  │   │
│   └────────────────────┘    └────────────────────┘    └────────────┘   │
└────────────────────────────────────────────────────────────────────────┘
```

### 5.1 WhiskerTalk
- **Purpose:** Conversational reasoning and human-agent interaction surface.
- **Protocol:** Real-time token delta streaming via Server-Sent Events (SSE) over `POST /api/v1/chat/stream`.
- **Model Routing & Transparent Failover:** Primary reasoning routed through frontier Claude models (`lyra-claude-premium`), automatically failing over to Google Gemini models (`lyra-gemini-premium`) on HTTP 429 rate-limiting, 5xx server errors, or token quota exhaustion.
- **Persistence:** Full conversation history indexed in SQLite virtual table with FTS5 full-text search and non-destructive historical branching.

### 5.2 WhiskerWork Supervisor & Dashboard
- **Purpose:** Asynchronous fleet supervision, agent task tracking, and human-in-the-loop triage.
- **Kanban Columns:** 5-stage pipeline: Backlog, Blocked / Triage, Staged Proposals, In Execution, and Verified Done.
- **Question Bubbling Tray:** When agent decision ambiguity exceeds 25%, execution halts on that branch and bubbles a structured card with context, options, and a 120-second quick-action decision timer.
- **Cognitive Energy Modes:** Toggle between `steady` (default pace), `high-dopamine` (rapid small wins and quick feedback), and `low-energy` (deferred complex tasks and minimal friction).
- **Zero Self-Certification:** Tasks transition to Verified Done only upon automated test suites passing with exit code 0.

### 5.3 WhiskerLedger
- **Purpose:** Autonomous memory indexing, semantic retrieval, and knowledge ingestion.
- **Vector Pipeline:** CPU Candle Text Embeddings Inference (`Qwen/Qwen3-Embedding-0.6B`, 1024 dimensions) indexing markdown files into the Qdrant vector database.
- **Knowledge Vault:** Mounts the Johnny Decimal knowledge repository strictly read-only (`read_only: true`), maintaining knowledge immutability.
- **Chunking & Storage:** Deterministic chunking (1100 characters max, 160 character overlap) paired with an SQLite metadata storage layer.

### 5.4 FoldHer Template Engine
- **Purpose:** Declarative project scaffolding, directory tree generation, and filesystem linting.
- **Schema & Contracts:** Generates compliant Johnny Decimal folder hierarchies from YAML definitions, enforcing strict file naming conventions and frontmatter validation.
- **Privacy Overlays:** Strips sensitive entity tags and internal network paths during template export.

### 5.5 Pebble Clinical Suite
- **Purpose:** Psychological wellbeing, mood tracking, and psychiatrist visit preparation with 100% anti-guilt UX.
- **Anti-Guilt UX:** Zero streak pressure, zero absence shaming, and zero guilt-inducing notifications.
- **Pre-Visit Editable Packet:** Compiles mood patterns, sleep metrics, and medication adherence records 3 to 5 days before scheduled psychiatrist consultations. Lyra edits the summary before compiling to a printable PDF via `latexmk -xelatex`.
- **Multi-Tenant Scoping:** Routes enforce tenant isolation via `X-Authentik-Sub` header binding.

### 5.6 WhiskerMusic
- **Purpose:** Intelligent music listening telemetry, offline acquisition, and audio profile switching.
- **Playback Tracking:** MPRIS2 / `playerctl` D-Bus listener tracks playback progress. A listen counts toward history only when at least 50% of the track plays without skipping.
- **Smart Acquisition:** Whenever a track reaches 3 plays or is liked, a background worker uses `yt-dlp` with SponsorBlock to download the audio in lossless FLAC format with embedded Vorbis metadata, automatically syncing to mobile devices for offline commute playback.
- **Dislike Purge:** Liking a track preserves it; disliking a previously downloaded track purges the FLAC file immediately and adds the track ID to a permanent blacklist.
- **Audio Output Switching:** Detects PipeWire sink changes and automatically swaps EasyEffects calibration curves between headphones/IEMs and external speakers.

### 5.7 Finance & Impulse Cooling Vault
- **Purpose:** Financial guardrails, automatic expense ingestion, and impulse purchase protection.
- **Receipt Parsing:** Scrapes and parses incoming MariBank transaction emails and receipts, categorizing expenses without manual data entry.
- **P0 Proportional Cooling Vault:** Binds discretionary spending to a mandatory cooling-off period (5 days for researched items, 9 days for impulse items), locking purchase funds until the cooldown timer expires.
- **Subscription Alarms:** Detects recurring charges and trial periods, firing high-priority WhiskerWork notification cards at T-72h, T-24h, and T-2h before renewal.
- **Data Minimization:** Masks sensitive financial details (all but last 4 card digits) in compliance with RA 10173.

---

## 6. Subsystem Guides and Technical References

- **[Desktop App Guide](guides/desktop-app.md):** Configure Castlabs Electron, Widevine CDM, and embedded openvscode-server.
- **[Audio Intake Guide](guides/audio-intake.md):** Set up the phone microphone PipeWire loopback bridge and systemd service.
- **[Komodo Deployment Guide](guides/komodo-deploy.md):** Detailed step-by-step instructions for production homelab clusters.
- **[Master Specification](version/unreleased/dev/specifications/MASTER-SPEC.md):** Canonical architectural contracts and routing tables across all domains.
- **Environment Variables Template:** Review the repository root `.env.example` for the exhaustive reference of all configurable parameters.
