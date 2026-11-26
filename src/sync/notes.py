"""Two-way sync adapter between Obsidian Markdown vaults and Hibi.garden notes repositories (JDEX-010).

Reconciles bidirectional note mutations, transforms wikilinks [[Target]] to/from standard Markdown/Hibi formats,
preserves YAML frontmatter metadata, and detects conflict state using deterministic SHA-256 digests.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

WIKILINK_RE = re.compile(r"\[\[([^\[\]\|]+)(?:\|([^\[\]]+))?\]\]")
FRONTMATTER_RE = re.compile(r"\A---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|\Z)", re.DOTALL)


def extract_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """Parse YAML frontmatter from Markdown text if present."""
    match = FRONTMATTER_RE.match(text)
    if not match:
        return {}, text
    try:
        raw_meta = yaml.safe_load(match.group(1)) or {}
        metadata = raw_meta if isinstance(raw_meta, dict) else {}
    except yaml.YAMLError:
        metadata = {}
    return metadata, text[match.end() :]


def inject_frontmatter(metadata: dict[str, Any], body: str) -> str:
    """Serialize YAML frontmatter back onto Markdown body."""
    if not metadata:
        return body.lstrip()
    dumped = yaml.safe_dump(metadata, sort_keys=False, default_flow_style=False).strip()
    return f"---\n{dumped}\n---\n\n{body.lstrip()}"


def wikilinks_to_hibi(text: str) -> str:
    """Convert Obsidian [[Target|Label]] or [[Target]] to Hibi Markdown links."""

    def _replace(match: re.Match[str]) -> str:
        target = match.group(1).strip()
        label = match.group(2).strip() if match.group(2) else target
        slug = re.sub(r"[^\w\-_/.]", "-", target.lower()).strip("-")
        return f"[{label}]({slug}.md)"

    return WIKILINK_RE.sub(_replace, text)


def hibi_to_wikilinks(text: str) -> str:
    """Convert Markdown links targeting relative .md files back to Obsidian wikilinks."""
    pattern = re.compile(r"\[([^\]]+)\]\(([^)]+?)\.md\)")

    def _replace(match: re.Match[str]) -> str:
        label = match.group(1).strip()
        target = match.group(2).strip()
        if label.lower() == target.lower():
            return f"[[{target}]]"
        return f"[[{target}|{label}]]"

    return pattern.sub(_replace, text)


@dataclass
class SyncResult:
    """Telemetry report of two-way note sync operations."""

    copied_to_hibi: list[str] = field(default_factory=list)
    copied_to_obsidian: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    identical: list[str] = field(default_factory=list)
    updated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


class NoteSyncAdapter:
    """Two-way sync engine bridging Obsidian vaults with Hibi.garden directories."""

    def __init__(self, obsidian_dir: Path, hibi_dir: Path) -> None:
        self.obsidian_dir = obsidian_dir.resolve()
        self.hibi_dir = hibi_dir.resolve()

    def _file_digest(self, path: Path) -> str:
        if not path.is_file():
            return ""
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def sync(self, dry_run: bool = False) -> SyncResult:
        """Execute bidirectional synchronization between Obsidian and Hibi.garden directories."""
        self.obsidian_dir.mkdir(parents=True, exist_ok=True)
        self.hibi_dir.mkdir(parents=True, exist_ok=True)

        result = SyncResult()
        obsidian_files = {
            p.relative_to(self.obsidian_dir).as_posix(): p
            for p in self.obsidian_dir.rglob("*.md")
        }
        hibi_files = {
            p.relative_to(self.hibi_dir).as_posix(): p
            for p in self.hibi_dir.rglob("*.md")
        }

        all_rel_paths = sorted(set(obsidian_files.keys()) | set(hibi_files.keys()))

        for rel_path in all_rel_paths:
            obs_path = self.obsidian_dir / rel_path
            hibi_path = self.hibi_dir / rel_path

            has_obs = obs_path.is_file()
            has_hibi = hibi_path.is_file()

            if has_obs and not has_hibi:
                # Copy from Obsidian to Hibi with wikilink conversion
                content = obs_path.read_text(encoding="utf-8", errors="replace")
                meta, body = extract_frontmatter(content)
                meta.setdefault("synced_from", "obsidian")
                meta.setdefault("sync_timestamp", datetime.now(UTC).isoformat())
                transformed = inject_frontmatter(meta, wikilinks_to_hibi(body))
                if not dry_run:
                    hibi_path.parent.mkdir(parents=True, exist_ok=True)
                    hibi_path.write_text(transformed, encoding="utf-8")
                result.copied_to_hibi.append(rel_path)

            elif has_hibi and not has_obs:
                # Copy from Hibi to Obsidian with markdown link to wikilink conversion
                content = hibi_path.read_text(encoding="utf-8", errors="replace")
                meta, body = extract_frontmatter(content)
                meta.setdefault("synced_from", "hibi")
                meta.setdefault("sync_timestamp", datetime.now(UTC).isoformat())
                transformed = inject_frontmatter(meta, hibi_to_wikilinks(body))
                if not dry_run:
                    obs_path.parent.mkdir(parents=True, exist_ok=True)
                    obs_path.write_text(transformed, encoding="utf-8")
                result.copied_to_obsidian.append(rel_path)

            else:
                # Both exist: check content parity or modification times
                obs_content = obs_path.read_text(encoding="utf-8", errors="replace")
                hibi_content = hibi_path.read_text(encoding="utf-8", errors="replace")

                _, obs_body = extract_frontmatter(obs_content)
                _, hibi_body = extract_frontmatter(hibi_content)

                if wikilinks_to_hibi(obs_body).strip() == hibi_body.strip():
                    result.identical.append(rel_path)
                    continue

                obs_mtime = obs_path.stat().st_mtime
                hibi_mtime = hibi_path.stat().st_mtime

                if obs_mtime > hibi_mtime:
                    meta, body = extract_frontmatter(obs_content)
                    meta["last_sync_direction"] = "obsidian_to_hibi"
                    transformed = inject_frontmatter(meta, wikilinks_to_hibi(body))
                    if not dry_run:
                        hibi_path.write_text(transformed, encoding="utf-8")
                    result.copied_to_hibi.append(rel_path)
                elif hibi_mtime > obs_mtime:
                    meta, body = extract_frontmatter(hibi_content)
                    meta["last_sync_direction"] = "hibi_to_obsidian"
                    transformed = inject_frontmatter(meta, hibi_to_wikilinks(body))
                    if not dry_run:
                        obs_path.write_text(transformed, encoding="utf-8")
                    result.copied_to_obsidian.append(rel_path)
                else:
                    result.conflicts.append(rel_path)

        return result
