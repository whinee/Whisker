# WhiskerLedger Memory & Knowledge Engine

WhiskerLedger is the autonomous knowledge indexing, semantic retrieval, and memory ingestion subsystem of Whisker. It provides unified vector search and structured recall across local notes, Johnny Decimal documentation repositories, and historical session logs.

---

## 1. Architectural Overview

WhiskerLedger operates as a decoupled microservice or embedded Python module running alongside the Whisker API:

```
┌────────────────────────────────────────────────────────┐
│ Johnny Decimal Knowledge Vault (/srv/whisker/knowledge)│
│ (Mounted strictly read-only: read_only: true)          │
└───────────────────────────┬────────────────────────────┘
                            │ Watcher / Poller
                            ▼
┌────────────────────────────────────────────────────────┐
│ WhiskerLedger Ingestion Pipeline                       │
│                                                        │
│  1. Invariant Filter (index-policy.yaml)               │
│  2. Deterministic Chunker (1100 chars, 160 overlap)    │
│  3. Text Embeddings Inference (TEI CPU Candle)         │
│     Model: Qwen/Qwen3-Embedding-0.6B (1024 dims)       │
└─────────────┬────────────────────────────┬─────────────┘
              │ Embeddings                 │ Metadata
              ▼                            ▼
┌───────────────────────────┐┌───────────────────────────┐
│ Qdrant Vector Database    ││ SQLite Storage            │
│ Port 6333 (whisker-int)   ││ memory.db (WAL enabled)   │
└───────────────────────────┘└───────────────────────────┘
```

---

## 2. Text Embeddings Inference (TEI) & Vector Storage

WhiskerLedger uses Hugging Face Text Embeddings Inference (TEI) compiled with the Candle CPU backend for fast, deterministic local vector generation without requiring GPU acceleration:

- **Model:** `Qwen/Qwen3-Embedding-0.6B`
- **Embedding Dimensions:** 1024 float32 dimensions
- **Batch Token Capacity:** 16,384 tokens
- **Max Client Batch Size:** 64 chunks per batch
- **Network Isolation:** Runs on the internal container network (`whisker-internal`) with no external port exposure.

### Qdrant Vector Collection Configuration
Vector points are stored in a dedicated Qdrant collection named `whisker_memory`:
- **Distance Metric:** Cosine similarity
- **HNSW M:** 16
- **ef_construct:** 100
- **Payload Schema:** `file_path`, `chunk_index`, `system_id`, `jdex_category`, `last_modified`, `content_hash`.

---

## 3. Chunking Strategy & Ingestion Invariants

To preserve semantic boundaries across markdown documents and technical specifications:
- **Max Chunk Size:** 1,100 characters.
- **Chunk Overlap:** 160 characters.
- **Boundary Splitting:** Splits prioritize markdown headers (`#`, `##`, `###`), horizontal rules, code block fences, and paragraph breaks before splitting on sentence boundaries.
- **Chunk ID Generation:** Deterministic SHA-256 hash of `system_id + file_path + chunk_index + content`. Re-indexing unmodified files results in zero vector churn.

---

## 4. Read-Only Johnny Decimal (JDex) Vault Protection

The Johnny Decimal knowledge vault contains canonical human documentation, personal reference files, and historical archives. To eliminate the risk of automated agents modifying or deleting personal notes:
1. Docker Compose and Komodo stack definitions mount `JDEX_PATH` with `read_only: true`.
2. WhiskerLedger opens files using read-only filesystem flags (`O_RDONLY`).
3. Memory write operations target the decoupled `memory.db` and Qdrant storage directories exclusively.

---

## 5. API Endpoints Reference

WhiskerLedger exposes REST endpoints authenticated via `Bearer <MEMORY_API_KEY>`:

### 5.1 Semantic Search
- **Endpoint:** `POST /v1/search`
- **Request Body:**
  ```json
  {
    "query": "How are PipeWire virtual null sinks initialized?",
    "limit": 6,
    "system_id": "SYS01",
    "min_score": 0.72
  }
  ```
- **Response:**
  ```json
  {
    "results": [
      {
        "file_path": "deploy/infra/phone-mic-setup.sh",
        "score": 0.892,
        "content": "# Create null sink if not present\nif ! pactl list short sinks...",
        "metadata": {"system_id": "SYS01", "chunk_index": 0}
      }
    ]
  }
  ```

### 5.2 Propose Memory Fact
- **Endpoint:** `POST /v1/propose`
- **Description:** Staged memory fact proposals submitted by autonomous agents. Requires human verification before indexing into persistent memory.

### 5.3 Trigger Manual Indexing Run
- **Endpoint:** `POST /v1/index`
- **Request Body:**
  ```json
  {
    "paths": ["docs/"],
    "force_reindex": false
  }
  ```

---

## 6. Index Policy & Redaction Filtering (`config/index-policy.yaml`)

Ingestion is filtered by declarative rules in `config/index-policy.yaml`:
- **Ignored Patterns:** `.git/`, `node_modules/`, `__pycache__/`, `.venv/`, `site/`, `tmp/`.
- **Max File Size:** 2,097,152 bytes (2 MB). Files exceeding this limit are skipped.
- **Sensitive Token Stripping:** High-entropy strings matching regex patterns for API keys, private certificates, and passwords are automatically redacted before embedding.
