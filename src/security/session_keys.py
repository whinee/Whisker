"""Session key management with automatic idle expiration and LRU capacity bounds."""

from __future__ import annotations

from .fences import (
    DEFAULT_SESSION_IDLE_TIMEOUT_SECONDS,
    SessionKeyExpiredError,
    SessionKeyManager,
)

__all__ = [
    "DEFAULT_SESSION_IDLE_TIMEOUT_SECONDS",
    "SessionKeyExpiredError",
    "SessionKeyManager",
]
