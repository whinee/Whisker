"""Fixture-only tests for groupmate reminder delivery (no live Discord or Messenger calls)."""

from __future__ import annotations

import json
import urllib.request

import pytest

from whisker.life.calendar_sync import GroupmateReminderGenerator
from whisker.life.reminders import DiscordWebhookSender, MessengerClipboardHelper

WEBHOOK = "https://discord.com/api/webhooks/1234/fake-token"
THREAD = "https://www.messenger.com/t/9999"


def _payload():
    return GroupmateReminderGenerator().generate_discord_payload(
        project_name="Thesis",
        task_name="Draft",
        due_date_str="2026-11-20",
        assigned_members=["alice"],
    )


def test_discord_sender_posts_json_and_accepts_204() -> None:
    seen: list[urllib.request.Request] = []

    def transport(req: urllib.request.Request, timeout: float) -> int:
        seen.append(req)
        return 204

    assert DiscordWebhookSender(WEBHOOK, transport=transport).send(_payload()) is True
    req = seen[0]
    assert req.get_method() == "POST"
    assert req.full_url == WEBHOOK
    body = json.loads(req.data.decode("utf-8"))
    assert "Thesis" in body["content"]


def test_discord_sender_reports_non_204_as_failure() -> None:
    sender = DiscordWebhookSender(WEBHOOK, transport=lambda req, t: 429)
    assert sender.send(_payload()) is False


@pytest.mark.parametrize(
    "url",
    [
        "http://discord.com/api/webhooks/1/x",
        "https://evil.example.com/api/webhooks/1/x",
        "https://discord.com/not-a-webhook",
    ],
)
def test_discord_sender_rejects_unsafe_urls(url: str) -> None:
    with pytest.raises(ValueError):
        DiscordWebhookSender(url, transport=lambda r, t: 204)


def test_messenger_helper_copies_without_opening_on_dry_run() -> None:
    copied: list[tuple[list[str], str]] = []
    opened: list[list[str]] = []
    helper = MessengerClipboardHelper(
        clipboard_runner=lambda cmd, text: copied.append((cmd, text)),
        opener=lambda cmd: opened.append(cmd),
        which=lambda name: "/usr/bin/" + name if name == "wl-copy" else None,
    )
    result = helper.copy_and_open("hello team", THREAD, dry_run=True)
    assert copied == [(["wl-copy"], "hello team")]
    assert opened == []
    assert result["opened"] is False


def test_messenger_helper_opens_thread_only_when_not_dry_run() -> None:
    opened: list[list[str]] = []
    helper = MessengerClipboardHelper(
        clipboard_runner=lambda cmd, text: None,
        opener=lambda cmd: opened.append(cmd),
        which=lambda name: "/usr/bin/" + name if name == "xclip" else None,
    )
    result = helper.copy_and_open("hi", THREAD, dry_run=False)
    assert opened == [["xdg-open", THREAD]]
    assert result["clipboard_tool"] == "xclip"


def test_messenger_helper_rejects_non_messenger_url() -> None:
    helper = MessengerClipboardHelper(
        clipboard_runner=lambda c, t: None, which=lambda n: "/x"
    )
    with pytest.raises(ValueError):
        helper.copy_and_open("hi", "https://example.com/t/1")


def test_messenger_helper_errors_without_clipboard_tool() -> None:
    helper = MessengerClipboardHelper(
        clipboard_runner=lambda c, t: None, which=lambda n: None
    )
    with pytest.raises(FileNotFoundError):
        helper.copy_and_open("hi", THREAD)
