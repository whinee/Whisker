from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from fakes import FakeEmbeddingProvider
from fastapi.testclient import TestClient

from whiskerledger.main import Services
from whiskerledger.settings import Settings


def test_healthz_endpoint(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readyz_endpoint_ready(client: TestClient) -> None:
    response = client.get("/readyz")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ready"
    assert data["tei"] is True
    assert data["qdrant"] is True


def test_readyz_endpoint_degraded_when_tei_down(
    client: TestClient, fake_embeddings: FakeEmbeddingProvider
) -> None:
    fake_embeddings.should_fail = True
    response = client.get("/readyz")
    assert response.status_code == 503
    data = response.json()
    assert "detail" in data


def test_readyz_endpoint_degraded_when_qdrant_down(
    client: TestClient, test_services: Services
) -> None:
    mock_client = MagicMock()
    mock_client.get_collections.side_effect = RuntimeError("Qdrant connection refused")
    test_services.vectors.client = mock_client

    response = client.get("/readyz")
    assert response.status_code == 503
    data = response.json()
    assert "detail" in data


def test_document_endpoint_returns_404_for_missing_file(
    client: TestClient, auth_header: dict[str, str]
) -> None:
    """Document endpoint must return 404 Not Found for missing markdown files."""
    response = client.post(
        "/v1/documents/read",
        json={"corpus": "jdex", "path": "nonexistent_file.md"},
        headers=auth_header,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Markdown document not found"


def test_document_endpoint_path_traversal_escape_returns_400(
    client: TestClient, auth_header: dict[str, str], fake_settings: Settings
) -> None:
    outside = fake_settings.jdex_root.parent / "escape.md"
    outside.write_text("# Escaped", encoding="utf-8")

    response = client.post(
        "/v1/documents/read",
        json={"corpus": "jdex", "path": "../escape.md"},
        headers=auth_header,
    )
    assert response.status_code == 400
    assert "escapes" in response.json()["detail"]


def test_document_endpoint_absolute_path_escape_returns_400(
    client: TestClient, auth_header: dict[str, str], fake_settings: Settings
) -> None:
    outside = fake_settings.jdex_root.parent / "root_escape.md"
    outside.write_text("# Outside Root", encoding="utf-8")

    response = client.post(
        "/v1/documents/read",
        json={"corpus": "jdex", "path": str(outside)},
        headers=auth_header,
    )
    assert response.status_code == 400
    assert "escapes" in response.json()["detail"]


def test_document_endpoint_symlink_escape_returns_400(
    client: TestClient,
    auth_header: dict[str, str],
    fake_settings: Settings,
    tmp_path: Path,
) -> None:
    external_target = tmp_path / "outside_corpus.md"
    external_target.write_text("# External", encoding="utf-8")

    symlink_path = fake_settings.jdex_root / "symlink_escape.md"
    try:
        symlink_path.symlink_to(external_target)
    except OSError:
        return

    response = client.post(
        "/v1/documents/read",
        json={"corpus": "jdex", "path": "symlink_escape.md"},
        headers=auth_header,
    )
    assert response.status_code == 400
    assert "escapes" in response.json()["detail"]


def test_document_endpoint_excluded_by_policy_returns_403(
    client: TestClient, auth_header: dict[str, str], fake_settings: Settings
) -> None:
    secret_dir = fake_settings.jdex_root / "10-19 Life Admin"
    secret_dir.mkdir(parents=True, exist_ok=True)
    doc = secret_dir / "private.md"
    doc.write_text("# Admin\n\nSecret data.", encoding="utf-8")

    response = client.post(
        "/v1/documents/read",
        json={"corpus": "jdex", "path": "10-19 Life Admin/private.md"},
        headers=auth_header,
    )
    assert response.status_code == 403
    assert "excluded" in response.json()["detail"]


def test_document_endpoint_non_markdown_rejected(
    client: TestClient, auth_header: dict[str, str], fake_settings: Settings
) -> None:
    text_file = fake_settings.jdex_root / "sample.txt"
    text_file.write_text("plain text", encoding="utf-8")

    response = client.post(
        "/v1/documents/read",
        json={"corpus": "jdex", "path": "sample.txt"},
        headers=auth_header,
    )
    assert response.status_code == 404


def test_document_endpoint_oversized_file_returns_413(
    client: TestClient, auth_header: dict[str, str], fake_settings: Settings
) -> None:
    big_file = fake_settings.jdex_root / "huge.md"
    big_file.write_text("x" * (fake_settings.max_file_bytes + 10), encoding="utf-8")

    response = client.post(
        "/v1/documents/read",
        json={"corpus": "jdex", "path": "huge.md"},
        headers=auth_header,
    )
    assert response.status_code == 413
    assert "exceeds read limit" in response.json()["detail"]


def test_search_endpoint_fails_503_when_tei_unreachable(
    client: TestClient,
    auth_header: dict[str, str],
    fake_embeddings: FakeEmbeddingProvider,
) -> None:
    fake_embeddings.should_fail = True
    response = client.post(
        "/v1/search",
        json={"query": "test search query"},
        headers=auth_header,
    )
    assert response.status_code == 503
    assert "Retrieval dependency failed" in response.json()["detail"]


def test_search_endpoint_fails_503_when_qdrant_unreachable(
    client: TestClient, auth_header: dict[str, str], test_services: Services
) -> None:
    mock_client = MagicMock()
    mock_client.query_points.side_effect = RuntimeError("Qdrant down")
    test_services.vectors.client = mock_client

    response = client.post(
        "/v1/search",
        json={"query": "test search query"},
        headers=auth_header,
    )
    assert response.status_code == 503
    assert "Retrieval dependency failed" in response.json()["detail"]


def test_search_endpoint_returns_fused_hybrid_results(
    client: TestClient,
    auth_header: dict[str, str],
    test_services: Services,
    fake_settings: Settings,
) -> None:
    doc = fake_settings.jdex_root / "20-29 Sysadmin" / "cifs.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text(
        "---\ntitle: CIFS Mounts\ntags: [storage, cifs]\n---\n\n"
        "# Storage Admin\n\n## Troubleshooting Stale Mounts\n\n"
        "CIFS automounts can cause stale mount issues.\n",
        encoding="utf-8",
    )
    test_services.indexer.index_corpus("jdex")

    response = client.post(
        "/v1/search",
        json={"query": "CIFS automounts", "corpora": ["jdex"], "limit": 5},
        headers=auth_header,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["query"] == "CIFS automounts"
    assert len(data["results"]) >= 1
    top = data["results"][0]
    assert top["title"] == "CIFS Mounts"
    assert "score" in top
    assert top["score"] > 0
    assert len(top["retrieval_methods"]) >= 1
