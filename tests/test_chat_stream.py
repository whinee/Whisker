"""Tests for the WhiskerTalk SSE route ``POST /api/v1/chat/stream`` and model failover."""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from whisker.core import create_app
from whisker.core.chat_failover import (
    ALL_EMERGENCY_CUES,
    CODE_WORDS,
    SAFE_WORD_RESPONSES,
    SAFE_WORDS,
    ProviderError,
    stream_with_failover,
)

STREAM_API_KEY = "chat-stream-test-key-only"  # gitleaks:allow


class FakeProvider:
    def __init__(
        self, name: str, chunks: Iterable[str] = (), error: ProviderError | None = None
    ) -> None:
        self.name = name
        self._chunks = list(chunks)
        self._error = error
        self.seen: list[list[dict[str, str]]] = []

    def stream(self, messages: list[dict[str, str]]) -> Iterator[str]:
        self.seen.append(messages)
        if self._error is not None and not self._chunks:
            raise self._error
        yield from self._chunks
        if self._error is not None:
            raise self._error


def parse_events(body: str) -> list[dict[str, object]]:
    return [
        json.loads(line[len("data: ") :])
        for line in body.split("\n\n")
        if line.startswith("data: ")
    ]


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("WHISKER_BACKUP_STATE_DIR", str(tmp_path / "backup-state"))
    app = create_app(
        tmp_path / "stream.db", api_key=STREAM_API_KEY, purge_shredder=None
    )
    with TestClient(
        app, headers={"Authorization": f"Bearer {STREAM_API_KEY}"}
    ) as test_client:
        yield test_client


def make_session(client: TestClient) -> str:
    response = client.post(
        "/api/v1/chat/sessions",
        json={"title": "Stream", "model": "lyra-claude-premium"},
    )
    assert response.status_code == 201
    return str(response.json()["session_id"])


def test_stream_unknown_session_returns_404(client: TestClient) -> None:
    response = client.post(
        "/api/v1/chat/stream", json={"session_id": "missing", "content": "hi"}
    )
    assert response.status_code == 404


