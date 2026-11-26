"""Hybrid retrieval engine: reciprocal rank fusion (RRF) at k=60 combining dense and lexical search."""

from __future__ import annotations

import logging
import math
from typing import Any

from .providers import EmbeddingProvider
from .qdrant_store import COLLECTIONS, VectorStore
from .storage import LexicalStore

logger = logging.getLogger(__name__)


def reciprocal_rank_fusion(
    dense: list[Any],
    lexical: list[Any],
    limit: int = 10,
    k: int = 60,
    min_score: float = 0.0,
) -> list[dict[str, Any]]:
    """Fuse dense vector results and lexical search results via Reciprocal Rank Fusion at k.

    RRF score = sum(1.0 / (k + rank)) across retrieval methods.
    Returns results sorted by fusion_score descending, capped at limit.
    """
    if not isinstance(k, (int, float)) or math.isnan(k) or k <= 0:
        raise ValueError("k must be greater than 0")

    fused: dict[str, dict[str, Any]] = {}

    for rank, item in enumerate(dense, start=1):
        if isinstance(item, dict):
            point_id = str(item.get("point_id", item.get("id", rank)))
            item_data = dict(item)
        else:
            point_id = str(item)
            item_data = {"point_id": point_id, "id": point_id}
        score = 1.0 / (k + rank)
        if point_id not in fused:
            fused[point_id] = {
                **item_data,
                "fusion_score": score,
                "retrieval_methods": ["dense"],
            }
        else:
            fused[point_id]["fusion_score"] += score
            if "dense" not in fused[point_id]["retrieval_methods"]:
                fused[point_id]["retrieval_methods"].append("dense")

    for rank, item in enumerate(lexical, start=1):
        if isinstance(item, dict):
            point_id = str(item.get("point_id", item.get("id", rank)))
            item_data = dict(item)
        else:
            point_id = str(item)
            item_data = {"point_id": point_id, "id": point_id}
        score = 1.0 / (k + rank)
        if point_id not in fused:
            fused[point_id] = {
                **item_data,
                "fusion_score": score,
                "retrieval_methods": ["lexical"],
            }
        else:
            fused[point_id]["fusion_score"] += score
            if "lexical" not in fused[point_id]["retrieval_methods"]:
                fused[point_id]["retrieval_methods"].append("lexical")

    output = sorted(fused.values(), key=lambda item: item["fusion_score"], reverse=True)
    if min_score > 0.0:
        output = [item for item in output if item["fusion_score"] >= min_score]
    return output[:limit]


def hybrid_search(
    query: str,
    *,
    corpora: list[str],
    vectors: VectorStore,
    lexical: LexicalStore,
    embeddings: EmbeddingProvider,
    limit: int = 10,
    k: int = 60,
    min_score: float = 0.0,
) -> list[dict[str, Any]]:
    """Perform hybrid retrieval: dense vector search fused with FTS5 BM25 lexical search via RRF (k=60)."""
    clean_corpora = list(dict.fromkeys(corpora))
    if not clean_corpora:
        return []

    query_vector = embeddings.embed(query, query=True)
    dense: list[dict[str, Any]] = []
    for corpus in clean_corpora:
        collection = COLLECTIONS.get(corpus, corpus)
        dense.extend(vectors.search(collection, query_vector, limit * 3))

    lexical_results = lexical.search(query, clean_corpora, limit * 3)
    return reciprocal_rank_fusion(
        dense, lexical_results, limit=limit, k=k, min_score=min_score
    )
