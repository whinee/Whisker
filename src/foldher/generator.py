from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .collision import assert_no_collisions
from .parser import FeatureFlagParser
from .schema import FoldHerNode, FoldHerProjectTemplate


def interpolate_text(text: str, eval_ctx: dict[str, Any]) -> str:
    """Interpolate variables, metadata, features, and shorthand tokens into text."""
    if not text:
        return ""
    result = text
    variables: dict[str, Any] = eval_ctx.get("variables", {})
    metadata: dict[str, Any] = eval_ctx.get("metadata", {})
    features: dict[str, Any] = eval_ctx.get("features", {})

    # Shorthand aliases for project_name and slug (FOLD-010)
    p_name = str(variables.get("project_name") or metadata.get("name") or "")
    p_slug = str(
        variables.get("slug")
        or variables.get("project_slug")
        or metadata.get("slug")
        or ""
    )

    shorthands: dict[str, str] = {
        "project_name": p_name,
        "slug": p_slug,
        "project_slug": p_slug,
    }
    for key, val in shorthands.items():
        result = result.replace(f"{{{{ {key} }}}}", val)
        result = result.replace(f"{{{{{key}}}}}", val)

    for k, v in variables.items():
        v_str = str(v)
        result = result.replace(f"{{{{ variables.{k} }}}}", v_str)
        result = result.replace(f"{{{{variables.{k}}}}}", v_str)
        result = result.replace(f"{{{{ {k} }}}}", v_str)
        result = result.replace(f"{{{{{k}}}}}", v_str)

    for k, v in metadata.items():
        v_str = str(v)
        result = result.replace(f"{{{{ metadata.{k} }}}}", v_str)
        result = result.replace(f"{{{{metadata.{k}}}}}", v_str)
        result = result.replace(f"{{{{ {k} }}}}", v_str)
        result = result.replace(f"{{{{{k}}}}}", v_str)

    for k, v in features.items():
        v_str = str(v)
        result = result.replace(f"{{{{ features.{k} }}}}", v_str)
        result = result.replace(f"{{{{features.{k}}}}}", v_str)

    return result


class GeneratorEngine:
    """Filesystem generator producing directory trees, preserving dotfiles, and managing transactional rollback."""

    @staticmethod
    def safe_child(parent_dir: Path, name: str) -> Path:
        """Validate that child path stays strictly within parent directory."""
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
    def materialize_nodes(
        cls,
        nodes: list[FoldHerNode],
        parent_dir: Path,
        eval_ctx: dict[str, Any],
        journal: list[Path],
        root_dir: Path | None = None,
    ) -> None:
        target_root = (root_dir or parent_dir).resolve()
        for node in nodes:
            node_name = interpolate_text(node.name, eval_ctx)
            current_path = cls.safe_child(parent_dir, node_name)

            if node.type == "directory":
                is_new = not current_path.exists()
                current_path.mkdir(parents=True, exist_ok=True)
                if is_new:
                    journal.append(current_path)

                perm_mode = int(node.permissions, 8) if node.permissions else 0o755
                os.chmod(current_path, perm_mode)

                if node.children:
                    cls.materialize_nodes(
                        node.children,
                        current_path,
                        eval_ctx,
                        journal,
                        root_dir=target_root,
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
                        content = interpolate_text(content, eval_ctx)
                elif node.template_type in ("mustache", "raw"):
                    content = interpolate_text(content, eval_ctx)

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
                target_path = Path(node.target)
                if target_path.is_absolute():
                    resolved_target = target_path.resolve()
                else:
                    resolved_target = (current_path.parent / target_path).resolve()

                if not resolved_target.is_relative_to(target_root):
                    raise ValueError(
                        f"Symlink target escapes target directory: {node.target!r}"
                    )
                current_path.symlink_to(node.target)
                journal.append(current_path)

    @classmethod
    def scaffold(
        cls,
        template: FoldHerProjectTemplate,
        target_dir: Path | str,
        feature_overrides: dict[str, bool] | None = None,
        variable_values: dict[str, Any] | None = None,
        overwrite: bool = False,
    ) -> list[Path]:
        target = Path(target_dir).resolve()
        assert_no_collisions(
            template,
            target,
            overwrite=overwrite,
            feature_overrides=feature_overrides,
            variable_values=variable_values,
        )

        eval_ctx = FeatureFlagParser.build_eval_context(
            template, feature_overrides, variable_values
        )
        pruned_tree = FeatureFlagParser.prune_nodes(template.tree, eval_ctx)

        journal: list[Path] = []
        try:
            target.mkdir(parents=True, exist_ok=True)
            cls.materialize_nodes(
                pruned_tree, target, eval_ctx, journal, root_dir=target
            )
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


generate_tree = GeneratorEngine.scaffold
scaffold = GeneratorEngine.scaffold
