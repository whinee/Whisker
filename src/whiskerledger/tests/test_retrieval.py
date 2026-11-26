from __future__ import annotations

from pathlib import Path

import pytest
from fakes import FakeEmbeddingProvider
from qdrant_client import QdrantClient

from whiskerledger.indexer import MarkdownIndexer
from whiskerledger.qdrant_store import VectorStore
from whiskerledger.retrieval import hybrid_search, reciprocal_rank_fusion
from whiskerledger.settings import Settings
from whiskerledger.storage import LexicalStore


def test_reciprocal_rank_fusion_k60_math() -> None:
    """Verify exact RRF score formula with k=60: 1 / (60 + rank)."""
    dense = [
        {"point_id": "doc-a", "title": "Doc A", "text": "Dense first"},
        {"point_id": "doc-b", "title": "Doc B", "text": "Dense second"},
    ]
    lexical = [
        {"point_id": "doc-b", "title": "Doc B", "text": "Lexical first"},
        {"point_id": "doc-c", "title": "Doc C", "text": "Lexical second"},
    ]

    results = reciprocal_rank_fusion(dense, lexical, limit=5, k=60)

    # doc-b is rank 2 in dense (1/62) and rank 1 in lexical (1/61): score = 1/62 + 1/61
    expected_b_score = (1.0 / 62.0) + (1.0 / 61.0)
    # doc-a is rank 1 in dense (1/61)
    expected_a_score = 1.0 / 61.0
    # doc-c is rank 2 in lexical (1/62)
    expected_c_score = 1.0 / 62.0

    assert len(results) == 3
    # Top result must be doc-b because it appears in both retrieval modalities
    assert results[0]["point_id"] == "doc-b"
    assert pytest.approx(results[0]["fusion_score"], rel=1e-6) == expected_b_score
    assert set(results[0]["retrieval_methods"]) == {"dense", "lexical"}

    # Second result is doc-a
    assert results[1]["point_id"] == "doc-a"
    assert pytest.approx(results[1]["fusion_score"], rel=1e-6) == expected_a_score
    assert results[1]["retrieval_methods"] == ["dense"]

    # Third result is doc-c
    assert results[2]["point_id"] == "doc-c"
    assert pytest.approx(results[2]["fusion_score"], rel=1e-6) == expected_c_score
    assert results[2]["retrieval_methods"] == ["lexical"]


def test_reciprocal_rank_fusion_respects_limit() -> None:
    dense = [{"point_id": f"doc-{i}", "title": f"Doc {i}"} for i in range(10)]
    lexical = [
        {"point_id": f"doc-{i + 10}", "title": f"Doc {i + 10}"} for i in range(10)
    ]

    results = reciprocal_rank_fusion(dense, lexical, limit=4, k=60)
    assert len(results) == 4


def test_reciprocal_rank_fusion_empty_inputs() -> None:
    assert reciprocal_rank_fusion([], [], limit=5, k=60) == []
    dense = [{"point_id": "doc-1", "title": "Only dense"}]
    results = reciprocal_rank_fusion(dense, [], limit=5, k=60)
    assert len(results) == 1
    assert results[0]["point_id"] == "doc-1"
    assert results[0]["retrieval_methods"] == ["dense"]


def test_hybrid_search_end_to_end_fake_qdrant(
    fake_settings: Settings,
    fake_embeddings: FakeEmbeddingProvider,
    tmp_path: Path,
) -> None:
    """Verify hybrid search fuses FTS5 BM25 lexical search with in-memory Qdrant vectors."""
    # Never use live Qdrant; use in-memory hermetic client
    vectors = VectorStore(fake_settings)
    vectors.client = QdrantClient(":memory:")
    lexical = LexicalStore(tmp_path / "hybrid_test.sqlite3")

    indexer = MarkdownIndexer(fake_settings, fake_embeddings, vectors, lexical)

    # Create test markdown notes in jdex root
    note1 = fake_settings.jdex_root / "20-29 Sysadmin" / "network.md"
    note1.parent.mkdir(parents=True, exist_ok=True)
    note1.write_text(
        "---\ntitle: WireGuard Mesh\ntags: [network, netbird]\n---\n\n"
        "# Network Architecture\n\nOverview of encrypted overlays.\n\n"
        "## NetBird Topology\n\nNetBird mesh VPN interconnects homelab hypervisors.\n\n"
        "### Firewall Rules\n\nStrict nftables allowlists protect endpoints.\n",
        encoding="utf-8",
    )

    note2 = fake_settings.jdex_root / "20-29 Sysadmin" / "storage.md"
    note2.write_text(
        "---\ntitle: ZFS Pools\ntags: [storage, proxmox]\n---\n\n"
        "# Storage Architecture\n\nOverview of disk layouts.\n\n"
        "## NVMe Mirrors\n\nHigh-speed NVMe mirror for virtual disks.\n",
        encoding="utf-8",
    )

    indexer.index_corpus("jdex")

    # Perform hybrid search for "NetBird"
    results = hybrid_search(
        "NetBird",
        corpora=["jdex"],
        vectors=vectors,
        lexical=lexical,
        embeddings=fake_embeddings,
        limit=5,
        k=60,
    )

    assert len(results) >= 1
    top = results[0]
    assert "NetBird" in top["text"] or "NetBird" in top["title"]
    assert "fusion_score" in top
    assert top["fusion_score"] > 0
    # Both dense and lexical should match
    assert "retrieval_methods" in top


def test_hybrid_search_empty_corpora(
    fake_settings: Settings,
    fake_embeddings: FakeEmbeddingProvider,
) -> None:
    vectors = VectorStore(fake_settings)
    vectors.client = QdrantClient(":memory:")
    lexical = LexicalStore(fake_settings.data_dir / "empty.sqlite3")

    results = hybrid_search(
        "test query",
        corpora=[],
        vectors=vectors,
        lexical=lexical,
        embeddings=fake_embeddings,
        limit=5,
        k=60,
    )
    assert results == []


def test_reciprocal_rank_fusion_min_score_cutoff() -> None:
    """Verify RRF min_score cutoff filter prunes low-confidence fused results (LEDGER-009)."""
    dense = [
        {"point_id": "doc-high", "title": "High"},
        {"point_id": "doc-low", "title": "Low"},
    ]
    # doc-high score = 1/61 (~0.01639), doc-low score = 1/62 (~0.01612)
    filtered = reciprocal_rank_fusion(dense, [], limit=10, k=60, min_score=0.0162)
    assert len(filtered) == 1
    assert filtered[0]["point_id"] == "doc-high"
