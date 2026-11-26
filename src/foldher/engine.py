from __future__ import annotations

import ast
import io
import json
import os
import re
import stat
import zipfile
from pathlib import Path
from typing import Any

import yaml

from .schema import (
    FoldHerMetadata,
    FoldHerNode,
    FoldHerProjectTemplate,
)


def _natural_key(k: Any) -> tuple[int, str]:
    s = str(k).strip()
    m = re.match(r"^(\d+)", s)
    if m:
        return (int(m.group(1)), s)
    return (999999, s)


class SafeASTEvaluator:
    """Safe AST condition evaluator restricted to boolean logic, comparisons, and membership tests."""

    def __init__(self, context: dict[str, Any]):
        self.context = context

    def evaluate(self, expr_str: str) -> bool:
        if not expr_str or not expr_str.strip():
            return True
        tree = ast.parse(expr_str.strip(), mode="eval")
        result = self._eval_node(tree.body)
        return bool(result)

    def _eval_node(self, node: ast.AST) -> Any:
        if isinstance(node, ast.Expression):
            return self._eval_node(node.body)

        if isinstance(node, ast.Constant):
            return node.value

        if isinstance(node, ast.Name):
            if node.id in self.context:
                return self.context[node.id]
            if (
                "features" in self.context
                and isinstance(self.context["features"], dict)
                and node.id in self.context["features"]
            ):
                return self.context["features"][node.id]
            if (
                "variables" in self.context
                and isinstance(self.context["variables"], dict)
                and node.id in self.context["variables"]
            ):
                return self.context["variables"][node.id]
            return None

        if isinstance(node, ast.Attribute):
            val = self._eval_node(node.value)
            if isinstance(val, dict):
                return val.get(node.attr)
            return getattr(val, node.attr, None)

        if isinstance(node, ast.Subscript):
            val = self._eval_node(node.value)
            slice_val = self._eval_node(node.slice)
            if isinstance(val, (dict, list, tuple)):
                try:
                    return val[slice_val]
                except (KeyError, IndexError, TypeError):
                    return None
            return None

        if isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.Not):
                return not self._eval_node(node.operand)
            if isinstance(node.op, ast.USub):
                return -self._eval_node(node.operand)
            if isinstance(node.op, ast.UAdd):
                return +self._eval_node(node.operand)
            raise ValueError(f"Unsupported unary operator: {type(node.op).__name__}")

        if isinstance(node, ast.BoolOp):
            if isinstance(node.op, ast.And):
                for val in node.values:
                    if not self._eval_node(val):
                        return False
                return True
            if isinstance(node.op, ast.Or):
                for val in node.values:
                    if self._eval_node(val):
                        return True
                return False
            raise ValueError(f"Unsupported boolean operator: {type(node.op).__name__}")

        if isinstance(node, ast.Compare):
            left = self._eval_node(node.left)
            for op, comparator in zip(node.ops, node.comparators):
                right = self._eval_node(comparator)
                if isinstance(op, ast.Eq):
                    matched = left == right
                elif isinstance(op, ast.NotEq):
                    matched = left != right
                elif isinstance(op, ast.Lt):
                    matched = left < right
                elif isinstance(op, ast.LtE):
                    matched = left <= right
                elif isinstance(op, ast.Gt):
                    matched = left > right
                elif isinstance(op, ast.GtE):
                    matched = left >= right
                elif isinstance(op, ast.In):
                    matched = left in right if right is not None else False
                elif isinstance(op, ast.NotIn):
                    matched = left not in right if right is not None else True
                else:
                    raise TypeError(
                        f"Unsupported comparison operator: {type(op).__name__}"
                    )
                if not matched:
                    return False
                left = right
            return True

        if isinstance(node, (ast.List, ast.Tuple)):
            return [self._eval_node(elt) for elt in node.elts]

        raise ValueError(f"Unsupported AST node type: {type(node).__name__}")


