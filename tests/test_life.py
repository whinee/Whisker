"""Comprehensive unit tests for the Whisker life management suite."""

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
    FasterWhisperTranscriber,
    GroupmateReminderGenerator,
    HomeworkAssistant,
    HomeworkMode,
    InMemoryCalendarProvider,
    JobIngestor,
    JobListing,
    PersonalGlossary,
    ResumeCompiler,
    TranscriptionResult,
    VoiceInboxProcessor,
    WhiskerDesktopLauncher,
    is_blocked_by_principles,
    validate_clean_room_format,
)


class TestMorningJobQueue:
    """Tests for job ingestion, 3-notch desperation dial, resume compiler, and launcher."""

    def test_parse_linkedin_email_alert(self) -> None:
        raw_email = (
            "From: jobalerts-noreply@linkedin.com\n"
            "Subject: 5 new jobs for 'Python Developer'\n\n"
            "Here are new jobs:\n"
            '<a href="https://www.linkedin.com/jobs/view/3920192841?trk=email">Senior Python Engineer at AcroTech</a>\n'
            '<a href="https://www.linkedin.com/jobs/view/3920192842?trk=email">Automation Specialist at HexaCorp</a>\n'
            '<a href="https://www.linkedin.com/jobs/view/all">View All Jobs</a>\n'
        )
        ingestor = JobIngestor()
        listings = ingestor.parse_email(raw_email)
        assert len(listings) == 2
        assert listings[0].platform == "linkedin"
        assert "Senior Python Engineer" in listings[0].title
        assert listings[0].company == "AcroTech"
        assert "https://www.linkedin.com/jobs/view/3920192841" in listings[0].url

    def test_parse_indeed_email_alert(self) -> None:
        raw_email = (
            "From: alert@indeed.com\n"
            "Subject: Indeed Job Alert: Linux Infrastructure Developer\n\n"
            '<a href="https://ph.indeed.com/viewjob?jk=abc12345">Linux Infrastructure Engineer</a>\n'
            '<a href="https://ph.indeed.com/viewjob?jk=def67890">DevOps Systems Administrator</a>\n'
        )
        ingestor = JobIngestor()
        listings = ingestor.parse_email(raw_email)
        assert len(listings) == 2
        assert listings[0].platform == "indeed"
        assert "Linux Infrastructure" in listings[0].title
        assert "https://ph.indeed.com/viewjob?jk=abc12345" in listings[0].url

    def test_desperation_dial_notches(self) -> None:
        dial = DesperationDial(notch=DesperationNotch.NOTCH_1_SELECTIVE)
        assert dial.notch.threshold == 0.75

        dial.set_notch(2)
        assert dial.notch == DesperationNotch.NOTCH_2_BALANCED
        assert dial.notch.threshold == 0.50

        dial.set_notch("survival")
        assert dial.notch == DesperationNotch.NOTCH_3_SURVIVAL
        assert dial.notch.threshold == 0.25

        with pytest.raises(ValueError):
            dial.set_notch("invalid_notch")

    def test_principle_blocklist_enforcement(self) -> None:
        blocked_title = "Lead Developer for Online Casino Sportsbook & POGO"
        blocked, reason = is_blocked_by_principles(blocked_title)
        assert blocked is True
        assert reason in ("pogo", "casino", "sportsbook")

        crypto_job = JobListing(
            id="job-crypto",
            title="Smart Contract Web3 DeFi Engineer",
            company="MoonScam LLC",
            description="Build tokenomics on Ethereum and crypto staking pools.",
        )
        spyware_job = JobListing(
            id="job-spyware",
            title="Backend Engineer",
            company="Crossover Work",
            description="Must install Time Doctor and keystroke logging software.",
        )
        unpaid_job = JobListing(
            id="job-unpaid",
            title="Fullstack Intern",
            company="FreeLabor Org",
            description="This is an unpaid internship for university credit only.",
        )
        valid_job = JobListing(
            id="job-clean",
            title="Python Automation Engineer",
            company="TechCorp",
            description="Build FastAPI endpoints, Linux scripts, and Docker pipelines.",
        )

        dial = DesperationDial(notch=DesperationNotch.NOTCH_3_SURVIVAL)
        filtered = dial.filter_leads([crypto_job, spyware_job, unpaid_job, valid_job])

        assert len(filtered) == 1
        assert filtered[0].id == "job-clean"

    def test_match_score_and_filtering(self) -> None:
        high_match = JobListing(
            id="high",
            title="Senior Python Automation Engineer",
            company="AutoTech",
            description="Extensive experience in Python, Linux, FastAPI, PostgreSQL, DevOps, Docker, Bash infrastructure.",
        )
        med_match = JobListing(
            id="med",
            title="Backend Developer",
            company="DataCo",
            description="Work with Python and PostgreSQL on cloud systems.",
        )
        low_match = JobListing(
            id="low",
            title="Frontend Specialist",
            company="WebAgency",
            description="HTML, CSS, React, and Figma UI design.",
        )

        dial = DesperationDial(notch=DesperationNotch.NOTCH_1_SELECTIVE)
        leads_notch1 = dial.filter_leads([high_match, med_match, low_match])
        assert len(leads_notch1) == 1
        assert leads_notch1[0].id == "high"

        dial.set_notch(DesperationNotch.NOTCH_2_BALANCED)
        leads_notch2 = dial.filter_leads([high_match, med_match, low_match])
        assert len(leads_notch2) >= 2
        assert any(j.id == "high" for j in leads_notch2)
        assert any(j.id == "med" for j in leads_notch2)

        dial.set_notch(DesperationNotch.NOTCH_3_SURVIVAL)
        leads_notch3 = dial.filter_leads([high_match, med_match, low_match])
        assert len(leads_notch3) >= 2

    def test_resume_compiler_render_latex(self) -> None:
        compiler = ResumeCompiler()
        context = {
            "name": "Lyra Phasma",
            "contact": "whinyaan@disroot.org | github.com/whinee",
            "summary": "Infrastructure & Automation Developer",
            "skills": ["Python", "FastAPI", "Linux", "Docker"],
            "experience": "Software Developer @ Klik-A-Snap (Automation)",
            "projects": "Whisker Personal Cyberdeck & Agent System",
        }
        tex = compiler.render_latex(context)
        assert "Lyra Phasma" in tex
        assert "whinyaan@disroot.org" in tex
        assert "\\textbf{Python}" in tex
        assert "Klik-A-Snap" in tex
        assert "\\documentclass" in tex

    def test_resume_compiler_xelatex_execution(self, tmp_path: Path) -> None:
        compiler = ResumeCompiler()
        context = {
            "name": "Lyra Phasma",
            "contact": "whinyaan@disroot.org",
            "summary": "Targeted Python Developer",
            "skills": ["Python", "Linux"],
            "experience": "Infrastructure Dev",
            "projects": "Whisker Framework",
        }
        out_pdf = tmp_path / "test_resume.pdf"
        compiled_path = compiler.compile(context, out_pdf)
        assert compiled_path.exists()
        assert compiled_path.stat().st_size > 0

    def test_whiskerdesktop_launcher_command(self) -> None:
        launcher = WhiskerDesktopLauncher()
        payload = launcher.launch(
            job_url="https://www.linkedin.com/jobs/view/12345",
            resume_path=Path("/tmp/resume.pdf"),
            dry_run=True,
        )
        assert payload["status"] == "prepared"
        assert payload["job_url"] == "https://www.linkedin.com/jobs/view/12345"
        assert payload["resume_path"] == "/tmp/resume.pdf"
        assert len(payload["command"]) >= 2


