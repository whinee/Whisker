from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

filter_path = (
    Path(__file__).resolve().parent.parent / "open-webui" / "whiskerledger_filter.py"
)
spec = importlib.util.spec_from_file_location("whiskerledger_filter", filter_path)
assert spec and spec.loader
filter_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(filter_module)
Filter = filter_module.Filter


def test_filter_valves_default_configuration() -> None:
    flt = Filter()
    assert hasattr(flt, "valves")
    assert flt.valves.API_URL == "http://memory-api:8000"
    assert flt.valves.API_KEY == ""
    assert flt.valves.OWNER_EMAIL == ""
    assert flt.valves.MAX_RESULTS == 6
    assert flt.valves.CORPORA == "memory,jdex"
    assert flt.valves.TIMEOUT_SECONDS == 8.0


def test_filter_api_contract_methods() -> None:
    flt = Filter()
    assert hasattr(flt, "inlet")
    assert callable(flt.inlet)
    assert hasattr(flt, "outlet")
    assert callable(flt.outlet)
    assert hasattr(flt, "request")
    assert flt.request == flt.inlet


def test_outlet_clean_payload_passing() -> None:
    flt = Filter()
    body = {"messages": [{"role": "assistant", "content": "Hello world"}]}
    result = asyncio.run(flt.outlet(body, __user__={"email": "owner@example.com"}))
    assert result == body


def test_inlet_ignores_unauthorized_user() -> None:
    flt = Filter()
    flt.valves.OWNER_EMAIL = "authorized@example.com"
    flt.valves.API_KEY = "test-key"
    body = {"messages": [{"role": "user", "content": "What is my task?"}]}
    result = asyncio.run(
        flt.inlet(body, __user__={"email": "unauthorized@example.com"})
    )
    assert result == body
    assert len(result["messages"]) == 1


def test_inlet_fails_closed_when_owner_email_empty() -> None:
    flt = Filter()
    flt.valves.OWNER_EMAIL = ""
    flt.valves.API_KEY = "test-key"
    body = {"messages": [{"role": "user", "content": "What is my task?"}]}
    result = asyncio.run(flt.inlet(body, __user__={"email": "someone@example.com"}))
    assert result == body
    assert len(result["messages"]) == 1


def test_inlet_successful_memory_injection() -> None:
    flt = Filter()
    flt.valves.OWNER_EMAIL = "lyra@example.com"
    flt.valves.API_KEY = "valid-api-key"

    fake_items = [
        {
            "corpus": "jdex",
            "source_path": "40-49 Hardware and Software/notes.md",
            "heading": "Cyberdeck",
            "text": "Cyberdeck uses Pi Zero 2W.",
        }
    ]

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"items": fake_items}

    body = {"messages": [{"role": "user", "content": "Tell me about my cyberdeck"}]}

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp
        result = asyncio.run(flt.inlet(body, __user__={"email": "lyra@example.com"}))

    assert len(result["messages"]) == 2
    system_msg = result["messages"][0]
    assert system_msg["role"] == "system"
    assert "<!-- PERSONAL_MEMORY_BEGIN -->" in system_msg["content"]
    assert "<!-- PERSONAL_MEMORY_END -->" in system_msg["content"]
    assert (
        "jdex:40-49 Hardware and Software/notes.md#Cyberdeck" in system_msg["content"]
    )
    assert "Cyberdeck uses Pi Zero 2W." in system_msg["content"]


def test_inlet_handles_api_failure_gracefully() -> None:
    flt = Filter()
    flt.valves.OWNER_EMAIL = "lyra@example.com"
    flt.valves.API_KEY = "valid-api-key"
    body = {"messages": [{"role": "user", "content": "Help me"}]}

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.side_effect = RuntimeError("Network error")
        result = asyncio.run(flt.inlet(body, __user__={"email": "lyra@example.com"}))

    assert result == body
    assert len(result["messages"]) == 1


def test_inlet_removes_stale_memory_context() -> None:
    flt = Filter()
    flt.valves.OWNER_EMAIL = "lyra@example.com"
    flt.valves.API_KEY = "valid-api-key"

    stale_system_content = (
        "<!-- PERSONAL_MEMORY_BEGIN -->\n"
        "stale context\n"
        "<!-- PERSONAL_MEMORY_END -->"
    )
    body = {
        "messages": [
            {"role": "system", "content": stale_system_content},
            {"role": "user", "content": "Hello"},
        ]
    }

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"items": []}

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp
        result = asyncio.run(flt.inlet(body, __user__={"email": "lyra@example.com"}))

    # Stale context removed, no new items returned, so system message should be cleaned
    assert len(result["messages"]) == 1
    assert result["messages"][0]["role"] == "user"
