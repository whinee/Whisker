from __future__ import annotations

import httpx

from .settings import Settings

QUERY_INSTRUCTION = (
    "Instruct: Given a question, retrieve relevant passages from the user's personal "
    "notes and knowledge base that answer the question.\nQuery: "
)


class EmbeddingProvider:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = httpx.Client(timeout=httpx.Timeout(120.0, connect=10.0))

    def embed(self, text: str, *, query: bool = False) -> list[float]:
        input_text = QUERY_INSTRUCTION + text if query else text
        base = self.settings.tei_base_url.rstrip("/")
        endpoint = (
            f"{base}/embeddings" if base.endswith("/v1") else f"{base}/v1/embeddings"
        )
        response = self.client.post(
            endpoint,
            json={"model": self.settings.embedding_model, "input": [input_text]},
        )
        response.raise_for_status()
        payload = response.json()
        vector = payload["data"][0]["embedding"]
        if len(vector) != self.settings.embedding_dimensions:
            raise RuntimeError(
                f"Embedding dimension mismatch: expected {self.settings.embedding_dimensions}, "
                f"received {len(vector)}"
            )
        return vector

    def health(self) -> bool:
        base = self.settings.tei_base_url.rstrip("/")
        health_base = base.removesuffix("/v1")
        response = self.client.get(f"{health_base}/health", timeout=5.0)
        return response.is_success
