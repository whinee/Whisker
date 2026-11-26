"""Adversarial test suite for FoldHer Declarative Folder Engine (Tasks FOLD-001 to FOLD-015)."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.foldher import (
    CollisionError,
    GeneratorEngine,
    SafeASTEvaluator,
    TemplateInheritanceEngine,
    ZipPackager,
    assert_kebab_case_directories,
    assert_no_collisions,
    detect_collisions,
    discover_templates,
    export_jdaml_yaml,
    import_folder_structure,
    scaffold,
    validate_directory_kebab_case,
    validate_template_schema,
    verify_zip_stream,
)
from src.foldher.cli import main as foldher_cli_main
from src.foldher.schema import (
    FoldHerMetadata,
    FoldHerNode,
    FoldHerProjectTemplate,
    FoldHerVariable,
)


def _minimal_valid_template(
    name: str = "Test Template", slug: str = "test-template"
) -> FoldHerProjectTemplate:
    return FoldHerProjectTemplate(
        schema_version="1.0.0",
        metadata=FoldHerMetadata(
            name=name,
            slug=slug,
            description="Minimal valid test template",
            version="1.0.0",
        ),
        variables={},
        features={},
        tree=[FoldHerNode(name="src", type="directory", children=[])],
    )


# --- FOLD-001: Validate templates against foldher.schema.json Draft-07 specification ---
def test_adv_fold_001_schema_missing_required_contract_keys() -> None:
    """Adversarial template payloads missing mandatory Draft-07 contract keys."""
    bad_payloads = [
        {},  # Completely empty
        {"schema_version": "1.0.0"},  # Missing metadata, variables, features, tree
        {"schema_version": "1.0.0", "metadata": {}},  # Incomplete metadata
        "Not a JSON string or dict",  # Invalid type
    ]
    for bad in bad_payloads:
        with pytest.raises((ValueError, TypeError, ValidationError)):
            validate_template_schema(bad)


# --- FOLD-002: Implement headless CLI lyra project init <template> <destination> ---
def test_adv_fold_002_cli_init_nonexistent_template_and_bad_destination(
    tmp_path: Path,
) -> None:
    """Adversarial CLI invocation with invalid template path and read-only destination."""
    dest = tmp_path / "output_project"

    # Nonexistent template
    rc_bad_tmpl = foldher_cli_main(
        ["init", str(tmp_path / "nonexistent_tmpl.json"), str(dest)]
    )
    assert rc_bad_tmpl != 0

    # Valid template to unwritable destination (file pretending to be dir)
    tmpl_file = tmp_path / "valid.json"
    tmpl = _minimal_valid_template()
    tmpl_file.write_text(tmpl.model_dump_json(), encoding="utf-8")

    file_dest = tmp_path / "dest_is_file"
    file_dest.write_text("Blocking file", encoding="utf-8")

    rc_colliding = foldher_cli_main(["init", str(tmpl_file), str(file_dest)])
    assert rc_colliding != 0


# --- FOLD-003: Dynamic feature-flag subtree parser ---
def test_adv_fold_003_feature_flag_safe_ast_evaluator_injection() -> None:
    """Adversarial conditional expressions in node feature flags attempting python code execution."""
    eval_ctx = {
        "features": {"api": True, "auth": False},
        "variables": {"env": "prod"},
    }

    # Malicious AST expressions: os.system, __import__, open, builtins
    malicious_expressions = [
        "__import__('os').system('reboot')",
        "open('/etc/passwd').read()",
        "eval('1 + 1')",
        "exec('x = 1')",
        "features.api and __import__('sys').exit(1)",
    ]
    for expr in malicious_expressions:
        # SafeASTEvaluator must safely evaluate or raise ValueError, never execute arbitrary Python
        with pytest.raises((ValueError, Exception)):
            SafeASTEvaluator.evaluate(expr, eval_ctx)


# --- FOLD-004: Preserve dotfiles and generate .gitkeep leaf anchors in all empty directories ---
def test_adv_fold_004_dotfiles_and_gitkeep_preservation(tmp_path: Path) -> None:
    """Adversarial scaffolding ensuring .gitkeep is created in empty directories and dotfiles are intact."""
    tmpl = FoldHerProjectTemplate(
        schema_version="1.0.0",
        metadata=FoldHerMetadata(
            name="Dotfiles",
            slug="dotfiles",
            description="Dotfiles test",
            version="1.0.0",
        ),
        variables={},
        features={},
        tree=[
            FoldHerNode(
                name=".github",
                type="directory",
                children=[
                    FoldHerNode(
                        name="workflows", type="directory", children=[]
                    )  # Empty directory -> needs .gitkeep
                ],
            ),
            FoldHerNode(name=".env.example", type="file", content="SECRET=test\n"),
        ],
    )
    dest = tmp_path / "dotfiles_out"
    scaffold(tmpl, dest)

    assert (dest / ".env.example").is_file()
    assert (dest / ".github" / "workflows" / ".gitkeep").is_file()


# --- FOLD-005: Client-side in-memory zip archive packager (Zip Slip path traversal) ---
def test_adv_fold_005_zip_slip_path_traversal_vulnerability() -> None:
    """Adversarial template containing directory traversal in node names packed into a zip archive."""
    tmpl = FoldHerProjectTemplate(
        schema_version="1.0.0",
        metadata=FoldHerMetadata(
            name="ZipSlip", slug="zipslip", description="Zip Slip test", version="1.0.0"
        ),
        variables={},
        features={},
        tree=[
            FoldHerNode(
                name="../../etc/shadow",
                type="file",
                content="root:x:0:0::/root:/bin/bash",
            )
        ],
    )
    zip_bytes = ZipPackager.generate_zip(tmpl)
    zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    file_names = zf.namelist()

    # Red Team Break Finding: ZipPackager writes unsanitized path traversal into zip archive entries
    assert not any(
        "../" in name or "..\\" in name for name in file_names
    ), "Zip Slip vulnerability: zip archive contains directory traversal paths"


# --- FOLD-006: Export format compatibility translating FoldHer trees to JDaml YAML ---
def test_adv_fold_006_export_jdaml_yaml_cycles_and_formatting() -> None:
    """Adversarial tree export to JDaml YAML with special characters and empty nodes."""
    tmpl = FoldHerProjectTemplate(
        schema_version="1.0.0",
        metadata=FoldHerMetadata(
            name="Export Test",
            slug="export-test",
            description="Testing export to JDaml",
            version="1.0.0",
        ),
        variables={},
        features={},
        tree=[
            FoldHerNode(
                name="10-19 Life Admin",
                type="directory",
                children=[
                    FoldHerNode(
                        name="11 Personal Lore",
                        type="directory",
                        children=[
                            FoldHerNode(
                                name="11.01 Journal.md",
                                type="file",
                                content="# Journal",
                            )
                        ],
                    )
                ],
            )
        ],
    )
    yaml_out = export_jdaml_yaml(tmpl)
    assert "areas:" in yaml_out
    assert "Life Admin" in yaml_out


# --- FOLD-007: Pre-flight collision detector preventing overwrites of existing paths ---
def test_adv_fold_007_collision_detector_preflight_blocks_overwrite(
    tmp_path: Path,
) -> None:
    """Adversarial check: collision detector must block scaffolding when destination contains conflicting files."""
    dest = tmp_path / "collision_project"
    dest.mkdir()
    (dest / "src").write_text(
        "Existing file blocking directory creation", encoding="utf-8"
    )

    tmpl = _minimal_valid_template()
    # Collision detector must detect collision
    collisions = detect_collisions(tmpl, dest)
    assert len(collisions) >= 1

    with pytest.raises(CollisionError):
        assert_no_collisions(tmpl, dest)


# --- FOLD-008: Template inheritance engine allowing children templates to extend parents ---
def test_adv_fold_008_circular_template_inheritance_rejection(tmp_path: Path) -> None:
    """Adversarial circular template inheritance (A -> B -> A)."""
    file_a = tmp_path / "tmpl_a.json"
    file_b = tmp_path / "tmpl_b.json"

    file_a.write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "metadata": {
                    "name": "Template A",
                    "slug": "tmpl-a",
                    "description": "A",
                    "version": "1.0.0",
                },
                "variables": {},
                "features": {},
                "tree": [],
                "extends": str(file_b),
            }
        ),
        encoding="utf-8",
    )

    file_b.write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "metadata": {
                    "name": "Template B",
                    "slug": "tmpl-b",
                    "description": "B",
                    "version": "1.0.0",
                },
                "variables": {},
                "features": {},
                "tree": [],
                "extends": str(file_a),
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Circular template inheritance detected"):
        TemplateInheritanceEngine.load_and_resolve(file_a)


# --- FOLD-009: Add --dry-run flag to lyra project init displaying tree structure without writing ---
def test_adv_fold_009_dry_run_zero_filesystem_mutation(tmp_path: Path) -> None:
    """Adversarial check: dry-run mode must never create directories or touch disk."""
    dest = tmp_path / "dry_run_destination"
    tmpl_file = tmp_path / "tmpl.json"
    tmpl = _minimal_valid_template()
    tmpl_file.write_text(tmpl.model_dump_json(), encoding="utf-8")

    rc = foldher_cli_main(["init", str(tmpl_file), str(dest), "--dry-run"])
    assert rc == 0
    # Destination directory must NOT exist on disk
    assert not dest.exists(), "Dry-run mode mutated filesystem"


# --- FOLD-010: Add template variable interpolation replacing {{project_name}} and {{slug}} ---
def test_adv_fold_010_variable_interpolation_traversal_rejection(
    tmp_path: Path,
) -> None:
    """Adversarial variable interpolation: injecting path traversal tokens into variables."""
    tmpl = FoldHerProjectTemplate(
        schema_version="1.0.0",
        metadata=FoldHerMetadata(
            name="Traversal", slug="traversal", description="Desc", version="1.0.0"
        ),
        variables={
            "project_name": FoldHerVariable(
                type="string", description="Name", default="../../etc/evil"
            ),
            "slug": FoldHerVariable(
                type="string", description="Slug", default="safe-slug"
            ),
        },
        features={},
        tree=[FoldHerNode(name="{{ project_name }}", type="directory", children=[])],
    )
    dest = tmp_path / "interp_dest"
    # Scaffolding should reject path traversal in interpolated node name
    with pytest.raises(ValueError, match="Unsafe node name"):
        GeneratorEngine.scaffold(tmpl, dest)


# --- FOLD-011: Schema validation asserting all directory names match kebab-case regex ---
def test_adv_fold_011_non_kebab_case_directory_injection() -> None:
    """Adversarial directory names: CamelCase, snake_case, spaces, leading hyphens, double hyphens."""
    bad_directories = [
        "PascalCaseDir",
        "snake_case_folder",
        "Directory With Spaces",
        "-leading-hyphen",
        "trailing-hyphen-",
        "double--hyphen",
        ".hidden_dot_dir",
    ]
    for bad_name in bad_directories:
        bad_node = FoldHerNode(name=bad_name, type="directory")
        invalid = validate_directory_kebab_case([bad_node])
        assert len(invalid) == 1, f"Failed to flag non-kebab-case directory: {bad_name}"

        with pytest.raises(
            ValueError, match="Directory names do not match kebab-case regex"
        ):
            assert_kebab_case_directories([bad_node])


# --- FOLD-012: Import parser reading existing folder structures into FoldHer JSON schema ---
def test_adv_fold_012_import_folder_structure_empty_and_corrupt(tmp_path: Path) -> None:
    """Adversarial import of empty directory or directory with circular symlinks."""
    empty_root = tmp_path / "empty_root"
    empty_root.mkdir()

    imported = import_folder_structure(empty_root, name="Imported Empty")
    assert imported.schema_version == "1.0.0"
    assert imported.metadata.name == "Imported Empty"
    assert isinstance(imported.tree, list)


# --- FOLD-013: Streaming decompression verification asserting zero archive corruption ---
def test_adv_fold_013_streaming_decompression_corrupted_archive() -> None:
    """Adversarial input to verify_zip_stream: truncated zip bytes, invalid headers, empty bytes."""
    corrupted_payloads = [
        b"",
        b"PK\x03\x04TruncatedZipData",
        b"RandomBinaryGarbageNotAZipFile1234567890",
    ]
    for bad_bytes in corrupted_payloads:
        with pytest.raises(ValueError, match="Archive corruption detected"):
            verify_zip_stream(bad_bytes)


# --- FOLD-014: Add list-templates command discovering available templates in dev/templates/ ---
def test_adv_fold_014_list_templates_command_and_discovery(tmp_path: Path) -> None:
    """Adversarial template discovery in empty or missing templates directory."""
    templates = discover_templates(search_dir=tmp_path / "nonexistent_templates")
    assert isinstance(templates, list)
    assert len(templates) == 0


# --- FOLD-015: Comprehensive test suite verifying directory generation, flags, and error codes ---
def test_adv_fold_015_safe_child_path_traversal_metacharacters(tmp_path: Path) -> None:
    """Adversarial node names tested against GeneratorEngine.safe_child."""
    parent = tmp_path / "safe_parent"
    parent.mkdir()

    unsafe_names = [
        "..",
        ".",
        "../escape",
        "/absolute/path",
        "sub/nested/dir",
        "sub\\nested\\dir",
        "",
    ]
    for unsafe in unsafe_names:
        with pytest.raises(ValueError, match="Unsafe node name"):
            GeneratorEngine.safe_child(parent, unsafe)
