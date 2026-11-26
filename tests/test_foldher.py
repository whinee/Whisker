from __future__ import annotations

import io
import json
import stat
import zipfile
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.foldher import (
    DeclarativeHierarchyEngine,
    FoldHerEngine,
    FoldHerFeature,
    FoldHerMetadata,
    FoldHerNode,
    FoldHerPreset,
    FoldHerProjectTemplate,
    FoldHerVariable,
    SafeASTEvaluator,
    generate_bundle,
    generate_zip,
)


def sample_template() -> FoldHerProjectTemplate:
    return FoldHerProjectTemplate(
        schema_version="1.0.0",
        metadata=FoldHerMetadata(
            name="Sample Cyberdeck Project",
            slug="sample-cyberdeck-project",
            description="Declarative template for cyberdeck and personal system testing.",
            version="1.0.0",
            author="Lyra Phasma",
            tags=["cyberdeck", "p01", "firmware"],
        ),
        features={
            "docs": FoldHerFeature(
                name="Documentation",
                description="Lyra doc pipeline",
                default=True,
                category="docs",
            ),
            "api": FoldHerFeature(
                name="API Service",
                description="FastAPI service",
                default=False,
                category="core",
            ),
            "hardware": FoldHerFeature(
                name="Hardware Firmware",
                description="PlatformIO cyberdeck build",
                default=False,
                category="embedded",
            ),
        },
        variables={
            "project_slug": FoldHerVariable(
                type="string", description="Project slug", default="sample-cyberdeck"
            ),
            "author_name": FoldHerVariable(
                type="string", description="Author name", default="Lyra Phasma"
            ),
            "baud_rate": FoldHerVariable(
                type="integer", description="UART baud rate", default=115200
            ),
        },
        presets={
            "cyberdeck": FoldHerPreset(
                name="Cyberdeck Preset",
                description="Cyberdeck preset",
                feature_overrides={"hardware": True},
            ),
        },
        tree=[
            FoldHerNode(
                name="docs",
                type="directory",
                when="features.docs",
                children=[
                    FoldHerNode(
                        name="README.md",
                        type="file",
                        content="# {{ variables.project_slug }}\nAuthor: {{ variables.author_name }}\nBaud: {{ variables.baud_rate }}",
                    ),
                    FoldHerNode(name="specs", type="directory", git_keep=True),
                ],
            ),
            FoldHerNode(
                name="api",
                type="directory",
                when="features.api",
                children=[
                    FoldHerNode(
                        name="main.py", type="file", content="print('API loaded')"
                    ),
                ],
            ),
            FoldHerNode(
                name="hardware",
                type="directory",
                when="features.hardware",
                children=[
                    FoldHerNode(
                        name="platformio.ini",
                        type="file",
                        content="[env:esp32]\nmonitor_speed = {{ variables.baud_rate }}",
                    ),
                ],
            ),
            FoldHerNode(
                name="scripts",
                type="directory",
                children=[
                    FoldHerNode(
                        name="deploy.sh",
                        type="file",
                        executable=True,
                        content="#!/usr/bin/env bash\necho deploying {{ variables.project_slug }}",
                    ),
                    FoldHerNode(
                        name="audit.py",
                        type="file",
                        permissions="0755",
                        content="#!/usr/bin/env python3\nprint('audit')",
                    ),
                    FoldHerNode(
                        name="api_tool.py",
                        type="file",
                        when="features.api and features.docs",
                        content="# api tool",
                    ),
                ],
            ),
            FoldHerNode(
                name="prune_container",
                type="directory",
                clean_empty=True,
                children=[
                    FoldHerNode(
                        name="never.txt", type="file", when="features.hardware"
                    ),
                ],
            ),
        ],
    )


