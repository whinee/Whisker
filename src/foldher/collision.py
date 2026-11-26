from __future__ import annotations

from pathlib import Path
from typing import Any

from .parser import FeatureFlagParser
from .schema import FoldHerNode, FoldHerProjectTemplate


class CollisionError(RuntimeError):
    """Raised when pre-flight collision detection finds existing paths and overwrite is disabled."""


class CollisionDetector:
    """Pre-flight collision detector preventing unintended overwrites of existing paths."""

    @classmethod
    def collect_target_paths(
        cls,
        nodes: list[FoldHerNode],
        parent_dir: Path,
        eval_ctx: dict[str, Any],
    ) -> list[Path]:
        from .generator import interpolate_text

        paths: list[Path] = []
        for node in nodes:
            name = interpolate_text(node.name, eval_ctx)
            current_path = parent_dir / name
            paths.append(current_path)
            if node.type == "directory" and node.children:
                paths.extend(
                    cls.collect_target_paths(node.children, current_path, eval_ctx)
                )
        return paths

    @classmethod
    def detect_collisions(
        cls,
        template: FoldHerProjectTemplate,
        target_dir: Path | str,
        feature_overrides: dict[str, bool] | None = None,
        variable_values: dict[str, Any] | None = None,
    ) -> list[Path]:
        target = Path(target_dir).resolve()
        eval_ctx = FeatureFlagParser.build_eval_context(
            template, feature_overrides, variable_values
        )
        pruned_nodes = FeatureFlagParser.prune_nodes(template.tree, eval_ctx)
        planned_paths = cls.collect_target_paths(pruned_nodes, target, eval_ctx)

        collisions: list[Path] = [p for p in planned_paths if p.exists()]
        return collisions

    @classmethod
    def assert_no_collisions(
        cls,
        template: FoldHerProjectTemplate,
        target_dir: Path | str,
        overwrite: bool = False,
        feature_overrides: dict[str, bool] | None = None,
        variable_values: dict[str, Any] | None = None,
    ) -> list[Path]:
        collisions = cls.detect_collisions(
            template,
            target_dir,
            feature_overrides=feature_overrides,
            variable_values=variable_values,
        )
        if collisions and not overwrite:
            collision_str = ", ".join(
                (
                    str(p.relative_to(Path(target_dir).resolve()))
                    if p.is_relative_to(Path(target_dir).resolve())
                    else str(p)
                )
                for p in collisions[:5]
            )
            if len(collisions) > 5:
                collision_str += f" and {len(collisions) - 5} more"
            raise CollisionError(
                f"Pre-flight collision detected: {len(collisions)} existing target path(s) would be overwritten in '{target_dir}': {collision_str}"
            )
        return collisions


detect_collisions = CollisionDetector.detect_collisions
assert_no_collisions = CollisionDetector.assert_no_collisions
