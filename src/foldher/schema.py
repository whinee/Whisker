from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

KEBAB_CASE_REGEX = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


class FoldHerMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., description="Human-readable name of the project template.")
    slug: str = Field(
        ...,
        pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$",
        description="Kebab-case identifier for the template.",
    )
    description: str = Field(
        ...,
        description="Detailed explanation of the template scope and target application.",
    )
    version: str = Field(
        ...,
        pattern=r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$",
        description="SemVer 2.0.0 version of this template.",
    )
    author: str | None = Field(default=None, description="Author or maintainer entity.")
    tags: list[str] = Field(
        default_factory=list,
        description="Categorization tags for filtering in the FoldHer UI.",
    )


class FoldHerVariable(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["string", "boolean", "integer", "number", "choice"]
    description: str
    default: Any | None = None
    choices: list[str] | None = None
    pattern: str | None = None
    secret: bool = False


class FoldHerFeature(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    description: str
    default: bool
    category: (
        Literal["core", "tooling", "docs", "infra", "testing", "embedded"] | None
    ) = None


class FoldHerPreset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    description: str
    feature_overrides: dict[str, bool] = Field(default_factory=dict)
    variable_defaults: dict[str, Any] = Field(default_factory=dict)


class FoldHerNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        ...,
        description="Filename or directory name. Supports Jinja2 parameter interpolation (e.g. {{ project_slug }}).",
    )
    type: Literal["directory", "file", "symlink"] = Field(
        ..., description="Filesystem node entity type."
    )
    when: str | None = Field(
        default=None,
        description="Boolean expression evaluated against feature flags and variables. Node is pruned if false.",
    )
    permissions: str | None = Field(
        default=None,
        pattern=r"^0[0-7]{3}$",
        description="POSIX mode octal string (e.g. '0755', '0644'). Defaults to 0755 for dirs, 0644 for files.",
    )
    description: str | None = Field(
        default=None,
        description="Human documentation of this node's role within the architecture.",
    )
    children: list[FoldHerNode] | None = Field(
        default=None,
        description="Subordinate nodes. Only valid when type is 'directory'.",
    )
    git_keep: bool = Field(
        default=False,
        description="Automatically generates an empty .gitkeep file if the directory has no active files.",
    )
    clean_empty: bool = Field(
        default=False,
        description="Prunes the directory entirely if all child files are toggled off by feature flags.",
    )
    template_type: Literal["raw", "jinja2", "mustache"] = Field(
        default="raw",
        description="Interpolation engine for file content. Only valid when type is 'file'.",
    )
    source: str | None = Field(
        default=None,
        description="Relative path to external template asset in template repository.",
    )
    content: str | None = Field(
        default=None,
        description="Inline text content for the file. Mutually exclusive with 'source'.",
    )
    executable: bool = Field(
        default=False,
        description="Shorthand to enforce POSIX 0755 executable permissions.",
    )
    overwrite_behavior: Literal["overwrite", "skip", "error"] = Field(
        default="error",
        description="Action when target file already exists in output directory.",
    )
    target: str | None = Field(
        default=None,
        description="Link destination path. Required when type is 'symlink'.",
    )
    metadata: dict[str, Any] | None = Field(
        default=None,
        description="Arbitrary key-value metadata tags (e.g. Johnny Decimal area, category).",
    )

    @model_validator(mode="after")
    def validate_node_constraints(self) -> FoldHerNode:
        if self.type == "symlink":
            if not self.target or not self.target.strip():
                raise ValueError(
                    f"Symlink node {self.name!r} requires a non-empty 'target'"
                )
            if self.target.strip() in (self.name, f"./{self.name}", f".\\{self.name}"):
                raise ValueError(
                    f"Cyclic self-referential symlink detected on node {self.name!r}"
                )
        if self.type == "file":
            if self.children is not None:
                raise ValueError(f"File node {self.name!r} cannot contain children")
            if self.content is not None and self.source is not None:
                raise ValueError(
                    f"File node {self.name!r} cannot have both 'content' and 'source'"
                )
        if self.type == "directory":
            if self.content is not None or self.source is not None:
                raise ValueError(
                    f"Directory node {self.name!r} cannot have 'content' or 'source'"
                )
            if self.target is not None:
                raise ValueError(f"Directory node {self.name!r} cannot have 'target'")
        return self


class FoldHerHooks(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pre_init: list[str] = Field(
        default_factory=list,
        description="Commands to execute non-interactively before scaffolding begins.",
    )
    post_init: list[str] = Field(
        default_factory=list,
        description="Commands to execute non-interactively after files are rendered.",
    )


class FoldHerProjectTemplate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0.0"] = Field(
        default="1.0.0", description="FoldHer schema specification version."
    )
    metadata: FoldHerMetadata
    extends: str | None = Field(
        default=None,
        description="Optional path, slug, or identifier of parent template to inherit from.",
    )
    variables: dict[str, FoldHerVariable] = Field(
        default_factory=dict,
        description="Dictionary of configurable template variables.",
    )
    features: dict[str, FoldHerFeature] = Field(
        default_factory=dict,
        description="Dynamic feature flag definitions used to toggle subtrees.",
    )
    presets: dict[str, FoldHerPreset] = Field(
        default_factory=dict,
        description="Preconfigured bundles of feature flags and default variable values.",
    )
    tree: list[FoldHerNode] = Field(
        ...,
        description="Top-level array of filesystem nodes forming the root project directory.",
    )
    hooks: FoldHerHooks | None = Field(
        default=None, description="Pre and post initialization hooks."
    )

    @model_validator(mode="after")
    def validate_tree_integrity(self) -> FoldHerProjectTemplate:
        symlinks: dict[str, str] = {}

        def collect_symlinks(nodes: list[FoldHerNode], current_path: str = "") -> None:
            for node in nodes:
                node_path = f"{current_path}/{node.name}".lstrip("/")
                if node.type == "symlink" and node.target:
                    target_norm = os.path.normpath(
                        os.path.join(current_path, node.target)
                    ).lstrip("/")
                    symlinks[node_path] = target_norm
                if node.children:
                    collect_symlinks(node.children, node_path)

        collect_symlinks(self.tree)

        for start in symlinks:
            visited: set[str] = set()
            curr: str | None = start
            while curr in symlinks:
                if curr in visited:
                    raise ValueError(f"Cyclic symlink cycle detected involving: {curr}")
                visited.add(curr)
                curr = symlinks[curr]

        return self


FoldHerNode.model_rebuild()
FoldHerProjectTemplate.model_rebuild()


def load_schema_spec() -> dict[str, Any]:
    """Load canonical foldher.schema.json Draft-07 / 2020-12 specification."""
    schema_path = Path(__file__).parent / "foldher.schema.json"
    if not schema_path.exists():
        raise FileNotFoundError(f"Canonical schema not found at {schema_path}")
    with open(schema_path, "r", encoding="utf-8") as f:
        return json.load(f)


def validate_template_schema(
    data: dict[str, Any] | str | Path,
    check_kebab_dirs: bool = False,
) -> FoldHerProjectTemplate:
    """Validate template data against FoldHer JSON Schema and Pydantic invariants."""
    if isinstance(data, Path):
        with open(data, "r", encoding="utf-8") as f:
            raw_data: Any = json.load(f)
    elif isinstance(data, str):
        if data.strip().startswith("{"):
            raw_data = json.loads(data)
        else:
            p = Path(data)
            if p.exists():
                with open(p, "r", encoding="utf-8") as f:
                    raw_data = json.load(f)
            else:
                raw_data = json.loads(data)
    else:
        raw_data = data

    if not isinstance(raw_data, dict):
        raise TypeError("Template data must be a JSON object / dictionary")

    # Validate top-level schema contract keys required by foldher.schema.json Draft-07 specification
    required_keys = {"schema_version", "metadata", "variables", "features", "tree"}
    missing = required_keys - set(raw_data.keys())
    if missing:
        raise ValueError(f"Template schema missing required fields: {sorted(missing)}")

    template = FoldHerProjectTemplate.model_validate(raw_data)
    if check_kebab_dirs:
        assert_kebab_case_directories(template)
    return template


def assert_kebab_case_directories(
    target: FoldHerProjectTemplate | list[FoldHerNode],
) -> None:
    """Assert that all directory nodes in a template or node list strictly match kebab-case regex."""
    invalid = validate_directory_kebab_case(target)
    if invalid:
        raise ValueError(
            f"Directory names do not match kebab-case regex ('^[a-z0-9]+(-[a-z0-9]+)*$'): {invalid}"
        )


def validate_directory_kebab_case(
    target: FoldHerProjectTemplate | list[FoldHerNode],
) -> list[str]:
    """Return a list of directory names failing the kebab-case regex constraint."""
    nodes = target.tree if isinstance(target, FoldHerProjectTemplate) else target
    invalid_names: list[str] = []

    def _check_nodes(node_list: list[FoldHerNode]) -> None:
        for node in node_list:
            if node.type == "directory":
                # Normalize out template interpolation markers like {{ slug }} or {{ project_name }}
                normalized_name = re.sub(r"\{\{.*?\}\}", "token", node.name).strip()
                if normalized_name and not KEBAB_CASE_REGEX.match(normalized_name):
                    invalid_names.append(node.name)
                if node.children:
                    _check_nodes(node.children)

    _check_nodes(nodes)
    return invalid_names