def test_tc_schema_01_strict_schema_compliance():
    """TC-SCHEMA-01: Validates template schema rules, regex validation, and cyclic symlink rejection."""
    tmpl = sample_template()
    assert tmpl.schema_version == "1.0.0"
    assert tmpl.metadata.slug == "sample-cyberdeck-project"

    # Schema JSON file verification
    schema_path = (
        Path(__file__).parent.parent / "src" / "foldher" / "foldher.schema.json"
    )
    assert schema_path.exists(), "foldher.schema.json must exist in package"
    schema_json = json.loads(schema_path.read_text(encoding="utf-8"))
    assert schema_json.get("title") == "FoldHerProjectTemplate"
    assert "schema_version" in schema_json.get("required", [])

    # Validate template against engine schema validator
    assert FoldHerEngine is DeclarativeHierarchyEngine
    assert "cyberdeck" in tmpl.presets
    validated = DeclarativeHierarchyEngine.validate_schema(tmpl.model_dump())
    assert validated.metadata.name == "Sample Cyberdeck Project"

    # Rejection of uppercase or space-separated slug
    with pytest.raises(ValidationError):
        FoldHerMetadata(
            name="Bad Slug", slug="Invalid Slug!", description="Desc", version="1.0.0"
        )

    # Rejection of invalid SemVer
    with pytest.raises(ValidationError):
        FoldHerMetadata(
            name="Bad Version",
            slug="bad-version",
            description="Desc",
            version="not-a-semver",
        )

    # Rejection of malformed permissions (missing leading 0 or non-octal digits)
    with pytest.raises(ValidationError):
        FoldHerNode(name="bad_mode.sh", type="file", permissions="755")

    with pytest.raises(ValidationError):
        FoldHerNode(name="bad_octal.sh", type="file", permissions="0888")

    # Rejection of forbidden extra properties
    with pytest.raises(ValidationError):
        FoldHerMetadata.model_validate(
            {
                "name": "Test",
                "slug": "test",
                "description": "Desc",
                "version": "1.0.0",
                "extra_bad_field": 123,
            }
        )

    # Rejection of file nodes containing children
    with pytest.raises(ValidationError):
        FoldHerNode(
            name="bad_file.txt",
            type="file",
            children=[FoldHerNode(name="child.txt", type="file")],
        )

    # Rejection of file nodes with both content and source
    with pytest.raises(ValidationError):
        FoldHerNode(
            name="conflict.txt", type="file", content="inline", source="path/to/source"
        )

    # Rejection of directory nodes with content
    with pytest.raises(ValidationError):
        FoldHerNode(name="bad_dir", type="directory", content="dir cannot have content")

    # Rejection of symlink without target
    with pytest.raises(ValidationError):
        FoldHerNode(name="bad_symlink", type="symlink")

    # Rejection of direct self-referential cyclic symlink
    with pytest.raises(ValidationError, match="Cyclic self-referential"):
        FoldHerNode(name="self_loop", type="symlink", target="self_loop")

    # Rejection of multi-node cyclic symlinks
    cyclic_template_data = {
        "schema_version": "1.0.0",
        "metadata": {
            "name": "Cyclic Test",
            "slug": "cyclic-test",
            "description": "Template with cyclic symlinks",
            "version": "1.0.0",
        },
        "variables": {},
        "features": {},
        "presets": {},
        "tree": [
            {
                "name": "dir1",
                "type": "directory",
                "children": [
                    {"name": "link1", "type": "symlink", "target": "../dir2/link2"},
                ],
            },
            {
                "name": "dir2",
                "type": "directory",
                "children": [
                    {"name": "link2", "type": "symlink", "target": "../dir1/link1"},
                ],
            },
        ],
    }
    with pytest.raises(ValidationError, match="Cyclic symlink cycle detected"):
        FoldHerProjectTemplate.model_validate(cyclic_template_data)


