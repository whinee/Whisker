from __future__ import annotations

from whiskerledger.chunking import chunk_markdown, split_frontmatter


def test_frontmatter_is_parsed_and_removed() -> None:
    metadata, body = split_frontmatter(
        "---\ntitle: Example\ntags:\n  - linux\n---\n\n# Body\nHello"
    )
    assert metadata["title"] == "Example"
    assert metadata["tags"] == ["linux"]
    assert "title:" not in body


def test_heading_context_is_retained() -> None:
    chunks = chunk_markdown(
        "# Main\n\nIntro text.\n\n## Nested\n\nDetails here.",
        relative_path="sample.md",
        max_chars=500,
    )
    assert len(chunks) == 2
    assert chunks[0].title == "sample"
    assert chunks[1].heading == "Main > Nested"
    assert "Section: Main > Nested" in chunks[1].text


def test_frontmatter_can_mark_document_tags() -> None:
    chunks = chunk_markdown(
        "---\ntitle: Tagged\ntags: [linux, networking]\n---\n\nText.",
        relative_path="tagged.md",
    )
    assert chunks[0].tags == ["linux", "networking"]


def test_stable_chunk_identity() -> None:
    """Same markdown input produces identical chunk structure and indices."""
    text = (
        "# First Section\n\nSome paragraph text here.\n\n"
        "## Sub Section\n\nAnother paragraph text here."
    )
    chunks1 = chunk_markdown(text, relative_path="path/to/doc.md", max_chars=400)
    chunks2 = chunk_markdown(text, relative_path="path/to/doc.md", max_chars=400)

    assert len(chunks1) == len(chunks2)
    for c1, c2 in zip(chunks1, chunks2, strict=True):
        assert c1.chunk_index == c2.chunk_index
        assert c1.text == c2.text
        assert c1.heading == c2.heading
        assert c1.title == c2.title


def test_deep_heading_provenance() -> None:
    """Verify H1 > H2 > H3 heading hierarchy is maintained."""
    text = "# Root\n\n## Level 2\n\n### Level 3\n\nDeeply nested note paragraph."
    chunks = chunk_markdown(text, relative_path="deep.md", max_chars=300)
    assert len(chunks) == 1
    assert chunks[0].heading == "Root > Level 2 > Level 3"
    assert "Section: Root > Level 2 > Level 3" in chunks[0].text


def test_h2_h3_ast_chunking_bounded_at_400_tokens() -> None:
    """Verify H2/H3 AST chunking respects max_tokens=400 budget with inherited context."""
    long_h2 = "Word " * 200  # ~1000 chars, ~250 tokens
    long_h3 = "Topic " * 250  # ~1500 chars, ~375 tokens
    text = (
        "---\ntitle: Systems Note\ntags: [infra, storage]\n---\n\n"
        "# Systems Overview\n\nInitial preamble text.\n\n"
        f"## Storage Topology\n\n{long_h2}\n\n"
        f"### NVMe Partitions\n\n{long_h3}\n"
    )

    chunks = chunk_markdown(text, relative_path="systems/storage.md", max_tokens=400)
    assert len(chunks) >= 3
    for chunk in chunks:
        assert chunk.token_count <= 400
        assert chunk.title == "Systems Note"
        assert chunk.tags == ["infra", "storage"]

    h2_chunks = [c for c in chunks if "Storage Topology" in c.heading]
    assert len(h2_chunks) >= 1
    assert "Systems Overview > Storage Topology" in h2_chunks[0].heading

    h3_chunks = [c for c in chunks if "NVMe Partitions" in c.heading]
    assert len(h3_chunks) >= 1
    assert (
        "Systems Overview > Storage Topology > NVMe Partitions" in h3_chunks[0].heading
    )


def test_atomic_code_block_and_table_preservation() -> None:
    """Verify code blocks with blank lines and markdown tables are preserved atomically (LEDGER-012)."""
    text = (
        "# Document\n\n"
        "Here is a table:\n\n"
        "| ID | Service | Port |\n"
        "|---|---|---|\n"
        "| 1 | Qdrant | 6333 |\n"
        "| 2 | TEI | 8080 |\n\n"
        "And here is a code block:\n\n"
        "```python\n"
        "def main():\n"
        "\n"
        "    return 'preserved'\n"
        "```\n"
    )
    chunks = chunk_markdown(text, relative_path="atomic.md", max_chars=1000)
    full_text = "\n\n".join(c.text for c in chunks)
    assert "| ID | Service | Port |" in full_text
    assert "| 2 | TEI | 8080 |" in full_text
    assert "def main():\n\n    return 'preserved'" in full_text

