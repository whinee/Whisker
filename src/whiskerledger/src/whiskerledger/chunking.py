from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import yaml

FRONTMATTER_RE = re.compile(r"\A---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|\Z)", re.DOTALL)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")


@dataclass(frozen=True)
class MarkdownChunk:
    text: str
    title: str
    heading: str
    tags: list[str]
    chunk_index: int
    token_count: int = 0


def estimate_tokens(text: str) -> int:
    """Estimate token count for markdown text (~4 chars per token)."""
    return max(1, (len(text) + 3) // 4)


def split_frontmatter(markdown: str) -> tuple[dict[str, Any], str]:
    match = FRONTMATTER_RE.match(markdown)
    if not match:
        return {}, markdown
    try:
        metadata = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError:
        metadata = {}
    if not isinstance(metadata, dict):
        metadata = {}
    return metadata, markdown[match.end() :]


def _normalise_tags(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value if item is not None]
    return []


def _split_long_paragraph(
    paragraph: str, max_chars: int, overlap_chars: int
) -> list[str]:
    parts: list[str] = []
    remaining = paragraph.strip()
    while len(remaining) > max_chars:
        cut = remaining.rfind(" ", 0, max_chars)
        if cut < max_chars // 2:
            cut = max_chars
        parts.append(remaining[:cut].strip())
        next_start = max(0, cut - overlap_chars)
        remaining = remaining[next_start:].strip()
    if remaining:
        parts.append(remaining)
    return parts


def _split_atomic_blocks(text: str) -> list[str]:
    """Split text into atomic blocks, preserving code blocks and tables intact (LEDGER-012)."""
    lines = text.splitlines()
    blocks: list[str] = []
    current_lines: list[str] = []
    in_code_block = False
    in_table = False

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_code_block = not in_code_block
            current_lines.append(line)
            if not in_code_block:
                blocks.append("\n".join(current_lines).strip())
                current_lines = []
            continue

        if in_code_block:
            current_lines.append(line)
            continue

        if stripped.startswith("|") and stripped.endswith("|"):
            in_table = True
            current_lines.append(line)
            continue
        elif in_table:
            in_table = False
            if current_lines:
                blocks.append("\n".join(current_lines).strip())
                current_lines = []

        if not stripped:
            if current_lines:
                blocks.append("\n".join(current_lines).strip())
                current_lines = []
            continue

        current_lines.append(line)

    if current_lines:
        blocks.append("\n".join(current_lines).strip())

    return [b for b in blocks if b]


def _chunk_section(
    text: str, prefix: str, max_chars: int, overlap_chars: int
) -> list[str]:
    paragraphs = _split_atomic_blocks(text.strip())
    if not paragraphs:
        return []

    prefix_block = f"{prefix}\n\n" if prefix else ""
    max_prefix_len = max(50, max_chars // 3)
    if len(prefix_block) > max_prefix_len:
        lines = prefix.splitlines()
        first_line = lines[0] if lines else ""
        sec_line = lines[1] if len(lines) > 1 else ""
        if sec_line.startswith("Section: "):
            parts = sec_line[len("Section: ") :].split(" > ")
            short_sec = "Section: ... > " + parts[-1]
            candidate_prefix = f"{first_line}\n{short_sec}\n\n"
            if len(candidate_prefix) <= max_prefix_len:
                prefix_block = candidate_prefix
            else:
                prefix_block = (
                    f"{first_line}\n{short_sec}"[:max_prefix_len].rstrip() + "...\n\n"
                )
        else:
            prefix_block = prefix[:max_prefix_len].rstrip() + "...\n\n"

    budget = max(50, max_chars - len(prefix_block))
    expanded: list[str] = []
    for paragraph in paragraphs:
        if len(paragraph) > budget:
            expanded.extend(_split_long_paragraph(paragraph, budget, overlap_chars))
        else:
            expanded.append(paragraph)

    chunks: list[str] = []
    current = ""
    for paragraph in expanded:
        candidate = f"{current}\n\n{paragraph}" if current else paragraph
        if len(candidate) <= budget:
            current = candidate
            continue
        if current:
            chunk = (prefix_block + current).strip()
            if len(chunk) > max_chars:
                chunk = chunk[:max_chars]
            chunks.append(chunk)
            carry = current[-overlap_chars:] if overlap_chars else ""
            candidate = f"{carry}\n\n{paragraph}".strip() if carry else paragraph
            current = candidate if len(candidate) <= budget else paragraph[:budget]
        else:
            current = paragraph[:budget]
    if current:
        chunk = (prefix_block + current).strip()
        if len(chunk) > max_chars:
            chunk = chunk[:max_chars]
        chunks.append(chunk)
    return chunks


def chunk_markdown(
    markdown: str,
    *,
    relative_path: str,
    max_tokens: int = 400,
    max_chars: int | None = None,
    overlap_chars: int = 160,
) -> list[MarkdownChunk]:
    if max_chars is None:
        max_chars = max_tokens * 4

    metadata, body = split_frontmatter(markdown)
    fallback_title = relative_path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    title = str(metadata.get("title") or fallback_title)
    tags = _normalise_tags(metadata.get("tags"))

    # Split by Markdown headings while retaining heading hierarchy in each chunk.
    sections: list[tuple[str, str]] = []
    heading_stack: dict[int, str] = {}
    section_lines: list[str] = []

    def flush() -> None:
        if section_lines:
            heading_path = " > ".join(
                heading_stack[level] for level in sorted(heading_stack)
            )
            sections.append((heading_path, "\n".join(section_lines).strip()))
            section_lines.clear()

    for line in body.splitlines():
        match = HEADING_RE.match(line)
        if match:
            flush()
            level = len(match.group(1))
            heading_stack[level] = match.group(2).strip()
            for deeper in list(heading_stack):
                if deeper > level:
                    del heading_stack[deeper]
        else:
            section_lines.append(line)
    flush()

    if not sections and body.strip():
        sections = [("", body.strip())]

    chunks: list[MarkdownChunk] = []
    for heading, section in sections:
        prefix = f"# {title}"
        if heading:
            prefix += f"\nSection: {heading}"
        for chunk_text in _chunk_section(section, prefix, max_chars, overlap_chars):
            chunks.append(
                MarkdownChunk(
                    text=chunk_text,
                    title=title,
                    heading=heading,
                    tags=tags,
                    chunk_index=len(chunks),
                    token_count=estimate_tokens(chunk_text),
                )
            )

    # Empty/heading-only files are not useful embedding targets.
    return chunks
