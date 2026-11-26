"""Ordered model routing with failover for WhiskerTalk streamed turns.

A provider is tried in order. It fails over to the next provider only when it
fails before the first token and the failure is retryable (HTTP 429, HTTP 5xx,
or quota exhaustion). A failure after tokens have been sent is reported as an
error, because the client already shows partial output from the first model.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Any, Protocol


class ProviderError(Exception):
    """A provider call failed. ``status`` is the HTTP status when known."""

    def __init__(
        self, message: str, status: int | None = None, quota: bool = False
    ) -> None:
        super().__init__(message)
        self.status = status
        self.quota = quota

    @property
    def retryable(self) -> bool:
        if self.quota or self.status == 429:
            return True
        return self.status is not None and self.status >= 500


class ChatProvider(Protocol):
    """Named model backend that yields text deltas for a message history."""

    name: str

    def stream(self, messages: list[dict[str, str]]) -> Iterable[str]: ...


def _reason(exc: ProviderError) -> str:
    if exc.quota:
        return "quota"
    return str(exc.status) if exc.status is not None else "error"


def stream_with_failover(
    providers: list[ChatProvider], messages: list[dict[str, str]]
) -> Iterator[dict[str, Any]]:
    """Yield ``start``, ``failover``, ``token``, ``done`` or ``error`` events in order."""
    if not providers:
        yield {"type": "error", "detail": "No chat model provider configured"}
        return

    for index, provider in enumerate(providers):
        yield {"type": "start", "model": provider.name}
        started = False
        try:
            for text in provider.stream(messages):
                started = True
                yield {"type": "token", "text": text}
        except ProviderError as exc:
            has_next = index + 1 < len(providers)
            if started or not exc.retryable or not has_next:
                yield {"type": "error", "model": provider.name, "detail": str(exc)}
                return
            yield {
                "type": "failover",
                "from": provider.name,
                "to": providers[index + 1].name,
                "reason": _reason(exc),
            }
            continue
        yield {"type": "done", "model": provider.name}
        return
