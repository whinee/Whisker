"""Adversarial test suite for WhiskerLedger Advanced Vector & Hybrid Retrieval (Tasks LEDGER-001 to LEDGER-015)."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
WHISKERLEDGER_SRC = REPO_ROOT / "src" / "whiskerledger" / "src"
if str(WHISKERLEDGER_SRC) not in sys.path:
    sys.path.insert(0, str(WHISKERLEDGER_SRC))

from whiskerledger.chunking import (
    _split_atomic_blocks,
    chunk_markdown,
)
from whiskerledger.nightly_embed import evaluate_governor_action
from whiskerledger.policy import IndexPolicy
from whiskerledger.qdrant_store import VectorStore
from whiskerledger.retrieval import reciprocal_rank_fusion
from whiskerledger.settings import Settings
from whiskerledger.storage import LexicalStore


# --- LEDGER-001: Tune Qdrant collection HNSW index parameters (m=16, ef_construct=100) ---
def test_adv_ledger_001_hnsw_index_parameters_contract() -> None:
    """Adversarial check: VectorStore.ensure_collection must configure m=16 and ef_construct=100."""
    store_file = WHISKERLEDGER_SRC / "whiskerledger" / "qdrant_store.py"
    assert store_file.is_file(), "qdrant_store.py missing"
    content = store_file.read_text(encoding="utf-8")

    assert "m=16" in content
    assert "ef_construct=100" in content
    assert "Distance.COSINE" in content


# --- LEDGER-002: Optimize Reciprocal Rank Fusion parameter k=60 balancing dense and lexical weights ---
def test_adv_ledger_002_rrf_zero_division_on_negative_k_break() -> None:
    """Adversarial RRF testing: negative k value causing ZeroDivisionError.

    Red Team Break Finding: In reciprocal_rank_fusion(), score is calculated as `1.0 / (k + rank)`.
    If an adversary or misconfigured caller passes `k = -1`, at rank 1: `k + rank = 0`, crashing
    with an unhandled `ZeroDivisionError: float division by zero` instead of raising a clean ValueError!
    """
    dense_items = [{"point_id": "doc_dense_1", "text": "Dense result"}]
    lexical_items = [{"point_id": "doc_lex_1", "text": "Lexical result"}]

    # Normal RRF at default k=60 works cleanly
    normal_fused = reciprocal_rank_fusion(dense_items, lexical_items, k=60)
    assert len(normal_fused) == 2
    assert normal_fused[0]["fusion_score"] > 0

    # Red Team Break Assertion: Calling with k=-1 must safely raise ValueError, NOT crash with ZeroDivisionError
    with pytest.raises(ValueError, match="k must be greater than 0"):
        reciprocal_rank_fusion(dense_items, lexical_items, k=-1)


# --- LEDGER-003: Implement SQLite FTS5 BM25 ranking function weights (title=5.0, headings=2.5, body=1.0) ---
def test_adv_ledger_003_fts5_bm25_weights_contract() -> None:
    """Adversarial check: LexicalStore must configure title=5.0, heading=2.5, body=1.0 in BM25 ranking."""
    storage_file = WHISKERLEDGER_SRC / "whiskerledger" / "storage.py"
    assert storage_file.is_file(), "storage.py missing"
    content = storage_file.read_text(encoding="utf-8")

    # bm25(chunks_fts, 0.0, 0.0, 0.0, 5.0, 2.5, 1.0)
    assert "bm25(chunks_fts, 0.0, 0.0, 0.0, 5.0, 2.5, 1.0)" in content


# --- LEDGER-004: Implement AST markdown heading chunker preserving hierarchical heading breadcrumbs ---
def test_adv_ledger_004_heading_breadcrumbs_deep_hierarchy() -> None:
    """Adversarial hierarchical heading chunking: deeply nested headings and breadcrumb preservation."""
    doc = """---
title: System Architecture
tags: [systems, core]
---

# Section 1
Introductory overview.

## Subsection 1.1
Detailed analysis of subsection.

