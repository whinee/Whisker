"""Authentication and API key verification for Whisker core API."""

from __future__ import annotations

import hmac
import time
from typing import Annotated

from fastapi import Header, HTTPException, Request, status

MAX_TOKEN_BYTES = 4096


def _validate_ascii_token(token: str | bytes) -> str:
    """Validate token is ASCII and does not exceed maximum byte limit."""
    if isinstance(token, bytes):
        if len(token) > MAX_TOKEN_BYTES:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials",
            )
        try:
            return token.decode("ascii")
        except UnicodeDecodeError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials",
            )
    if not isinstance(token, str):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )
    if len(token) > MAX_TOKEN_BYTES:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )
    try:
        raw_bytes = token.encode("ascii")
    except UnicodeEncodeError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )
    if not token.isascii() or len(raw_bytes) > MAX_TOKEN_BYTES:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )
    return token


class TokenVerificationCache:
    """In-memory TTL cache for API token verification."""

    def __init__(self, ttl_seconds: float = 300.0, max_entries: int = 1000) -> None:
        self.ttl = ttl_seconds
        self.max_entries = max_entries
        self._cache: dict[tuple[str, str], tuple[bool, float]] = {}

    def verify(self, supplied: str | bytes, expected: str) -> bool:
        """Verify token against expected value with TTL caching and constant-time comparison."""
        supplied_clean = _validate_ascii_token(supplied)
        expected_clean = _validate_ascii_token(expected)

        now = time.monotonic()
        cache_key = (supplied_clean, expected_clean)
        cached = self._cache.get(cache_key)
        if cached is not None:
            is_valid, expires_at = cached
            if now < expires_at:
                return is_valid

        is_valid = hmac.compare_digest(supplied_clean, expected_clean)
        if len(self._cache) >= self.max_entries:
            self._cache.clear()
        self._cache[cache_key] = (is_valid, now + self.ttl)
        return is_valid

    def clear(self) -> None:
        """Clear cached verification records."""
        self._cache.clear()


default_token_cache = TokenVerificationCache()


def verify_api_key(
    supplied: str | bytes,
    expected: str,
    cache: TokenVerificationCache | None = None,
) -> bool:
    """Verify an API key against expected key using constant-time comparison and TTL cache."""
    _validate_ascii_token(supplied)
    verifier = cache if cache is not None else default_token_cache
    return verifier.verify(supplied, expected)


def get_api_key(request: Request) -> str:
    """Extract configured API key from application state."""
    key: str = getattr(request.app.state, "api_key", "")
    return key


def require_api_key(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    """FastAPI dependency enforcing constant-time Bearer token authentication with TTL cache."""
    expected: str = getattr(request.app.state, "api_key", "").strip()
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="API key not configured (WHISKER_API_KEY)",
        )
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )
    supplied = authorization.removeprefix("Bearer ").strip()
    if not verify_api_key(supplied, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid bearer token",
        )


__all__ = [
    "MAX_TOKEN_BYTES",
    "TokenVerificationCache",
    "default_token_cache",
    "get_api_key",
    "require_api_key",
    "verify_api_key",
]
