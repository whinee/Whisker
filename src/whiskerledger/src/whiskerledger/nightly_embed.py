"""Nightly P01d vector embedder job (whiskerledger-nightly-embed).

Synchronizes Markdown notes (P01d / JDex) into Qdrant vector database using
HuggingFace Text Embeddings Inference (TEI) embeddings.

Core architectural properties:
- Ephemeral & Rebuildable: Vector indices and lexical tables are strictly
  rebuildable projections of the local-first Markdown source of truth.
- Activity-Gated: Scans notes and executes vector embedding only when files
  have been added, modified, or deleted.
- Governor-Throttled: Integrates with whisker-backup-governor, respecting
  pause (aborts execution) and throttle (paces embedding requests).
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .indexer import MarkdownIndexer
from .providers import EmbeddingProvider
from .qdrant_store import COLLECTIONS, VectorStore
from .settings import Settings
from .storage import LexicalStore

logger = logging.getLogger("whiskerledger.nightly_embed")


def get_governor_mode(state_dir: Path | None = None) -> str:
    """Read governor throttle mode from state file, defaulting to 'on'."""
    override = os.environ.get("WHISKER_BACKUP_STATE_DIR")
    base = state_dir or (
        Path(override) if override else Path("/var/lib/whisker-backup")
    )
    mode_file = base / "mode"
    try:
        content = mode_file.read_text(encoding="utf-8").strip()
        if content in {"on", "off", "pause"}:
            return content
    except OSError:
        pass
    return "on"


def evaluate_governor_action(
    mode: str,
    idle_ms: int | None = None,
    load_ratio: float | None = None,
) -> str:
    """Evaluate whether the job should run at full speed, throttled, or paused.

    Follows the domain specification:
    - 'pause': job stops / refuses to start.
    - 'off': run full speed without throttling.
    - 'on': throttled if user active (idle < 60s) or CPU load > 40%.
    """
    if mode == "pause":
        return "pause"
    if mode == "off":
        return "full"

    if idle_ms is not None and idle_ms < 60_000:
        return "throttle"
    if load_ratio is not None and load_ratio > 0.40:
        return "throttle"
    return "full"


def detect_activity(
    indexer: MarkdownIndexer,
    corpus: str = "jdex",
) -> tuple[bool, dict[str, Any]]:
    """Determine if any notes in the corpus changed since the last indexing run.

    Compares current file digests against stored state in LexicalStore.
    Returns (has_activity, details).
    """
    root = indexer._root(corpus)
    if not root.is_dir():
        return False, {"error": f"Root directory {root} does not exist"}

    stored_states = indexer.lexical.file_states(corpus)
    current_files = list(indexer._iter_files(corpus))

    seen_paths: set[str] = set()
    changed_count = 0

    for path, relative in current_files:
        seen_paths.add(relative)
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
            content_digest = indexer._state_digest(
                hashlib.sha256(content.encode("utf-8")).hexdigest()
            )
            if stored_states.get(relative) != content_digest:
                changed_count += 1
        except OSError:
            changed_count += 1

    removed_count = len(set(stored_states.keys()) - seen_paths)
    has_activity = (changed_count > 0) or (removed_count > 0)

    details = {
        "discovered": len(current_files),
        "changed": changed_count,
        "removed": removed_count,
        "total_stored": len(stored_states),
    }
    return has_activity, details


def clear_corpus_projections(
    indexer: MarkdownIndexer,
    corpus: str = "jdex",
) -> None:
    """Clear Qdrant collection and lexical records for corpus, ensuring a clean rebuild."""
    if corpus not in COLLECTIONS:
        raise ValueError(f"Unsupported corpus: {corpus}")
    collection_name = COLLECTIONS[corpus]

    # Delete all vectors for this corpus in Qdrant
    if indexer.vectors.client.collection_exists(collection_name):
        try:
            indexer.vectors.client.delete_collection(collection_name)
        except Exception as exc:
            logger.warning(
                "Could not drop Qdrant collection %s: %s", collection_name, exc
            )

    # Recreate the clean collection
    indexer.vectors.ensure_collection(collection_name)

    # Clear lexical records for this corpus
    stored = indexer.lexical.file_states(corpus)
    for source_path in stored:
        indexer.lexical.remove_source(corpus, source_path)


def run_nightly_embed(
    settings: Settings,
    embeddings: EmbeddingProvider,
    vectors: VectorStore,
    lexical: LexicalStore,
    corpus: str = "jdex",
    *,
    rebuild: bool = False,
    force: bool = False,
    throttle_state_dir: Path | None = None,
    idle_ms: int | None = None,
    load_ratio: float | None = None,
    throttle_delay: float = 0.05,
    progress_callback: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Execute the nightly vector embedder job.

    Args:
        settings: Application settings.
        embeddings: TEI EmbeddingProvider.
        vectors: Qdrant VectorStore.
        lexical: SQLite LexicalStore.
        corpus: Target corpus ('jdex' for P01d notes, or 'memory').
        rebuild: When True, wipes projections and re-embeds all files from scratch.
        force: Bypass governor pause and activity checks.
        throttle_state_dir: Custom directory for governor mode file.
        idle_ms: User idle time in ms (for throttling simulation/test).
        load_ratio: 1-minute load ratio (for throttling simulation/test).
        throttle_delay: Delay in seconds injected per indexed file when throttled.
        progress_callback: Optional progress listener.

    Returns:
        Summary dict of execution status, stats, and governor telemetry.
    """
    indexer = MarkdownIndexer(settings, embeddings, vectors, lexical)

    # 1. Governor check
    mode = get_governor_mode(throttle_state_dir)
    action = evaluate_governor_action(mode, idle_ms, load_ratio)

    if action == "pause" and not force:
        logger.info("Governor mode is 'pause'; nightly embedding job paused.")
        return {
            "status": "paused",
            "reason": "governor pause",
            "governor_mode": mode,
            "governor_action": action,
            "rebuilt": rebuild,
        }

    # 2. Activity check (unless rebuild or force)
    if not rebuild and not force:
        has_activity, activity_details = detect_activity(indexer, corpus)
        if not has_activity:
            logger.info(
                "No activity detected in %s; skipping nightly embed run.", corpus
            )
            return {
                "status": "skipped",
                "reason": "no activity",
                "activity": activity_details,
                "governor_mode": mode,
                "governor_action": action,
                "rebuilt": False,
            }

    # 3. Handle rebuild: wipe ephemeral projections
    if rebuild:
        logger.info("Rebuilding vector cache and lexical indices for %s...", corpus)
        clear_corpus_projections(indexer, corpus)

    # 4. Wrap indexing with pacing if throttled
    wrapped_progress = progress_callback
    if action == "throttle" and throttle_delay > 0:

        def _throttled_progress(info: dict[str, Any]) -> None:
            time.sleep(throttle_delay)
            if progress_callback:
                progress_callback(info)

        wrapped_progress = _throttled_progress

    # 5. Execute indexing
    start_time = time.monotonic()
    stats = indexer.index_corpus(corpus, progress=wrapped_progress)
    duration = round(time.monotonic() - start_time, 4)

    logger.info(
        "Nightly embedding completed for %s: chunks=%s, duration=%ss, model=%s",
        corpus,
        stats.get("chunks", 0),
        duration,
        settings.embedding_model,
    )

    return {
        "status": "completed",
        "corpus": corpus,
        "stats": stats,
        "duration_seconds": duration,
        "embedding_model": settings.embedding_model,
        "rebuilt": rebuild,
        "governor_mode": mode,
        "governor_action": action,
    }


