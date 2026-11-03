from __future__ import annotations

from whiskerledger.settings import Settings


class FakeEmbeddingProvider:
    """Hermetic embedding provider with deterministic output and controllable health."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.should_fail = False

    def embed(self, text: str, *, query: bool = False) -> list[float]:
        if self.should_fail:
            raise RuntimeError("TEI embedding service is unavailable")
        dim = self.settings.embedding_dimensions
        val = 1.0 / (dim**0.5)
        return [val] * dim

    def health(self) -> bool:
        return not self.should_fail
