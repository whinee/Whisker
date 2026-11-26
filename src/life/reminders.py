"""Groupmate reminder delivery: Discord webhook sender and Messenger copy-to-clipboard helper.

Neither helper sends Messenger messages. The Messenger path copies text and opens
the thread URL so the human pastes and sends by hand.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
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

    def __init__(
        self,
        webhook_url: str,
        transport: Transport | None = None,
        timeout: float = 10.0,
    ) -> None:
        parsed = urlparse(webhook_url)
        if parsed.scheme != "https" or parsed.hostname not in DISCORD_WEBHOOK_HOSTS:
            raise ValueError(
                "Discord webhook URL must be an https URL on discord.com or discordapp.com"
            )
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
            headers={
                "Content-Type": "application/json",
                "User-Agent": "whisker-reminders/1",
            },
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
        raise FileNotFoundError(
            "No clipboard tool found (install wl-clipboard, xclip, or xsel)"
        )

    def copy_and_open(
        self, text: str, thread_url: str, dry_run: bool = True
    ) -> dict[str, Any]:
        """Copy text, then open thread_url in the browser for manual paste. dry_run skips the browser launch."""
        parsed = urlparse(thread_url)
        if parsed.scheme != "https" or parsed.hostname not in (
            "www.messenger.com",
            "messenger.com",
        ):
            raise ValueError("Messenger thread URL must be an https messenger.com URL")
        cmd = self._clipboard_command()
        self._run(cmd, text)
        opened = False
        if not dry_run:
            self._open(["xdg-open", thread_url])
            opened = True
        return {
            "status": "copied",
            "clipboard_tool": cmd[0],
            "thread_url": thread_url,
            "opened": opened,
        }


def _run_clipboard(cmd: list[str], text: str) -> None:
    subprocess.run(cmd, input=text, text=True, check=True, timeout=10)


def _spawn(cmd: list[str]) -> None:
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class DeliverableNotch(str, Enum):
    """Desperation Dial notches for academic and project deliverables."""

    NOTCH_1_DEPTH_75 = "depth_75"
    NOTCH_2_CORE_50 = "core_50"
    NOTCH_3_SURVIVAL_25 = "survival_25"

    @property
    def ratio(self) -> float:
        """Numeric scaling ratio associated with this notch."""
        if self == DeliverableNotch.NOTCH_1_DEPTH_75:
            return 0.75
        if self == DeliverableNotch.NOTCH_2_CORE_50:
            return 0.50
        return 0.25


# Backwards compatibility and shorthand aliases
DeliverableNotch.NOTCH_1 = DeliverableNotch.NOTCH_1_DEPTH_75  # type: ignore[attr-defined]
DeliverableNotch.NOTCH_2 = DeliverableNotch.NOTCH_2_CORE_50  # type: ignore[attr-defined]
DeliverableNotch.NOTCH_3 = DeliverableNotch.NOTCH_3_SURVIVAL_25  # type: ignore[attr-defined]
DialNotch = DeliverableNotch


@dataclass
class AcademicDeliverable:
    """Academic deliverable container capturing task depth, requirements, and word count."""

    title: str
    requirements: list[str] = field(default_factory=list)
    word_count: int | None = None
    core_requirements: list[str] = field(default_factory=list)
    mode: str = "full"
    scale_factor: float = 1.0
    metadata: dict[str, Any] = field(default_factory=dict)


class DeliverableDial:
    """
    Desperation Dial logic scaling deliverables to 75% depth, 50% core-only, and 25% emergency survival mode.
    """

    def __init__(
        self, notch: DeliverableNotch | float | str = DeliverableNotch.NOTCH_1_DEPTH_75
    ) -> None:
        self.notch = self.parse_notch(notch)

    @classmethod
    def parse_notch(cls, value: DeliverableNotch | float | str) -> DeliverableNotch:
        """Parse raw notch representations (numeric, string, or enum) into DeliverableNotch."""
        if isinstance(value, DeliverableNotch):
            return value

        if isinstance(value, int) and not isinstance(value, bool):
            if value == 1:
                return DeliverableNotch.NOTCH_1_DEPTH_75
            if value == 2:
                return DeliverableNotch.NOTCH_2_CORE_50
            if value == 3:
                return DeliverableNotch.NOTCH_3_SURVIVAL_25
            raise ValueError(
                f"Unsupported numeric deliverable notch integer: {value}. Expected 1, 2, or 3."
            )

        if isinstance(value, float):
            if math.isclose(value, 0.75):
                return DeliverableNotch.NOTCH_1_DEPTH_75
            if math.isclose(value, 0.50):
                return DeliverableNotch.NOTCH_2_CORE_50
            if math.isclose(value, 0.25):
                return DeliverableNotch.NOTCH_3_SURVIVAL_25
            raise ValueError(
                f"Unsupported numeric deliverable notch float ratio: {value}. Expected 0.75, 0.50, or 0.25."
            )

        normalized = str(value).strip().lower()
        if normalized in ("1", "0.75", "75%", "75", "depth", "depth_75", "selective"):
            return DeliverableNotch.NOTCH_1_DEPTH_75
        if normalized in (
            "2",
            "0.5",
            "0.50",
            "50%",
            "50",
            "core",
            "core_50",
            "balanced",
        ):
            return DeliverableNotch.NOTCH_2_CORE_50
        if normalized in (
            "3",
            "0.25",
            "25%",
            "25",
            "survival",
            "survival_25",
            "emergency",
        ):
            return DeliverableNotch.NOTCH_3_SURVIVAL_25

        raise ValueError(f"Unrecognized deliverable notch descriptor: '{value}'")

    def set_notch(self, value: DeliverableNotch | float | str) -> None:
        """Update active dial notch."""
        self.notch = self.parse_notch(value)

    def scale(
        self,
        deliverable: AcademicDeliverable | list[str] | dict[str, Any],
        notch: DeliverableNotch | float | str | None = None,
    ) -> AcademicDeliverable:
        """
        Scale deliverable based on active or specified notch:
        - NOTCH_1_DEPTH_75: 75% depth of requirements and target length.
        - NOTCH_2_CORE_50: 50% core-only requirements and target length.
        - NOTCH_3_SURVIVAL_25: 25% emergency survival mode minimum viable deliverable.
        """
        active_notch = self.parse_notch(notch) if notch is not None else self.notch

        if isinstance(deliverable, list):
            obj = AcademicDeliverable(
                title="Deliverable", requirements=list(deliverable)
            )
        elif isinstance(deliverable, dict):
            obj = AcademicDeliverable(**deliverable)
        else:
            obj = deliverable

        reqs = list(obj.requirements)
        core_reqs = list(obj.core_requirements)
        ratio = active_notch.ratio

        scaled_wc: int | None = None
        if obj.word_count is not None:
            scaled_wc = max(1, int(obj.word_count * ratio))

        if active_notch == DeliverableNotch.NOTCH_1_DEPTH_75:
            # 75% depth
            count = max(1, math.ceil(len(reqs) * 0.75)) if reqs else 0
            scaled_reqs = reqs[:count]
            mode_name = "depth_75"
        elif active_notch == DeliverableNotch.NOTCH_2_CORE_50:
            # 50% core-only
            if core_reqs:
                scaled_reqs = core_reqs
            else:
                count = max(1, math.ceil(len(reqs) * 0.50)) if reqs else 0
                scaled_reqs = reqs[:count]
            mode_name = "core_50"
        else:
            # 25% emergency survival mode
            count = max(1, math.ceil(len(reqs) * 0.25)) if reqs else 0
            scaled_reqs = reqs[:count]
            mode_name = "survival_25"

        return AcademicDeliverable(
            title=obj.title,
            requirements=scaled_reqs,
            word_count=scaled_wc,
            core_requirements=core_reqs,
            mode=mode_name,
            scale_factor=ratio,
            metadata=dict(obj.metadata),
        )


def scale_deliverable(
    deliverable: AcademicDeliverable | list[str] | dict[str, Any],
    notch: DeliverableNotch | float | str,
) -> AcademicDeliverable:
    """Helper function to scale an academic deliverable via Desperation Dial."""
    return DeliverableDial(notch).scale(deliverable)


@dataclass
class CommuteFlashcard:
    """5-minute commute micro-learning review card."""

    id: str
    topic: str
    question: str
    answer: str
    estimated_minutes: int = 5
    tags: list[str] = field(default_factory=list)


class CommuteFlashcardGenerator:
    """Generates 5-minute commute micro-learning flash review cards from notes and study outlines."""

    def generate(
        self, content: str, topic: str = "Commute Review", max_cards: int = 5
    ) -> list[CommuteFlashcard]:
        """Extract bite-sized question/answer cards bounded to 5-minute micro-learning sessions."""
        cards: list[CommuteFlashcard] = []
        lines = [line.strip() for line in content.strip().splitlines() if line.strip()]

        # Try parsing key: value / term: definition / Q: ... A: ... pairs
        for line in lines:
            if len(cards) >= max_cards:
                break

            # Format: Q: Question | A: Answer
            qa_match = re.search(
                r"(?:Q:|Question:)\s*(.+?)\s*\|\s*(?:A:|Answer:)\s*(.+)",
                line,
                re.IGNORECASE,
            )
            if qa_match:
                cards.append(
                    CommuteFlashcard(
                        id=f"card-{uuid.uuid4().hex[:8]}",
                        topic=topic,
                        question=qa_match.group(1).strip(),
                        answer=qa_match.group(2).strip(),
                        estimated_minutes=5,
                    )
                )
                continue

            # Format: - **Term**: Definition or Term: Definition
            def_match = re.match(r"^[-*]?\s*(?:\*\*(.+?)\*\*|([^:]+)):\s*(.+)$", line)
            if def_match:
                term = (def_match.group(1) or def_match.group(2)).strip()
                defn = def_match.group(3).strip()
                if len(term) <= 60 and len(defn) >= 5:
                    cards.append(
                        CommuteFlashcard(
                            id=f"card-{uuid.uuid4().hex[:8]}",
                            topic=topic,
                            question=f"What is {term}?",
                            answer=defn,
                            estimated_minutes=5,
                            tags=[term.lower()],
                        )
                    )

        # Fallback if no specific pattern matched: chunk sentences
        if not cards and content.strip():
            sentences = [
                s.strip()
                for s in re.split(r"[.!?]\s+", content.strip())
                if len(s.strip()) > 15
            ]
            for idx, s in enumerate(sentences[:max_cards], 1):
                cards.append(
                    CommuteFlashcard(
                        id=f"card-{uuid.uuid4().hex[:8]}",
                        topic=topic,
                        question=f"Key Concept {idx} ({topic})",
                        answer=s,
                        estimated_minutes=5,
                    )
                )

        return cards


def generate_commute_flashcards(
    content: str,
    topic: str = "Commute Review",
    max_cards: int = 5,
) -> list[CommuteFlashcard]:
    """Helper function to generate 5-minute commute micro-learning flash review cards."""
    return CommuteFlashcardGenerator().generate(
        content, topic=topic, max_cards=max_cards
    )


PROHIBITED_HABIT_GUILT_TERMS: frozenset[str] = frozenset(
    {
        "streak",
        "streaks",
        "consecutive",
        "you missed",
        "missed days",
        "shame",
        "failure",
        "broken streak",
        "unproductive",
        "penalty",
        "inactivity penalty",
    }
)


@dataclass
class HabitItem:
    """Anti-guilt habit checklist item supporting zero-penalty rollovers."""

    id: str
    title: str
    completed: bool = False
    created_date: str = ""
    rollover_count: int = 0
    notes: str = ""


class AntiGuiltHabitChecklist:
    """Anti-guilt habit checklist where uncompleted items rollover without penalty or streak shaming."""

    def __init__(self, habits: list[HabitItem] | None = None) -> None:
        self.habits: list[HabitItem] = list(habits) if habits is not None else []

    def add_habit(
        self, title: str, habit_id: str | None = None, notes: str = ""
    ) -> HabitItem:
        """Add habit to checklist."""
        item = HabitItem(
            id=habit_id or f"habit-{uuid.uuid4().hex[:8]}",
            title=title.strip(),
            completed=False,
            rollover_count=0,
            notes=notes,
        )
        self.habits.append(item)
        return item

    def complete_habit(self, habit_id: str) -> bool:
        """Mark habit as completed."""
        for h in self.habits:
            if h.id == habit_id:
                h.completed = True
                return True
        return False

    def rollover_to_next_day(self) -> list[HabitItem]:
        """
        Rollover uncompleted items to the next day without penalty.
        Increments rollover_count for tracking without any punitive metrics.
        """
        rolled_over: list[HabitItem] = []
        for h in self.habits:
            if not h.completed:
                h.rollover_count += 1
                rolled_over.append(h)
            else:
                # Reset completion for next cycle
                h.completed = False
        return rolled_over

    def get_summary(self) -> str:
        """Generate compassionate, non-punitive summary copy with zero streak metrics."""
        uncompleted = [h for h in self.habits if not h.completed]
        if not uncompleted:
            summary = "All habits checked off peacefully for the day. Rest well."
        else:
            summary = f"Welcome back. {len(uncompleted)} item(s) active on your checklist. Take your time, zero rush."

        # Rigorous anti-guilt verification
        lower = summary.lower()
        for term in PROHIBITED_HABIT_GUILT_TERMS:
            if term in lower:
                raise ValueError(
                    f"Prohibited guilt term detected in habit summary: '{term}'"
                )

        return summary
