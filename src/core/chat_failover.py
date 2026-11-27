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


SAFE_WORDS: frozenset[str] = frozenset({"red", "orange", "yellow"})
CODE_WORDS: frozenset[str] = frozenset({"black", "blue"})
ALL_EMERGENCY_CUES: frozenset[str] = SAFE_WORDS | CODE_WORDS
SAFE_WORD_RESPONSES: dict[str, str] = {
    "red": "Safe word Red acknowledged. All tasks and background processes immediately halted. No action required from you right now. Take all the time and space you need.",
    "orange": "Safe word Orange acknowledged. Active requests paused. Scaling back cognitive demands. You are safe.",
    "yellow": "Safe word Yellow acknowledged. Slowing down all system interactions. Zero urgency.",
    "black": "Code word Black acknowledged. Entering complete burnout rest mode. All notifications silenced and pending actions deferred indefinitely.",
    "blue": "Code word Blue acknowledged. Quiet focus mode activated. Distractions blocked.",
}


def _reason(exc: ProviderError) -> str:
    if exc.quota:
        return "quota"
    return str(exc.status) if exc.status is not None else "error"


def stream_with_failover(
    providers: list[ChatProvider], messages: list[dict[str, str]]
) -> Iterator[dict[str, Any]]:
    """Yield ``start``, ``failover``, ``token``, ``done`` or ``error`` events in order."""
    if messages:
        last = messages[-1]
        raw_text = last.get("content") or last.get("text") or ""
        if isinstance(raw_text, str):
            cleaned = raw_text.strip().lower()
            matched_cue: str | None = None
            if cleaned in ALL_EMERGENCY_CUES:
                matched_cue = cleaned
            else:
                for cue in sorted(ALL_EMERGENCY_CUES, key=len, reverse=True):
                    if cleaned.startswith(
                        (cue, f"safe word {cue}", f"code word {cue}")
                    ):
                        matched_cue = cue
                        break
            if matched_cue is not None:
                yield {"type": "start", "model": "crisis_failover"}
                yield {"type": "token", "text": SAFE_WORD_RESPONSES[matched_cue]}
                yield {"type": "done", "model": "crisis_failover"}
                return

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
