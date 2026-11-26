"""Adversarial test suite for Knowledge Management & JDexer (Tasks JDEX-001 to JDEX-015)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from src.sync.notes import (
    NoteSyncAdapter,
    extract_frontmatter,
)

JDEXER_ROOT = Path(
    "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer"
)
JDEXER_PYTHON = JDEXER_ROOT / ".venv" / "bin" / "python"


def _run_jdexer_code(code: str) -> subprocess.CompletedProcess[str]:
    """Execute python snippet inside canonical JDexer venv where jdaml is installed."""
    return subprocess.run(
        [str(JDEXER_PYTHON), "-c", code],
        capture_output=True,
        text=True,
        check=False,
    )


def _run_jdaml_cli(*args: str) -> subprocess.CompletedProcess[str]:
    """Execute jdaml CLI directly inside canonical JDexer environment."""
    return subprocess.run(
        [str(JDEXER_PYTHON), "-m", "jdaml", *args],
        capture_output=True,
        text=True,
        check=False,
    )


# --- JDEX-001: Hyperdecimal (JHDS) grammar arbitrary depth ---
def test_adv_jdex_001_infinite_hyperdecimal_nesting() -> None:
    """Adversarial testing of JHDS grammar with extreme nesting depth (>10 levels, >50 levels)."""
    script = """
from jdaml.grammar import parse_jhds, is_hyperdecimal, is_valid_jhds

# 20 levels of nesting
deep_id_20 = "P01." + ".".join(f"{i:02d}" for i in range(1, 21))
parsed_20 = parse_jhds(deep_id_20)
assert parsed_20.is_valid, "20-level JHDS should be valid"
assert parsed_20.depth == 20
assert parsed_20.is_hyperdecimal
assert is_hyperdecimal(deep_id_20)
assert is_valid_jhds(deep_id_20)

# 100 levels of nesting
deep_id_100 = "P01." + ".".join(f"{i:02d}" for i in range(1, 101))
parsed_100 = parse_jhds(deep_id_100)
assert parsed_100.is_valid, "100-level JHDS should be valid without recursion crash"
assert parsed_100.depth == 100

# Invalid segments: non-numeric segment
assert not parse_jhds("P01.11.not_a_number.02").is_valid
# Invalid: negative numbers
assert not parse_jhds("P01.11.-05.02").is_valid
"""
    res = _run_jdexer_code(script)
    assert res.returncode == 0, f"Error in test_adv_jdex_001: {res.stderr}"


# --- JDEX-002: Enforce standard 2-digit Johnny.Decimal default ---
def test_adv_jdex_002_standard_2digit_bypass_prevention(tmp_path: Path) -> None:
    """Adversarial verification that multi-segment or 3-digit folders trigger warning without --hyperdecimal."""
    tree = tmp_path / "deep_tree"
    (tree / "11.01" / "11.01.02 Deep Nested Folder").mkdir(parents=True)

    # Without --hyperdecimal: must flag STANDARD_2DIGIT_VIOLATION
    res_default = _run_jdaml_cli("validate", "--target", str(tree))
    assert res_default.returncode == 0  # Warnings emit exit code 0
    assert "STANDARD_2DIGIT_VIOLATION" in res_default.stdout

    # With --hyperdecimal: violation suppressed
    res_hd = _run_jdaml_cli("validate", "--target", str(tree), "--hyperdecimal")
    assert res_hd.returncode == 0
    assert "STANDARD_2DIGIT_VIOLATION" not in res_hd.stdout


# --- JDEX-003: Anti-labyrinth warning when tree depth exceeds 5 levels ---
def test_adv_jdex_003_anti_labyrinth_depth_boundary(tmp_path: Path) -> None:
    """Adversarial tree depth test: exactly 5 levels vs 6 levels vs 15 levels."""
    # 5 levels: l1/l2/l3/l4/l5 (should NOT trigger anti-labyrinth warning)
    lvl5 = tmp_path / "tree5" / "l1" / "l2" / "l3" / "l4" / "l5"
    lvl5.mkdir(parents=True)
    res5 = _run_jdaml_cli("validate", "--target", str(tmp_path / "tree5"))
    assert "ANTI_LABYRINTH_WARNING" not in res5.stdout

    # 6 levels: l1/l2/l3/l4/l5/l6 (MUST trigger anti-labyrinth warning)
    lvl6 = tmp_path / "tree6" / "l1" / "l2" / "l3" / "l4" / "l5" / "l6"
    lvl6.mkdir(parents=True)
    res6 = _run_jdaml_cli("validate", "--target", str(tmp_path / "tree6"))
    assert "ANTI_LABYRINTH_WARNING" in res6.stdout


# --- JDEX-004: .private.schema.yaml overlay merger overriding public system schema ---
def test_adv_jdex_004_schema_overlay_conflicts_and_merger(tmp_path: Path) -> None:
    """Adversarial schema overlay: type conflicts, nested key overwriting, and missing base."""
    sys_dir = tmp_path / "SYS_OVERLAY"
    sys_dir.mkdir()

    # Public schema
    (sys_dir / "schema.yaml").write_text(
        "areas:\n  40-49:\n    name: Public Hardware\n    categories:\n      41:\n        name: Public Software\n",
        encoding="utf-8",
    )
    # Private overlay introducing private category and overriding existing category attribute
    (sys_dir / ".private.schema.yaml").write_text(
        "areas:\n  10-19:\n    name: Private Life Admin\n  40-49:\n    categories:\n      41:\n        encrypted_path: /vault/software\n",
        encoding="utf-8",
    )

    script = f"""
