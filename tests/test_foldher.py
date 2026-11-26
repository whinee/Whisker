from __future__ import annotations

import io
import json
import stat
import zipfile
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.foldher import (
    CollisionError,
    DeclarativeHierarchyEngine,
    FeatureFlagParser,
    FoldHerEngine,
    FoldHerFeature,
    FoldHerMetadata,
    FoldHerNode,
    FoldHerPreset,
    FoldHerProjectTemplate,
    FoldHerVariable,
    GeneratorEngine,
    SafeASTEvaluator,
    SubtreeParser,
    assert_kebab_case_directories,
    assert_no_collisions,
    detect_collisions,
    discover_templates,
    export_jdaml_yaml,
    extend_template,
    generate_bundle,
    generate_zip,
    import_folder_structure,
    load_schema_spec,
    pack_zip,
    validate_directory_kebab_case,
    validate_template_schema,
    verify_zip_stream,
)
from src.foldher import (
    main as cli_main,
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


def test_fold_001_validate_template_schema_draft07(tmp_path: Path):
    """FOLD-001: Validate folder templates against foldher.schema.json Draft-07 specification."""
    spec = load_schema_spec()
    assert spec["title"] == "FoldHerProjectTemplate"
    assert "schema_version" in spec["required"]
    assert "tree" in spec["required"]

    tmpl = sample_template()
    dumped = tmpl.model_dump()
    validated = validate_template_schema(dumped)
    assert validated.metadata.slug == "sample-cyberdeck-project"

    # From JSON file
    file_path = tmp_path / "valid_template.json"
    file_path.write_text(json.dumps(dumped), encoding="utf-8")
    val_file = validate_template_schema(file_path)
    assert val_file.schema_version == "1.0.0"

    # Missing required field rejects
    bad_data = dict(dumped)
    del bad_data["tree"]
    with pytest.raises(ValueError, match="missing required fields"):
        validate_template_schema(bad_data)


def test_fold_002_and_009_headless_cli_init_and_dry_run(tmp_path: Path):
    """FOLD-002 & FOLD-009: Headless CLI 'lyra project init' with --dry-run and live scaffold."""
    tmpl = sample_template()
    tmpl_file = tmp_path / "cyberdeck_tmpl.json"
    tmpl_file.write_text(json.dumps(tmpl.model_dump()), encoding="utf-8")

    dry_dest = tmp_path / "dry_run_destination"
    # CLI invocation with leading 'lyra project'
    code_dry = cli_main(
        [
            "lyra",
            "project",
            "init",
            str(tmpl_file),
            str(dry_dest),
            "--dry-run",
            "--output-format",
            "json",
        ]
    )
    assert code_dry == 0
    assert not dry_dest.exists(), "Dry-run must not create target directory on disk"

    live_dest = tmp_path / "live_destination"
    code_live = cli_main(
        [
            "init",
            str(tmpl_file),
            str(live_dest),
            "--output-format",
            "json",
        ]
    )
    assert code_live == 0
    assert live_dest.exists()
    assert (live_dest / "docs" / "README.md").exists()
    assert (live_dest / "scripts" / "deploy.sh").exists()


def test_fold_003_parser_dynamic_feature_flags():
    """FOLD-003: Dynamic feature-flag subtree parser enabling and disabling optional directories."""
    tmpl = sample_template()

    # Disable docs, enable api and hardware
    ctx = FeatureFlagParser.build_eval_context(
        tmpl,
        feature_overrides={"docs": False, "api": True, "hardware": True},
    )
    pruned = FeatureFlagParser.prune_nodes(tmpl.tree, ctx)
    top_names = [n.name for n in pruned]

    assert "docs" not in top_names
    assert "api" in top_names
    assert "hardware" in top_names
    assert "scripts" in top_names

    # Clean empty cascade check
    ctx_nohw = FeatureFlagParser.build_eval_context(
        tmpl,
        feature_overrides={"hardware": False},
    )
    pruned_nohw = SubtreeParser.prune_nodes(tmpl.tree, ctx_nohw)
    names_nohw = [n.name for n in pruned_nohw]
    assert "prune_container" not in names_nohw


def test_fold_004_and_010_generator_dotfiles_and_variable_interpolation(tmp_path: Path):
    """FOLD-004 & FOLD-010: Dotfile preservation, .gitkeep empty leaf anchors, and {{project_name}} / {{slug}} interpolation."""
    tmpl = FoldHerProjectTemplate(
        schema_version="1.0.0",
        metadata=FoldHerMetadata(
            name="Dotfile Master",
            slug="dotfile-master",
            description="Testing dotfiles and shorthand interpolations.",
            version="1.0.0",
        ),
        tree=[
            FoldHerNode(
                name=".config",
                type="directory",
                children=[
                    FoldHerNode(
                        name=".env",
                        type="file",
                        content="PROJECT_NAME={{project_name}}\nSLUG={{slug}}\n",
                    ),
                    FoldHerNode(
                        name=".gitignore",
                        type="file",
                        content="*.pyc\n.venv/\n",
                    ),
                    FoldHerNode(name="empty_dir", type="directory", git_keep=True),
                ],
            ),
            FoldHerNode(
                name="src",
                type="directory",
                children=[
                    FoldHerNode(
                        name="main.py",
                        type="file",
                        content="# {{ project_name }} ({{ slug }})\n",
                    ),
                ],
            ),
        ],
    )

    dest = tmp_path / "dotfile_project"
    journal = GeneratorEngine.scaffold(tmpl, dest)
    assert len(journal) > 0

    env_path = dest / ".config" / ".env"
    gitignore_path = dest / ".config" / ".gitignore"
    gitkeep_path = dest / ".config" / "empty_dir" / ".gitkeep"

    assert env_path.exists(), "Preserve .env dotfile"
    assert gitignore_path.exists(), "Preserve .gitignore dotfile"
    assert gitkeep_path.exists(), "Generate .gitkeep in empty directory"

    env_content = env_path.read_text(encoding="utf-8")
    assert "PROJECT_NAME=Dotfile Master" in env_content
    assert "SLUG=dotfile-master" in env_content

    main_content = (dest / "src" / "main.py").read_text(encoding="utf-8")
    assert "# Dotfile Master (dotfile-master)" in main_content


def test_fold_005_and_013_in_memory_zip_and_streaming_verification():
    """FOLD-005 & FOLD-013: Client-side in-memory zip archive packager and streaming decompression verification."""
    tmpl = sample_template()
    zip_bytes = pack_zip(tmpl, variable_values={"project_slug": "deck-v1"})
    assert len(zip_bytes) > 0

    # Streaming decompression verification asserting zero archive corruption
    stats = verify_zip_stream(zip_bytes)
    assert stats["valid"] is True
    assert stats["files_count"] >= 3
    assert stats["total_bytes"] > 0

    # Corrupting the archive bytes must trigger verification failure
    corrupted_bytes = bytearray(zip_bytes)
    # Flip bits inside central directory or file data
    midpoint = len(corrupted_bytes) // 2
    corrupted_bytes[midpoint : midpoint + 8] = b"\x00\xff\x00\xff\x00\xff\x00\xff"
    with pytest.raises((ValueError, zipfile.BadZipFile)):
        verify_zip_stream(bytes(corrupted_bytes))


def test_fold_006_and_012_export_jdaml_and_import_folder_structure(tmp_path: Path):
    """FOLD-006 & FOLD-012: Export to JDaml YAML and import parser reading existing folder structures."""
    source_dir = tmp_path / "existing_repo"
    source_dir.mkdir()
    (source_dir / "src").mkdir()
    (source_dir / "src" / "app.py").write_text("print('app')", encoding="utf-8")
    (source_dir / "docs").mkdir()
    (source_dir / "docs" / "index.md").write_text("# Documentation", encoding="utf-8")
    (source_dir / "empty_anchor").mkdir()

    # Import existing structure
    tmpl = import_folder_structure(
        source_dir, name="Scanned Repository", slug="scanned-repo"
    )
    assert tmpl.metadata.slug == "scanned-repo"
    tree_names = [n.name for n in tmpl.tree]
    assert "src" in tree_names
    assert "docs" in tree_names
    assert "empty_anchor" in tree_names

    empty_node = next(n for n in tmpl.tree if n.name == "empty_anchor")
    assert empty_node.git_keep is True

    # Export to JDaml YAML
    jdaml_yaml = export_jdaml_yaml(tmpl)
    assert isinstance(jdaml_yaml, str)
    assert "areas" in jdaml_yaml


def test_fold_007_preflight_collision_detector(tmp_path: Path):
    """FOLD-007: Pre-flight collision detector preventing overwrites of existing paths."""
    tmpl = sample_template()
    target_dir = tmp_path / "collision_target"
    target_dir.mkdir()
    (target_dir / "docs").mkdir()
    readme_file = target_dir / "docs" / "README.md"
    readme_file.write_text("Pre-existing readme!", encoding="utf-8")

    collisions = detect_collisions(tmpl, target_dir)
    assert len(collisions) >= 1
    assert readme_file in collisions

    # assert_no_collisions fails if overwrite is False
    with pytest.raises(CollisionError, match="Pre-flight collision detected"):
        assert_no_collisions(tmpl, target_dir, overwrite=False)

    # assert_no_collisions passes if overwrite is True
    ok_collisions = assert_no_collisions(tmpl, target_dir, overwrite=True)
    assert len(ok_collisions) >= 1


def test_fold_008_template_inheritance():
    """FOLD-008: Template inheritance engine allowing child templates to extend parents."""
    parent = FoldHerProjectTemplate(
        schema_version="1.0.0",
        metadata=FoldHerMetadata(
            name="Base Project",
            slug="base-project",
            description="Parent template.",
            version="1.0.0",
            tags=["base"],
        ),
        features={
            "docs": FoldHerFeature(name="Docs", description="Docs", default=True),
        },
        variables={
            "env": FoldHerVariable(
                type="string", description="Environment", default="dev"
            ),
        },
        tree=[
            FoldHerNode(
                name="docs",
                type="directory",
                children=[
                    FoldHerNode(
                        name="README.md", type="file", content="# Parent README"
                    ),
                    FoldHerNode(
                        name="CHANGELOG.md", type="file", content="# Changelog"
                    ),
                ],
            ),
            FoldHerNode(name="base_tool.sh", type="file", content="# base"),
        ],
    )

    child = FoldHerProjectTemplate(
        schema_version="1.0.0",
        metadata=FoldHerMetadata(
            name="Child Extended",
            slug="child-extended",
            description="Child template.",
            version="1.1.0",
            tags=["extended"],
        ),
        features={
            "api": FoldHerFeature(name="API", description="API", default=True),
        },
        variables={
            "port": FoldHerVariable(type="integer", description="Port", default=8000),
        },
        tree=[
            FoldHerNode(
                name="docs",
                type="directory",
                children=[
                    FoldHerNode(
                        name="README.md", type="file", content="# Child Override README"
                    ),
                    FoldHerNode(name="API.md", type="file", content="# Child API Spec"),
                ],
            ),
            FoldHerNode(name="child_tool.sh", type="file", content="# child"),
        ],
    )

    merged = extend_template(parent, child)
    assert merged.metadata.name == "Child Extended"
    assert "base" in merged.metadata.tags
    assert "extended" in merged.metadata.tags
    assert "docs" in merged.features
    assert "api" in merged.features
    assert "env" in merged.variables
    assert "port" in merged.variables

    # Verify merged tree: docs should contain overridden README.md, inherited CHANGELOG.md, and new API.md
    docs_node = next(n for n in merged.tree if n.name == "docs")
    assert docs_node.children is not None
    doc_filenames = {c.name: c for c in docs_node.children}
    assert "README.md" in doc_filenames
    assert doc_filenames["README.md"].content == "# Child Override README"
    assert "CHANGELOG.md" in doc_filenames
    assert "API.md" in doc_filenames

    # Top-level should have both base_tool.sh and child_tool.sh
    top_names = {n.name for n in merged.tree}
    assert "base_tool.sh" in top_names
    assert "child_tool.sh" in top_names


def test_fold_011_schema_kebab_case_directory_assertion():
    """FOLD-011: Schema validation asserting all directory names match kebab-case regex."""
    valid_tmpl = FoldHerProjectTemplate(
        schema_version="1.0.0",
        metadata=FoldHerMetadata(
            name="Kebab Good", slug="kebab-good", description="Desc", version="1.0.0"
        ),
        tree=[
            FoldHerNode(
                name="docs-dev",
                type="directory",
                children=[
                    FoldHerNode(name="sub-specs", type="directory"),
                ],
            ),
            FoldHerNode(name="src-api", type="directory"),
        ],
    )
    # Must succeed without error
    assert_kebab_case_directories(valid_tmpl)

    bad_tmpl = FoldHerProjectTemplate(
        schema_version="1.0.0",
        metadata=FoldHerMetadata(
            name="Kebab Bad", slug="kebab-bad", description="Desc", version="1.0.0"
        ),
        tree=[
            FoldHerNode(name="Docs Dev", type="directory"),
        ],
    )
    with pytest.raises(ValueError, match="kebab-case regex"):
        assert_kebab_case_directories(bad_tmpl)


def test_foldher_circular_template_inheritance_cycle_detection(tmp_path: Path) -> None:
    """Verifies that circular template inheritance (A -> B -> A and self-extension) raises clean ValueError."""
    from src.foldher.template import TemplateInheritanceEngine

    # 1. Self-extension (A -> A)
    p_self = tmp_path / "tmpl_self.json"
    tmpl_self = {
        "schema_version": "1.0.0",
        "metadata": {
            "name": "SelfRef",
            "slug": "self-ref",
            "description": "Self",
            "version": "1.0.0",
        },
        "extends": str(p_self),
        "variables": {},
        "features": {},
        "tree": [],
    }
    p_self.write_text(json.dumps(tmpl_self), encoding="utf-8")
    with pytest.raises(
        ValueError, match=r"Circular template inheritance detected: SelfRef -> SelfRef"
    ):
        TemplateInheritanceEngine.load_and_resolve(p_self)

    # 2. Mutual cycle (A -> B -> A)
    p1 = tmp_path / "tmpl_a.json"
    p2 = tmp_path / "tmpl_b.json"
    tmpl_a = {
        "schema_version": "1.0.0",
        "metadata": {"name": "A", "slug": "a", "description": "A", "version": "1.0.0"},
        "extends": str(p2),
        "variables": {},
        "features": {},
        "tree": [],
    }
    tmpl_b = {
        "schema_version": "1.0.0",
        "metadata": {"name": "B", "slug": "b", "description": "B", "version": "1.0.0"},
        "extends": str(p1),
        "variables": {},
        "features": {},
        "tree": [],
    }
    p1.write_text(json.dumps(tmpl_a), encoding="utf-8")
    p2.write_text(json.dumps(tmpl_b), encoding="utf-8")
    with pytest.raises(
        ValueError, match=r"Circular template inheritance detected: A -> B -> A"
    ):
        TemplateInheritanceEngine.load_and_resolve(p1)

    # 3. Multi-node cycle (A -> B -> C -> A)
    p_c = tmp_path / "tmpl_c.json"
    tmpl_a["extends"] = str(p2)
    tmpl_b["extends"] = str(p_c)
    tmpl_c = {
        "schema_version": "1.0.0",
        "metadata": {"name": "C", "slug": "c", "description": "C", "version": "1.0.0"},
        "extends": str(p1),
        "variables": {},
        "features": {},
        "tree": [],
    }
    p1.write_text(json.dumps(tmpl_a), encoding="utf-8")
    p2.write_text(json.dumps(tmpl_b), encoding="utf-8")
    p_c.write_text(json.dumps(tmpl_c), encoding="utf-8")
    with pytest.raises(
        ValueError, match=r"Circular template inheritance detected: A -> B -> C -> A"
    ):
        TemplateInheritanceEngine.load_and_resolve(p1)

    bad_tmpl_underscore = FoldHerProjectTemplate(
        schema_version="1.0.0",
        metadata=FoldHerMetadata(
            name="Underscore Bad",
            slug="underscore-bad",
            description="Desc",
            version="1.0.0",
        ),
        tree=[
            FoldHerNode(name="bad_directory", type="directory"),
        ],
    )
    invalid_list = validate_directory_kebab_case(bad_tmpl_underscore)
    assert "bad_directory" in invalid_list


def test_fold_014_list_templates_command():
    """FOLD-014: Discover available templates in dev/templates/."""
    templates = discover_templates("dev/templates")
    assert len(templates) >= 1
    slugs = [t["slug"] for t in templates]
    assert "lyra-cyberdeck-firmware" in slugs

    code = cli_main(
        ["list-templates", "--template-dir", "dev/templates", "--output-format", "json"]
    )
    assert code == 0


def test_fold_015_cli_error_codes(tmp_path: Path):
    """FOLD-015: CLI error code matrix (0 = success, 2 = validation/not found, 3 = target conflict)."""
    dest = tmp_path / "error_code_dest"

    # Exit code 2: Missing template file
    code_missing = cli_main(["init", "nonexistent-template-file.json", str(dest)])
    assert code_missing == 2

    # Exit code 0: Successful scaffold
    tmpl_file = Path("dev/templates/foldher/cyberdeck.json")
    code_ok = cli_main(["init", str(tmpl_file), str(dest)])
    assert code_ok == 0

    # Exit code 3: Target collision without --overwrite
    code_conflict = cli_main(["init", str(tmpl_file), str(dest)])
    assert code_conflict == 3

    # With --overwrite, passes with code 0
    code_overwritten = cli_main(["init", str(tmpl_file), str(dest), "--overwrite"])
    assert code_overwritten == 0