def build_parser() -> argparse.ArgumentParser:
    """Construct CLI argument parser for whiskerledger-nightly-embed."""
    parser = argparse.ArgumentParser(
        prog="whiskerledger-nightly-embed",
        description="Nightly P01d / JDex vector embedder job using Qdrant and TEI.",
    )
    parser.add_argument(
        "--corpus",
        choices=["jdex", "memory"],
        default="jdex",
        help="Target corpus to embed (default: 'jdex' for P01d notes)",
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Rebuild vector cache from source Markdown notes from scratch",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force run even if governor is paused or no activity is detected",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for whiskerledger-nightly-embed."""
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO)

    try:
        settings = Settings.from_env()
    except Exception as exc:
        print(f"[whiskerledger-nightly-embed] Settings error: {exc}", file=sys.stderr)
        return 1

    embeddings = EmbeddingProvider(settings)
    vectors = VectorStore(settings)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    lexical = LexicalStore(settings.data_dir / "memory-index.sqlite3")

    result = run_nightly_embed(
        settings=settings,
        embeddings=embeddings,
        vectors=vectors,
        lexical=lexical,
        corpus=args.corpus,
        rebuild=args.rebuild,
        force=args.force,
    )
    print(f"[whiskerledger-nightly-embed] Result: {result}")
    return 0 if result["status"] in {"completed", "skipped", "paused"} else 1


if __name__ == "__main__":
    sys.exit(main())
