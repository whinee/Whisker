"""Calendar & Groupmate Sync: 2-way CalDAV / Google Calendar sync daemon and group reminder generator."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol


@dataclass
class CalendarEvent:
    """Canonical calendar event representation shared across CalDAV and Google Calendar."""

    id: str
    title: str
    start_time: datetime
    end_time: datetime
    description: str = ""
    location: str = ""
    status: str = "confirmed"
    source: str = "local"
    last_modified: datetime | None = None
    etag: str | None = None
    remote_id: str | None = None

    def fingerprint(self) -> str:
        """Deterministic fingerprint for change detection."""
        return f"{self.title}|{self.start_time.isoformat()}|{self.end_time.isoformat()}|{self.description}|{self.location}"


class CalendarProvider(Protocol):
    """Protocol for calendar backend integration (CalDAV or Google Calendar)."""

    def fetch_events(self) -> list[CalendarEvent]: ...
    def create_event(self, event: CalendarEvent) -> CalendarEvent: ...
    def update_event(self, event: CalendarEvent) -> CalendarEvent: ...
    def delete_event(self, event_id: str) -> bool: ...


@dataclass
class InMemoryCalendarProvider:
    """Mockable or in-memory provider implementation for CalDAV or Google Calendar."""

    name: str
    events: dict[str, CalendarEvent] = field(default_factory=dict)

    def fetch_events(self) -> list[CalendarEvent]:
        return list(self.events.values())

    def create_event(self, event: CalendarEvent) -> CalendarEvent:
        event.source = self.name
        if not event.last_modified:
            event.last_modified = datetime.now(UTC)
        self.events[event.id] = event
        return event

    def update_event(self, event: CalendarEvent) -> CalendarEvent:
        event.source = self.name
        event.last_modified = datetime.now(UTC)
        self.events[event.id] = event
        return event

    def delete_event(self, event_id: str) -> bool:
        return self.events.pop(event_id, None) is not None


@dataclass
class CalendarSyncResult:
    """Summary of operations performed during a 2-way sync pass."""

    synced_to_google: int = 0
    synced_to_caldav: int = 0
    updated_in_google: int = 0
    updated_in_caldav: int = 0
    deleted_in_google: int = 0
    deleted_in_caldav: int = 0
    conflicts_resolved: int = 0
    errors: list[str] = field(default_factory=list)


class CalendarSyncDaemon:
    """
    Lightweight 2-Way CalDAV & Google Calendar synchronization daemon.
    Avoids Nextcloud dependency by managing peer-to-peer sync and conflict resolution directly.
    """

    def __init__(
        self,
        caldav_provider: CalendarProvider,
        google_provider: CalendarProvider,
    ) -> None:
        self.caldav = caldav_provider
        self.google = google_provider
        self.id_mapping: dict[str, str] = {}

    def sync(self) -> CalendarSyncResult:
        """
        Execute a full two-way synchronization pass.
        Reconciles additions, updates, and conflicts based on last_modified timestamps.
        """
        result = CalendarSyncResult()
        try:
            caldav_events = {e.id: e for e in self.caldav.fetch_events()}
            google_events = {e.id: e for e in self.google.fetch_events()}
        except (RuntimeError, ValueError, OSError, KeyError) as exc:
            result.errors.append(f"Failed to fetch calendar events: {exc}")
            return result

        google_by_title_time = {
            (e.title, e.start_time.isoformat()): e for e in google_events.values()
        }
        caldav_by_title_time = {
            (e.title, e.start_time.isoformat()): e for e in caldav_events.values()
        }

        for c_id, c_event in caldav_events.items():
            key = (c_event.title, c_event.start_time.isoformat())
            g_event = google_by_title_time.get(key)
            if not g_event and c_id in self.id_mapping:
                g_event = google_events.get(self.id_mapping[c_id])

            if not g_event:
                new_g = CalendarEvent(
                    id=f"g-{c_event.id}",
                    title=c_event.title,
                    start_time=c_event.start_time,
                    end_time=c_event.end_time,
                    description=c_event.description,
                    location=c_event.location,
                    source="google",
                    last_modified=c_event.last_modified or datetime.now(UTC),
                    remote_id=c_event.id,
                )
                self.google.create_event(new_g)
                self.id_mapping[c_event.id] = new_g.id
                result.synced_to_google += 1
            else:
                self.id_mapping[c_event.id] = g_event.id
                c_time = c_event.last_modified or datetime.min.replace(tzinfo=UTC)
                g_time = g_event.last_modified or datetime.min.replace(tzinfo=UTC)

                if c_event.fingerprint() != g_event.fingerprint():
                    if c_time > g_time:
                        g_event.description = c_event.description
                        g_event.location = c_event.location
                        g_event.end_time = c_event.end_time
                        self.google.update_event(g_event)
                        result.updated_in_google += 1
                        result.conflicts_resolved += 1
                    elif g_time > c_time:
                        c_event.description = g_event.description
                        c_event.location = g_event.location
                        c_event.end_time = g_event.end_time
                        self.caldav.update_event(c_event)
                        result.updated_in_caldav += 1
                        result.conflicts_resolved += 1

        for g_id, g_event in google_events.items():
            key = (g_event.title, g_event.start_time.isoformat())
            c_event = caldav_by_title_time.get(key)
            if not c_event and g_event.remote_id:
                c_event = caldav_events.get(g_event.remote_id)

            if not c_event and not any(self.id_mapping.get(cid) == g_id for cid in caldav_events):
                new_c = CalendarEvent(
                    id=f"c-{g_event.id}",
                    title=g_event.title,
                    start_time=g_event.start_time,
                    end_time=g_event.end_time,
                    description=g_event.description,
                    location=g_event.location,
                    source="caldav",
                    last_modified=g_event.last_modified or datetime.now(UTC),
                    remote_id=g_event.id,
                )
                self.caldav.create_event(new_c)
                self.id_mapping[new_c.id] = g_event.id
                result.synced_to_caldav += 1

        return result


@dataclass
class DiscordReminderPayload:
    """Discord Webhook payload container."""

    content: str
    embeds: list[dict[str, Any]]

    def as_dict(self) -> dict[str, Any]:
        return {"content": self.content, "embeds": self.embeds}


@dataclass
class MessengerReminderDraft:
    """Formatted plaintext draft and browser thread URL for manual 1-click paste."""

    formatted_text: str
    thread_url: str
    thread_id: str


class GroupmateReminderGenerator:
    """Generates respectful, actionable reminders for group project tasks."""

    def __init__(self, default_accent_color: int = 0xAE89FF) -> None:
        self.default_accent_color = default_accent_color

    def generate_discord_payload(
        self,
        project_name: str,
        task_name: str,
        due_date_str: str,
        assigned_members: list[str],
        deliverables: str = "",
        urgent: bool = False,
    ) -> DiscordReminderPayload:
        """Create structured Discord Webhook message payload."""
        mentions = " ".join(f"@{m.lstrip('@')}" for m in assigned_members)
        prefix = "[URGENT] " if urgent else ""
        content = f"Reminder for {project_name}: {mentions}"

        fields = [
            {"name": "Assigned", "value": ", ".join(assigned_members) if assigned_members else "Team", "inline": True},
            {"name": "Due Date", "value": due_date_str, "inline": True},
        ]
        if deliverables:
            fields.append({"name": "Deliverables / Action Items", "value": deliverables, "inline": False})

        embed = {
            "title": f"{prefix}Project Deadline: {project_name} - {task_name}",
            "description": f"Target milestone for **{task_name}** scheduled for **{due_date_str}**.",
            "color": 0xFF5555 if urgent else self.default_accent_color,
            "fields": fields,
            "footer": {"text": "Whisker Life-Management Suite | Groupmate Sync"},
        }

        return DiscordReminderPayload(content=content, embeds=[embed])

    def generate_messenger_draft(
        self,
        project_name: str,
        task_name: str,
        due_date_str: str,
        thread_id: str,
        assigned_members: list[str] | None = None,
        deliverables: str = "",
        note: str = "",
    ) -> MessengerReminderDraft:
        """
        Generate human-friendly formatted message draft for Facebook Messenger
        and direct thread URL to avoid Meta bot bans through manual 1-click paste.
        """
        members_text = ""
        if assigned_members:
            members_text = f" ({', '.join(assigned_members)})"

        lines = [
            f"Hey team! Quick reminder for {project_name}:",
            f"- Task: {task_name}{members_text}",
            f"- Due: {due_date_str}",
        ]
        if deliverables:
            lines.append(f"- Deliverable: {deliverables}")
        if note:
            lines.append(f"- Note: {note}")
        lines.append("Let me know if you run into any blockers!")

        formatted = "\n".join(lines)
        thread_url = f"https://www.messenger.com/t/{thread_id}"
        return MessengerReminderDraft(
            formatted_text=formatted,
            thread_url=thread_url,
            thread_id=thread_id,
        )