def test_stream_without_providers_emits_error_and_keeps_user_turn(
    client: TestClient,
) -> None:
    session_id = make_session(client)
    response = client.post(
        "/api/v1/chat/stream", json={"session_id": session_id, "content": "hello there"}
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = parse_events(response.text)
    assert events[0]["type"] == "user"
    assert events[-1] == {
        "type": "error",
        "detail": "No chat model provider configured",
    }

    messages = client.get(f"/api/v1/chat/sessions/{session_id}/messages").json()
    assert [m["role"] for m in messages] == ["user"]
    assert messages[0]["content"] == "hello there"


def test_stream_persists_assistant_reply_after_tokens(client: TestClient) -> None:
    session_id = make_session(client)
    provider = FakeProvider("lyra-claude-premium", chunks=["Hel", "lo"])
    client.app.state.chat_providers = [provider]  # type: ignore[attr-defined]

    response = client.post(
        "/api/v1/chat/stream", json={"session_id": session_id, "content": "hi"}
    )
    events = parse_events(response.text)
    assert [e["type"] for e in events] == ["user", "start", "token", "token", "done"]
    assert events[-1] == {"type": "done", "model": "lyra-claude-premium"}

    messages = client.get(f"/api/v1/chat/sessions/{session_id}/messages").json()
    assert [(m["role"], m["content"]) for m in messages] == [
        ("user", "hi"),
        ("assistant", "Hello"),
    ]
    assert provider.seen[0] == [{"role": "user", "content": "hi"}]


def test_failover_from_claude_to_gemini_on_429(client: TestClient) -> None:
    session_id = make_session(client)
    primary = FakeProvider(
        "lyra-claude-premium", error=ProviderError("rate limited", status=429)
    )
    fallback = FakeProvider("lyra-gemini-premium", chunks=["ok"])
    client.app.state.chat_providers = [primary, fallback]  # type: ignore[attr-defined]

    response = client.post(
        "/api/v1/chat/stream", json={"session_id": session_id, "content": "hi"}
    )
    events = parse_events(response.text)
    assert {
        "type": "failover",
        "from": "lyra-claude-premium",
        "to": "lyra-gemini-premium",
        "reason": "429",
    } in events
    assert events[-1] == {"type": "done", "model": "lyra-gemini-premium"}


def test_failover_engine_rules() -> None:
    gemini = FakeProvider("lyra-gemini-premium", chunks=["x"])

    # Quota exhaustion and 5xx fail over before the first token.
    for error in (
        ProviderError("quota", quota=True),
        ProviderError("boom", status=503),
    ):
        events = list(
            stream_with_failover([FakeProvider("a", error=error), gemini], [])
        )
        assert any(e["type"] == "failover" for e in events)

    # A 400 is not retryable and is reported without failover.
    events = list(
        stream_with_failover(
            [FakeProvider("a", error=ProviderError("bad", status=400)), gemini], []
        )
    )
    assert events[-1]["type"] == "error"
    assert not any(e["type"] == "failover" for e in events)

    # A failure after tokens started is not retried, so the client never sees two model replies mixed.
    partial = FakeProvider(
        "a", chunks=["part"], error=ProviderError("drop", status=500)
    )
    events = list(stream_with_failover([partial, gemini], []))
    assert events[-1]["type"] == "error"
    assert not any(e["type"] == "failover" for e in events)


def test_safe_and_code_words_constants() -> None:
    assert SAFE_WORDS == frozenset({"red", "orange", "yellow"})
    assert CODE_WORDS == frozenset({"black", "blue"})
    assert ALL_EMERGENCY_CUES == SAFE_WORDS | CODE_WORDS
    assert set(SAFE_WORD_RESPONSES.keys()) == ALL_EMERGENCY_CUES


def test_stream_with_failover_emergency_cues_interception() -> None:
    provider = FakeProvider("primary-model", chunks=["should not be called"])

    for cue in ALL_EMERGENCY_CUES:
        # Exact match lowercase and uppercase
        for variant in (cue, cue.upper(), f"  {cue.title()}  "):
            events = list(
                stream_with_failover([provider], [{"role": "user", "content": variant}])
            )
            assert events == [
                {"type": "start", "model": "crisis_failover"},
                {"type": "token", "text": SAFE_WORD_RESPONSES[cue]},
                {"type": "done", "model": "crisis_failover"},
            ]
            assert len(provider.seen) == 0

        # Prefix match
        events = list(
            stream_with_failover(
                [provider], [{"role": "user", "content": f"{cue} halt immediately"}]
            )
        )
        assert events == [
            {"type": "start", "model": "crisis_failover"},
            {"type": "token", "text": SAFE_WORD_RESPONSES[cue]},
            {"type": "done", "model": "crisis_failover"},
        ]
        assert len(provider.seen) == 0

        # "text" key instead of "content"
        events = list(stream_with_failover([provider], [{"role": "user", "text": cue}]))
        assert events == [
            {"type": "start", "model": "crisis_failover"},
            {"type": "token", "text": SAFE_WORD_RESPONSES[cue]},
            {"type": "done", "model": "crisis_failover"},
        ]
        assert len(provider.seen) == 0


def test_emergency_cue_interception_without_providers() -> None:
    # Works even if no LLM provider is configured
    events = list(stream_with_failover([], [{"role": "user", "content": "red"}]))
    assert events == [
        {"type": "start", "model": "crisis_failover"},
        {"type": "token", "text": SAFE_WORD_RESPONSES["red"]},
        {"type": "done", "model": "crisis_failover"},
    ]


def test_stream_endpoint_emergency_safe_word_integration(client: TestClient) -> None:
    session_id = make_session(client)
    provider = FakeProvider("lyra-claude-premium", chunks=["unreachable"])
    client.app.state.chat_providers = [provider]  # type: ignore[attr-defined]

    response = client.post(
        "/api/v1/chat/stream", json={"session_id": session_id, "content": "Red"}
    )
    assert response.status_code == 200
    events = parse_events(response.text)
    assert events[0]["type"] == "user"
    assert events[1:] == [
        {"type": "start", "model": "crisis_failover"},
        {"type": "token", "text": SAFE_WORD_RESPONSES["red"]},
        {"type": "done", "model": "crisis_failover"},
    ]
    assert len(provider.seen) == 0

    messages = client.get(f"/api/v1/chat/sessions/{session_id}/messages").json()
    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "Red"
    assert messages[1]["role"] == "assistant"
    assert messages[1]["content"] == SAFE_WORD_RESPONSES["red"]


def test_stream_endpoint_emergency_code_word_integration(client: TestClient) -> None:
    session_id = make_session(client)
    provider = FakeProvider("lyra-claude-premium", chunks=["unreachable"])
    client.app.state.chat_providers = [provider]  # type: ignore[attr-defined]

    response = client.post(
        "/api/v1/chat/stream", json={"session_id": session_id, "content": "black"}
    )
    assert response.status_code == 200
    events = parse_events(response.text)
    assert events[0]["type"] == "user"
    assert events[1:] == [
        {"type": "start", "model": "crisis_failover"},
        {"type": "token", "text": SAFE_WORD_RESPONSES["black"]},
        {"type": "done", "model": "crisis_failover"},
    ]
    assert len(provider.seen) == 0

    messages = client.get(f"/api/v1/chat/sessions/{session_id}/messages").json()
    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "black"
    assert messages[1]["role"] == "assistant"
    assert messages[1]["content"] == SAFE_WORD_RESPONSES["black"]
