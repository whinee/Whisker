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
    text = (
        "# Root\n\n" "## Level 2\n\n" "### Level 3\n\n" "Deeply nested note paragraph."
    )
    chunks = chunk_markdown(text, relative_path="deep.md", max_chars=300)
    assert len(chunks) == 1
    assert chunks[0].heading == "Root > Level 2 > Level 3"
    assert "Section: Root > Level 2 > Level 3" in chunks[0].text