def test_tc_prune_02_deterministic_feature_flag_pruning():
    """TC-PRUNE-02: Condition evaluation, dynamic pruning of disabled subtrees, and clean_empty cascade."""
    tmpl = sample_template()

    # Default flags: docs=True, api=False, hardware=False
    ctx_default = DeclarativeHierarchyEngine.build_eval_context(tmpl)
    pruned_default = DeclarativeHierarchyEngine.prune_nodes(tmpl.tree, ctx_default)
    top_names_default = [n.name for n in pruned_default]

    assert "docs" in top_names_default
    assert "scripts" in top_names_default
    assert "api" not in top_names_default
    assert "hardware" not in top_names_default
    assert "prune_container" not in top_names_default

    # Verify script child condition: optional_tool.py requires both api and docs (api is False, so pruned)
    scripts_node = next(n for n in pruned_default if n.name == "scripts")
    script_child_names = [c.name for c in scripts_node.children or []]
    assert "deploy.sh" in script_child_names
    assert "audit.py" in script_child_names
    assert "api_tool.py" not in script_child_names

    # Overrides: disable docs, enable hardware
    ctx_hw = DeclarativeHierarchyEngine.build_eval_context(
        tmpl,
        feature_overrides={"docs": False, "hardware": True},
    )
    pruned_hw = DeclarativeHierarchyEngine.prune_nodes(tmpl.tree, ctx_hw)
    top_names_hw = [n.name for n in pruned_hw]

    assert "docs" not in top_names_hw
    assert "hardware" in top_names_hw
    assert "api" not in top_names_hw
    # prune_container child never.txt has when="features.hardware", which is now True, so prune_container survives
    assert "prune_container" in top_names_hw


def test_tc_gitkeep_03_git_hygiene_automation():
    """TC-GITKEEP-03: Empty directories retained after pruning automatically get .gitkeep with mode 0644."""
    tmpl = sample_template()
    ctx = DeclarativeHierarchyEngine.build_eval_context(tmpl)
    pruned = DeclarativeHierarchyEngine.prune_nodes(tmpl.tree, ctx)

    docs_node = next(n for n in pruned if n.name == "docs")
    assert docs_node.children is not None

    specs_dir = next(n for n in docs_node.children if n.name == "specs")
    assert specs_dir.children is not None
    assert len(specs_dir.children) == 1

    gitkeep = specs_dir.children[0]
    assert gitkeep.name == ".gitkeep"
    assert gitkeep.type == "file"
    assert gitkeep.permissions == "0644"
    assert gitkeep.content == ""


def test_tc_zip_04_and_tc_perm_06_in_memory_zip_generation():
    """TC-ZIP-04 / TC-PERM-06: In-memory zip generation preserving POSIX permissions (0755 executables, 0644 files)."""
    tmpl = sample_template()

    # Generate in-memory zip bytes using generate_zip and alias generate_bundle
    zip_bytes = generate_zip(
        tmpl, variable_values={"project_slug": "whisker-deck", "baud_rate": 921600}
    )
    bundle_bytes = generate_bundle(
        tmpl, variable_values={"project_slug": "whisker-deck", "baud_rate": 921600}
    )
    assert len(zip_bytes) > 0
    assert len(bundle_bytes) == len(zip_bytes)

    # Inspect zip entries in memory
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        infolist = zf.infolist()
        info_by_name = {info.filename: info for info in infolist}

        # Check directory entry
        assert "docs/" in info_by_name or any(
            f.startswith("docs/") for f in info_by_name
        )
        if "docs/" in info_by_name:
            dir_info = info_by_name["docs/"]
            mode = (dir_info.external_attr >> 16) & 0o777
            assert mode == 0o755
            assert stat.S_ISDIR(dir_info.external_attr >> 16)

        # Check executable scripts retain 0755
        assert "scripts/deploy.sh" in info_by_name
        sh_info = info_by_name["scripts/deploy.sh"]
        sh_mode = (sh_info.external_attr >> 16) & 0o777
        assert (
            oct(sh_mode) == "0o755"
        ), f"Expected 0o755 for executable deploy.sh, got {oct(sh_mode)}"
        sh_content = zf.read("scripts/deploy.sh").decode("utf-8")
        assert "whisker-deck" in sh_content

        assert "scripts/audit.py" in info_by_name
        py_info = info_by_name["scripts/audit.py"]
        py_mode = (py_info.external_attr >> 16) & 0o777
        assert (
            oct(py_mode) == "0o755"
        ), f"Expected 0o755 for explicit 0755 audit.py, got {oct(py_mode)}"

        # Check standard text files retain 0644
        assert "docs/README.md" in info_by_name
        readme_info = info_by_name["docs/README.md"]
        readme_mode = (readme_info.external_attr >> 16) & 0o777
        assert (
            oct(readme_mode) == "0o644"
        ), f"Expected 0o644 for README.md, got {oct(readme_mode)}"
        readme_text = zf.read("docs/README.md").decode("utf-8")
        assert "# whisker-deck" in readme_text
        assert "Author: Lyra Phasma" in readme_text
        assert "Baud: 921600" in readme_text

        # Check injected .gitkeep in empty specs dir has 0644
        assert "docs/specs/.gitkeep" in info_by_name
        gitkeep_info = info_by_name["docs/specs/.gitkeep"]
        gitkeep_mode = (gitkeep_info.external_attr >> 16) & 0o777
        assert oct(gitkeep_mode) == "0o644"


