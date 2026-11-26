from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

from .schema import FoldHerMetadata, FoldHerNode, FoldHerProjectTemplate

EXCLUDED_IMPORT_NAMES = {
    ".git",
    "__pycache__",
    ".venv",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    ".tox",
    ".DS_Store",
}


def _natural_key(k: Any) -> tuple[int, str]:
    s = str(k).strip()
    m = re.match(r"^(\d+)", s)
    if m:
        return (int(m.group(1)), s)
    return (999999, s)


class ExporterEngine:
    """Format compatibility translator for JDaml YAML and importer for existing folder structures."""

    @classmethod
    def import_jdaml(cls, yaml_content: str | dict[str, Any]) -> FoldHerProjectTemplate:
        if isinstance(yaml_content, str):
            data = yaml.safe_load(yaml_content)
        else:
            data = yaml_content

        if not isinstance(data, dict):
            raise TypeError("JDaml content must be a dictionary")

        areas = data.get("areas", {})
        if not isinstance(areas, dict):
            raise TypeError("JDaml areas must be a dictionary")

        tree_nodes: list[FoldHerNode] = []

        for area_key, area_data in sorted(
            areas.items(), key=lambda x: _natural_key(x[0])
        ):
            area_str = str(area_key).strip()
            if area_str.startswith("_"):
                continue
            if not isinstance(area_data, dict):
                continue
            area_name = area_data.get("name", f"Area {area_str}")

            m_range = re.match(r"^(\d+)-(\d+)$", area_str)
            if m_range:
                start_int = int(m_range.group(1))
                end_int = int(m_range.group(2))
                area_base: int | None = start_int // 10
                area_folder = f"{start_int:02d}-{end_int:02d} {area_name}"
            elif area_str.isdigit():
                a_int = int(area_str)
                start_int = a_int * 10
                end_int = start_int + 9
                area_base = a_int
                area_folder = f"{start_int:02d}-{end_int:02d} {area_name}"
            else:
                area_base = None
                area_folder = f"{area_str} {area_name}"

            categories = area_data.get("categories", {})
            cat_nodes: list[FoldHerNode] = []

            if isinstance(categories, dict):
                for cat_key, cat_data in sorted(
                    categories.items(), key=lambda x: _natural_key(x[0])
                ):
                    cat_str = str(cat_key).strip()
                    if cat_str.startswith("_"):
                        continue
                    if not isinstance(cat_data, dict):
                        continue
                    cat_name = cat_data.get("name", f"Category {cat_str}")

                    if cat_str.isdigit():
                        c_int = int(cat_str)
                        if area_base is not None:
                            if (area_base * 10) <= c_int <= (area_base * 10 + 9):
                                full_cat_prefix = f"{c_int:02d}"
                            else:
                                full_cat_prefix = f"{(area_base * 10) + c_int:02d}"
                        else:
                            full_cat_prefix = f"{c_int:02d}"
                        cat_folder = f"{full_cat_prefix} {cat_name}"
                    else:
                        full_cat_prefix = cat_str
                        cat_folder = f"{cat_str} {cat_name}"

                    items = cat_data.get("items", {})
                    item_nodes: list[FoldHerNode] = []

                    if isinstance(items, dict):
                        for item_key, item_data in sorted(
                            items.items(), key=lambda x: _natural_key(x[0])
                        ):
                            item_str = str(item_key).strip()
                            if item_str.startswith("_"):
                                continue
                            if isinstance(item_data, dict):
                                item_name = item_data.get("name", f"Item {item_str}")
                            else:
                                item_name = str(item_data)
                            item_folder = f"{full_cat_prefix}.{item_str} {item_name}"
                            item_nodes.append(
                                FoldHerNode(
                                    name=item_folder,
                                    type="directory",
                                    git_keep=True,
                                    metadata={"original_key": item_str},
                                )
                            )

                    cat_nodes.append(
                        FoldHerNode(
                            name=cat_folder,
                            type="directory",
                            children=item_nodes,
                            git_keep=True,
                            metadata={"original_key": cat_str},
                        )
                    )

            tree_nodes.append(
                FoldHerNode(
                    name=area_folder,
                    type="directory",
                    children=cat_nodes,
                    git_keep=True,
                    metadata={"original_key": area_str},
                )
            )

        metadata = FoldHerMetadata(
            name="Imported JHdS Structure",
            slug="imported-jhds",
            description="Imported from Johnny.Decimal / JHdS schema.",
            version="1.0.0",
            tags=["jdaml", "jhds"],
        )
        return FoldHerProjectTemplate(
            schema_version="1.0.0", metadata=metadata, tree=tree_nodes
        )

    @classmethod
    def export_jdaml(cls, template: FoldHerProjectTemplate) -> dict[str, Any]:
        """Export template tree to JDaml dictionary preserving original numbers, keys, and names."""
        areas_dict: dict[str, Any] = {}
        for a_idx, area_node in enumerate(template.tree):
            orig_area_key = (
                area_node.metadata.get("original_key") if area_node.metadata else None
            )
            m_range = re.match(r"^(\d+)-(\d+)\s+(.+)$", area_node.name)
            if m_range:
                start_val = int(m_range.group(1))
                clean_area_name = m_range.group(3).strip()
                area_key = (
                    str(orig_area_key)
                    if orig_area_key is not None
                    else str(start_val // 10)
                )
            else:
                m_single = re.match(r"^(\d+)\s+(.+)$", area_node.name)
                if m_single:
                    clean_area_name = m_single.group(2).strip()
                    area_key = (
                        str(orig_area_key)
                        if orig_area_key is not None
                        else m_single.group(1)
                    )
                else:
                    area_key = (
                        str(orig_area_key) if orig_area_key is not None else str(a_idx)
                    )
                    clean_area_name = area_node.name

            cats_dict: dict[str, Any] = {}
            if area_node.children:
                for c_idx, cat_node in enumerate(area_node.children):
                    if cat_node.name == ".gitkeep":
                        continue
                    orig_cat_key = (
                        cat_node.metadata.get("original_key")
                        if cat_node.metadata
                        else None
                    )
                    m_cat = re.match(r"^(\d+)\s+(.+)$", cat_node.name)
                    if m_cat:
                        full_cat = m_cat.group(1)
                        clean_cat_name = m_cat.group(2).strip()
                        if orig_cat_key is not None:
                            cat_key = str(orig_cat_key)
                        elif full_cat.isdigit() and area_key.isdigit():
                            cat_key = str(int(full_cat) % 10)
                        else:
                            cat_key = full_cat
                    else:
                        cat_key = (
                            str(orig_cat_key)
                            if orig_cat_key is not None
                            else str(c_idx)
                        )
                        clean_cat_name = cat_node.name

                    items_dict: dict[str, Any] = {}
                    if cat_node.children:
                        for i_idx, item_node in enumerate(cat_node.children):
                            if item_node.name == ".gitkeep":
                                continue
                            orig_item_key = (
                                item_node.metadata.get("original_key")
                                if item_node.metadata
                                else None
                            )
                            m_item = re.match(
                                r"^(?:[\w\d]+)\.(\S+)\s+(.+)$", item_node.name
                            )
                            if m_item:
                                item_key = (
                                    str(orig_item_key)
                                    if orig_item_key is not None
                                    else m_item.group(1)
                                )
                                clean_item_name = m_item.group(2).strip()
                            else:
                                m_item2 = re.match(
                                    r"^([\w\d]+)\s+(.+)$", item_node.name
                                )
                                if m_item2:
                                    item_key = (
                                        str(orig_item_key)
                                        if orig_item_key is not None
                                        else m_item2.group(1)
                                    )
                                    clean_item_name = m_item2.group(2).strip()
                                else:
                                    item_key = (
                                        str(orig_item_key)
                                        if orig_item_key is not None
                                        else str(10 + i_idx + 1)
                                    )
                                    clean_item_name = item_node.name

                            items_dict[item_key] = {"name": clean_item_name}

                    cats_dict[cat_key] = {"name": clean_cat_name, "items": items_dict}
            areas_dict[area_key] = {"name": clean_area_name, "categories": cats_dict}

        return {"areas": areas_dict}

    @classmethod
    def export_jdaml_yaml(cls, template: FoldHerProjectTemplate) -> str:
        data = cls.export_jdaml(template)
        dumped = yaml.dump(data, sort_keys=False)
        return str(dumped)

    @classmethod
    def import_folder_structure(
        cls,
        source_dir: Path | str,
        name: str = "Imported Project",
        slug: str | None = None,
        description: str = "Imported folder structure.",
        include_file_contents: bool = True,
        max_file_size_bytes: int = 131072,
    ) -> FoldHerProjectTemplate:
        """Scan and import an existing directory structure into a FoldHer JSON schema template (FOLD-012)."""
        src = Path(source_dir).resolve()
        if not src.exists() or not src.is_dir():
            raise ValueError(
                f"Source directory does not exist or is not a directory: {source_dir}"
            )

        computed_slug = slug or re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        if not computed_slug:
            computed_slug = "imported-project"

        def _scan_dir(current_dir: Path) -> list[FoldHerNode]:
            nodes: list[FoldHerNode] = []
            entries = sorted(
                current_dir.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())
            )
            for entry in entries:
                if entry.name in EXCLUDED_IMPORT_NAMES:
                    continue

                if entry.is_symlink():
                    target_link = os.readlink(entry)
                    nodes.append(
                        FoldHerNode(name=entry.name, type="symlink", target=target_link)
                    )
                elif entry.is_dir():
                    children = _scan_dir(entry)
                    nodes.append(
                        FoldHerNode(
                            name=entry.name,
                            type="directory",
                            children=children,
                            git_keep=len(children) == 0,
                        )
                    )
                elif entry.is_file():
                    content: str | None = None
                    if include_file_contents:
                        try:
                            if entry.stat().st_size <= max_file_size_bytes:
                                content = entry.read_text(encoding="utf-8")
                        except (UnicodeDecodeError, OSError):
                            content = None

                    is_executable = os.access(entry, os.X_OK)
                    st_mode = entry.stat().st_mode
                    mode_octal = oct(st_mode & 0o777)[2:].zfill(4)
                    permissions = f"0{mode_octal[-3:]}"

                    nodes.append(
                        FoldHerNode(
                            name=entry.name,
                            type="file",
                            content=content,
                            executable=is_executable,
                            permissions=(
                                permissions
                                if permissions != "0644" and not is_executable
                                else None
                            ),
                        )
                    )
            return nodes

        tree = _scan_dir(src)
        metadata = FoldHerMetadata(
            name=name,
            slug=computed_slug,
            description=description,
            version="1.0.0",
            tags=["imported"],
        )
        return FoldHerProjectTemplate(
            schema_version="1.0.0", metadata=metadata, tree=tree
        )


export_jdaml = ExporterEngine.export_jdaml
export_jdaml_yaml = ExporterEngine.export_jdaml_yaml
import_jdaml = ExporterEngine.import_jdaml
import_folder_structure = ExporterEngine.import_folder_structure