class TestHomeworkAssistant:
    """Tests for academic clean-room writer, strictly zero .docx enforcement, and seed box."""

    def test_banned_docx_validation(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="Strictly zero .docx policy"):
            validate_clean_room_format("assignment.docx")

        with pytest.raises(ValueError, match="Strictly zero .docx policy"):
            validate_clean_room_format(tmp_path / "essay.doc")

        with pytest.raises(ValueError, match="Strictly zero .docx policy"):
            validate_clean_room_format(tmp_path / "paper.rtf")

        assistant = HomeworkAssistant()
        sub = CourseworkSubmission(
            title="Analysis",
            course_code="CS401",
            assignment_name="Paper 1",
        )
        with pytest.raises(ValueError, match="Strictly zero .docx policy"):
            assistant.export(sub, "docx", tmp_path / "paper.docx")

    def test_thesis_formal_mode_structural_scaffolding(self) -> None:
        assistant = HomeworkAssistant()
        sub = CourseworkSubmission(
            title="Microkernel Resilience in Cyberdeck Architectures",
            course_code="CS499",
            assignment_name="Undergraduate Thesis Scaffolding",
            student_name="Lyra Phasma",
            mode=HomeworkMode.THESIS_FORMAL,
            personal_experience_seed="Observed flash wear issues during high-frequency SQLite writes on the Pi Zero 2W.",
            sections=[
                ("Introduction & Problem Statement", "Introduce physical microkernel isolation and flash endurance."),
                ("Methodology", "Detail btrfs transparent zstd compression benchmark setup."),
            ],
            abstract_or_summary="Investigation into flash longevity in battery-backed field cyberdecks.",
        )
        latex_code = assistant.generate_latex(sub)

        assert "\\title{" in latex_code
        assert "Lyra Phasma" in latex_code
        assert "[WRITE: Introduce physical microkernel isolation and flash endurance.]" in latex_code
        assert "[WRITE: Detail btrfs transparent zstd compression benchmark setup.]" in latex_code
        assert "Observed flash wear issues" in latex_code
        assert "Personal Perspective" in latex_code

    def test_routine_coursework_mode_and_latexmk_compilation(self, tmp_path: Path) -> None:
        assistant = HomeworkAssistant()
        sub = CourseworkSubmission(
            title="Discrete Mathematics Problem Set 4",
            course_code="MATH201",
            assignment_name="Problem Set 4",
            student_name="Lyra Phasma",
            mode=HomeworkMode.ROUTINE_COURSEWORK,
            personal_experience_seed="Lecturer noted that problem 3 requires proof by mathematical induction.",
            sections=[
                ("Question 1: Graph Theory", "Let $G = (V, E)$ be a connected planar graph with $|V| = 6$ and $|E| = 9$."),
                ("Question 2: Induction", "Base case $n=1$ holds trivially."),
            ],
            references=["Kenneth Rosen, Discrete Mathematics and Its Applications, 8th Edition."],
        )
        latex_code = assistant.generate_latex(sub)
        assert "[WRITE:" not in latex_code
        assert "Question 1: Graph Theory" in latex_code
        assert "Kenneth Rosen" in latex_code

        pdf_path = tmp_path / "discrete_math_ps4.pdf"
        compiled = assistant.compile_pdf(sub, pdf_path)
        assert compiled.exists()
        assert compiled.stat().st_size > 0


