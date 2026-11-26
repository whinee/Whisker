from __future__ import annotations

import dataclasses
from pathlib import Path

from fakes import FakeEmbeddingProvider

from whiskerledger.indexer import MarkdownIndexer
from whiskerledger.main import Services
from whiskerledger.settings import Settings


def test_indexing_idempotence_and_incremental(
    fake_settings: Settings,
    test_services: Services,
) -> None:
    doc = fake_settings.jdex_root / "guide.md"
    doc.write_text("# Guide\n\nInitial content for guide.", encoding="utf-8")

    # Initial index
    res1 = test_services.indexer.index_corpus("jdex")
    assert res1["discovered"] == 1
    assert res1["indexed"] == 1
    assert res1["unchanged"] == 0
    assert res1["chunks"] > 0

    # Second index with no changes
    res2 = test_services.indexer.index_corpus("jdex")
    assert res2["discovered"] == 1
    assert res2["indexed"] == 0
    assert res2["unchanged"] == 1
    assert res2["chunks"] == 0

    # Modify file
    doc.write_text(
        "# Guide\n\nUpdated content with more information.", encoding="utf-8"
    )
    res3 = test_services.indexer.index_corpus("jdex")
    assert res3["discovered"] == 1
    assert res3["indexed"] == 1
    assert res3["unchanged"] == 0


def test_stale_file_removal(
    fake_settings: Settings,
    test_services: Services,
) -> None:
    temp_doc = fake_settings.jdex_root / "temp_note.md"
    temp_doc.write_text(
        "# Temporary Note\n\nTemporary content to delete.", encoding="utf-8"
    )

    res1 = test_services.indexer.index_corpus("jdex")
    assert res1["indexed"] == 1
    assert "temp_note.md" in test_services.lexical.file_states("jdex")

    # Remove the file from disk
    temp_doc.unlink()

    res2 = test_services.indexer.index_corpus("jdex")
    assert res2["removed"] == 1
    assert "temp_note.md" not in test_services.lexical.file_states("jdex")

    # Vector store and lexical store should have 0 hits for the deleted document
    hits = test_services.lexical.search("Temporary content", ["jdex"], 5)
    assert len(hits) == 0


def test_symlinks_are_skipped_during_indexing(
    fake_settings: Settings,
    test_services: Services,
    tmp_path: Path,
) -> None:
    target = tmp_path / "target.md"
    target.write_text("# Target Note\n\nContent in target.", encoding="utf-8")

    link = fake_settings.jdex_root / "symlink_note.md"
    try:
        link.symlink_to(target)
    except OSError:
        return

    result = test_services.indexer.index_corpus("jdex")
    assert result["discovered"] == 0
    assert result["indexed"] == 0


def test_unsupported_extensions_and_oversized_files_skipped(
    fake_settings: Settings,
    test_services: Services,
) -> None:
    txt = fake_settings.jdex_root / "note.txt"
    txt.write_text("plain text", encoding="utf-8")

    pdf = fake_settings.jdex_root / "document.pdf"
    pdf.write_bytes(b"%PDF-1.4 dummy")

    big = fake_settings.jdex_root / "huge.md"
    big.write_text("x" * (fake_settings.max_file_bytes + 100), encoding="utf-8")

    result = test_services.indexer.index_corpus("jdex")
    assert result["discovered"] == 0
    assert result["indexed"] == 0


def test_cache_invalidation_when_embedding_model_changes(
    fake_settings: Settings,
    test_services: Services,
    fake_embeddings: FakeEmbeddingProvider,
) -> None:
    """Verify cache is invalidated (file not treated as unchanged) when embedding model changes."""
    doc = fake_settings.jdex_root / "model_test.md"
    doc.write_text(
        "# Model Test\n\nTesting model change invalidation.", encoding="utf-8"
    )

    res1 = test_services.indexer.index_corpus("jdex")
    assert res1["indexed"] == 1

    # Switch embedding model in settings
    updated_settings = dataclasses.replace(
        fake_settings, embedding_model="new-model-v2"
    )
    new_embeddings = FakeEmbeddingProvider(updated_settings)
    new_indexer = MarkdownIndexer(
        updated_settings, new_embeddings, test_services.vectors, test_services.lexical
    )

    res2 = new_indexer.index_corpus("jdex")
    assert (
        res2["unchanged"] == 0
    ), "Cache was not invalidated: file was marked unchanged despite embedding model change"
    assert res2["indexed"] == 1


def test_cache_invalidation_when_chunking_parameters_change(
    fake_settings: Settings,
    test_services: Services,
    fake_embeddings: FakeEmbeddingProvider,
) -> None:
    """Verify cache is invalidated when chunking parameters change."""
    doc = fake_settings.jdex_root / "chunk_test.md"
    doc.write_text(
        "# Chunk Test\n\nTesting chunk parameter invalidation.", encoding="utf-8"
    )

    res1 = test_services.indexer.index_corpus("jdex")
    assert res1["indexed"] == 1

    # Switch chunk_max_chars
    updated_settings = dataclasses.replace(fake_settings, chunk_max_chars=500)
    new_indexer = MarkdownIndexer(
        updated_settings, fake_embeddings, test_services.vectors, test_services.lexical
    )

    res2 = new_indexer.index_corpus("jdex")
    assert (
        res2["unchanged"] == 0
    ), "Cache was not invalidated: file was marked unchanged despite chunk_max_chars change"
    assert res2["indexed"] == 1
