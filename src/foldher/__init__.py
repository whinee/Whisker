"""FoldHer declarative folder hierarchy and templating engine."""

from .cli import discover_templates, main, run_cli, run_init
from .collision import (
    CollisionDetector,
    CollisionError,
    assert_no_collisions,
    detect_collisions,
)
from .engine import (
    DeclarativeHierarchyEngine,
    FoldHerEngine,
    generate_bundle,
    generate_zip,
)
from .export import (
    ExporterEngine,
    export_jdaml,
    export_jdaml_yaml,
    import_folder_structure,
    import_jdaml,
)
from .generator import GeneratorEngine, generate_tree, interpolate_text, scaffold
from .parser import (
    FeatureFlagParser,
    SafeASTEvaluator,
    SubtreeParser,
    build_eval_context,
    prune_nodes,
)
from .schema import (
    FoldHerFeature,
    FoldHerHooks,
    FoldHerMetadata,
    FoldHerNode,
    FoldHerPreset,
    FoldHerProjectTemplate,
    FoldHerVariable,
    assert_kebab_case_directories,
    load_schema_spec,
    validate_directory_kebab_case,
    validate_template_schema,
)
from .template import TemplateInheritanceEngine, extend_template, load_and_resolve
from .zip import ZipPackager, pack_zip, verify_zip_archive, verify_zip_stream

__all__ = [
    "CollisionDetector",
    "CollisionError",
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
    "SubtreeParser",
    "TemplateInheritanceEngine",
    "ZipPackager",
    "assert_kebab_case_directories",
    "assert_no_collisions",
    "build_eval_context",
    "detect_collisions",
    "discover_templates",
    "export_jdaml",
    "export_jdaml_yaml",
    "extend_template",
    "generate_bundle",
    "generate_tree",
    "generate_zip",
    "import_folder_structure",
    "import_jdaml",
    "interpolate_text",
    "load_and_resolve",
    "load_schema_spec",
    "main",
    "pack_zip",
    "prune_nodes",
    "run_cli",
    "run_init",
    "scaffold",
    "validate_directory_kebab_case",
    "validate_template_schema",
    "verify_zip_archive",
    "verify_zip_stream",
]
