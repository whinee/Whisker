from __future__ import annotations

from pathlib import Path

from whiskerledger.policy import IndexPolicy
from whiskerledger.storage import LexicalStore


def test_lexical_store_replace_search_and_stats(tmp_path: Path) -> None:
    store = LexicalStore(tmp_path / "index.sqlite3")
    store.replace_source(
        corpus="jdex",
        source_path="20-29 Sysadmin/cifs.md",
        sha256="abc",
        indexed_at="2026-11-02T00:00:00+00:00",
        chunks=[
            {
                "point_id": "point-1",
                "title": "CIFS automounts",
                "heading": "Linux troubleshooting",
                "text": "CIFS automounts can cause stale mount problems.",
                "tags": ["linux", "cifs"],
            }
        ],
    )

    results = store.search("CIFS automounts", ["jdex"], 5)
    assert len(results) == 1
    assert results[0]["point_id"] == "point-1"
    assert store.file_states("jdex")["20-29 Sysadmin/cifs.md"] == "abc"
    assert store.stats()["chunks"]["jdex"] == 1

    store.remove_source("jdex", "20-29 Sysadmin/cifs.md")
    assert store.search("CIFS automounts", ["jdex"], 5) == []


def test_lexical_store_empty_corpus_behavior(tmp_path: Path) -> None:
    store = LexicalStore(tmp_path / "index.sqlite3")
    # Search on empty database
    assert store.search("anything", ["jdex"], 5) == []
    # Search with empty corpora list
    assert store.search("anything", [], 5) == []
    # Stats on empty database
    stats = store.stats()
    assert stats["chunks"] == {}
    assert stats["files"] == {}


def test_policy_change_hash_changes(tmp_path: Path) -> None:
    policy_file = tmp_path / "policy.yaml"
    policy_file.write_text("jdex:\n  exclude_prefixes: []\n", encoding="utf-8")
    first = IndexPolicy(policy_file).version_hash
    policy_file.write_text(
        "jdex:\n  exclude_prefixes:\n    - private\n", encoding="utf-8"
    )
    second = IndexPolicy(policy_file).version_hash
    assert first != second
