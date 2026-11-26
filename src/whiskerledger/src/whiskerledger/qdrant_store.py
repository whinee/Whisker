from __future__ import annotations

from typing import Any

from qdrant_client import QdrantClient, models

from .settings import Settings

COLLECTIONS = {
    "memory": "personal_memory",
    "jdex": "jdex_knowledge",
}


class VectorStore:
    def __init__(self, settings: Settings) -> None:
        self.client = QdrantClient(url=settings.qdrant_url, timeout=30)
        self.dimensions = settings.embedding_dimensions

    def ensure_collection(self, name: str) -> None:
        if not self.client.collection_exists(name):
            self.client.create_collection(
                collection_name=name,
                vectors_config=models.VectorParams(
                    size=self.dimensions,
                    distance=models.Distance.COSINE,
                ),
                hnsw_config=models.HnswConfigDiff(
                    m=16,
                    ef_construct=100,
                ),
            )
            for field in ("source_path", "corpus"):
                self.client.create_payload_index(
                    collection_name=name,
                    field_name=field,
                    field_schema=models.PayloadSchemaType.KEYWORD,
                    wait=True,
                )

    def create_snapshot(self, collection: str) -> str:
        """Create a point-in-time snapshot of the collection (LEDGER-006)."""
        if not self.client.collection_exists(collection):
            raise ValueError(f"Collection '{collection}' does not exist")
        snapshot = self.client.create_snapshot(collection_name=collection)
        return snapshot.name if hasattr(snapshot, "name") else str(snapshot)

    def delete_source(self, collection: str, corpus: str, source_path: str) -> None:
        if not self.client.collection_exists(collection):
            return
        selector = models.Filter(
            must=[
                models.FieldCondition(
                    key="corpus", match=models.MatchValue(value=corpus)
                ),
                models.FieldCondition(
                    key="source_path", match=models.MatchValue(value=source_path)
                ),
            ]
        )
        self.client.delete(
            collection_name=collection, points_selector=selector, wait=True
        )

    def upsert(self, collection: str, points: list[models.PointStruct]) -> None:
        if points:
            self.client.upsert(collection_name=collection, points=points, wait=True)

    def search(
        self, collection: str, vector: list[float], limit: int
    ) -> list[dict[str, Any]]:
        if not self.client.collection_exists(collection):
            return []
        result = self.client.query_points(
            collection_name=collection,
            query=vector,
            limit=limit,
            with_payload=True,
        )
        matches: list[dict[str, Any]] = []
        for point in result.points:
            payload = point.payload or {}
            matches.append(
                {
                    "point_id": str(point.id),
                    "corpus": payload.get("corpus"),
                    "source_path": payload.get("source_path"),
                    "title": payload.get("title"),
                    "heading": payload.get("heading", ""),
                    "text": payload.get("text", ""),
                    "tags": payload.get("tags", []),
                    "score": float(point.score or 0.0),
                    "updated_at": payload.get("updated_at"),
                    "retrieval": "dense",
                }
            )
        return matches

    def count(self, collection: str) -> int:
        if not self.client.collection_exists(collection):
            return 0
        return int(self.client.count(collection_name=collection, exact=True).count)

    def ready(self) -> bool:
        # An empty collection catalog is healthy; this call only verifies the REST API responds.
        self.client.get_collections()
        return True
