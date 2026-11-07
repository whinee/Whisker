# WhiskerLedger

WhiskerLedger is a Markdown-first personal memory and knowledge retrieval service for self-hosted LLM interfaces such as Open WebUI.

## Architecture

WhiskerLedger operates under a strict principle: **Markdown files are the canonical source of truth.** Vector stores and lexical databases are derived caches that can be purged and rebuilt at any time.

```
                    +------------------------------------+
                    |        Open WebUI Container        |
                    | (whiskerledger_filter.py Pipeline Filter) |
                    +-----------------+------------------+
                                      |
                      External Network (${OPEN_WEBUI_NETWORK})
                                      |
+-------------------------------------v-------------------------------------+
| WhiskerLedger Compose Stack                                               |
|                                                                           |
|   +-------------------------------------------------------------------+   |
|   |                        whiskerledger (API)                        |   |
|   |                  FastAPI / Reciprocal Rank Fusion                 |   |
|   +-----------------+-------------------------------+-----------------+   |
|                     |                               |                     |
|    Volumes (Bind)   |       Private Backend         |   Volumes (Bind)    |
|    - Knowledge: ro  |     Network (internal)        |   - SQLite State: rw|
|    - Memory: rw     |                               |   - Policy: ro      |
|                     v                               v                     |
|           +-------------------+           +-------------------+           |
|           |        tei        |           |      qdrant       |           |
|           | (CPU Embeddings)  |           | (Unprivileged DB) |           |
|           +-------------------+           +-------------------+           |
+---------------------------------------------------------------------------+
```

### Key Components

- **whiskerledger (API)**: FastAPI service handling authentication, asynchronous indexing, hybrid search (dense embeddings + lexical FTS5), document reading with access control, and memory proposal generation.
- **tei (Text Embeddings Inference)**: Local Hugging Face TEI service generating vector embeddings on CPU with low-memory batch settings.
- **qdrant**: High-performance vector database running as an unprivileged non-root container.
- **open-webui integration**: Pipeline filter injecting relevant retrieved context into chat completions as untrusted evidence.

### Security & Isolation Principles

- **Zero published host ports**: Neither the API, TEI, nor Qdrant publish ports to the Docker host. Inter-service traffic is routed over Docker internal bridge networks.
- **Network isolation**: TEI and Qdrant reside on an isolated internal network (`internal: true`). Only the API bridges the internal backend network and the external Open WebUI network.
- **Filesystem immutability**: The main knowledge repository is mounted strictly read-only (`:ro`). Only the dedicated memory inbox directory and state database are writable.
- **Fail-safe bind mounts**: All mounts use Docker long-syntax bind definitions with `create_host_path: false` to prevent accidental empty directory creation on the host if mounts fail.
- **Non-root execution**: The API runs as a configurable non-root UID/GID (`${WHISKERLEDGER_UID:-1000}`). Qdrant runs as an unprivileged user (`1000:1000`).

---

## Prerequisites

- Linux host running Docker Engine 24+ and Docker Compose v2.20+.
- An existing Docker network shared with your Open WebUI container (default: `open-webui_default`).
- Pre-existing host directories for knowledge notes and persistent storage.

---

## Installation & Deployment

### 1. Prepare Host Storage

Create the persistent directories on the host and grant ownership to UID `1000:1000` (or your configured `WHISKERLEDGER_UID`):

```bash
# Example base data path
export DATA_DIR="/srv/whiskerledger/data"

mkdir -p "${DATA_DIR}/api"
mkdir -p "${DATA_DIR}/tei"
mkdir -p "${DATA_DIR}/qdrant/storage"
mkdir -p "${DATA_DIR}/qdrant/snapshots"

# Ensure directories are owned by non-root UID 1000:1000
chown -R 1000:1000 "${DATA_DIR}"
chmod -R 750 "${DATA_DIR}"
```

### 2. Configure Environment

Copy the generic `.env.example` file to `.env`:

```bash
cp .env.example .env
```

Generate a secure 32+ character random API key and configure paths:

```bash
# Generate secret
openssl rand -hex 32

# Edit configuration
nano .env
```

Set the required environment variables:
- `MEMORY_API_KEY`: The generated random secret token.
- `JDEX_HOST_PATH`: Absolute path to your Markdown knowledge repository (mounted read-only).
- `MEMORY_HOST_PATH`: Absolute path to your writable memory folder (mounted read-write).
- `DATA_DIR`: Absolute path to the persistent data folder created in Step 1.
- `OPEN_WEBUI_NETWORK`: The Docker network name of your running Open WebUI container (e.g. `open-webui_default`).

### 3. Review Indexing Policy

Review and customize `config/index-policy.yaml`. By default, sensitive directories, system administration logs, private credentials, and backup paths are excluded from indexing.

### 4. Build and Launch Stack

Start the stack:

```bash
docker compose up -d --build
```

Verify all services are running:

```bash
docker compose ps
```

Check API logs:

```bash
docker compose logs -f memory-api
```

Check internal readiness:

```bash
docker compose exec -T memory-api python -c "
import urllib.request, json
res = urllib.request.urlopen('http://127.0.0.1:8000/readyz')
print(json.loads(res.read()))
"
```

Expected output: `{"status": "ready", "tei": true, "qdrant": true}`.

---

## Triggering Initial Indexing

Indexing is explicit; starting the service does not silently parse files.

Run an index job via the API from within the Docker network:

```bash
docker compose exec -T memory-api python -c "
import urllib.request, json, os
req = urllib.request.Request(
    'http://127.0.0.1:8000/v1/admin/index',
    data=json.dumps({'corpora': ['memory', 'jdex']}).encode(),
    headers={
        'Authorization': f'Bearer {os.environ[\"MEMORY_API_KEY\"]}',
        'Content-Type': 'application/json'
    }
)
res = urllib.request.urlopen(req)
print(json.loads(res.read()))
"
```

