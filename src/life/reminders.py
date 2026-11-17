"""Groupmate reminder delivery: Discord webhook sender and Messenger copy-to-clipboard helper.

Neither helper sends Messenger messages. The Messenger path copies text and opens
the thread URL so the human pastes and sends by hand.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

from .calendar_sync import DiscordReminderPayload

DISCORD_WEBHOOK_HOSTS: tuple[str, ...] = ("discord.com", "discordapp.com")
CLIPBOARD_COMMANDS: tuple[tuple[str, ...], ...] = (
    ("wl-copy",),
    ("xclip", "-selection", "clipboard"),
    ("xsel", "--clipboard", "--input"),
)

Transport = Callable[[urllib.request.Request, float], int]


def _default_transport(request: urllib.request.Request, timeout: float) -> int:
    """Send request and return the HTTP status code."""
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return int(response.status)
    except urllib.error.HTTPError as exc:
        return exc.code


class DiscordWebhookSender:
    """Posts a reminder payload to a Discord webhook URL. Requires an allowlisted Discord host."""

    def __init__(self, webhook_url: str, transport: Transport | None = None, timeout: float = 10.0) -> None:
        parsed = urlparse(webhook_url)
        if parsed.scheme != "https" or parsed.hostname not in DISCORD_WEBHOOK_HOSTS:
            raise ValueError("Discord webhook URL must be an https URL on discord.com or discordapp.com")
        if not parsed.path.startswith("/api/webhooks/"):
            raise ValueError("Discord webhook URL must point at /api/webhooks/")
        self._url = webhook_url
        self._transport = transport or _default_transport
        self._timeout = timeout

    def send(self, payload: DiscordReminderPayload) -> bool:
        """POST payload. Returns True on HTTP 204 (Discord's webhook success status)."""
        body = json.dumps(payload.as_dict()).encode("utf-8")
        request = urllib.request.Request(
            self._url,
            data=body,
            headers={"Content-Type": "application/json", "User-Agent": "whisker-reminders/1"},
            method="POST",
        )
        status = self._transport(request, self._timeout)
        return status == 204


class MessengerClipboardHelper:
    """Copies a drafted Messenger message to the clipboard and opens the thread URL. Never sends."""

    def __init__(
        self,
        clipboard_runner: Callable[[list[str], str], None] | None = None,
        opener: Callable[[list[str]], None] | None = None,
        which: Callable[[str], str | None] = shutil.which,
    ) -> None:
        self._run = clipboard_runner or _run_clipboard
        self._open = opener or _spawn
        self._which = which

    def _clipboard_command(self) -> list[str]:
        for cmd in CLIPBOARD_COMMANDS:
            if self._which(cmd[0]):
                return list(cmd)
        raise FileNotFoundError("No clipboard tool found (install wl-clipboard, xclip, or xsel)")

    def copy_and_open(self, text: str, thread_url: str, dry_run: bool = True) -> dict[str, Any]:
        """Copy text, then open thread_url in the browser for manual paste. dry_run skips the browser launch."""
        parsed = urlparse(thread_url)
        if parsed.scheme != "https" or parsed.hostname not in ("www.messenger.com", "messenger.com"):
            raise ValueError("Messenger thread URL must be an https messenger.com URL")
        cmd = self._clipboard_command()
        self._run(cmd, text)
        opened = False
        if not dry_run:
            self._open(["xdg-open", thread_url])
            opened = True
        return {"status": "copied", "clipboard_tool": cmd[0], "thread_url": thread_url, "opened": opened}


def _run_clipboard(cmd: list[str], text: str) -> None:
    subprocess.run(cmd, input=text, text=True, check=True, timeout=10)


def _spawn(cmd: list[str]) -> None:
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
