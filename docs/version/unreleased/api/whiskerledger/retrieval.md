# Module whiskerledger.retrieval

Hybrid retrieval engine: reciprocal rank fusion (RRF) at k=60 combining dense and lexical search.

[← Go back to `whiskerledger`](./README.md)

## Functions

### hybrid_search

```python
def hybrid_search(query: str, *, corpora: list[str], vectors: VectorStore, lexical: LexicalStore, embeddings: EmbeddingProvider, limit: int = 10, k: int = 60, min_score: float = 0.0) -> list[dict[str, typing.Any]]
```

Perform hybrid retrieval: dense vector search fused with FTS5 BM25 lexical search via RRF (k=60).

### reciprocal_rank_fusion

```python
def reciprocal_rank_fusion(dense: list[dict[str, Any]], lexical: list[dict[str, Any]], limit: int = 10, k: int = 60, min_score: float = 0.0) -> list[dict[str, typing.Any]]
```

Fuse dense vector results and lexical search results via Reciprocal Rank Fusion at k.

RRF score = sum(1.0 / (k + rank)) across retrieval methods.
Returns results sorted by fusion_score descending, capped at limit.

---

[← Go back to `whiskerledger`](./README.md)