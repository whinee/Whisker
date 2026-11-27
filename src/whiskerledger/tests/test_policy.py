from __future__ import annotations

from pathlib import Path

from whiskerledger.policy import IndexPolicy, PurposeScopeACL


def test_default_policy_excludes_life_admin_and_ai_memory():
    policy = IndexPolicy(Path(__file__).parents[1] / "config" / "index-policy.yaml")
    assert policy.excluded("jdex", "10-19 Life Admin/notes.md", {})
    assert policy.excluded(
        "jdex", "00-09 System/00 Management/05 AI/memory/profile/background.md", {}
    )
    assert not policy.excluded("jdex", "20-29 Sysadmin/21 Devices/server.md", {})


def test_frontmatter_can_opt_out():
    policy = IndexPolicy(Path(__file__).parents[1] / "config" / "index-policy.yaml")
    assert policy.excluded("jdex", "notes/private.md", {"ai_index": False})
    # Explicit opt-in remains allowed if not matching exclude rules
    assert not policy.excluded("jdex", "notes/public.md", {"ai_index": True})


def test_path_traversal_non_canonical_paths_cannot_bypass_exclusions():
    """Verify non-canonical paths (../, ./) are rejected or cannot bypass policy."""
    policy = IndexPolicy(Path(__file__).parents[1] / "config" / "index-policy.yaml")

    # Non-canonical paths attempting to disguise excluded prefixes
    assert policy.excluded_path("jdex", "allowed/../10-19 Life Admin/secret.md")
    assert policy.excluded_path("jdex", "./10-19 Life Admin/secret.md")
    assert policy.excluded_path(
        "jdex", "20-29 Sysadmin/../../10-19 Life Admin/notes.md"
    )

    # Paths with dot-segments anywhere are treated as excluded
    assert policy.excluded_path("jdex", "../escape.md")
    assert policy.excluded_path("jdex", "foo/./bar.md")


def test_hidden_directories_and_files_are_excluded():
    policy = IndexPolicy(Path(__file__).parents[1] / "config" / "index-policy.yaml")
    assert policy.excluded_path("jdex", ".git/config.md")
    assert policy.excluded_path("jdex", "subfolder/.hidden_note.md")
    assert policy.excluded_path("jdex", ".obsidian/workspace.md")


def test_excluded_terms_in_path():
    policy = IndexPolicy(Path(__file__).parents[1] / "config" / "index-policy.yaml")
    assert policy.excluded_path("jdex", "20-29 Sysadmin/my_api_key_backup.md")
    assert policy.excluded_path("jdex", "notes/credential_storage.md")
    assert policy.excluded_path("jdex", "personal/passport_copy.md")


def test_excluded_directory_names():
    policy = IndexPolicy(Path(__file__).parents[1] / "config" / "index-policy.yaml")
    assert policy.excluded_path("jdex", "project/node_modules/readme.md")
    assert policy.excluded_path("jdex", "project/.venv/installed.md")
    assert policy.excluded_path("jdex", "notes/assets/diagram.md")


def test_errata_and_file_of_shame_are_excluded():
    policy = IndexPolicy(Path(__file__).parents[1] / "config" / "index-policy.yaml")
    assert policy.excluded("memory", "errata/file-of-shame.md", {}) is True
    assert policy.excluded_path("memory", "errata/file-of-shame.md") is True
    assert (
        policy.excluded(
            "jdex",
            "00-09 System/00 Management/05 AI/memory/errata/file-of-shame.md",
            {},
        )
        is True
    )
    assert (
        policy.excluded_path(
            "jdex", "00-09 System/00 Management/05 AI/memory/errata/file-of-shame.md"
        )
        is True
    )
    assert policy.excluded("memory", "memory/errata/test.md", {}) is True
    assert policy.excluded_path("memory", "memory/errata/test.md") is True
    assert policy.excluded("memory", "file-of-shame.md", {}) is True
    assert policy.excluded_path("memory", "file-of-shame.md") is True
    assert policy.excluded("jdex", "memory/errata/test.md", {}) is True
    assert policy.excluded_path("jdex", "memory/errata/test.md") is True
    assert policy.excluded("jdex", "file-of-shame.md", {}) is True
    assert policy.excluded_path("jdex", "file-of-shame.md") is True


def test_policy_excludes_00_09_system_and_clinical_banking_tags():
    policy = IndexPolicy(Path(__file__).parents[1] / "config" / "index-policy.yaml")
    # Area 00-09 System top-level prefix exclusion
    assert policy.excluded_path("jdex", "00-09 System/01 Inbox/inbox.md") is True
    assert policy.excluded("jdex", "00-09 System/05 Templates/template.md", {}) is True

    # Note tags exclusion for clinical and banking notes
    assert policy.excluded("jdex", "notes/public.md", {"tags": ["clinical"]}) is True
    assert policy.excluded("jdex", "notes/public.md", {"tags": ["psychiatric"]}) is True
    assert policy.excluded("jdex", "notes/public.md", {"tags": ["banking"]}) is True
    assert policy.excluded("jdex", "notes/public.md", {"tags": ["sensitive-banking"]}) is True
    assert policy.excluded("jdex", "notes/public.md", {"tags": ["development"]}) is False

    # Canonical Johnny.Decimal banking path conformance in PurposeScopeACL
    canonical_banking = "10-19 Life Admin/13 Money earned, saved, owed, & spent/ledger.md"
    assert PurposeScopeACL.is_banking_scope(canonical_banking) is True
    assert PurposeScopeACL.is_scope_forbidden("software_development", canonical_banking) is True
    assert PurposeScopeACL.is_scope_forbidden("personal_planning", canonical_banking) is False
