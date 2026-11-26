from __future__ import annotations

import os
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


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
