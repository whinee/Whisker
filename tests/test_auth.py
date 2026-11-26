"""Unit tests for Whisker core API authentication and token verification."""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from whisker.core.auth import (
    MAX_TOKEN_BYTES,
    TokenVerificationCache,
    verify_api_key,
)


def test_verify_api_key_valid() -> None:
    assert verify_api_key("valid-secret-12345", "valid-secret-12345") is True


def test_verify_api_key_invalid() -> None:
    assert verify_api_key("wrong-secret-00000", "valid-secret-12345") is False


def test_verify_api_key_non_ascii_unicode_raises_401() -> None:
    with pytest.raises(HTTPException) as exc_info:
        verify_api_key("🔑", "valid-secret-12345")
    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid authentication credentials"


def test_verify_api_key_raw_non_ascii_raises_401() -> None:
    with pytest.raises(HTTPException) as exc_info:
        verify_api_key("\x80\xff", "valid-secret-12345")
    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid authentication credentials"


def test_verify_api_key_bytes_non_ascii_raises_401() -> None:
    with pytest.raises(HTTPException) as exc_info:
        verify_api_key(b"\x80\xff", "valid-secret-12345")
    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid authentication credentials"


def test_verify_api_key_bytes_valid_ascii() -> None:
    assert verify_api_key(b"valid-secret-12345", "valid-secret-12345") is True


def test_verify_api_key_oversized_token_raises_401() -> None:
    huge_token = "A" * (MAX_TOKEN_BYTES + 1)
    with pytest.raises(HTTPException) as exc_info:
        verify_api_key(huge_token, "valid-secret-12345")
    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid authentication credentials"


def test_token_verification_cache_capacity_and_eviction() -> None:
    cache = TokenVerificationCache(ttl_seconds=60.0, max_entries=5)
    for i in range(10):
        key = f"token-{i}"
        assert cache.verify(key, "expected-key") is False
    assert len(cache._cache) <= 5
