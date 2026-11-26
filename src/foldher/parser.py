from __future__ import annotations

import ast
from typing import Any

from .schema import FoldHerNode, FoldHerProjectTemplate


class SafeASTEvaluator:
    """Safe AST condition evaluator restricted to boolean logic, comparisons, and membership tests."""

    def __init__(self, context: dict[str, Any]):
        self.context = context

    def evaluate(self, expr_str: str | None) -> bool:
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


class FeatureFlagParser:
    """Dynamic feature-flag subtree parser enabling and disabling optional directories and subtrees."""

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

        metadata_dict = template.metadata.model_dump()
        return {
            "features": features,
            "variables": variables,
            "metadata": metadata_dict,
            "project_name": variables.get("project_name") or metadata_dict.get("name"),
            "slug": variables.get("slug") or metadata_dict.get("slug"),
        }

    @classmethod
    def prune_nodes(
        cls,
        nodes: list[FoldHerNode],
        eval_ctx: dict[str, Any],
    ) -> list[FoldHerNode]:
        evaluator = SafeASTEvaluator(eval_ctx)
        retained: list[FoldHerNode] = []

        for node in nodes:
            # Rule 1: Inherited Discard (when condition evaluation)
            if node.when and not evaluator.evaluate(node.when):
                continue

            if node.type == "directory":
                pruned_children: list[FoldHerNode] = []
                if node.children:
                    pruned_children = cls.prune_nodes(node.children, eval_ctx)

                # Rule 2: Dynamic Pruning (clean_empty prunes directory if all children pruned)
                if node.clean_empty and not pruned_children:
                    continue

                # Rule 3: Git Hygiene (empty leaf directories get .gitkeep anchor)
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
    def parse_subtrees(
        cls,
        template: FoldHerProjectTemplate,
        feature_overrides: dict[str, bool] | None = None,
        variable_values: dict[str, Any] | None = None,
    ) -> list[FoldHerNode]:
        ctx = cls.build_eval_context(template, feature_overrides, variable_values)
        return cls.prune_nodes(template.tree, ctx)


SubtreeParser = FeatureFlagParser
build_eval_context = FeatureFlagParser.build_eval_context
prune_nodes = FeatureFlagParser.prune_nodes