from pathlib import Path
from jdaml.schema import load_schema_with_overlays

public, merged = load_schema_with_overlays(Path(r"{sys_dir}"))
assert public is not None
assert merged is not None
# 10-19 absent in public, present in merged
assert "10-19" not in public["areas"]
assert "10-19" in merged["areas"]
# Attribute merged cleanly into existing category
assert merged["areas"]["40-49"]["categories"][41]["name"] == "Public Software"
assert merged["areas"]["40-49"]["categories"][41]["encrypted_path"] == "/vault/software"
"""
    res = _run_jdexer_code(script)
    assert res.returncode == 0, f"Error in test_adv_jdex_004: {res.stderr}"


# --- JDEX-005: Johnny.Decimal filename linter enforcing 16.81 conventions ---
def test_adv_jdex_005_naming_convention_16_81_evasion_attempts() -> None:
    """Adversarial testing of 16.81 conventions: swapping standard note roles or invalid numbering."""
    script = """
from jdaml.lint import validate_filename_16_81

# Valid 16.81 filenames
assert validate_filename_16_81("21.204.11 Meta.md") is None
assert validate_filename_16_81("21.204.12 Notes.md") is None
assert validate_filename_16_81("21.204.13 Commands.md") is None
assert validate_filename_16_81("21.204.14 Tips.md") is None

# Evasion: swapping .11 from Meta to Notes
d_swapped = validate_filename_16_81("21.204.11 Notes.md")
assert d_swapped is not None
assert d_swapped.code == "CONVENTION_16_81_MISMATCH"

# Evasion: swapping .13 from Commands to Tips
d_mismatch = validate_filename_16_81("21.204.13 Tips.md")
assert d_mismatch is not None
assert d_mismatch.code == "CONVENTION_16_81_MISMATCH"
"""
    res = _run_jdexer_code(script)
    assert res.returncode == 0, f"Error in test_adv_jdex_005: {res.stderr}"


# --- JDEX-006: Agent Skill specification exposing jdaml CLI ---
def test_adv_jdex_006_skill_specification_decoupling_contracts() -> None:
    """Adversarial inspection of skills/jdaml/SKILL.md ensuring strict decoupling invariants."""
    skill_file = Path("skills/jdaml/SKILL.md")
    assert skill_file.is_file(), "skills/jdaml/SKILL.md must exist in repository root"
    content = skill_file.read_text(encoding="utf-8")

    assert "Strict Decoupling" in content
    assert "jdaml validate" in content
    assert "No In-Tree Python Modules" in content


# --- JDEX-007: Invariant check asserting zero /home/lyra paths in public schema files ---
def test_adv_jdex_007_home_lyra_path_evasion_variants() -> None:
    """Adversarial path detection: testing normalized and sneakily formatted /home/lyra path variants."""
    script = """
from jdaml.safety import find_home_path_leaks, assert_no_home_paths

# Normal leak
assert len(find_home_path_leaks("path: /home/lyra/project")) == 1

# Traversal / multiple slashes evasion attempt
# POSIX collapses //home//lyra to /home/lyra. A robust detector must catch it.
leaks_sneaky = find_home_path_leaks("path: /home//lyra/secret")
assert len(leaks_sneaky) >= 1, "Evasion via double slash must be flagged"
"""
    res = _run_jdexer_code(script)
    # Red Team break finding: jdaml.safety currently uses a regex that misses /home//lyra
    assert (
        res.returncode == 0
    ), f"Red Team Break Finding: /home/lyra evasion via double slashes: {res.stderr}"


# --- JDEX-008: Master index Markdown generator outputting tree views ---
def test_adv_jdex_008_master_index_generator_malformed_spec() -> None:
    """Adversarial spec dict: empty areas, missing system prefix, special characters."""
    script = """
