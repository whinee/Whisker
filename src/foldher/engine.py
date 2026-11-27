from __future__ import annotations

from pathlib import Path
from typing import Any

from .collision import CollisionDetector, assert_no_collisions, detect_collisions
from .export import (
    ExporterEngine,
    export_jdaml,
    export_jdaml_yaml,
    import_folder_structure,
    import_jdaml,
)
from .generator import GeneratorEngine, interpolate_text
from .parser import FeatureFlagParser, SafeASTEvaluator, build_eval_context, prune_nodes
from .schema import (
    FoldHerFeature,
    FoldHerHooks,
    FoldHerMetadata,
    FoldHerNode,
    FoldHerPreset,
    FoldHerProjectTemplate,
    FoldHerVariable,
    assert_kebab_case_directories,
    validate_directory_kebab_case,
    validate_template_schema,
)
from .template import TemplateInheritanceEngine, extend_template
from .zip import ZipPackager, generate_bundle, generate_zip, verify_zip_stream


class DeclarativeHierarchyEngine:
    """Core declarative hierarchy and templating engine for FoldHer."""

    build_eval_context = staticmethod(FeatureFlagParser.build_eval_context)
    prune_nodes = classmethod(
        lambda cls, nodes, ctx: FeatureFlagParser.prune_nodes(nodes, ctx)
    )
    _interpolate = staticmethod(interpolate_text)
    _safe_child = staticmethod(GeneratorEngine.safe_child)

    @classmethod
    def _materialize_nodes(
        cls,
        nodes: list[FoldHerNode],
        parent_dir: Path,
        eval_ctx: dict[str, Any],
        journal: list[Path],
        *args: Any,
        **kwargs: Any,
    ) -> None:
        GeneratorEngine.materialize_nodes(
            nodes, parent_dir, eval_ctx, journal, *args, **kwargs
        )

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

        eval_ctx = cls.build_eval_context(template, feature_overrides, variable_values)
        pruned_tree = cls.prune_nodes(template.tree, eval_ctx)

        journal: list[Path] = []
        try:
            target.mkdir(parents=True, exist_ok=True)
            cls._materialize_nodes(pruned_tree, target, eval_ctx, journal)
            return journal
        except Exception:
            for path in reversed(journal):
                try:
                    if path.is_file() or path.is_symlink():
                        path.unlink(missing_ok=True)
                    elif path.is_dir() and not any(path.iterdir()):
                        path.rmdir()
                except OSError:
                    pass
            raise

    generate_zip = classmethod(
        lambda cls, template, feature_overrides=None, variable_values=None, root_dir=None: ZipPackager.generate_zip(
            template, feature_overrides, variable_values, root_dir
        )
    )
    generate_bundle = generate_zip
    verify_zip_stream = staticmethod(verify_zip_stream)

    import_jdaml = classmethod(
        lambda cls, yaml_content: ExporterEngine.import_jdaml(yaml_content)
    )
    export_jdaml = classmethod(
        lambda cls, template: ExporterEngine.export_jdaml(template)
    )
    export_jdaml_yaml = classmethod(
        lambda cls, template: ExporterEngine.export_jdaml_yaml(template)
    )
    import_folder_structure = classmethod(
        lambda cls, source_dir, name="Imported Project", slug=None, description="Imported folder structure.": ExporterEngine.import_folder_structure(
            source_dir, name, slug, description
        )
    )

    validate_schema = staticmethod(validate_template_schema)
    extend_template = classmethod(
        lambda cls, parent, child: TemplateInheritanceEngine.extend_template(
            parent, child
        )
    )
    detect_collisions = classmethod(
        lambda cls, template, target_dir, feature_overrides=None, variable_values=None: CollisionDetector.detect_collisions(
            template, target_dir, feature_overrides, variable_values
        )
    )
    assert_no_collisions = classmethod(
        lambda cls, template, target_dir, overwrite=False, feature_overrides=None, variable_values=None: CollisionDetector.assert_no_collisions(
            template, target_dir, overwrite, feature_overrides, variable_values
        )
    )


FoldHerEngine = DeclarativeHierarchyEngine

__all__ = [
    "CollisionDetector",
    "DeclarativeHierarchyEngine",
    "ExporterEngine",
    "FeatureFlagParser",
    "FoldHerEngine",
    "FoldHerFeature",
    "FoldHerHooks",
    "FoldHerMetadata",
    "FoldHerNode",
    "FoldHerPreset",
    "FoldHerProjectTemplate",
    "FoldHerVariable",
    "GeneratorEngine",
    "SafeASTEvaluator",
    "TemplateInheritanceEngine",
    "ZipPackager",
    "assert_kebab_case_directories",
    "assert_no_collisions",
    "build_eval_context",
    "detect_collisions",
    "export_jdaml",
    "export_jdaml_yaml",
    "extend_template",
    "generate_bundle",
    "generate_zip",
    "import_folder_structure",
    "import_jdaml",
    "interpolate_text",
    "prune_nodes",
    "validate_directory_kebab_case",
    "validate_template_schema",
    "verify_zip_stream",
]
