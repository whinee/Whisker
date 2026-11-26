"""LIFE-03C gap tests: dial boundaries, PDF-only homework output, calendar sync direction."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from whisker.life import (
    CalendarEvent,
    CalendarSyncDaemon,
    CourseworkSubmission,
    DesperationDial,
    DesperationNotch,
    HomeworkAssistant,
    HomeworkMode,
    InMemoryCalendarProvider,
    JobListing,
)

SKILLS = ["python", "linux", "docker", "fastapi", "postgres", "bash", "git", "rust"]


def _job_with_matches(job_id: str, n_matches: int) -> JobListing:
    """Build a clean job whose match score is n_matches / 4 (8 target skills, denominator 4)."""
    description = " ".join(SKILLS[:n_matches])
    return JobListing(
        id=job_id,
        title="Automation Engineer",
        company="TechCorp",
        description=description,
    )


@pytest.mark.parametrize(
    ("notch", "n_matches", "accepted"),
    [
        (
            DesperationNotch.NOTCH_1_SELECTIVE,
            3,
            True,
        ),  # score 0.75 sits exactly on the threshold
        (DesperationNotch.NOTCH_1_SELECTIVE, 2, False),  # 0.50 is below 0.75
        (
            DesperationNotch.NOTCH_2_BALANCED,
            2,
            True,
        ),  # 0.50 sits exactly on the threshold
        (DesperationNotch.NOTCH_2_BALANCED, 1, False),  # 0.25 is below 0.50
        (
            DesperationNotch.NOTCH_3_SURVIVAL,
            1,
            True,
        ),  # 0.25 sits exactly on the threshold
        (DesperationNotch.NOTCH_3_SURVIVAL, 0, False),  # 0.00 is below 0.25
    ],
)
def test_dial_threshold_boundaries(
    notch: DesperationNotch, n_matches: int, accepted: bool
) -> None:
    dial = DesperationDial(notch=notch, target_skills=SKILLS)
    job = _job_with_matches("boundary", n_matches)
    leads = dial.filter_leads([job])
    assert (len(leads) == 1) is accepted


def test_blocklist_enforced_on_every_notch() -> None:
    blocked = JobListing(
        id="blocked",
        title="Python Engineer",
        company="Acme",
        description="python linux docker fastapi postgres bash git rust crypto staking",
    )
    for notch in DesperationNotch:
        dial = DesperationDial(notch=notch, target_skills=SKILLS)
        assert dial.filter_leads([blocked]) == [], notch


def test_homework_pdf_export_writes_no_docx(tmp_path: Path) -> None:
    assistant = HomeworkAssistant()
    sub = CourseworkSubmission(
        title="Problem Set 5",
        course_code="MATH202",
        assignment_name="Problem Set 5",
        student_name="Lyra Phasma",
        mode=HomeworkMode.ROUTINE_COURSEWORK,
        sections=[("Question 1", "Show that $1 + 1 = 2$.")],
    )
    pdf = assistant.export(sub, "pdf", tmp_path / "ps5.pdf")

    assert pdf.suffix == ".pdf"
    assert pdf.exists()
    written = [p.name for p in tmp_path.rglob("*") if p.is_file()]
    assert not [
        n
        for n in written
        if ".docx" in n.lower() or n.lower().endswith((".doc", ".rtf", ".odt"))
    ]


def test_calendar_sync_direction_is_bidirectional_without_duplicates() -> None:
    caldav = InMemoryCalendarProvider(name="caldav")
    google = InMemoryCalendarProvider(name="google")
    start = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)
    end = datetime(2026, 11, 25, 10, 0, tzinfo=UTC)

    caldav.create_event(
        CalendarEvent(id="c-only", title="CalDAV only", start_time=start, end_time=end)
    )
    google.create_event(
        CalendarEvent(id="g-only", title="Google only", start_time=start, end_time=end)
    )

    daemon = CalendarSyncDaemon(caldav, google)
    first = daemon.sync()
    assert first.synced_to_google == 1
    assert first.synced_to_caldav == 1
    assert {e.title for e in caldav.fetch_events()} == {"CalDAV only", "Google only"}
    assert {e.title for e in google.fetch_events()} == {"CalDAV only", "Google only"}

    second = daemon.sync()
    assert second.synced_to_google == 0
    assert second.synced_to_caldav == 0
    assert len(caldav.fetch_events()) == 2
    assert len(google.fetch_events()) == 2


def test_launcher_rejects_non_http_urls() -> None:
    from src.life.jobs import WhiskerDesktopLauncher

    launcher = WhiskerDesktopLauncher(browser_binary="firefox")
    with pytest.raises(ValueError):
        launcher.build_launch_command("file:///etc/passwd")
    with pytest.raises(ValueError):
        launcher.build_launch_command("--new-window")
    assert (
        launcher.build_launch_command("https://example.com/job")[-1]
        == "https://example.com/job"
    )


def test_resume_render_escapes_latex_specials() -> None:
    from src.life.jobs import ResumeCompiler

    out = ResumeCompiler("<EXPERIENCE_SECTION>").render_latex(
        {"experience": "50% & $x$"}
    )
    assert out == r"50\% \& \$x\$"