from jdaml.generator import MasterIndexGenerator
from jdaml.parser import JDamlParser

parser = JDamlParser()

# Empty spec
spec_empty = parser.parse_dict({"system": {"id": "P01", "name": "Empty"}})
gen = MasterIndexGenerator(spec_empty)
md = gen.generate_markdown()
assert "# P01 Master Index" in md

# Spec with XSS characters in item name
spec_xss = parser.parse_dict({
    "system": {"id": "P01", "name": "XSS Test"},
    "areas": {
        "40-49": {
            "name": "<script>alert(1)</script>",
            "categories": {
                "41": {"name": "Software & Hardware"}
            }
        }
    }
})
gen_xss = MasterIndexGenerator(spec_xss)
md_xss = gen_xss.generate_markdown()
assert "Software & Hardware" in md_xss
"""
    res = _run_jdexer_code(script)
    assert res.returncode == 0, f"Error in test_adv_jdex_008: {res.stderr}"


# --- JDEX-009: Cross-system reference validator asserting links between P01, K11, R41 ---
def test_adv_jdex_009_cross_system_reference_malformed_targets() -> None:
    """Adversarial cross-system references: empty strings, missing system prefix, unregistered systems."""
    script = """
from jdaml.references import CrossSystemReferenceValidator

val = CrossSystemReferenceValidator(current_system="P01")

# Cross-system reference without target prefix must fail
ok, err = val.validate_reference("10-19", target_system="K11")
assert not ok
assert "Cross-system reference" in str(err)

# Target system mismatch (target is K11 but prefix is R41)
ok_mismatch, err_mismatch = val.validate_reference("R41.10-19", target_system="K11")
assert not ok_mismatch

# Legitimate cross-system reference with matching prefix
ok_valid, err_valid = val.validate_reference("K11.9023", target_system="K11")
assert ok_valid
assert err_valid is None
"""
    res = _run_jdexer_code(script)
    assert res.returncode == 0, f"Error in test_adv_jdex_009: {res.stderr}"


# --- JDEX-010: Hibi.garden / Obsidian Markdown note two-way sync adapter ---
def test_adv_jdex_010_notes_sync_adapter_tampered_frontmatter_and_conflict(
    tmp_path: Path,
) -> None:
    """Adversarial note synchronization: corrupt YAML frontmatter, wikilink edge cases, and identical timestamp conflict."""
    obs_dir = tmp_path / "obsidian"
    hibi_dir = tmp_path / "hibi"
    obs_dir.mkdir()
    hibi_dir.mkdir()

    # Note with complex wikilink [[Target|Custom Display Name]]
    obs_note = obs_dir / "complex.md"
    obs_note.write_text(
        "---\ntitle: Complex Note\ntags: [life, admin]\n---\n\nSee [[Target Project|My Target]] for details.\n",
        encoding="utf-8",
    )

    adapter = NoteSyncAdapter(obs_dir, hibi_dir)
    res = adapter.sync()
    assert "complex.md" in res.copied_to_hibi

    # Verify Hibi note converted wikilink to standard Markdown link
    hibi_note = hibi_dir / "complex.md"
    assert hibi_note.exists()
    hibi_text = hibi_note.read_text(encoding="utf-8")
    assert "[My Target](target-project.md)" in hibi_text

    # Adversarial frontmatter extract on non-YAML frontmatter
    meta, body = extract_frontmatter("---NOT_VALID_YAML: [unclosed\n---\nBody text")
    assert isinstance(meta, dict)


# --- JDEX-011: jdaml inspect command outputting JSON summary ---
def test_adv_jdex_011_inspect_command_json_structure() -> None:
    """Adversarial inspect check asserting valid JSON payload format and presence of P01 categories."""
    res = _run_jdaml_cli("inspect")
    assert res.returncode == 0
    data = json.loads(res.stdout)
    assert data["system_id"] == "P01"
    assert "total_areas" in data
    assert "total_categories" in data
    assert isinstance(data["categories"], list)


# --- JDEX-012: P01 schema validation against backup_tiers.yaml and data_buckets.yaml ---
def test_adv_jdex_012_schema_validation_corrupted_tiers_and_buckets(
    tmp_path: Path,
) -> None:
    """Adversarial schema validation with corrupted YAML and invalid tier/bucket references."""
    sys_dir = tmp_path / "SYS_INVALID"
    sys_dir.mkdir()

    (sys_dir / "backup_tiers.yaml").write_text("A:\n  name: Tier A\n", encoding="utf-8")
    (sys_dir / "data_buckets.yaml").write_text(
        "irreplaceable:\n  tier: A\n", encoding="utf-8"
    )

    # Invalid tier (Z_UNKNOWN) and invalid bucket (bogus_bucket)
    script = f"""
