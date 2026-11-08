"""Lightweight, deterministic YAML configuration pipeline with recursive dictionary merging."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

SEMANTIC_EXTENSIONS = (".const.yaml", ".schema.yaml", ".env.yaml")


def deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    """
    Recursively merge overlay dictionary into base dictionary.

    Returns a new merged dictionary without mutating inputs.
    Values in overlay override scalars or lists in base; dictionaries are merged recursively.
    """
    result = dict(base)
    for key, value in overlay.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_semantic_yaml(file_path: Path | str) -> dict[str, Any]:
    """Load and parse a single YAML configuration file."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Configuration file not found: {path}")
    content = path.read_text(encoding="utf-8")
    loaded = yaml.safe_load(content)
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise TypeError(
            f"Expected dictionary at root of {path}, got {type(loaded).__name__}"
        )
    return loaded


def merge_semantic_configs(*paths: Path | str) -> dict[str, Any]:
    """Load and recursively merge multiple semantic YAML configuration files in sequence."""
    merged: dict[str, Any] = {}
    for p in paths:
        loaded = load_semantic_yaml(p)
        merged = deep_merge(merged, loaded)
    return merged


def ingest_directory(
    directory: Path | str,
    extensions: tuple[str, ...] = SEMANTIC_EXTENSIONS,
) -> dict[str, Any]:
    """
    Discover all configuration files matching multi-part semantic extensions and merge them recursively.

    Files are sorted deterministically by path name before merging.
    """
    dir_path = Path(directory)
    if not dir_path.is_dir():
        raise NotADirectoryError(f"Directory not found: {dir_path}")

    matching_files: list[Path] = []
    for item in sorted(dir_path.rglob("*")):
        if item.is_file():
            name = item.name
            if any(name.endswith(ext) for ext in extensions):
                matching_files.append(item)

    merged: dict[str, Any] = {}
    for f in matching_files:
        loaded = load_semantic_yaml(f)
        merged = deep_merge(merged, loaded)
    return merged
