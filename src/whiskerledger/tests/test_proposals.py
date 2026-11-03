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