class TestCalendarAndGroupmateSync:
    """Tests for 2-way CalDAV / Google Calendar sync daemon and reminder generator."""

    def test_two_way_calendar_sync(self) -> None:
        caldav = InMemoryCalendarProvider(name="caldav")
        google = InMemoryCalendarProvider(name="google")

        t1 = datetime(2026, 11, 20, 10, 0, tzinfo=UTC)
        t2 = datetime(2026, 11, 20, 11, 0, tzinfo=UTC)
        c_event = CalendarEvent(
            id="c1",
            title="CS Thesis Defense Meeting",
            start_time=t1,
            end_time=t2,
            description="Discuss prototype metrics.",
            location="Room 304",
        )
        caldav.create_event(c_event)

        t3 = datetime(2026, 11, 21, 14, 0, tzinfo=UTC)
        t4 = datetime(2026, 11, 21, 15, 0, tzinfo=UTC)
        g_event = CalendarEvent(
            id="g1",
            title="Klik-A-Snap Infrastructure Sprint",
            start_time=t3,
            end_time=t4,
            description="Review SnapID pipeline.",
            location="Remote",
        )
        google.create_event(g_event)

        daemon = CalendarSyncDaemon(caldav, google)
        result = daemon.sync()

        assert result.synced_to_google == 1
        assert result.synced_to_caldav == 1
        assert len(caldav.fetch_events()) == 2
        assert len(google.fetch_events()) == 2

    def test_conflict_resolution_last_modified_wins(self) -> None:
        caldav = InMemoryCalendarProvider(name="caldav")
        google = InMemoryCalendarProvider(name="google")

        start = datetime(2026, 11, 22, 9, 0, tzinfo=UTC)
        end = datetime(2026, 11, 22, 10, 0, tzinfo=UTC)

        c_event = CalendarEvent(
            id="shared_1",
            title="Group Meeting",
            start_time=start,
            end_time=end,
            description="Old description",
            last_modified=datetime(2026, 11, 18, 8, 0, tzinfo=UTC),
        )
        caldav.create_event(c_event)

        g_event = CalendarEvent(
            id="shared_1",
            title="Group Meeting",
            start_time=start,
            end_time=end,
            description="Updated description in Google Calendar",
            last_modified=datetime(2026, 11, 18, 9, 0, tzinfo=UTC),
        )
        google.create_event(g_event)

        daemon = CalendarSyncDaemon(caldav, google)
        result = daemon.sync()

        assert result.conflicts_resolved >= 1
        caldav_updated = next(e for e in caldav.fetch_events() if e.title == "Group Meeting")
        assert caldav_updated.description == "Updated description in Google Calendar"

    def test_discord_reminder_payload(self) -> None:
        generator = GroupmateReminderGenerator()
        payload = generator.generate_discord_payload(
            project_name="Software Engineering Final Project",
            task_name="Sprint 3 API Integration",
            due_date_str="Friday, Nov 21 at 11:59 PM",
            assigned_members=["@alex", "maria", "juan"],
            deliverables="PR merged and passing unit tests",
            urgent=True,
        )
        p_dict = payload.as_dict()
        assert "@alex" in p_dict["content"]
        assert len(p_dict["embeds"]) == 1
        embed = p_dict["embeds"][0]
        assert "[URGENT]" in embed["title"]
        assert embed["color"] == 0xFF5555
        assert any(f["name"] == "Deliverables / Action Items" for f in embed["fields"])

    def test_messenger_reminder_draft_and_url(self) -> None:
        generator = GroupmateReminderGenerator()
        draft = generator.generate_messenger_draft(
            project_name="Data Structures Project",
            task_name="Binary Search Tree Benchmark",
            due_date_str="Tomorrow at 5:00 PM",
            thread_id="100092837465",
            assigned_members=["Maria", "Juan"],
            deliverables="PDF report + GitHub repo link",
            note="Please test with 10k random elements.",
        )
        assert "Hey team! Quick reminder" in draft.formatted_text
        assert "Binary Search Tree Benchmark (Maria, Juan)" in draft.formatted_text
        assert "https://www.messenger.com/t/100092837465" == draft.thread_url


