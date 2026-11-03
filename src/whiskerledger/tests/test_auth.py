from __future__ import annotations

from fastapi.testclient import TestClient

from whiskerledger.settings import Settings


def test_missing_auth_header_returns_401(client: TestClient) -> None:
    response = client.post(
        "/v1/documents/read", json={"corpus": "jdex", "path": "test.md"}
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Missing bearer token"


def test_invalid_scheme_returns_401(client: TestClient) -> None:
    response = client.post(
        "/v1/documents/read",
        json={"corpus": "jdex", "path": "test.md"},
        headers={"Authorization": "Basic dXNlcjpwYXNz"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Missing bearer token"


def test_invalid_bearer_token_returns_401(client: TestClient) -> None:
    response = client.post(
        "/v1/documents/read",
        json={"corpus": "jdex", "path": "test.md"},
        headers={"Authorization": "Bearer wrong-key-here-123456789012345"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid bearer token"


def test_valid_bearer_token_authenticates(
    client: TestClient, fake_settings: Settings, auth_header: dict[str, str]
) -> None:
    # Set up a readable file to confirm 200 response when authorized
    test_file = fake_settings.jdex_root / "test.md"
    test_file.write_text("# Authorized Doc\n\nContent here.", encoding="utf-8")

    response = client.post(
        "/v1/documents/read",
        json={"corpus": "jdex", "path": "test.md"},
        headers=auth_header,
    )
    assert response.status_code == 200
    assert response.json()["corpus"] == "jdex"


def test_health_endpoints_do_not_require_auth(client: TestClient) -> None:
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").status_code == 200
