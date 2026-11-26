"""Tests for CalDAVCalendarProvider using httpx.MockTransport; no network access."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest

from whisker.life.calendar_sync import CalDAVCalendarProvider, CalendarEvent

COLLECTION = "https://dav.example.test/calendars/lyra/work"

MULTISTATUS = """<?xml version="1.0" encoding="utf-8"?>
<D:multistatus xmlns:D="DAV:" xmlns:C="urn:ietf:params:xml:ns:caldav">
  <D:response>
    <D:href>/calendars/lyra/work/meet-1.ics</D:href>
    <D:propstat><D:prop>
      <D:getetag>"etag-1"</D:getetag>
      <C:calendar-data>BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:meet-1
DTSTAMP:20261101T090000Z
LAST-MODIFIED:20261102T080000Z
DTSTART:20261120T100000Z
DTEND:20261120T110000Z
SUMMARY:Group\\, sync
DESCRIPTION:Agenda: review\\;
 deliverables
LOCATION:Room 4
STATUS:CONFIRMED
END:VEVENT
END:VCALENDAR</C:calendar-data>
    </D:prop></D:propstat>
  </D:response>
  <D:response>
    <D:href>/calendars/lyra/work/no-dtstart.ics</D:href>
    <D:propstat><D:prop>
      <C:calendar-data>BEGIN:VCALENDAR
BEGIN:VEVENT
UID:broken
SUMMARY:Missing start
END:VEVENT
END:VCALENDAR</C:calendar-data>
    </D:prop></D:propstat>
  </D:response>
</D:multistatus>"""


def _provider(handler) -> CalDAVCalendarProvider:  # type: ignore[no-untyped-def]
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return CalDAVCalendarProvider(
        COLLECTION, "lyra", "app-password", calendar_name="work", client=client
    )


def _event(event_id: str = "task-9") -> CalendarEvent:
    return CalendarEvent(
        id=event_id,
        title="Review, then ship",
        start_time=datetime(2026, 11, 25, 9, 0, tzinfo=UTC),
        end_time=datetime(2026, 11, 25, 10, 0, tzinfo=UTC),
        description="line one\nline two",
        location="Desk",
    )


def test_fetch_events_parses_vevent_and_skips_incomplete_entries() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(207, content=MULTISTATUS.encode())

    events = _provider(handler).fetch_events()

    assert seen[0].method == "REPORT"
    assert seen[0].headers["Depth"] == "1"
    assert len(events) == 1
    event = events[0]
    assert event.id == "meet-1"
    assert event.title == "Group, sync"
    assert event.description == "Agenda: review;deliverables"
    assert event.location == "Room 4"
    assert event.start_time == datetime(2026, 11, 20, 10, 0, tzinfo=UTC)
    assert event.end_time == datetime(2026, 11, 20, 11, 0, tzinfo=UTC)
    assert event.last_modified == datetime(2026, 11, 2, 8, 0, tzinfo=UTC)
    assert event.etag == '"etag-1"'
    assert event.remote_id == "https://dav.example.test/calendars/lyra/work/meet-1.ics"
    assert event.source == "work"


def test_create_event_puts_ics_with_if_none_match() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(201, headers={"ETag": '"etag-new"'})

    created = _provider(handler).create_event(_event())

    request = seen[0]
    assert request.method == "PUT"
    assert str(request.url) == f"{COLLECTION}/task-9.ics"
    assert request.headers["If-None-Match"] == "*"
    body = request.content.decode()
    assert "UID:task-9" in body
    assert "DTSTART:20261125T090000Z" in body
    assert "SUMMARY:Review\\, then ship" in body
    assert "DESCRIPTION:line one\\nline two" in body
    assert created.etag == '"etag-new"'
    assert created.source == "work"


def test_update_event_sends_if_match_with_known_etag() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(204)

    event = _event()
    event.etag = '"etag-old"'
    _provider(handler).update_event(event)

    assert seen[0].method == "PUT"
    assert seen[0].headers["If-Match"] == '"etag-old"'
    assert "If-None-Match" not in seen[0].headers


def test_update_uses_href_recorded_by_fetch() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.method == "REPORT":
            return httpx.Response(207, content=MULTISTATUS.encode())
        return httpx.Response(204)

    provider = _provider(handler)
    provider.fetch_events()
    event = _event("meet-1")
    provider.update_event(event)

    assert (
        str(seen[-1].url) == "https://dav.example.test/calendars/lyra/work/meet-1.ics"
    )


def test_delete_event_returns_true_then_false_when_missing() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "DELETE"
        if request.url.path.endswith("/gone.ics"):
            return httpx.Response(404)
        return httpx.Response(204)

    provider = _provider(handler)
    assert provider.delete_event("task-9") is True
    assert provider.delete_event("gone") is False


def test_server_errors_raise_for_callers_to_handle() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    provider = _provider(handler)
    with pytest.raises(httpx.HTTPStatusError):
        provider.fetch_events()
    with pytest.raises(httpx.HTTPStatusError):
        provider.create_event(_event())