class TestVoiceInboxFasterWhisperPipeline:
    """Tests for 00.05 AI/11 voice-inbox pipeline, glossary cleaning, and memory proposals."""

    def test_personal_glossary_cleaning(self) -> None:
        glossary = PersonalGlossary()
        raw_text = (
            "Um so uh basically whin yaan asked if lyra plasma can configure "
            "sezanne with net bird and comodo on prox mox for cv su thesis."
        )
        cleaned = glossary.clean(raw_text)

        assert "um" not in cleaned.lower().split()
        assert "uh" not in cleaned.lower().split()
        assert "basically" not in cleaned.lower().split()
        assert "whinyaan" in cleaned
        assert "Lyra Phasma" in cleaned
        assert "Cezanne" in cleaned
        assert "NetBird" in cleaned
        assert "Komodo" in cleaned
        assert "Proxmox" in cleaned
        assert "CvSU" in cleaned

    def test_voice_inbox_transcribe_and_proposal_creation(self, tmp_path: Path) -> None:
        inbox_dir = tmp_path / "00.05 AI" / "11 voice-inbox"
        proposals_dir = tmp_path / "00.05 AI" / "12 memory-proposals"
        archive_dir = tmp_path / "00.05 AI" / "13 memory-logs"
        inbox_dir.mkdir(parents=True)

        audio_file = inbox_dir / "thought_001.wav"
        audio_file.write_bytes(b"RIFFWAVEfmt dummy header payload")

        def mock_transcribe(path: Path) -> TranscriptionResult:
            return TranscriptionResult(
                text="Uh like win yaan needs to port pebble recall to whisker frame.",
                language="en",
                duration=3.5,
            )

        transcriber = FasterWhisperTranscriber(transcribe_fn=mock_transcribe)
        processor = VoiceInboxProcessor(transcriber=transcriber)

        proposals = processor.scan_inbox(inbox_dir, proposals_dir, archive_dir=archive_dir)
        assert len(proposals) == 1
        prop = proposals[0]

        assert "whinyaan" in prop.cleaned_text
        assert "Pebble Recall" in prop.cleaned_text
        assert "WhiskerFrame" in prop.cleaned_text

        assert prop.proposal_file_path is not None
        assert prop.proposal_file_path.exists()

        content = prop.proposal_file_path.read_text(encoding="utf-8")
        assert "status: \"pending_review\"" in content
        assert "tags:" in content
        assert "<details>" in content
        assert "<summary>Raw Transcript</summary>" in content
        assert "Uh like win yaan needs to port" in content

        assert prop.whiskerwork_card["category"] == "ideas_bin"
        assert prop.whiskerwork_card["pinned"] is True
        assert prop.whiskerwork_card["status"] == "unread"

        assert not audio_file.exists()
        archived_file = archive_dir / "thought_001.wav"
        assert archived_file.exists()
