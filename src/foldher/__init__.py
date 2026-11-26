"""FoldHer declarative folder hierarchy and templating engine."""

from .engine import (
    DeclarativeHierarchyEngine,
    FoldHerEngine,
    SafeASTEvaluator,
    generate_bundle,
    generate_zip,
)
from .schema import (
    FoldHerFeature,
    FoldHerHooks,
    FoldHerMetadata,
    FoldHerNode,
    FoldHerPreset,
    FoldHerProjectTemplate,
    FoldHerVariable,
)

__all__ = [
    "DeclarativeHierarchyEngine",
    "FoldHerEngine",
    "FoldHerFeature",
    "FoldHerHooks",
    "FoldHerMetadata",
    "FoldHerNode",
    "FoldHerPreset",
    "FoldHerProjectTemplate",
    "FoldHerVariable",
    "SafeASTEvaluator",
    "generate_bundle",
    "generate_zip",
]
