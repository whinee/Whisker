from __future__ import annotations

from pathlib import Path

import pytest
from fakes import FakeEmbeddingProvider

from whiskerledger.indexer import MarkdownIndexer
from whiskerledger.nightly_embed import (
    detect_activity,
    evaluate_governor_action,
    get_governor_mode,
    run_nightly_embed,
)
from whiskerledger.qdrant_store import COLLECTIONS, VectorStore
from whiskerledger.settings import Settings
from whiskerledger.storage import LexicalStore


@pytest.fixture
def note_root(fake_settings: Settings) -> Path:
    (fake_settings.jdex_root / "n").mkdir(parents=True)
    (fake_settings.jdex_root / "n" / "a.md").write_text(
        "## A\nalpha\n", encoding="utf-8"
    )
    return fake_settings.jdex_root


def _run(fake_settings, fake_embeddings, fake_vectors, fake_lexical, **kwargs):
    return run_nightly_embed(
        fake_settings,
        fake_embeddings,
        fake_vectors,
        fake_lexical,
        throttle_state_dir=kwargs.pop("state_dir", None),
        **kwargs,
    )


def test_governor_mode_defaults_to_on_when_unset(tmp_path: Path) -> None:
    assert get_governor_mode(tmp_path) == "on"


def test_governor_mode_reads_stored_value(tmp_path: Path) -> None:
    (tmp_path / "mode").write_text("pause\n", encoding="utf-8")
    assert get_governor_mode(tmp_path) == "pause"


def test_governor_action_maps_modes_and_activity() -> None:
    assert evaluate_governor_action("pause") == "pause"
    assert evaluate_governor_action("off", idle_ms=0, load_ratio=9.0) == "full"
    assert evaluate_governor_action("on", idle_ms=5_000) == "throttle"
    assert evaluate_governor_action("on", idle_ms=None, load_ratio=0.9) == "throttle"
    assert evaluate_governor_action("on", idle_ms=None, load_ratio=0.1) == "full"


def test_detect_activity_on_cold_cache_then_idle(
    note_root: Path,
    fake_settings: Settings,
    fake_vectors: VectorStore,
    fake_lexical: LexicalStore,
) -> None:
    indexer = MarkdownIndexer(
        fake_settings, FakeEmbeddingProvider(fake_settings), fake_vectors, fake_lexical
    )

    assert detect_activity(indexer, "jdex")[0] is True
    indexer.index_corpus("jdex")
    assert detect_activity(indexer, "jdex")[0] is False


def test_run_skips_when_no_activity(
    note_root: Path,
    fake_settings: Settings,
    fake_embeddings: FakeEmbeddingProvider,
    fake_vectors: VectorStore,
    fake_lexical: LexicalStore,
    tmp_path: Path,
) -> None:
    _run(fake_settings, fake_embeddings, fake_vectors, fake_lexical, state_dir=tmp_path)

    result = _run(
        fake_settings, fake_embeddings, fake_vectors, fake_lexical, state_dir=tmp_path
    )

    assert result["status"] == "skipped"
    assert result["reason"] == "no activity"


def test_run_indexes_changed_note_after_edit(
    note_root: Path,
    fake_settings: Settings,
    fake_embeddings: FakeEmbeddingProvider,
    fake_vectors: VectorStore,
    fake_lexical: LexicalStore,
    tmp_path: Path,
) -> None:
    _run(fake_settings, fake_embeddings, fake_vectors, fake_lexical, state_dir=tmp_path)
    (note_root / "n" / "a.md").write_text("## A\nedited\n", encoding="utf-8")

    result = _run(
        fake_settings, fake_embeddings, fake_vectors, fake_lexical, state_dir=tmp_path
    )

    assert result["status"] == "completed"
    assert result["stats"]["indexed"] == 1


def test_pause_blocks_run_unless_forced(
    note_root: Path,
    fake_settings: Settings,
    fake_embeddings: FakeEmbeddingProvider,
    fake_vectors: VectorStore,
    fake_lexical: LexicalStore,
    tmp_path: Path,
) -> None:
    (tmp_path / "mode").write_text("pause\n", encoding="utf-8")

    paused = _run(
        fake_settings, fake_embeddings, fake_vectors, fake_lexical, state_dir=tmp_path
    )
    forced = _run(
        fake_settings,
        fake_embeddings,
        fake_vectors,
        fake_lexical,
        state_dir=tmp_path,
        force=True,
    )

    assert paused["status"] == "paused"
    assert forced["status"] == "completed"


def test_rebuild_reindexes_everything_even_without_activity(
    note_root: Path,
    fake_settings: Settings,
    fake_embeddings: FakeEmbeddingProvider,
    fake_vectors: VectorStore,
    fake_lexical: LexicalStore,
    tmp_path: Path,
) -> None:
    _run(fake_settings, fake_embeddings, fake_vectors, fake_lexical, state_dir=tmp_path)

    result = _run(
        fake_settings,
        fake_embeddings,
        fake_vectors,
        fake_lexical,
        state_dir=tmp_path,
        rebuild=True,
    )

    assert result["status"] == "completed"
    assert result["rebuilt"] is True
    assert result["stats"]["indexed"] == 1
    assert fake_vectors.count(COLLECTIONS["jdex"]) > 0
