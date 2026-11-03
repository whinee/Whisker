from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

import yaml


class IndexPolicy:
    def __init__(self, path: Path) -> None:
        raw: dict[str, Any] = {}
        raw_bytes = b""
        if path.exists():
            raw_bytes = path.read_bytes()
            loaded = yaml.safe_load(raw_bytes) or {}
            if isinstance(loaded, dict):
                raw = loaded
        self.raw = raw
        self.version_hash = hashlib.sha256(raw_bytes).hexdigest()

    def excluded_path(self, corpus: str, relative_path: str) -> bool:
        section = self.raw.get("jdex" if corpus == "jdex" else "memory", {})
        if not isinstance(section, dict):
            section = {}
        path_segments = [
            seg for seg in relative_path.replace("\\", "/").split("/") if seg
        ]
        if any(seg.startswith(".") for seg in path_segments):
            return True

        normalized = relative_path.replace("\\", "/").strip("/")
        lowered = normalized.casefold()
        lowered_spaces = re.sub(r"[-_]+", " ", lowered)

        for prefix in section.get("exclude_prefixes", []) or []:
            prefix = str(prefix).replace("\\", "/").strip("/").casefold()
            if lowered == prefix or lowered.startswith(prefix + "/"):
                return True

        for term in section.get("exclude_path_terms", []) or []:
            term_str = str(term).casefold()
            term_spaces = re.sub(r"[-_]+", " ", term_str)
            if term_str in lowered or term_spaces in lowered_spaces:
                return True

        excluded_dirs = {
            str(name).casefold()
            for name in section.get("exclude_directory_names", []) or []
        }
        if any(
            part.casefold() in excluded_dirs for part in Path(normalized).parts[:-1]
        ):
            return True

        return False

    def excluded(
        self, corpus: str, relative_path: str, metadata: dict[str, Any]
    ) -> bool:
        # A note can explicitly opt out using YAML frontmatter: ai_index: false.
        if (
            metadata.get("ai_index") is False
            or str(metadata.get("ai_index", "")).casefold() == "false"
        ):
            return True
        status = metadata.get("status")
        if status in {"proposal", "needs-review"} or str(status).casefold() in {
            "proposal",
            "needs-review",
        }:
            return True
        normalized = relative_path.replace("\\", "/").strip("/")
        if relative_path.startswith("inbox/") or normalized.startswith("inbox/"):
            return True
        return self.excluded_path(corpus, relative_path)
