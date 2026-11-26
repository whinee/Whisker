from __future__ import annotations

import hashlib
import logging
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from qdrant_client import models

from .chunking import chunk_markdown, split_frontmatter
from .policy import IndexPolicy
from .providers import EmbeddingProvider
from .qdrant_store import COLLECTIONS, VectorStore
from .settings import Settings
from .storage import LexicalStore, purge_tombstone

logger = logging.getLogger(__name__)


def _is_tombstone(metadata: dict[str, Any]) -> bool:
    return str(metadata.get("status", "")).casefold() == "tombstone"


class MarkdownIndexer:
    def __init__(
        self,
        settings: Settings,
        embeddings: EmbeddingProvider,
        vectors: VectorStore,
        lexical: LexicalStore,
    ) -> None:
        self.settings = settings
        self.embeddings = embeddings
        self.vectors = vectors
        self.lexical = lexical
        self.policy = IndexPolicy(settings.index_policy_file)

    def _state_digest(self, content_digest: str) -> str:
        payload = (
            f"{content_digest}:{self.policy.version_hash}:"
            f"{self.settings.embedding_model}:{self.settings.embedding_dimensions}:"
            f"{self.settings.chunk_max_chars}:{self.settings.chunk_overlap_chars}"
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _root(self, corpus: str) -> Path:
        if corpus == "jdex":
            return self.settings.jdex_root
        if corpus == "memory":
            return self.settings.memory_root
        raise ValueError(f"Unsupported corpus: {corpus}")

    def _iter_files(self, corpus: str):
        root = self._root(corpus)
        if not root.is_dir():
            raise RuntimeError(f"Corpus root is not accessible: {root}")
        for path in root.rglob("*"):
            if not path.is_file() or path.is_symlink():
                continue
            if path.suffix.casefold() not in {".md", ".markdown"}:
                continue
            try:
                relative = path.relative_to(root).as_posix()
                stat = path.stat()
            except (OSError, ValueError):
                continue
            if stat.st_size > self.settings.max_file_bytes:
                logger.warning("Skipping oversized Markdown file: %s", relative)
                continue
            if self.policy.excluded_path(corpus, relative):
                continue
            yield path, relative

    def _prepare_file(
        self, corpus: str, path: Path, relative: str
    ) -> tuple[str, list[dict[str, Any]]]:
        raw = path.read_text(encoding="utf-8", errors="replace")
        metadata, _ = split_frontmatter(raw)
        if self.policy.excluded(corpus, relative, metadata):
            return hashlib.sha256(raw.encode("utf-8")).hexdigest(), []

        chunks = chunk_markdown(
            raw,
            relative_path=relative,
            max_chars=self.settings.chunk_max_chars,
            overlap_chars=self.settings.chunk_overlap_chars,
        )
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        prepared: list[dict[str, Any]] = []
        for chunk in chunks:
            chunk_hash = hashlib.sha256(chunk.text.encode("utf-8")).hexdigest()
            point_id = str(
                uuid.uuid5(
                    uuid.NAMESPACE_URL,
                    f"{corpus}:{relative}:{chunk.chunk_index}:{chunk_hash}",
                )
            )
            prepared.append(
                {
                    "point_id": point_id,
                    "title": chunk.title,
                    "heading": chunk.heading,
                    "text": chunk.text,
                    "tags": chunk.tags,
                    "sha256": digest,
                }
            )
        return digest, prepared

    def index_corpus(
        self,
        corpus: str,
        progress: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        if corpus not in COLLECTIONS:
            raise ValueError(f"Unsupported corpus: {corpus}")
        collection = COLLECTIONS[corpus]
        self.vectors.ensure_collection(collection)

        files = list(self._iter_files(corpus))
        seen: set[str] = set()
        stats = {
            "corpus": corpus,
            "discovered": len(files),
            "indexed": 0,
            "unchanged": 0,
            "chunks": 0,
            "errors": 0,
            "removed": 0,
        }
        previous_states = self.lexical.file_states(corpus)

        for number, (path, relative) in enumerate(files, start=1):
            seen.add(relative)
            try:
                content = path.read_text(encoding="utf-8", errors="replace")
                content_digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
                state_digest = self._state_digest(content_digest)
                metadata, _ = split_frontmatter(content)
                if _is_tombstone(metadata):
                    # Purge only while file state exists. The purge removes that state, so the
                    # next run does not write a second audit row for the same tombstone.
                    if relative in previous_states:
                        purge_tombstone(
                            vectors=self.vectors,
                            lexical=self.lexical,
                            collection=collection,
                            corpus=corpus,
                            source_path=relative,
                        )
                        stats["removed"] += 1
                elif previous_states.get(relative) == state_digest:
                    stats["unchanged"] += 1
                else:
                    # Delete old vectors first. The old state is removed before embedding so an
                    # interrupted update is retried on the next index operation.
                    self.vectors.delete_source(collection, corpus, relative)
                    self.lexical.remove_source(corpus, relative)
                    digest, chunks = self._prepare_file(corpus, path, relative)
                    points: list[models.PointStruct] = []
                    indexed_at = datetime.now(UTC).isoformat()
                    lexical_chunks: list[dict[str, Any]] = []
                    for chunk in chunks:
                        vector = self.embeddings.embed(chunk["text"], query=False)
                        payload = {
                            "corpus": corpus,
                            "source_path": relative,
                            "title": chunk["title"],
                            "heading": chunk["heading"],
                            "text": chunk["text"],
                            "tags": chunk["tags"],
                            "sha256": digest,
                            "updated_at": indexed_at,
                        }
                        points.append(
                            models.PointStruct(
                                id=chunk["point_id"], vector=vector, payload=payload
                            )
                        )
                        lexical_chunks.append(chunk)
                    self.vectors.upsert(collection, points)
                    self.lexical.replace_source(
                        corpus=corpus,
                        source_path=relative,
                        sha256=state_digest,
                        indexed_at=indexed_at,
                        chunks=lexical_chunks,
                    )
                    stats["indexed"] += 1
                    stats["chunks"] += len(chunks)
            except (
                Exception
            ) as exc:  # Keep indexing the remaining notes; report the failing path.
                stats["errors"] += 1
                logger.exception("Indexing failed for %s/%s: %s", corpus, relative, exc)
            if progress:
                progress(
                    {
                        **stats,
                        "current": number,
                        "total": len(files),
                        "current_path": relative,
                    }
                )

        # Remove records for Markdown files that were deleted or became excluded by policy.
        for stale_path in set(previous_states) - seen:
            try:
                self.vectors.delete_source(collection, corpus, stale_path)
                self.lexical.remove_source(corpus, stale_path)
                stats["removed"] += 1
            except Exception:
                stats["errors"] += 1
                logger.exception(
                    "Failed to remove stale source %s/%s", corpus, stale_path
                )

        return stats

    def index_single_memory_file(self, path: Path) -> None:
        root = self.settings.memory_root
        resolved = path.resolve(strict=True)
        if not resolved.is_relative_to(root):
            raise ValueError("Memory file is outside the writable memory directory")
        relative = resolved.relative_to(root).as_posix()
        metadata, _ = split_frontmatter(
            resolved.read_text(encoding="utf-8", errors="replace")
        )
        if _is_tombstone(metadata):
            purge_tombstone(
                vectors=self.vectors,
                lexical=self.lexical,
                collection=COLLECTIONS["memory"],
                corpus="memory",
                source_path=relative,
            )
            return
        if self.policy.excluded_path("memory", relative):
            self.vectors.ensure_collection(COLLECTIONS["memory"])
            self.vectors.delete_source(COLLECTIONS["memory"], "memory", relative)
            self.lexical.remove_source("memory", relative)
            return
        self.vectors.ensure_collection(COLLECTIONS["memory"])
        digest, chunks = self._prepare_file("memory", resolved, relative)
        self.vectors.delete_source(COLLECTIONS["memory"], "memory", relative)
        self.lexical.remove_source("memory", relative)
        if not chunks:
            return
        points: list[models.PointStruct] = []
        indexed_at = datetime.now(UTC).isoformat()
        for chunk in chunks:
            vector = self.embeddings.embed(chunk["text"], query=False)
            points.append(
                models.PointStruct(
                    id=chunk["point_id"],
                    vector=vector,
                    payload={
                        "corpus": "memory",
                        "source_path": relative,
                        "title": chunk["title"],
                        "heading": chunk["heading"],
                        "text": chunk["text"],
                        "tags": chunk["tags"],
                        "sha256": digest,
                        "updated_at": indexed_at,
                    },
                )
            )
        self.vectors.upsert(COLLECTIONS["memory"], points)
        state_digest = self._state_digest(digest)
        self.lexical.replace_source(
            corpus="memory",
            source_path=relative,
            sha256=state_digest,
            indexed_at=indexed_at,
            chunks=chunks,
        )
