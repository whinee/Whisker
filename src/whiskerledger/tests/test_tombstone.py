from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from whiskerledger.main import Services
from whiskerledger.policy import IndexPolicy
from whiskerledger.settings import Settings
from whiskerledger.storage import LexicalStore, purge_tombstone

SOURCE = "20-29 Sysadmin/retired.md"
OTHER = "20-29 Sysadmin/kept.md"
COLLECTION = "personal_memory"


class FakeVectorDeleter:
    """Records Qdrant delete calls. Never contacts a server."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []
        self.fail = False

    def delete_source(self, collection: str, corpus: str, source_path: str) -> None:
        if self.fail:
            raise ConnectionError("fake qdrant unavailable")
        self.calls.append((collection, corpus, source_path))


def _seed(store: LexicalStore, corpus: str, source: str, point_prefix: str) -> None:
    store.replace_source(
        corpus=corpus,
        source_path=source,
        sha256=f"sha-{point_prefix}",
        indexed_at="2026-11-01T00:00:00+00:00",
        chunks=[
            {
                "point_id": f"{point_prefix}-1",
                "title": "Retired runbook",
                "heading": "Steps",
                "text": "zebrafish migration checklist for the old cluster",
                "tags": ["ops"],
            },
            {
                "point_id": f"{point_prefix}-2",
                "title": "Retired runbook",
                "heading": "Notes",
                "text": "zebrafish rollback notes",
                "tags": [],
            },
        ],
    )


def _fts_ids(path: Path, source: str) -> list[str]:
    with sqlite3.connect(path) as db:
        rows = db.execute(
            "SELECT point_id FROM chunks_fts WHERE source_path=? ORDER BY point_id",
            (source,),
        ).fetchall()
    return [str(row[0]) for row in rows]


def test_tombstone_purges_vectors_fts_and_appends_audit(tmp_path: Path) -> None:
    db_path = tmp_path / "index.sqlite3"
    store = LexicalStore(db_path)
    _seed(store, "memory", SOURCE, "retired")
    _seed(store, "memory", OTHER, "kept")
    vectors = FakeVectorDeleter()

    removed = purge_tombstone(
        vectors=vectors,
        lexical=store,
        collection=COLLECTION,
        corpus="memory",
        source_path=SOURCE,
    )

    assert removed == ["retired-1", "retired-2"]
    assert vectors.calls == [(COLLECTION, "memory", SOURCE)]
    assert (
        store.search("zebrafish", ["memory"], 10) != []
    )  # other source still searchable
    assert _fts_ids(db_path, SOURCE) == []
    assert _fts_ids(db_path, OTHER) == ["kept-1", "kept-2"]
    assert SOURCE not in store.file_states("memory")
    assert OTHER in store.file_states("memory")

    audit = store.audit_rows()
    assert len(audit) == 1
    row = audit[0]
    assert row["action"] == "tombstone_purge"
    assert row["corpus"] == "memory"
    assert row["source_path"] == SOURCE
    assert json.loads(row["point_ids_json"]) == ["retired-1", "retired-2"]
    assert row["reason"] == "status: tombstone"
    assert row["occurred_at"]


def test_vector_failure_leaves_fts_and_audit_untouched(tmp_path: Path) -> None:
    store = LexicalStore(tmp_path / "index.sqlite3")
    _seed(store, "memory", SOURCE, "retired")
    vectors = FakeVectorDeleter()
    vectors.fail = True

    with pytest.raises(ConnectionError):
        purge_tombstone(
            vectors=vectors,
            lexical=store,
            collection=COLLECTION,
            corpus="memory",
            source_path=SOURCE,
        )

    assert store.search("zebrafish", ["memory"], 10) != []
    assert store.audit_rows() == []


def test_repeat_tombstone_is_idempotent_and_audited_each_time(tmp_path: Path) -> None:
    store = LexicalStore(tmp_path / "index.sqlite3")
    _seed(store, "memory", SOURCE, "retired")
    vectors = FakeVectorDeleter()
    kwargs: dict[str, Any] = {
        "vectors": vectors,
        "lexical": store,
        "collection": COLLECTION,
        "corpus": "memory",
        "source_path": SOURCE,
    }
    purge_tombstone(**kwargs)
    second = purge_tombstone(**kwargs)

    assert second == []
    assert len(store.audit_rows()) == 2
    assert store.audit_rows()[1]["point_ids_json"] == "[]"


def test_audit_rows_are_immutable(tmp_path: Path) -> None:
    store = LexicalStore(tmp_path / "index.sqlite3")
    _seed(store, "memory", SOURCE, "retired")
    purge_tombstone(
        vectors=FakeVectorDeleter(),
        lexical=store,
        collection=COLLECTION,
        corpus="memory",
        source_path=SOURCE,
    )

    with sqlite3.connect(tmp_path / "index.sqlite3") as db:
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            db.execute("UPDATE audit_log SET reason='edited'")
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            db.execute("DELETE FROM audit_log")
    assert store.audit_rows()[0]["reason"] == "status: tombstone"


def test_quarantined_statuses_stay_excluded_from_index(tmp_path: Path) -> None:
    policy_file = tmp_path / "policy.yaml"
    policy_file.write_text(
        "memory:\n  exclude_prefixes: []\n  exclude_path_terms: []\n"
        "  exclude_directory_names: []\n",
        encoding="utf-8",
    )
    policy = IndexPolicy(policy_file)
    for status in ("proposal", "needs-review"):
        assert policy.excluded("memory", SOURCE, {"status": status})


TOMBSTONE_BODY = (
    "---\nstatus: tombstone\n---\n# Retired\n\nzebrafish retired procedure\n"
)
LIVE_BODY = "# Live\n\nzebrafish live procedure\n"


def test_tombstone_file_purged_on_corpus_index_and_never_reindexed(
    fake_settings: Settings, test_services: Services
) -> None:
    live = fake_settings.memory_root / "live.md"
    doomed = fake_settings.memory_root / "retired.md"
    live.write_text(LIVE_BODY, encoding="utf-8")
    doomed.write_text("# Retired\n\nzebrafish retired procedure\n", encoding="utf-8")
    first = test_services.indexer.index_corpus("memory")
    assert first["indexed"] == 2
    assert test_services.lexical.file_states("memory").keys() >= {
        "retired.md",
        "live.md",
    }

    doomed.write_text(TOMBSTONE_BODY, encoding="utf-8")
    second = test_services.indexer.index_corpus("memory")
    assert second["indexed"] == 0
    assert second["removed"] == 1
    assert "retired.md" not in test_services.lexical.file_states("memory")
    assert _fts_ids(fake_settings.data_dir / "test-index.sqlite3", "retired.md") == []
    assert _fts_ids(fake_settings.data_dir / "test-index.sqlite3", "live.md") != []
    assert [r["source_path"] for r in test_services.lexical.audit_rows()] == [
        "retired.md"
    ]

    # Repeat runs leave the tombstone out: no re-index, no extra audit row.
    third = test_services.indexer.index_corpus("memory")
    assert third["indexed"] == 0
    assert third["removed"] == 0
    assert len(test_services.lexical.audit_rows()) == 1


def test_tombstone_single_file_purges_and_never_reindexes(
    fake_settings: Settings, test_services: Services
) -> None:
    doomed = fake_settings.memory_root / "retired.md"
    doomed.write_text("# Retired\n\nzebrafish retired procedure\n", encoding="utf-8")
    test_services.indexer.index_single_memory_file(doomed)
    assert "retired.md" in test_services.lexical.file_states("memory")
    assert test_services.vectors.count("personal_memory") > 0

    doomed.write_text(TOMBSTONE_BODY, encoding="utf-8")
    test_services.indexer.index_single_memory_file(doomed)
    assert test_services.vectors.count("personal_memory") == 0
    assert "retired.md" not in test_services.lexical.file_states("memory")
    assert _fts_ids(fake_settings.data_dir / "test-index.sqlite3", "retired.md") == []
    assert [r["action"] for r in test_services.lexical.audit_rows()] == [
        "tombstone_purge"
    ]
    # Still a tombstone on a later index run: nothing is written back.
    test_services.indexer.index_single_memory_file(doomed)
    assert test_services.vectors.count("personal_memory") == 0
    assert test_services.lexical.search("zebrafish", ["memory"], 5) == []


def test_tombstone_policy_exclusion_from_metadata(tmp_path: Path) -> None:
    policy_file = tmp_path / "policy.yaml"
    policy_file.write_text("memory:\n  exclude_prefixes: []\n", encoding="utf-8")
    assert IndexPolicy(policy_file).excluded("memory", "x.md", {"status": "tombstone"})