def test_tc_jdaml_05_import_and_export_roundtrip():
    """TC-JDAML-05: JDaml format import, range normalization, and lossless export round-trip."""
    source_jdaml = {
        "areas": {
            "0": {
                "name": "System & Meta",
                "categories": {
                    "0": {
                        "name": "System Operations",
                        "items": {
                            "11": {"name": "Runbooks"},
                            "12": {"name": "Automation Scripts"},
                        },
                    },
                },
            },
            "20-29": {
                "name": "Sysadmin",
                "categories": {
                    "21": {
                        "name": "Devices",
                        "items": {
                            "200": {"name": "Midori Neko Cyberdeck"},
                            "204": {"name": "Cezanne Shiroi Neko"},
                        },
                    },
                },
            },
            "4": {
                "name": "Software Projects",
                "categories": {
                    "1": {
                        "name": "Applications",
                        "items": {
                            "29.01": {"name": "JDexer Hyper Sub"},
                            "42": {"name": "Whisker Core Engine"},
                        },
                    },
                },
            },
        },
    }

    # Import into FoldHer template
    tmpl = DeclarativeHierarchyEngine.import_jdaml(source_jdaml)
    assert tmpl.metadata.slug == "imported-jhds"
    area_names = [n.name for n in tmpl.tree]

    assert "00-09 System & Meta" in area_names
    assert "20-29 Sysadmin" in area_names
    assert "40-49 Software Projects" in area_names

    # Check category naming
    sysadmin_area = next(n for n in tmpl.tree if "Sysadmin" in n.name)
    assert sysadmin_area.children is not None
    cat_names = [c.name for c in sysadmin_area.children]
    assert "21 Devices" in cat_names

    # Check item naming with subitem support
    sw_area = next(n for n in tmpl.tree if "Software Projects" in n.name)
    sw_cat = sw_area.children[0]
    sw_item_names = [i.name for i in sw_cat.children]
    assert "41.29.01 JDexer Hyper Sub" in sw_item_names
    assert "41.42 Whisker Core Engine" in sw_item_names

    # Export back to JDaml and verify preservation
    exported = DeclarativeHierarchyEngine.export_jdaml(tmpl)
    assert "areas" in exported
    exported_areas = exported["areas"]

    assert "0" in exported_areas
    assert exported_areas["0"]["name"] == "System & Meta"
    assert "0" in exported_areas["0"]["categories"]
    assert "11" in exported_areas["0"]["categories"]["0"]["items"]

    assert "20-29" in exported_areas
    assert exported_areas["20-29"]["name"] == "Sysadmin"
    assert "21" in exported_areas["20-29"]["categories"]
    assert "200" in exported_areas["20-29"]["categories"]["21"]["items"]

    assert "4" in exported_areas
    assert exported_areas["4"]["name"] == "Software Projects"
    assert "1" in exported_areas["4"]["categories"]
    assert "29.01" in exported_areas["4"]["categories"]["1"]["items"]
    assert (
        exported_areas["4"]["categories"]["1"]["items"]["29.01"]["name"]
        == "JDexer Hyper Sub"
    )

    # YAML export string verification
    yaml_str = DeclarativeHierarchyEngine.export_jdaml_yaml(tmpl)
    assert "Sysadmin" in yaml_str
    assert "29.01" in yaml_str


