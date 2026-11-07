from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    jdex_root: Path
    memory_root: Path
    data_dir: Path
    tei_base_url: str
    qdrant_url: str
    embedding_model: str
    embedding_dimensions: int
    memory_api_key: str
    index_policy_file: Path
    chunk_max_chars: int
    chunk_overlap_chars: int
    max_file_bytes: int
    default_search_limit: int

    @classmethod
    def from_env(cls) -> Settings:
        key = os.environ.get("MEMORY_API_KEY", "").strip()
        if len(key) < 32:
            raise RuntimeError(
                "MEMORY_API_KEY must be set to a random value of at least 32 characters"
            )

        return cls(
            jdex_root=Path(os.getenv("JDEX_ROOT", "/knowledge/jdex")).resolve(),
            memory_root=Path(os.getenv("MEMORY_ROOT", "/memory")).resolve(),
            data_dir=Path(os.getenv("MEMORY_DATA_DIR", "/data")).resolve(),
            tei_base_url=os.getenv("TEI_BASE_URL", "http://tei:80/v1").rstrip("/"),
            qdrant_url=os.getenv("QDRANT_URL", "http://qdrant:6333").rstrip("/"),
            embedding_model=os.getenv("EMBEDDING_MODEL", "Qwen/Qwen3-Embedding-0.6B"),
            embedding_dimensions=int(os.getenv("EMBEDDING_DIMENSIONS", "1024")),
            memory_api_key=key,
            index_policy_file=Path(
                os.getenv("INDEX_POLICY_FILE", "/app/config/index-policy.yaml")
            ),
            chunk_max_chars=int(os.getenv("CHUNK_MAX_CHARS", "1100")),
            chunk_overlap_chars=int(os.getenv("CHUNK_OVERLAP_CHARS", "160")),
            max_file_bytes=int(os.getenv("MAX_FILE_BYTES", str(2 * 1024 * 1024))),
            default_search_limit=int(os.getenv("DEFAULT_SEARCH_LIMIT", "6")),
        )
