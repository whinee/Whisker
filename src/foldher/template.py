from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .schema import (
    FoldHerFeature,
    FoldHerHooks,
    FoldHerMetadata,
    FoldHerNode,
    FoldHerPreset,
    FoldHerProjectTemplate,
    FoldHerVariable,
)


class TemplateInheritanceEngine:
    """Template inheritance engine allowing child templates to extend and override parents."""

    @classmethod
    def merge_node_trees(
        cls,
        parent_nodes: list[FoldHerNode],
        child_nodes: list[FoldHerNode],
    ) -> list[FoldHerNode]:
        parent_map: dict[str, FoldHerNode] = {n.name: n for n in parent_nodes}
        merged: list[FoldHerNode] = []

        for child_node in child_nodes:
            if child_node.name in parent_map:
                p_node = parent_map.pop(child_node.name)
                if p_node.type == "directory" and child_node.type == "directory":
                    merged_children = cls.merge_node_trees(
                        p_node.children or [], child_node.children or []
                    )
                    merged.append(
                        child_node.model_copy(update={"children": merged_children})
                    )
                else:
                    merged.append(child_node.model_copy())
            else:
                merged.append(child_node.model_copy())

        # Retain parent nodes not overridden or shadowed by child
        for p_node in parent_map.values():
            merged.append(p_node.model_copy())

        return merged

    @classmethod
    def extend_template(
        cls,
        parent: FoldHerProjectTemplate,
        child: FoldHerProjectTemplate | dict[str, Any],
    ) -> FoldHerProjectTemplate:
        """Merge a child template onto a parent template, creating an inherited derivative."""
        if isinstance(child, dict):
            child_tmpl = FoldHerProjectTemplate.model_validate(child)
        else:
            child_tmpl = child

        # Merge Metadata
        merged_tags = list(
            dict.fromkeys(parent.metadata.tags + child_tmpl.metadata.tags)
        )
        merged_meta = FoldHerMetadata(
            name=child_tmpl.metadata.name or parent.metadata.name,
            slug=child_tmpl.metadata.slug or parent.metadata.slug,
            description=child_tmpl.metadata.description or parent.metadata.description,
            version=child_tmpl.metadata.version or parent.metadata.version,
            author=child_tmpl.metadata.author or parent.metadata.author,
            tags=merged_tags,
        )

        # Merge Variables
        merged_variables: dict[str, FoldHerVariable] = dict(parent.variables)
        merged_variables.update(child_tmpl.variables)

        # Merge Features
        merged_features: dict[str, FoldHerFeature] = dict(parent.features)
        merged_features.update(child_tmpl.features)

        # Merge Presets
        merged_presets: dict[str, FoldHerPreset] = dict(parent.presets)
        for preset_name, c_preset in child_tmpl.presets.items():
            if preset_name in merged_presets:
                p_preset = merged_presets[preset_name]
                merged_features_ov = dict(p_preset.feature_overrides)
                merged_features_ov.update(c_preset.feature_overrides)
                merged_var_defs = dict(p_preset.variable_defaults)
                merged_var_defs.update(c_preset.variable_defaults)
                merged_presets[preset_name] = FoldHerPreset(
                    name=c_preset.name or p_preset.name,
                    description=c_preset.description or p_preset.description,
                    feature_overrides=merged_features_ov,
                    variable_defaults=merged_var_defs,
                )
            else:
                merged_presets[preset_name] = c_preset

        # Merge Hooks
        parent_hooks = parent.hooks or FoldHerHooks()
        child_hooks = child_tmpl.hooks or FoldHerHooks()
        merged_hooks = FoldHerHooks(
            pre_init=list(dict.fromkeys(parent_hooks.pre_init + child_hooks.pre_init)),
            post_init=list(
                dict.fromkeys(parent_hooks.post_init + child_hooks.post_init)
            ),
        )

        # Merge Tree
        merged_tree = cls.merge_node_trees(parent.tree, child_tmpl.tree)

        return FoldHerProjectTemplate(
            schema_version="1.0.0",
            metadata=merged_meta,
            variables=merged_variables,
            features=merged_features,
            presets=merged_presets,
            hooks=merged_hooks,
            tree=merged_tree,
        )

    @classmethod
    def load_and_resolve(
        cls,
        template_input: Path | str | dict[str, Any] | FoldHerProjectTemplate,
        template_dir: Path | str | None = None,
        visited_templates: set[str] | None = None,
        _stack: list[str] | None = None,
    ) -> FoldHerProjectTemplate:
        """Load template and recursively resolve inheritance if 'extends' is defined."""
        visited = set(visited_templates) if visited_templates is not None else set()
        stack = list(_stack) if _stack is not None else []

        source_path: Path | None = None
        if isinstance(template_input, FoldHerProjectTemplate):
            tmpl = template_input
        elif isinstance(template_input, dict):
            tmpl = FoldHerProjectTemplate.model_validate(template_input)
        else:
            path = Path(template_input)
            if path.exists() and path.is_file():
                source_path = path.resolve()
                tmpl = FoldHerProjectTemplate.model_validate(
                    json.loads(path.read_text(encoding="utf-8"))
                )
            else:
                tmpl = FoldHerProjectTemplate.model_validate(
                    json.loads(str(template_input))
                )

        name = (
            tmpl.metadata.name
            or tmpl.metadata.slug
            or (source_path.stem if source_path else "template")
        )
        ident_keys = {name}
        if tmpl.metadata.slug:
            ident_keys.add(tmpl.metadata.slug)
        if tmpl.metadata.name:
            ident_keys.add(tmpl.metadata.name)
        if source_path:
            ident_keys.add(str(source_path))
            ident_keys.add(str(source_path.resolve()))
            ident_keys.add(source_path.name)
            ident_keys.add(source_path.stem)

        # Check for circular inheritance
        if any(k in visited for k in ident_keys):
            matching_name = next(
                (s for s in stack if s in ident_keys or s == name), name
            )
            cycle_path = " -> ".join(stack + [matching_name])
            raise ValueError(
                f"Circular template inheritance detected: {cycle_path}"
            )

        visited.update(ident_keys)
        stack.append(name)

        if not tmpl.extends:
            return tmpl

        # Check self-extension before locating parent
        parent_ref = tmpl.extends
        if parent_ref in ident_keys:
            cycle_path = f"{name} -> {name}"
            raise ValueError(
                f"Circular template inheritance detected: {cycle_path}"
            )

        # Locate parent
        parent_path: Path | None = None
        if Path(parent_ref).exists() and Path(parent_ref).is_file():
            parent_path = Path(parent_ref).resolve()
        elif template_dir and (Path(template_dir) / parent_ref).is_file():
            parent_path = (Path(template_dir) / parent_ref).resolve()
        elif template_dir and (Path(template_dir) / f"{parent_ref}.json").is_file():
            parent_path = (Path(template_dir) / f"{parent_ref}.json").resolve()

        if parent_path and source_path and parent_path == source_path:
            cycle_path = f"{name} -> {name}"
            raise ValueError(
                f"Circular template inheritance detected: {cycle_path}"
            )

        if parent_path and parent_path.exists():
            parent_tmpl = cls.load_and_resolve(
                parent_path,
                template_dir=template_dir,
                visited_templates=visited,
                _stack=stack,
            )
            return cls.extend_template(parent_tmpl, tmpl)

        raise FileNotFoundError(
            f"Parent template '{parent_ref}' specified in 'extends' not found"
        )


extend_template = TemplateInheritanceEngine.extend_template
load_and_resolve = TemplateInheritanceEngine.load_and_resolve