def test_tc_rollback_07_atomic_scaffold_reversibility(tmp_path: Path):
    """TC-ROLLBACK-07: Verifies atomic rollback on failure and directory traversal defenses."""
    tmpl = sample_template()
    target_dir = tmp_path / "scaffold_target"

    # Successful scaffold
    journal = DeclarativeHierarchyEngine.scaffold(tmpl, target_dir)
    assert len(journal) > 0
    assert (target_dir / "docs" / "README.md").exists()
    assert (target_dir / "scripts" / "deploy.sh").exists()

    # POSIX permissions on disk
    deploy_stat = (target_dir / "scripts" / "deploy.sh").stat()
    assert oct(deploy_stat.st_mode & 0o777) == "0o755"

    readme_stat = (target_dir / "docs" / "README.md").stat()
    assert oct(readme_stat.st_mode & 0o777) == "0o644"

    # Failure injection: verify atomic rollback leaves no partial debris
    class BrokenEngine(DeclarativeHierarchyEngine):
        @classmethod
        def _materialize_nodes(cls, nodes, parent_dir, eval_ctx, journal):
            super()._materialize_nodes(nodes, parent_dir, eval_ctx, journal)
            raise RuntimeError("Synthetic disk write error!")

    fail_target = tmp_path / "rollback_target"
    with pytest.raises(RuntimeError, match="Synthetic disk write error"):
        BrokenEngine.scaffold(tmpl, fail_target)

    if fail_target.exists():
        assert len(list(fail_target.rglob("*"))) == 0

    # Directory traversal prevention
    bad_tmpl = FoldHerProjectTemplate(
        schema_version="1.0.0",
        metadata=FoldHerMetadata(
            name="Bad", slug="bad-traversal", description="Desc", version="1.0.0"
        ),
        tree=[FoldHerNode(name="../escape", type="directory")],
    )
    escape_target = tmp_path / "escape_target"
    with pytest.raises(ValueError, match="Unsafe node name"):
        DeclarativeHierarchyEngine.scaffold(bad_tmpl, escape_target)


def test_tc_ast_security_08_safe_evaluator():
    """TC-AST-SECURITY-08: SafeASTEvaluator strictly restricts AST nodes to boolean and comparison logic."""
    ctx = {
        "features": {"docs": True, "api": False, "flag_num": 42},
        "variables": {"env": "prod", "cluster": "alpha"},
    }
    evaluator = SafeASTEvaluator(ctx)

    # Valid expressions
    assert evaluator.evaluate("features.docs") is True
    assert evaluator.evaluate("not features.api") is True
    assert evaluator.evaluate("features.docs and not features.api") is True
    assert evaluator.evaluate("variables.env == 'prod'") is True
    assert evaluator.evaluate("variables.cluster in ['alpha', 'beta']") is True
    assert evaluator.evaluate("features.flag_num > 40") is True

    # Empty string defaults to True
    assert evaluator.evaluate("") is True
    assert evaluator.evaluate("   ") is True

    # Rejection of function calls and malicious payloads
    with pytest.raises(ValueError, match="Unsupported AST node type"):
        evaluator.evaluate("__import__('os').system('rm -rf /')")

    with pytest.raises(ValueError, match="Unsupported AST node type"):
        evaluator.evaluate("open('/etc/passwd').read()")
