"""Chunk-hash tracking for markdown notes that feed the vector index.

Notes are split at H2/H3 headings. A note is queued for re-indexing when its
set of chunk hashes changes. The tracker is an ephemeral cache. Its state
can be rebuilt from the markdown files.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

from .gitdetect import EXCLUDED_DIR_NAMES

HEADING_START = re.compile(r"^#{2,3} ", re.MULTILINE)


def split_chunks(text: str) -> list[str]:
    """Split markdown at H2/H3 headings. Blank chunks are dropped."""
    starts = [0] + [m.start() for m in HEADING_START.finditer(text) if m.start() != 0]
    ends = starts[1:] + [len(text)]
    chunks = (text[s:e] for s, e in zip(starts, ends))
    return [c for c in chunks if c.strip()]


def chunk_hash(chunk: str) -> str:
    """Return the SHA-256 hex digest of one chunk."""
    return hashlib.sha256(chunk.encode("utf-8")).hexdigest()


@dataclass
class ReindexTracker:
    """Tracks chunk hashes per note and queues notes whose chunks changed."""

    hashes: dict[str, frozenset[str]] = field(default_factory=dict)
    pending: set[str] = field(default_factory=set)

    def observe(self, note: str, text: str) -> frozenset[str]:
        """Record the current text of a note.

        Returns the chunk hashes that disappeared since the last observation.
        A note never seen before is queued, so a cold cache indexes everything.
        """
        new = frozenset(chunk_hash(c) for c in split_chunks(text))
        old = self.hashes.get(note)
        self.hashes[note] = new
        if old == new:
            return frozenset()
        self.pending.add(note)
        return frozenset() if old is None else old - new

    def invalidate(self, note: str) -> None:
        """Drop a note's cached hashes and queue it. Use this from a watcher event."""
        self.hashes.pop(note, None)
        self.pending.add(note)

    def scan(self, root: Path) -> list[str]:
        """Read every markdown note under root and queue the ones that changed."""
        root = root.resolve()
        for path in sorted(root.rglob("*.md")):
            if any(part in EXCLUDED_DIR_NAMES for part in path.relative_to(root).parts):
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            self.observe(path.relative_to(root).as_posix(), text)
        return self.drain()

    def drain(self) -> list[str]:
        """Return queued notes in sorted order and clear the queue."""
        queued = sorted(self.pending)
        self.pending.clear()
        return queued
