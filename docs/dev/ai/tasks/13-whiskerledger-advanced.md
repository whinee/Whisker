# Workstream: WhiskerLedger Advanced Vector & Hybrid Retrieval

Target Domain File: `docs/dev/ai/tasks/13-whiskerledger-advanced.md`
Total Tasks: 15

---

- [x] **LEDGER-001** (`src/whiskerledger/src/whiskerledger/qdrant_store.py`): Tune Qdrant collection HNSW index parameters (m=16, ef_construct=100) for fast cosine retrieval
  - *Verification:* `uv run pytest src/whiskerledger/tests/`
- [x] **LEDGER-002** (`src/whiskerledger/src/whiskerledger/retrieval.py`): Optimize Reciprocal Rank Fusion parameter k=60 balancing dense and lexical search weights
  - *Verification:* `uv run pytest src/whiskerledger/tests/`
- [x] **LEDGER-003** (`src/whiskerledger/src/whiskerledger/storage.py`): Implement SQLite FTS5 BM25 ranking function weights (title=5.0, headings=2.5, body=1.0)
  - *Verification:* `uv run pytest src/whiskerledger/tests/`
- [x] **LEDGER-004** (`src/whiskerledger/src/whiskerledger/chunking.py`): Implement AST markdown heading chunker preserving hierarchical heading breadcrumbs
  - *Verification:* `uv run pytest src/whiskerledger/tests/`
- [x] **LEDGER-005** (`src/whiskerledger/src/whiskerledger/nightly_embed.py`): Implement nightly embedding daemon with incremental document change detection
  - *Verification:* `uv run pytest src/whiskerledger/tests/`
- [x] **LEDGER-006** (`src/whiskerledger/src/whiskerledger/qdrant_store.py`): Implement collection snapshot creation endpoint generating automated point-in-time backups
  - *Verification:* `uv run pytest src/whiskerledger/tests/`
- [x] **LEDGER-007** (`src/whiskerledger/src/whiskerledger/chunking.py`): Add chunk token length boundary enforcement (target 512 tokens with 64 token overlap)
  - *Verification:* `uv run pytest src/whiskerledger/tests/`
- [x] **LEDGER-008** (`src/whiskerledger/src/whiskerledger/storage.py`): Implement FTS5 porter stemmer and unicode61 tokenizer for robust query matching
  - *Verification:* `uv run pytest src/whiskerledger/tests/`
- [x] **LEDGER-009** (`src/whiskerledger/src/whiskerledger/retrieval.py`): Add reciprocal rank fusion score cutoff filter pruning low-confidence fused results
  - *Verification:* `uv run pytest src/whiskerledger/tests/`
- [x] **LEDGER-010** (`src/whiskerledger/src/whiskerledger/nightly_embed.py`): Implement batch embedding queue processor respecting rate limits and TEI throughput
  - *Verification:* `uv run pytest src/whiskerledger/tests/`
- [x] **LEDGER-011** (`src/whiskerledger/src/whiskerledger/policy.py`): Enforce strict index exclusions rejecting .env, private keys, and excluded JDex paths
  - *Verification:* `uv run pytest src/whiskerledger/tests/`
- [x] **LEDGER-012** (`src/whiskerledger/src/whiskerledger/chunking.py`): Add markdown code block and table atomic preservation preventing split table rows
  - *Verification:* `uv run pytest src/whiskerledger/tests/`
- [x] **LEDGER-013** (`src/whiskerledger/src/whiskerledger/storage.py`): Add SQLite WAL mode pragma and synchronous=NORMAL tuning for high concurrency read throughput
  - *Verification:* `uv run pytest src/whiskerledger/tests/`
- [x] **LEDGER-014** (`src/whiskerledger/src/whiskerledger/nightly_embed.py`): Add telemetry logger recording indexed chunk counts, duration, and embedding model version
  - *Verification:* `uv run pytest src/whiskerledger/tests/`
- [x] **LEDGER-015** (`src/whiskerledger/src/whiskerledger/indexer.py`): Implement idempotent re-indexing verifying zero duplicate points created in Qdrant and SQLite
  - *Verification:* `uv run pytest src/whiskerledger/tests/`
