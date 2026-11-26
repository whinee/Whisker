"""Tests for the P01/K11/R41 tri-system boundary guard."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from whisker.core import create_app
from whisker.privacy import BoundaryGuard, BoundaryViolation, System

TEST_API_KEY = "test-api-key-for-unit-tests-only"  # gitleaks:allow
AUTH = {"Authorization": f"Bearer {TEST_API_KEY}"}


def test_cross_system_denied_by_default() -> None:
    guard = BoundaryGuard()
    with pytest.raises(BoundaryViolation, match="BOUNDARY WARNING"):
        guard.check(System.K11, System.P01)
    with pytest.raises(BoundaryViolation):
        guard.check(System.R41, System.K11)


def test_same_system_allowed() -> None:
    guard = BoundaryGuard()
    for system in System:
        guard.check(system, system)


def test_override_allows_then_expires_with_session() -> None:
    guard = BoundaryGuard()
    with guard:
        guard.override_until_session_close()
        guard.check(System.K11, System.P01)
        assert guard.override_active
    assert not guard.override_active
    with pytest.raises(BoundaryViolation):
        guard.check(System.K11, System.P01)


def test_override_does_not_carry_into_new_guard() -> None:
    first = BoundaryGuard()
    first.override_until_session_close()
    second = BoundaryGuard()
    with pytest.raises(BoundaryViolation):
        second.check(System.R41, System.P01)


def test_api_refuses_cross_system_without_override(tmp_path: Path) -> None:
    guard = BoundaryGuard()
    app = create_app(
        tmp_path / "b.db", api_key=TEST_API_KEY, system=System.P01, boundary_guard=guard
    )
    with TestClient(app) as client:
        assert client.get("/api/v1/work/tasks", headers=AUTH).status_code == 200
        denied = client.get(
            "/api/v1/work/tasks", headers={**AUTH, "X-Whisker-System": "K11"}
        )
        assert denied.status_code == 403
        assert "BOUNDARY WARNING" in denied.json()["detail"]
        assert (
            client.get(
                "/api/v1/work/tasks", headers={**AUTH, "X-Whisker-System": "P01"}
            ).status_code
            == 200
        )
        assert (
            client.get(
                "/api/v1/work/tasks", headers={**AUTH, "X-Whisker-System": "XX"}
            ).status_code
            == 400
        )

        guard.override_until_session_close()
        assert (
            client.get(
                "/api/v1/work/tasks", headers={**AUTH, "X-Whisker-System": "K11"}
            ).status_code
            == 200
        )

        guard.close_session()
        assert (
            client.get(
                "/api/v1/work/tasks", headers={**AUTH, "X-Whisker-System": "K11"}
            ).status_code
            == 403
        )