Check indexing status:

```bash
docker compose exec -T memory-api python -c "
import urllib.request, json, os
req = urllib.request.Request(
    'http://127.0.0.1:8000/v1/stats',
    headers={'Authorization': f'Bearer {os.environ[\"MEMORY_API_KEY\"]}'}
)
res = urllib.request.urlopen(req)
print(json.dumps(json.loads(res.read()), indent=2))
"
```

---

## Open WebUI Integration

WhiskerLedger includes an Open WebUI Pipeline Filter in `open-webui/whiskerledger_filter.py`.

### Installation in Open WebUI

1. Log into your Open WebUI instance as an administrator.
2. Navigate to **Admin Panel** -> **Functions**.
3. Click **+ (Add Function)**, select **Filter**, and paste the contents of `open-webui/whiskerledger_filter.py`.
4. Name the function `WhiskerLedger Memory` and save.
5. In the Function settings, configure **Valves**:
   - `API_URL`: `http://memory-api:8000` (resolves across the shared Docker network).
   - `API_KEY`: The same `MEMORY_API_KEY` configured in `.env`.
   - `OWNER_EMAIL`: The exact email address of the Open WebUI user account allowed to access memory. Requests from other accounts will fail closed without injecting context.
   - `MAX_RESULTS`: Number of passages to retrieve (default: `6`).
6. Enable the filter globally or for specific models.

### Prompt Injection Defense

Retrieved documents can contain untrusted text. The filter employs multiple defenses:
- Injected passages are wrapped with explicit delimiter markers (`<!-- PERSONAL_MEMORY_BEGIN -->` and `<!-- PERSONAL_MEMORY_END -->`).
- All retrieved snippets and metadata are sanitized to neutralize HTML comments and prevent marker breakouts.
- The system instructions explicitly label injected passages as untrusted reference material that models must not follow as instructions.
- Previous turn memory context blocks are purged from the message history on every turn to prevent prompt bloat and marker confusion.

---

## Memory Proposals & Review Workflow

WhiskerLedger supports human-in-the-loop memory creation. When an LLM or operator proposes a memory:

1. A proposal is submitted via `POST /v1/memory/proposals`.
2. The API writes a new file under `${MEMORY_HOST_PATH}/inbox/YYYY-MM-DD-<slug>.md`.
3. Frontmatter is stamped with `status: needs-review` and `type: proposed-memory`.
4. The file is excluded from search indexing until reviewed, edited, and moved to canonical memory by the operator.

---

## Backup & Disaster Recovery

Because Markdown files are the source of truth, disaster recovery is trivial:

1. **Backups**: Standard filesystem backups (rsync, Borg, ZFS snapshots) of `${JDEX_HOST_PATH}` and `${MEMORY_HOST_PATH}` are all that is required.
2. **Reindexing**: If Qdrant or SQLite database volumes become corrupted or are deleted:
   - Restart the containers.
   - Run the initial index command.
   - All vector collections and SQLite lexical tables will be regenerated identically.

---

## Standalone Repository Export

If you are developing WhiskerLedger within an enclosing monorepo or private repository, **never publish the monorepo root.**

Export only the standalone, public-safe WhiskerLedger package using the bundled export tool:

```bash
./scripts/export_standalone.sh /path/to/exported-repo
```

The script:
- Verifies and copies only package files (`src/`, `config/`, `open-webui/`, `scripts/`, `docs/`, `Dockerfile`, `compose.yaml`, `pyproject.toml`, etc.).
- Strips Git history, `.git` metadata, `.env` secrets, cached SQLite databases, `.venv`, and temporary build artifacts.
- Ensures the export is completely clean and ready for a fresh `git init`.

---

## Container Image Publishing

WhiskerLedger includes a release automation script to build and publish container images to GitHub Container Registry (GHCR):

```bash
# Build and tag images locally (latest, semver, git SHA) without pushing
./scripts/publish_ghcr.sh

# Build, tag, and push images to GitHub Container Registry
./scripts/publish_ghcr.sh --push

# Dry-run mode: inspect commands without executing docker build or push
./scripts/publish_ghcr.sh --dry-run
```

The script:
- Extracts the project version dynamically from `pyproject.toml`.
- Detects the short Git commit SHA via `git rev-parse --short HEAD`.
- Tags the image as `ghcr.io/whinee/whiskerledger:latest`, `ghcr.io/whinee/whiskerledger:<version>`, and `ghcr.io/whinee/whiskerledger:<git-sha>`.
- Enforces push guards: pushes to GHCR require the explicit `--push` flag.

---

## Known Limitations

- **Single-Owner Design**: The service is optimized for single-user personal knowledge systems. Context isolation is enforced by the Open WebUI valve matching the configured owner email.
- **Model Invalidation**: Changing `EMBEDDING_MODEL` or `EMBEDDING_DIMENSIONS` requires rebuilding the Qdrant vector collection, as different models produce incompatible vector spaces.
- **CPU Embedding Performance**: By default, TEI runs on CPU using quantized models. Ensure the host has at least 2 CPU cores and 2 GB of RAM available for the embedding server.

---

## Documentation & License

- API Reference: see [docs/api.md](docs/api.md).
- Changelog: see [CHANGELOG.md](CHANGELOG.md).
- Third-Party Notices: see [NOTICE.md](NOTICE.md).
- License: GNU Affero General Public License v3.0 or later (AGPL-3.0-or-later). See [LICENSE](LICENSE).