### Deep Topic 1.1.1
Exhaustive leaf discussion.
"""
    chunks = chunk_markdown(doc, relative_path="docs/arch.md")
    assert len(chunks) >= 1

    # Deep chunk must retain hierarchical breadcrumb
    deep_chunk = [c for c in chunks if "Deep Topic 1.1.1" in c.heading]
    assert len(deep_chunk) == 1
    assert "Section 1 > Subsection 1.1 > Deep Topic 1.1.1" in deep_chunk[0].heading


# --- LEDGER-005: Implement nightly embedding daemon with incremental document change detection ---
def test_adv_ledger_005_governor_action_evaluation_states() -> None:
    """Adversarial test of governor mode evaluation: 'pause', 'off', 'on' with various idle times."""
    # Pause mode must immediately return 'pause' regardless of idle time or load
    assert (
        evaluate_governor_action("pause", idle_ms=9999999, load_ratio=0.01) == "pause"
    )

    # Off mode must return full
    assert evaluate_governor_action("off", idle_ms=0, load_ratio=1.0) == "full"

    # On mode with high idle and low load runs full
    assert evaluate_governor_action("on", idle_ms=300000, load_ratio=0.1) == "full"

    # On mode with low idle (< 120s) must throttle
    assert evaluate_governor_action("on", idle_ms=5000, load_ratio=0.1) == "throttle"


# --- LEDGER-006: Implement collection snapshot creation endpoint generating automated backups ---
def test_adv_ledger_006_snapshot_creation_nonexistent_collection() -> None:
    """Adversarial snapshot request for nonexistent collection raises ValueError."""
    mock_settings = MagicMock(spec=Settings)
    mock_settings.qdrant_url = "http://localhost:6333"
    mock_settings.embedding_dimensions = 384

    store = VectorStore(mock_settings)
    store.client = MagicMock()
    store.client.collection_exists.return_value = False

    with pytest.raises(ValueError, match="does not exist"):
        store.create_snapshot("nonexistent_collection")


# --- LEDGER-007: Add chunk token length boundary enforcement (512 tokens with overlap) ---
def test_adv_ledger_007_chunk_boundary_extreme_paragraph() -> None:
    """Adversarial chunking on giant monolithic text (10,000 characters without whitespace)."""
    giant_text = "A" * 10000
    doc = f"# Monolith\n\n{giant_text}\n"

    chunks = chunk_markdown(doc, relative_path="docs/giant.md", max_tokens=100)
    assert len(chunks) > 1
    for chunk in chunks:
        # Each chunk text should be bounded
        assert len(chunk.text) <= 500  # 100 tokens * 4 + overhead


# --- LEDGER-008: Implement FTS5 porter stemmer and unicode61 tokenizer for robust query matching ---
def test_adv_ledger_008_fts5_porter_stemmer_tokenizer_contract() -> None:
    """Adversarial check: FTS5 virtual table must declare porter unicode61 tokenizer."""
    storage_file = WHISKERLEDGER_SRC / "whiskerledger" / "storage.py"
    content = storage_file.read_text(encoding="utf-8")

    assert "tokenize='porter unicode61'" in content


# --- LEDGER-009: Add reciprocal rank fusion score cutoff filter pruning low-confidence results ---
def test_adv_ledger_009_rrf_min_score_cutoff_pruning() -> None:
    """Adversarial check: min_score filter must discard results below threshold."""
    dense_items = [
        {"point_id": "high_1", "text": "Top result"},
        {"point_id": "low_2", "text": "Low result"},
    ]
    # At rank 2 with k=60, score = 1/62 ~= 0.0161
    # If min_score = 0.0162, rank 2 item must be pruned
    cutoff_results = reciprocal_rank_fusion(dense_items, [], k=60, min_score=0.0162)
    assert len(cutoff_results) == 1
    assert cutoff_results[0]["point_id"] == "high_1"


# --- LEDGER-010: Implement batch embedding queue processor respecting rate limits ---
def test_adv_ledger_010_batch_embedding_settings_and_limits() -> None:
    """Adversarial inspection of batch queue processing constants."""
    nightly_file = WHISKERLEDGER_SRC / "whiskerledger" / "nightly_embed.py"
    assert nightly_file.is_file(), "nightly_embed.py missing"
    content = nightly_file.read_text(encoding="utf-8")

    # Verify governor integration and batch processing presence
    assert "whisker-backup" in content or "governor" in content
    assert "evaluate_governor_action" in content


# --- LEDGER-011: Enforce strict index exclusions rejecting .env, private keys, and excluded JDex paths ---
def test_adv_ledger_011_strict_index_exclusions_adversarial_paths(
    tmp_path: Path,
) -> None:
    """Adversarial file paths: .env variants, SSH keys, SSL certificates, dotfiles."""
    policy_file = tmp_path / "index-policy.yaml"
    policy_file.write_text(
        "jdex:\n  exclude_prefixes: ['90-99 Private/']\n", encoding="utf-8"
    )

    policy = IndexPolicy(policy_file)

    forbidden_files = [
        ".env",
        ".env.local",
        "sub/.env.production",
        "id_rsa",
        "keys/id_ed25519",
        "certs/server.key",
        "certs/private.pem",
        ".git/config",
        "90-99 Private/secret.md",
    ]
    for path in forbidden_files:
        assert (
            policy.excluded_path("jdex", path) is True
        ), f"Failed to exclude sensitive path: {path}"


# --- LEDGER-012: Add markdown code block and table atomic preservation preventing split table rows ---
def test_adv_ledger_012_markdown_code_and_table_atomic_preservation() -> None:
    """Adversarial check: code blocks and markdown tables must not be broken across atomic blocks."""
    code_block = "```python\ndef exploit():\n    pass\n```"
    table_block = (
        "| Col 1 | Col 2 |\n| --- | --- |\n| Data 1 | Data 2 |\n| Data 3 | Data 4 |"
    )
    full_markdown = f"{code_block}\n\nSome text.\n\n{table_block}"

    blocks = _split_atomic_blocks(full_markdown)
    assert len(blocks) == 3
    # Code block must be preserved intact in a single block
    assert blocks[0] == code_block
    # Table must be preserved intact in a single block
    assert blocks[2] == table_block


# --- LEDGER-013: Add SQLite WAL mode pragma and synchronous=NORMAL tuning ---
def test_adv_ledger_013_sqlite_wal_and_synchronous_pragmas(tmp_path: Path) -> None:
    """Adversarial check: LexicalStore initializes with WAL mode and synchronous=NORMAL."""
    db_path = tmp_path / "pragmas_test.db"
    store = LexicalStore(db_path)

    storage_file = WHISKERLEDGER_SRC / "whiskerledger" / "storage.py"
    content = storage_file.read_text(encoding="utf-8")
    assert "PRAGMA journal_mode=WAL" in content
    assert "PRAGMA synchronous=NORMAL" in content


# --- LEDGER-014: Add telemetry logger recording indexed chunk counts, duration, and embedding model version ---
def test_adv_ledger_014_telemetry_logger_contract() -> None:
    """Adversarial inspection of telemetry logging in nightly embedder."""
    nightly_file = WHISKERLEDGER_SRC / "whiskerledger" / "nightly_embed.py"
    content = nightly_file.read_text(encoding="utf-8")

    assert "logger" in content
    assert "whiskerledger.nightly_embed" in content


# --- LEDGER-015: Implement idempotent re-indexing verifying zero duplicate points created ---
def test_adv_ledger_015_idempotent_reindexing_duplicate_prevention(
    tmp_path: Path,
) -> None:
    """Adversarial check: re-indexing the same file multiple times never creates duplicate rows in lexical store."""
    db_path = tmp_path / "idempotent_test.db"
    store = LexicalStore(db_path)

    chunk_payload = [
        {
            "point_id": "pt_001",
            "title": "Idempotent Test",
            "heading": "Section 1",
            "text": "Unique text content for idempotent verification.",
            "tags": ["idempotent"],
        }
    ]

    # First indexing
    store.replace_source(
        corpus="memory",
        source_path="notes/idempotent.md",
        sha256="hash_v1",
        indexed_at="2026-11-26T00:00:00Z",
        chunks=chunk_payload,
    )

    stats1 = store.stats()
    assert stats1["files"]["memory"] == 1
    assert stats1["chunks"]["memory"] == 1

    # Second indexing with same source_path replaces existing rows cleanly
    store.replace_source(
        corpus="memory",
        source_path="notes/idempotent.md",
        sha256="hash_v2",
        indexed_at="2026-11-26T00:05:00Z",
        chunks=chunk_payload,
    )

    stats2 = store.stats()
    # Must remain 1 file and 1 chunk, ZERO duplicate rows!
    assert stats2["files"]["memory"] == 1
    assert stats2["chunks"]["memory"] == 1