class DeclarativeHierarchyEngine:
    """Core declarative hierarchy and templating engine for FoldHer."""

    @staticmethod
    def build_eval_context(
        template: FoldHerProjectTemplate,
        feature_overrides: dict[str, bool] | None = None,
        variable_values: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        features: dict[str, bool] = {k: v.default for k, v in template.features.items()}
        if feature_overrides:
            features.update(feature_overrides)

        variables: dict[str, Any] = {
            k: v.default for k, v in template.variables.items()
        }
        if variable_values:
            variables.update(variable_values)

        return {
            "features": features,
            "variables": variables,
            "metadata": template.metadata.model_dump(),
        }

    @classmethod
    def prune_nodes(
        cls, nodes: list[FoldHerNode], eval_ctx: dict[str, Any]
    ) -> list[FoldHerNode]:
        evaluator = SafeASTEvaluator(eval_ctx)
        retained: list[FoldHerNode] = []

        for node in nodes:
            # Rule 1: Inherited Discard
            if node.when and not evaluator.evaluate(node.when):
                continue

            if node.type == "directory":
                pruned_children: list[FoldHerNode] = []
                if node.children:
                    pruned_children = cls.prune_nodes(node.children, eval_ctx)

                # Rule 2: Dynamic Pruning
                if node.clean_empty and not pruned_children:
                    continue

                # Rule 3: Git Hygiene Automation (empty leaf directories get .gitkeep)
                has_files = any(child.type == "file" for child in pruned_children)
                if not has_files and (node.git_keep or not pruned_children):
                    gitkeep_node = FoldHerNode(
                        name=".gitkeep",
                        type="file",
                        permissions="0644",
                        content="",
                    )
                    pruned_children.append(gitkeep_node)

                node_copy = node.model_copy(update={"children": pruned_children})
                retained.append(node_copy)
            else:
                retained.append(node.model_copy())

        return retained

    @classmethod
    def scaffold(
        cls,
        template: FoldHerProjectTemplate,
        target_dir: Path | str,
        feature_overrides: dict[str, bool] | None = None,
        variable_values: dict[str, Any] | None = None,
    ) -> list[Path]:
        target = Path(target_dir).resolve()
        eval_ctx = cls.build_eval_context(template, feature_overrides, variable_values)
        pruned_tree = cls.prune_nodes(template.tree, eval_ctx)

        journal: list[Path] = []
        try:
            target.mkdir(parents=True, exist_ok=True)
            cls._materialize_nodes(pruned_tree, target, eval_ctx, journal)
            return journal
        except Exception:
            # Atomic Rollback Protocol: clean up all created entries in reverse order
            for path in reversed(journal):
                try:
                    if path.is_file() or path.is_symlink():
                        path.unlink(missing_ok=True)
                    elif path.is_dir() and not any(path.iterdir()):
                        path.rmdir()
                except OSError:
                    pass
            raise

    @staticmethod
    def _safe_child(parent_dir: Path, name: str) -> Path:
        """Return parent_dir/name only if name is one plain component inside parent_dir."""
        if (
            not name
            or name in (".", "..")
            or "/" in name
            or "\\" in name
            or Path(name).is_absolute()
        ):
            raise ValueError(f"Unsafe node name: {name!r}")
        child = parent_dir / name
        if not child.resolve().is_relative_to(parent_dir.resolve()):
            raise ValueError(f"Node path escapes target directory: {name!r}")
        return child

    @classmethod
    def _materialize_nodes(
        cls,
        nodes: list[FoldHerNode],
        parent_dir: Path,
        eval_ctx: dict[str, Any],
        journal: list[Path],
    ) -> None:
        for node in nodes:
            node_name = cls._interpolate(node.name, eval_ctx)
            current_path = cls._safe_child(parent_dir, node_name)

            if node.type == "directory":
                is_new = not current_path.exists()
                current_path.mkdir(parents=True, exist_ok=True)
                if is_new:
                    journal.append(current_path)

                perm_mode = int(node.permissions, 8) if node.permissions else 0o755
                os.chmod(current_path, perm_mode)

                if node.children:
                    cls._materialize_nodes(
                        node.children, current_path, eval_ctx, journal
                    )

            elif node.type == "file":
                content = node.content or ""
                if node.template_type == "jinja2":
                    try:
                        import jinja2

                        template_obj = jinja2.Template(content)
                        content = template_obj.render(
                            **eval_ctx, **eval_ctx.get("variables", {})
                        )
                    except (ImportError, jinja2.TemplateError, TypeError, ValueError):
                        content = cls._interpolate(content, eval_ctx)
                elif node.template_type in ("mustache", "raw"):
                    content = cls._interpolate(content, eval_ctx)

                current_path.write_text(content, encoding="utf-8")
                journal.append(current_path)

                if node.executable:
                    perm_mode = 0o755
                elif node.permissions:
                    perm_mode = int(node.permissions, 8)
                else:
                    perm_mode = 0o644
                os.chmod(current_path, perm_mode)

            elif node.type == "symlink":
                if not node.target:
                    raise ValueError(f"Symlink node {node.name!r} requires a target")
                current_path.symlink_to(node.target)
                journal.append(current_path)

    @classmethod
    def generate_zip(
        cls,
        template: FoldHerProjectTemplate,
        feature_overrides: dict[str, bool] | None = None,
        variable_values: dict[str, Any] | None = None,
        root_dir: str | None = None,
    ) -> bytes:
        eval_ctx = cls.build_eval_context(template, feature_overrides, variable_values)
        pruned_tree = cls.prune_nodes(template.tree, eval_ctx)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            cls._write_zip_nodes(zf, pruned_tree, eval_ctx, root_dir or "")
        return buffer.getvalue()

    generate_bundle = generate_zip

    @classmethod
    def _write_zip_nodes(
        cls,
        zf: zipfile.ZipFile,
        nodes: list[FoldHerNode],
        eval_ctx: dict[str, Any],
        parent_path: str,
    ) -> None:
        for node in nodes:
            node_name = cls._interpolate(node.name, eval_ctx)
            rel_path = f"{parent_path}/{node_name}" if parent_path else node_name

            if node.type == "directory":
                dir_entry = rel_path.rstrip("/") + "/"
                zinfo = zipfile.ZipInfo(dir_entry)
                zinfo.create_system = 3
                perm = int(node.permissions, 8) if node.permissions else 0o755
                zinfo.external_attr = (stat.S_IFDIR | perm) << 16
                zf.writestr(zinfo, b"")

                if node.children:
                    cls._write_zip_nodes(zf, node.children, eval_ctx, rel_path)

            elif node.type == "file":
                zinfo = zipfile.ZipInfo(rel_path)
                zinfo.create_system = 3
                if node.executable:
                    perm = 0o755
                elif node.permissions:
                    perm = int(node.permissions, 8)
                else:
                    perm = 0o644
                zinfo.external_attr = (stat.S_IFREG | perm) << 16
                content = node.content or ""
                if node.template_type == "jinja2":
                    try:
                        import jinja2

                        template_obj = jinja2.Template(content)
                        content = template_obj.render(
                            **eval_ctx, **eval_ctx.get("variables", {})
                        )
                    except (ImportError, jinja2.TemplateError, TypeError, ValueError):
                        content = cls._interpolate(content, eval_ctx)
                elif node.template_type in ("mustache", "raw"):
                    content = cls._interpolate(content, eval_ctx)
                zf.writestr(zinfo, content.encode("utf-8"))

            elif node.type == "symlink":
                zinfo = zipfile.ZipInfo(rel_path)
                zinfo.create_system = 3
                zinfo.external_attr = (stat.S_IFLNK | 0o777) << 16
                zf.writestr(zinfo, (node.target or "").encode("utf-8"))

    @staticmethod
    def _interpolate(text: str, eval_ctx: dict[str, Any]) -> str:
        if not text:
            return ""
        result = text
        variables = eval_ctx.get("variables", {})
        metadata = eval_ctx.get("metadata", {})
        features = eval_ctx.get("features", {})
        for k, v in variables.items():
            result = result.replace(f"{{{{ variables.{k} }}}}", str(v))
            result = result.replace(f"{{{{variables.{k}}}}}", str(v))
            result = result.replace(f"{{{{{k}}}}}", str(v))
            result = result.replace(f"{{{{ {k} }}}}", str(v))
        for k, v in metadata.items():
            result = result.replace(f"{{{{ metadata.{k} }}}}", str(v))
            result = result.replace(f"{{{{metadata.{k}}}}}", str(v))
            result = result.replace(f"{{{{{k}}}}}", str(v))
            result = result.replace(f"{{{{ {k} }}}}", str(v))
        for k, v in features.items():
            result = result.replace(f"{{{{ features.{k} }}}}", str(v))
            result = result.replace(f"{{{{features.{k}}}}}", str(v))
        return result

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
        return yaml.dump(data, sort_keys=False)

    @classmethod
    def validate_schema(cls, data: dict[str, Any] | str) -> FoldHerProjectTemplate:
        if isinstance(data, str):
            parsed = json.loads(data)
        else:
            parsed = data
        return FoldHerProjectTemplate.model_validate(parsed)


FoldHerEngine = DeclarativeHierarchyEngine
generate_zip = DeclarativeHierarchyEngine.generate_zip
generate_bundle = DeclarativeHierarchyEngine.generate_bundle
