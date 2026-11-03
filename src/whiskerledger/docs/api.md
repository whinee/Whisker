# WhiskerLedger API Reference

WhiskerLedger exposes a REST API for indexing, hybrid retrieval, safe document retrieval, and memory proposals.

## Authentication

All `/v1/*` endpoints require HTTP Bearer authentication:

```http
Authorization: Bearer <MEMORY_API_KEY>
```

Requests with missing or invalid keys return `401 Unauthorized`.
Health check endpoints (`/healthz` and `/readyz`) do not require authentication.

---

## Health & Readiness

### `GET /healthz`
Liveness check. Always returns `200 OK` if the Python service is running.

**Response:**
```json
{
  "status": "ok"
}
```

### `GET /readyz`
Readiness check. Probes TEI embeddings and Qdrant vector database connectivity.

**Response (200 OK):**
```json
{
  "status": "ready",
  "tei": true,
  "qdrant": true
}
```

If a backend dependency is unreachable, returns `503 Service Unavailable`.

---

## Retrieval & Search

### `POST /v1/search`
Performs hybrid search combining dense vector search (Qdrant) and full-text lexical search (SQLite FTS5) using Reciprocal Rank Fusion (RRF, k=60).

**Request Body:**
```json
{
  "query": "string (2-4000 chars)",
  "corpora": ["memory", "jdex"],
  "limit": 6
}
```

- `corpora`: list of collections to search (valid values: `"memory"`, `"jdex"`). Default: `["memory", "jdex"]`.
- `limit`: maximum number of fused results to return (1-20, default 6).

**Response (200 OK):**
```json
{
  "query": "search query",
  "items": [
    {
      "point_id": "b3e0c0c...",
      "corpus": "jdex",
      "source_path": "topics/networking.md",
      "heading": "DNS Configuration",
      "title": "Local DNS Setup",
      "text": "Snippet of chunk content...",
      "tags": ["dns", "networking"],
      "fusion_score": 0.032,
      "retrieval_methods": ["dense", "lexical"]
    }
  ]
}
```

---

## Document Access

### `GET /v1/document`
Safely reads an entire Markdown document from a corpus. Enforces path traversal checks and privacy policy exclusions.

**Query Parameters:**
- `corpus`: `"memory"` or `"jdex"` (required)
- `path`: relative path within the corpus root (required)

**Response (200 OK):**
```json
{
  "corpus": "jdex",
  "path": "topics/networking.md",
  "metadata": {
    "title": "Local DNS Setup",
    "tags": ["dns", "networking"]
  },
  "content": "# Local DNS Setup\n\nFull Markdown body..."
}
```

**Errors:**
- `400 Bad Request`: path traversal escape attempted or invalid path.
- `403 Forbidden`: document matches policy exclusion rules.
- `404 Not Found`: file does not exist.

---

## Indexing Administration

### `POST /v1/admin/index`
Triggers an incremental or full reindexing job in the background. Markdown is read-only; derived Qdrant and SQLite indexes are updated idempotently.

**Request Body:**
```json
{
  "corpora": ["memory", "jdex"]
}
```

**Response (200 OK):**
```json
{
  "job_id": "a1b2c3d4e5f6...",
  "status": "queued",
  "corpora": ["memory", "jdex"]
}
```

### `GET /v1/admin/index/{job_id}`
Checks the execution status and progress of a background indexing job.

**Response (200 OK):**
```json
{
  "id": "a1b2c3d4e5f6...",
  "status": "completed",
  "corpora": ["memory", "jdex"],
  "started_at": "2026-11-03T12:00:00Z",
  "finished_at": "2026-11-03T12:00:05Z",
  "results": {
    "memory": {
      "scanned_files": 12,
      "indexed_files": 2,
      "unmodified_files": 10,
      "deleted_files": 0,
      "total_chunks": 45
    },
    "jdex": {
      "scanned_files": 150,
      "indexed_files": 5,
      "unmodified_files": 145,
      "deleted_files": 0,
      "total_chunks": 620
    }
  }
}
```

---

## Memory Proposals

### `POST /v1/memory/proposals`
Creates a new Markdown memory proposal file under `/memory/inbox/`. Files are written with frontmatter marked `status: needs-review` and `type: proposed-memory`. Proposals are not indexed until reviewed and moved by an operator.

**Request Body:**
```json
{
  "title": "User preferred shell is fish",
  "content": "Operator prefers fish shell with starship prompt for local sessions.",
  "tags": ["preferences", "shell"],
  "source": "Open WebUI chat conversation"
}
```

**Response (200 OK):**
```json
{
  "status": "created",
  "filename": "2026-11-03-user-preferred-shell-is-fish.md",
  "path": "inbox/2026-11-03-user-preferred-shell-is-fish.md"
}
```

---

## System Statistics

### `GET /v1/stats`
Returns index statistics across all corpora.

**Response (200 OK):**
```json
{
  "lexical": {
    "files": { "memory": 12, "jdex": 150 },
    "chunks": { "memory": 45, "jdex": 620 }
  },
  "vector": {
    "collections": {
      "whiskerledger_memory": 45,
      "whiskerledger_jdex": 620
    }
  }
}
```
