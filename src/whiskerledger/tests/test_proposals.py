from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from whiskerledger.main import Services
from whiskerledger.settings import Settings


def test_proposal_path_containment_and_review_status(
    client: TestClient, auth_header: dict[str, str], fake_settings: Settings
) -> None:
    payload = {
        "title": "New Personal Observation",
        "content": "A detailed memory proposal that must be reviewed first.",
        "tags": ["personal", "notes"],
        "source": "manual-input",
    }
    response = client.post("/v1/memory/proposals", json=payload, headers=auth_header)
    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "created"
    assert data["review_status"] == "needs-review"
    assert data["path"].startswith("inbox/")
    filename = Path(data["path"]).name
    assert filename.endswith(".md")

    # File must exist inside memory_root/inbox
    created_path = fake_settings.memory_root / data["path"]
    assert created_path.is_file()
    content = created_path.read_text(encoding="utf-8")
    assert "status: needs-review" in content
    assert "type: proposed-memory" in content
    assert "A detailed memory proposal that must be reviewed first." in content


def test_proposal_unique_filenames_for_same_title(
    client: TestClient, auth_header: dict[str, str], fake_settings: Settings
) -> None:
    payload = {
        "title": "Duplicate Title Observation",
        "content": "First entry with this specific title.",
    }
    res1 = client.post("/v1/memory/proposals", json=payload, headers=auth_header)
    res2 = client.post("/v1/memory/proposals", json=payload, headers=auth_header)

    assert res1.status_code == 200
    assert res2.status_code == 200
    path1 = res1.json()["path"]
    path2 = res2.json()["path"]
    assert path1 != path2
    assert Path(path1).name != Path(path2).name


def test_proposal_quarantine_not_automatically_indexed(
    client: TestClient,
    auth_header: dict[str, str],
    fake_settings: Settings,
    test_services: Services,
) -> None:
    """Memory proposals written to inbox/ must NOT be automatically indexed."""
    payload = {
        "title": "Quarantined Proposal",
        "content": "Secret proposal that must remain unindexed until human review.",
        "tags": ["quarantine"],
    }
    response = client.post("/v1/memory/proposals", json=payload, headers=auth_header)
    assert response.status_code == 200
    data = response.json()

    # Proposal must not be marked as indexed upon creation
    assert (
        data.get("index_status") != "indexed"
    ), "Memory proposal was automatically indexed without review"

    # Stores must not have indexed chunks for this proposal
    relative_path = data["path"]
    file_states = test_services.lexical.file_states("memory")
    assert (
        relative_path not in file_states
    ), f"Proposal {relative_path} was indexed in lexical store file_states"

    lexical_hits = test_services.lexical.search("Quarantined Proposal", ["memory"], 5)
    assert len(lexical_hits) == 0, "Quarantined proposal chunk found in lexical store"


def test_proposal_quarantined_from_corpus_and_single_file_indexing(
    client: TestClient,
    auth_header: dict[str, str],
    fake_settings: Settings,
    test_services: Services,
) -> None:
    """Verify proposals in inbox/ remain unindexed during full corpus and single-file indexing."""
    payload = {
        "title": "Strictly Quarantined Observation",
        "content": "Confidential proposal data that must never appear in search results.",
        "tags": ["classified"],
    }
    response = client.post("/v1/memory/proposals", json=payload, headers=auth_header)
    assert response.status_code == 200
    data = response.json()
    rel_path = data["path"]
    abs_path = fake_settings.memory_root / rel_path

    # Attempt full corpus reindexing
    test_services.indexer.index_corpus("memory")
    # File in inbox/ is excluded by policy, so it should not be indexed
    file_states = test_services.lexical.file_states("memory")
    assert (
        rel_path not in file_states
    ), "Proposal file in inbox/ was indexed during index_corpus"

    # Attempt explicit single-file indexing on the proposal
    test_services.indexer.index_single_memory_file(abs_path)
    file_states_after = test_services.lexical.file_states("memory")
    assert (
        rel_path not in file_states_after
    ), "Proposal file was indexed during index_single_memory_file"

    # Verify search yields zero hits across lexical store
    search_hits = test_services.lexical.search(
        "Confidential proposal data", ["memory"], 5
    )
    assert len(search_hits) == 0, "Quarantined proposal content found in search results"


def test_approved_memory_indexing_and_searchability(
    fake_settings: Settings,
    test_services: Services,
) -> None:
    """Verify that once a note is outside inbox/ with active status, indexing succeeds."""
    active_note = fake_settings.memory_root / "2026-observations.md"
    active_note.write_text(
        "---\nstatus: active\ntitle: Approved Memory\ntags: [verified]\n---\n# Approved Memory\n\nVerified operational knowledge ready for retrieval.\n",
        encoding="utf-8",
    )
    test_services.indexer.index_single_memory_file(active_note)

    file_states = test_services.lexical.file_states("memory")
    assert "2026-observations.md" in file_states

    search_hits = test_services.lexical.search(
        "Verified operational knowledge", ["memory"], 5
    )
    assert len(search_hits) >= 1
    assert search_hits[0]["title"] == "Approved Memory"