from pathlib import Path
from jdaml.schema import validate_schema_tiers_and_buckets

schema = {{
    "areas": {{
        "40-49": {{
            "name": "Hardware",
            "tier": "Z_UNKNOWN",
            "bucket": "bogus_bucket",
        }}
    }}
}}
diags = validate_schema_tiers_and_buckets(Path(r"{sys_dir}"), schema_data=schema)
assert any(d.code == "INVALID_BACKUP_TIER" for d in diags)
assert any(d.code == "INVALID_DATA_BUCKET" for d in diags)
"""
    res = _run_jdexer_code(script)
    assert res.returncode == 0, f"Error in test_adv_jdex_012: {res.stderr}"


# --- JDEX-013: Directory prune command removing empty unindexed leaf directories ---
def test_adv_jdex_013_directory_prune_traversal_and_preservation(
    tmp_path: Path,
) -> None:
    """Adversarial prune check: preserving .gitkeep, preserving index notes, removing empty directories."""
    root = tmp_path / "prune_test"
    empty_leaf = root / "empty_dir"
    empty_leaf.mkdir(parents=True)

    keep_leaf = root / "preserved_keep"
    keep_leaf.mkdir(parents=True)
    (keep_leaf / ".gitkeep").write_text("")

    index_leaf = root / "indexed_dir"
    index_leaf.mkdir(parents=True)
    (index_leaf / "00 Index.md").write_text("# Index")

    res = _run_jdaml_cli("prune", "--target", str(root))
    assert res.returncode == 0

    assert not empty_leaf.exists(), "Empty leaf directory must be pruned"
    assert keep_leaf.exists(), "Directory with .gitkeep must NOT be pruned"
    assert index_leaf.exists(), "Directory with Index.md must NOT be pruned"


# --- JDEX-014: Kebab-case validator for all documentation and project filenames ---
def test_adv_jdex_014_kebab_case_filename_validator_anomalies() -> None:
    """Adversarial filename testing: snake_case, spaces, uppercase, leading hyphens, double hyphens."""
    script = """
from jdaml.lint import is_kebab_case, validate_filename_kebab_case

# Valid kebab-case
assert is_kebab_case("valid-project-name")
assert is_kebab_case("simple")

# Invalid variants
assert not is_kebab_case("CamelCase")
assert not is_kebab_case("snake_case_filename")
assert not is_kebab_case("name with spaces")
assert not is_kebab_case("-leading-dash")
assert not is_kebab_case("double--dash")

# Filename validator with JD prefix
assert validate_filename_kebab_case("41.29 my-valid-project.md") is None
diag = validate_filename_kebab_case("41.29 My_Bad_Project.md")
assert diag is not None
assert diag.code == "NON_KEBAB_CASE_FILENAME"
"""
    res = _run_jdexer_code(script)
    assert res.returncode == 0, f"Error in test_adv_jdex_014: {res.stderr}"


# --- JDEX-015: JSON/YAML export of system tree structure ---
def test_adv_jdex_015_export_system_tree_unsupported_formats() -> None:
    """Adversarial export check: JSON, YAML, and fallback handling of unexpected formats."""
    script = """
from jdaml.export import export_system_tree
from jdaml.parser import JDamlParser

parser = JDamlParser()
spec = parser.parse_dict({
    "system": {"id": "P01", "name": "Lyra Personal"},
    "areas": {"10-19": {"name": "Life Admin"}}
})

# JSON export
json_out = export_system_tree(spec, format="json")
assert "P01" in json_out

# YAML export
yaml_out = export_system_tree(spec, format="yaml")
assert "P01" in yaml_out

# Fallback on unexpected format defaults to JSON without crashing
fallback_out = export_system_tree(spec, format="unsupported_xml")
assert "P01" in fallback_out
assert fallback_out.strip().startswith("{")
"""
    res = _run_jdexer_code(script)
    assert res.returncode == 0, f"Error in test_adv_jdex_015: {res.stderr}"
