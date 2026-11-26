"""Comprehensive unit tests for the Whisker life management suite."""

from __future__ import annotations

import math
import struct
import wave
from datetime import UTC, datetime
from pathlib import Path

import pytest

from whisker.life import (
    AcademicDeliverable,
    AntiGuiltHabitChecklist,
    CalendarEvent,
    CalendarSyncDaemon,
    CommuteFlashcardGenerator,
    CourseMilestone,
    CourseworkSubmission,
    DeliverableDial,
    DeliverableNotch,
    DesperationDial,
    DesperationNotch,
    FasterWhisperTranscriber,
    GroupmateReminderGenerator,
    HomeworkAssistant,
    HomeworkMode,
    InMemoryCalendarProvider,
    JobIngestor,
    JobListing,
    LatexPacketCompiler,
    LectureAudioSegmenter,
    PersonalGlossary,
    ResumeCompiler,
    RubricCriterion,
    SensitiveDownloadsPreviewError,
    SyllabusParser,
    TranscriptionResult,
    UnclassifiedFileMonitor,
    VoiceInboxProcessor,
    WhiskerDesktopLauncher,
    format_action_draft,
    generate_commute_flashcards,
    has_johnny_decimal_id,
    is_blocked_by_principles,
    is_screenshot,
    parse_syllabus_milestones,
    scale_deliverable,
    triage_file,
    validate_bibtex_citations,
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
            "contact": "applicant@example.com | github.com/example",
            "summary": "Infrastructure & Automation Developer",
            "skills": ["Python", "FastAPI", "Linux", "Docker"],
            "experience": "Software Developer @ Klik-A-Snap (Automation)",
            "projects": "Whisker Personal Cyberdeck & Agent System",
        }
        tex = compiler.render_latex(context)
        assert "Lyra Phasma" in tex
        assert "applicant@example.com" in tex
        assert "\\textbf{Python}" in tex
        assert "Klik-A-Snap" in tex
        assert "\\documentclass" in tex

    def test_resume_compiler_xelatex_execution(self, tmp_path: Path) -> None:
        compiler = ResumeCompiler()
        context = {
            "name": "Lyra Phasma",
            "contact": "applicant@example.com",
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
                (
                    "Introduction & Problem Statement",
                    "Introduce physical microkernel isolation and flash endurance.",
                ),
                (
                    "Methodology",
                    "Detail btrfs transparent zstd compression benchmark setup.",
                ),
            ],
            abstract_or_summary="Investigation into flash longevity in battery-backed field cyberdecks.",
        )
        latex_code = assistant.generate_latex(sub)

        assert "\\title{" in latex_code
        assert "Lyra Phasma" in latex_code
        assert (
            "[WRITE: Introduce physical microkernel isolation and flash endurance.]"
            in latex_code
        )
        assert (
            "[WRITE: Detail btrfs transparent zstd compression benchmark setup.]"
            in latex_code
        )
        assert "Observed flash wear issues" in latex_code
        assert "Personal Perspective" in latex_code

    def test_routine_coursework_mode_and_latexmk_compilation(
        self, tmp_path: Path
    ) -> None:
        assistant = HomeworkAssistant()
        sub = CourseworkSubmission(
            title="Discrete Mathematics Problem Set 4",
            course_code="MATH201",
            assignment_name="Problem Set 4",
            student_name="Lyra Phasma",
            mode=HomeworkMode.ROUTINE_COURSEWORK,
            personal_experience_seed="Lecturer noted that problem 3 requires proof by mathematical induction.",
            sections=[
                (
                    "Question 1: Graph Theory",
                    "Let $G = (V, E)$ be a connected planar graph with $|V| = 6$ and $|E| = 9$.",
                ),
                ("Question 2: Induction", "Base case $n=1$ holds trivially."),
            ],
            references=[
                "Kenneth Rosen, Discrete Mathematics and Its Applications, 8th Edition."
            ],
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
        caldav_updated = next(
            e for e in caldav.fetch_events() if e.title == "Group Meeting"
        )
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

        proposals = processor.scan_inbox(
            inbox_dir, proposals_dir, archive_dir=archive_dir
        )
        assert len(proposals) == 1
        prop = proposals[0]

        assert "whinyaan" in prop.cleaned_text
        assert "Pebble Recall" in prop.cleaned_text
        assert "WhiskerFrame" in prop.cleaned_text

        assert prop.proposal_file_path is not None
        assert prop.proposal_file_path.exists()

        content = prop.proposal_file_path.read_text(encoding="utf-8")
        assert 'status: "pending_review"' in content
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

    def test_faster_whisper_fallback_when_unavailable(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """Verifies unmocked faster-whisper fallback and graceful degradation when faster-whisper is not installed."""
        from src.life import voice_inbox as voice_module
        from src.life.voice_inbox import (
            FasterWhisperTranscriber,
            transcribe_audio,
        )

        monkeypatch.setattr(voice_module, "FASTER_WHISPER_AVAILABLE", False)
        monkeypatch.setattr(voice_module, "WhisperModel", None)

        dummy_audio = tmp_path / "test_audio.wav"
        dummy_audio.write_bytes(b"RIFFWAVEfmt dummy")

        # 1. transcribe_audio with fallback returns typed TranscriptionResult
        result = transcribe_audio(
            dummy_audio, fallback_transcription="Fallback transcript test"
        )
        assert result.text == "Fallback transcript test"
        assert result.language == "en"
        assert result.duration == 0.0

        # 2. transcribe_audio without fallback raises clean RuntimeError
        with pytest.raises(
            RuntimeError,
            match=r"faster-whisper is not installed\. Install with 'uv pip install faster-whisper'",
        ):
            transcribe_audio(dummy_audio)

        # 3. FasterWhisperTranscriber unmocked transcribe raises clean RuntimeError without crashing daemon
        transcriber = FasterWhisperTranscriber()
        with pytest.raises(
            RuntimeError,
            match=r"faster-whisper is not installed\. Install with 'uv pip install faster-whisper'",
        ):
            transcriber.transcribe(dummy_audio)


class TestDeliverableDesperationDial:
    """Tests for academic deliverable scaling via Desperation Dial (LIFE-001, LIFE-002, LIFE-003)."""

    def test_desperation_dial_scale_75_percent_depth(self) -> None:
        """LIFE-001: Scale academic deliverables to 75% depth."""
        deliverable = AcademicDeliverable(
            title="Operating Systems Design Project",
            requirements=[
                "Implement virtual memory pager",
                "Implement round-robin scheduler",
                "Implement POSIX thread sync",
                "Implement benchmarking test harness",
            ],
            word_count=2000,
        )
        dial = DeliverableDial(notch=DeliverableNotch.NOTCH_1_DEPTH_75)
        scaled = dial.scale(deliverable)

        assert scaled.scale_factor == 0.75
        assert scaled.mode == "depth_75"
        assert len(scaled.requirements) == 3
        assert scaled.word_count == 1500
        assert scaled.requirements == [
            "Implement virtual memory pager",
            "Implement round-robin scheduler",
            "Implement POSIX thread sync",
        ]

    def test_desperation_dial_scale_50_percent_core_only(self) -> None:
        """LIFE-002: Scale deliverables to 50% core-only requirements."""
        deliverable = AcademicDeliverable(
            title="Distributed Systems Consensus Report",
            requirements=[
                "Core Raft leader election",
                "Core log replication loop",
                "Optional cluster membership changes",
                "Optional log compaction snapshotting",
            ],
            core_requirements=[
                "Core Raft leader election",
                "Core log replication loop",
            ],
            word_count=4000,
        )
        dial = DeliverableDial(notch=DeliverableNotch.NOTCH_2_CORE_50)
        scaled = dial.scale(deliverable)

        assert scaled.scale_factor == 0.50
        assert scaled.mode == "core_50"
        assert scaled.requirements == [
            "Core Raft leader election",
            "Core log replication loop",
        ]
        assert scaled.word_count == 2000

    def test_desperation_dial_scale_25_percent_survival_mode(self) -> None:
        """LIFE-003: Scale deliverables to 25% emergency survival mode."""
        deliverable = AcademicDeliverable(
            title="Microkernel Paper",
            requirements=[
                "Minimum working prototype explanation",
                "Detailed cache latency benchmarks",
                "Comparison with monolithic kernels",
                "Future research roadmap",
            ],
            word_count=3200,
        )
        dial = DeliverableDial(notch=DeliverableNotch.NOTCH_3_SURVIVAL_25)
        scaled = dial.scale(deliverable)

        assert scaled.scale_factor == 0.25
        assert scaled.mode == "survival_25"
        assert len(scaled.requirements) == 1
        assert scaled.requirements == ["Minimum working prototype explanation"]
        assert scaled.word_count == 800

    def test_desperation_dial_notch_parsing_and_set_notch(self) -> None:
        """Test flexible notch parsing (strings, numbers, aliases)."""
        dial = DeliverableDial("75%")
        assert dial.notch == DeliverableNotch.NOTCH_1_DEPTH_75

        dial.set_notch("core")
        assert dial.notch == DeliverableNotch.NOTCH_2_CORE_50

        dial.set_notch(3)
        assert dial.notch == DeliverableNotch.NOTCH_3_SURVIVAL_25

        scaled = scale_deliverable(
            ["Task A", "Task B", "Task C", "Task D"], notch="survival"
        )
        assert len(scaled.requirements) == 1

        with pytest.raises(ValueError):
            DeliverableDial.parse_notch("invalid-notch")


class TestHomeworkPacketAndFormatEnforcement:
    """Tests for LaTeX packet compiler and strict PDF-only export enforcement (LIFE-004 & LIFE-005)."""

    def test_enforce_pdf_only_export_rejects_markdown_drafts(
        self, tmp_path: Path
    ) -> None:
        """LIFE-005: Enforce PDF-only export for homework: never submit raw drafts."""
        with pytest.raises(ValueError, match="Strictly zero .docx policy"):
            validate_clean_room_format("submission.md")

        with pytest.raises(ValueError, match="Strictly zero .docx policy"):
            validate_clean_room_format("draft.markdown")

        with pytest.raises(ValueError, match="Strictly zero .docx policy"):
            validate_clean_room_format("raw_notes.txt")

        assistant = HomeworkAssistant()
        sub = CourseworkSubmission(
            title="Cyberdeck Operating System",
            course_code="CS402",
            assignment_name="Design Spec",
        )
        with pytest.raises(ValueError, match="Strictly zero .docx policy"):
            assistant.export(sub, "markdown", tmp_path / "submission.md")

        with pytest.raises(ValueError, match="Strictly zero .docx policy"):
            assistant.export(sub, "txt", tmp_path / "submission.txt")

    def test_homework_latex_packet_compiler(self, tmp_path: Path) -> None:
        """LIFE-004: Implement homework LaTeX packet compiler enforcing university rubric formatting."""
        assistant = HomeworkAssistant()
        sub = CourseworkSubmission(
            title="Microkernel Memory Paging Implementation",
            course_code="COSC410",
            assignment_name="Laboratory Packet 2",
            student_name="Lyra Phasma",
            mode=HomeworkMode.ROUTINE_COURSEWORK,
            personal_experience_seed="Benchmarked page faults on Pi Zero 2W running ARM64 kernel.",
            sections=[
                (
                    "Section 1: Memory Allocation",
                    "Paging implementation uses a two-level page table.",
                ),
                (
                    "Section 2: Benchmark Results",
                    "Average page fault recovery time is 14 microseconds.",
                ),
            ],
            rubric=[
                RubricCriterion(
                    name="Technical Correctness",
                    points=40,
                    description="Paging logic operates without page leaks.",
                ),
                RubricCriterion(
                    name="Methodology & Proofs",
                    points=30,
                    description="Includes mathematical model of latency.",
                ),
                RubricCriterion(
                    name="Rubric Conformance",
                    points=30,
                    description="Clean XeLaTeX formatting adhering to rubric.",
                ),
            ],
            university="Cavite State University",
        )

        compiler = LatexPacketCompiler(assistant=assistant)
        latex_code = compiler.generate_packet_latex(sub)

        assert "Cavite State University" in latex_code
        assert "Academic Rubric Evaluation Table" in latex_code
        assert "Technical Correctness" in latex_code
        assert "40 pts" in latex_code
        assert "Paging logic operates without page leaks" in latex_code

        out_pdf = tmp_path / "packet_submission.pdf"
        compiled = compiler.compile(sub, out_pdf)
        assert compiled.exists()
        assert compiled.stat().st_size > 0


class TestVoiceInboxActionDrafts:
    """Tests for voice note STT pipeline and bulleted action drafts in P01.01 Inbox (LIFE-006 & LIFE-007)."""

    def test_voice_note_transcribed_to_bulleted_action_draft_in_p01_inbox(
        self, tmp_path: Path
    ) -> None:
        """LIFE-006 & LIFE-007: Speech-to-text pipeline formatting into bulleted action drafts in P01.01 Inbox."""
        p01_inbox_dir = tmp_path / "P01.01 Inbox"
        archive_dir = tmp_path / "archive"
        audio_file = tmp_path / "voice_memo_002.wav"
        audio_file.write_bytes(b"RIFFWAVEfmt dummy payload")

        def mock_transcribe(path: Path) -> TranscriptionResult:
            return TranscriptionResult(
                text="Basically whin yaan needs to port pebble recall to whiskerframe and remember to fix the downloads inbox.",
                language="en",
                duration=4.2,
            )

        transcriber = FasterWhisperTranscriber(transcribe_fn=mock_transcribe)
        processor = VoiceInboxProcessor(transcriber=transcriber)

        draft_file = processor.process_action_draft_to_inbox(
            audio_path=audio_file,
            p01_inbox_dir=p01_inbox_dir,
            archive_dir=archive_dir,
        )

        assert draft_file.exists()
        assert draft_file.parent == p01_inbox_dir.resolve()

        content = draft_file.read_text(encoding="utf-8")
        assert 'inbox: "P01.01 Inbox"' in content
        assert 'category: "action_draft"' in content
        assert "## Action Items" in content
        assert "- [ ]" in content
        assert "whinyaan" in content
        assert "Pebble Recall" in content
        assert "WhiskerFrame" in content
        assert "<details>" in content
        assert "<summary>Raw Transcript</summary>" in content

        # Verify format_action_draft helper output
        direct_draft = format_action_draft("Clean", "Raw", "Direct Draft", "test.wav")
        assert "Action Draft: Direct Draft" in direct_draft

        # Verify source audio archived
        assert not audio_file.exists()
        assert (archive_dir / "voice_memo_002.wav").exists()


class TestUnclassifiedInboxAndSensitivityBanner:
    """Tests for unclassified file monitor and Downloads sensitivity warning banner (LIFE-008 & LIFE-009)."""

    def test_unclassified_missing_id_file_routed_to_p01_inbox(
        self, tmp_path: Path
    ) -> None:
        """LIFE-008: Implement unclassified file monitor routing missing-ID files to P01.01 Inbox."""
        p01_inbox = tmp_path / "P01.01 Inbox"
        watch_dir = tmp_path / "staging"
        watch_dir.mkdir(parents=True)

        unclassified_file = watch_dir / "fleeting_thought.txt"
        unclassified_file.write_text("Remember to buy bread.", encoding="utf-8")

        classified_file = watch_dir / "41.42 Whisker Architecture.md"
        classified_file.write_text("# Whisker", encoding="utf-8")

        assert not has_johnny_decimal_id(unclassified_file)
        assert has_johnny_decimal_id(classified_file)

        monitor = UnclassifiedFileMonitor(p01_inbox_dir=p01_inbox)

        # File without ID is routed to P01.01 Inbox
        dest_unclass, cat_unclass = monitor.triage(unclassified_file)
        assert cat_unclass == "unclassified_inbox"
        assert dest_unclass.parent == p01_inbox.resolve()
        assert dest_unclass.exists()
        assert not unclassified_file.exists()

        # File with JD ID is classified and kept
        dest_class, cat_class = monitor.triage(classified_file)
        assert cat_class == "johnny_decimal_classified"
        assert dest_class == classified_file

    def test_adult_content_and_sensitivity_warning_banner_before_downloads_preview(
        self, tmp_path: Path
    ) -> None:
        """LIFE-009: Add adult-content & sensitivity warning banner before Downloads preview."""
        downloads_dir = tmp_path / "Downloads"
        downloads_dir.mkdir()
        (downloads_dir / "private_archive.zip").write_bytes(b"dummy")

        monitor = UnclassifiedFileMonitor()

        # Without acknowledgment: files hidden, banner returned
        banner, files = monitor.preview_downloads(downloads_dir, acknowledged=False)
        assert "WARNING" in banner
        assert "SENSITIVE / ADULT CONTENT PRIVACY NOTICE" in banner
        assert files is None

        # When must_acknowledge=True and not acknowledged: raises error
        with pytest.raises(SensitiveDownloadsPreviewError):
            monitor.preview_downloads(
                downloads_dir, acknowledged=False, must_acknowledge=True
            )

        # With explicit acknowledgment: files visible
        banner_ack, files_ack = monitor.preview_downloads(
            downloads_dir, acknowledged=True
        )
        assert "SENSITIVE / ADULT CONTENT PRIVACY NOTICE" in banner_ack
        assert files_ack is not None
        assert len(files_ack) == 1
        assert files_ack[0]["name"] == "private_archive.zip"


class TestLectureAudioSegmenterAndSyllabusParser:
    """Tests for lecture audio silence splitting and syllabus milestone parsing (LIFE-010 & LIFE-011)."""

    def test_lecture_audio_segmenter_splitting_at_silence_boundaries(
        self, tmp_path: Path
    ) -> None:
        """LIFE-010: Implement lecture audio segmenter splitting long files at silence boundaries."""
        wav_path = tmp_path / "lecture.wav"
        framerate = 8000
        nchannels = 1
        sampwidth = 2

        # Create audio: 0.5s tone, 0.6s silence, 0.5s tone
        tone_frames_1 = [
            int(15000 * math.sin(2 * math.pi * 440 * i / framerate))
            for i in range(4000)
        ]
        silence_frames = [0] * 4800  # 0.6s of complete silence
        tone_frames_2 = [
            int(15000 * math.sin(2 * math.pi * 440 * i / framerate))
            for i in range(4000)
        ]
        all_samples = tone_frames_1 + silence_frames + tone_frames_2
        raw_pcm = struct.pack(f"<{len(all_samples)}h", *all_samples)

        with wave.open(str(wav_path), "wb") as wav:
            wav.setnchannels(nchannels)
            wav.setsampwidth(sampwidth)
            wav.setframerate(framerate)
            wav.writeframes(raw_pcm)

        out_dir = tmp_path / "lecture_segments"
        segmenter = LectureAudioSegmenter(
            min_silence_duration_ms=400,
            silence_threshold_db=-30.0,
            chunk_size_ms=50,
        )
        segments = segmenter.segment_audio(wav_path, out_dir)

        assert len(segments) >= 2
        for seg in segments:
            assert seg.file_path.exists()
            assert seg.duration_ms > 0

    def test_parse_syllabus_markdown_into_course_exam_milestones(self) -> None:
        """LIFE-011: Parse university syllabus Markdown into structured course exam milestones."""
        syllabus_md = """
# COSC 410: Distributed Systems Syllabus
Instructor: Dr. Alan Turing | Semester: 1st Sem 2026

## Course Assessment Milestones
| Week | Milestone / Assessment | Date | Weight | Description |
| :--- | :--- | :--- | :--- | :--- |
| Week 5 | Prelim Examination | 2026-10-10 | 20% | Written exam on RPC and IPC |
| Week 10 | Midterm Examination | 2026-11-15 | 30% | Consensus protocols and Paxos |
| Week 18 | Final Thesis Defense & Exam | 2026-12-22 | 50% | Working cyberdeck demonstration |

## Additional Project Notes
- Quiz 1: 2026-09-25 (5%)
- Final Project Presentation: 2026-12-18 (15%)
"""
        parser = SyllabusParser()
        milestones = parser.parse(syllabus_md, course_code="COSC410")
        milestones_helper = parse_syllabus_milestones(
            syllabus_md, course_code="COSC410"
        )

        assert len(milestones) >= 3
        assert len(milestones_helper) >= 3
        assert all(isinstance(m, CourseMilestone) for m in milestones_helper)

        prelim = next((m for m in milestones if "Prelim" in m.title), None)
        assert prelim is not None
        assert prelim.course_code == "COSC410"
        assert prelim.weight_percent == 20.0
        assert prelim.date == "2026-10-10"

        midterm = next((m for m in milestones if "Midterm" in m.title), None)
        assert midterm is not None
        assert midterm.weight_percent == 30.0
        assert midterm.milestone_type == "midterm"

        final = next((m for m in milestones if "Final" in m.title), None)
        assert final is not None
        assert final.weight_percent in (50.0, 15.0)


class TestFlashcardsCitationAndRolloverHabits:
    """Tests for commute flashcards, BibTeX validator, and anti-guilt habit checklist (LIFE-012, LIFE-013, LIFE-014)."""

    def test_generate_5_minute_commute_flashcards(self) -> None:
        """LIFE-012: Generate 5-minute commute micro-learning flash review cards."""
        notes = """
Q: What is the primary difference between a microkernel and a monolithic kernel? | A: Microkernels run core drivers and filesystems in user-space, keeping only IPC, scheduling, and basic memory management in kernel-space.
- **Btrfs Transparent Compression**: Enables zstd compression at the filesystem layer to prolong flash endurance on SD cards.
- **Circumplex Model of Affect**: Maps emotional states across two dimensions: valence (pleasure) and arousal (energy).
"""
        cards = generate_commute_flashcards(
            notes, topic="Computer Systems", max_cards=3
        )
        cards_generator = CommuteFlashcardGenerator().generate(
            notes, topic="Computer Systems", max_cards=3
        )
        assert len(cards) == 3
        assert len(cards_generator) == 3
        for card in cards:
            assert card.estimated_minutes <= 5
            assert card.topic == "Computer Systems"
            assert len(card.question) > 0
            assert len(card.answer) > 0

    def test_bibtex_citation_validator(self) -> None:
        """LIFE-013: Implement BibTeX citation validator checking for missing DOI and author fields."""
        valid_bibtex = """
@article{phasma2026microkernel,
    author = {Lyra Phasma and Whinyaan Cat},
    title = {Resilient Cyberdeck Architecture on ARM64},
    journal = {Journal of Systems Architecture},
    year = {2026},
    doi = {10.1016/j.sysarc.2026.1099}
}
"""
        res_valid = validate_bibtex_citations(valid_bibtex)
        assert res_valid.is_valid is True
        assert res_valid.total_entries == 1
        assert len(res_valid.missing_authors) == 0
        assert len(res_valid.missing_dois) == 0

        invalid_bibtex = """
@article{missing_author_entry,
    title = {Anonymous Systems Paper},
    year = {2025},
    doi = {10.1016/j.anon.2025.101}
}
@inproceedings{missing_doi_entry,
    author = {Ada Lovelace},
    title = {Analytical Engine Computation},
    booktitle = {IEEE Historical Computing},
    year = {2024}
}
"""
        res_invalid = validate_bibtex_citations(invalid_bibtex)
        assert res_invalid.is_valid is False
        assert "missing_author_entry" in res_invalid.missing_authors
        assert "missing_doi_entry" in res_invalid.missing_dois
        assert len(res_invalid.errors) == 2

    def test_anti_guilt_rollover_habit_checklist(self) -> None:
        """LIFE-014: Implement anti-guilt habit checklist: uncompleted items rollover without penalty."""
        checklist = AntiGuiltHabitChecklist()
        h1 = checklist.add_habit("Review 5-minute commute flashcard")
        h2 = checklist.add_habit("Hydrate and take afternoon medication")
        h3 = checklist.add_habit("Check P01.01 Inbox downloads")

        checklist.complete_habit(h1.id)

        rolled_over = checklist.rollover_to_next_day()
        assert len(rolled_over) == 2
        assert h2 in rolled_over
        assert h3 in rolled_over
        assert h2.rollover_count == 1
        assert h3.rollover_count == 1

        # Assert anti-guilt compliance: zero shame terms, zero streak metrics
        summary = checklist.get_summary()
        assert "streak" not in summary.lower()
        assert "consecutive" not in summary.lower()
        assert "missed" not in summary.lower()
        assert "penalty" not in summary.lower()
        assert "shame" not in summary.lower()
        assert "active on your checklist" in summary


class TestScreenshotTriage:
    """Tests for automated screenshot triage (LIFE-015)."""

    def test_screenshot_images_categorized_into_system_dir(
        self, tmp_path: Path
    ) -> None:
        """LIFE-015: Add automated triage rule categorizing screenshot images into 00-09 System/."""
        inbox_dir = tmp_path / "P01.01 Inbox"
        system_dir = tmp_path / "00-09 System"

        shot1 = tmp_path / "Screenshot_20261125_143000.png"
        shot1.write_bytes(b"png data")

        shot2 = tmp_path / "flameshot_desktop_crop.jpg"
        shot2.write_bytes(b"jpg data")

        assert is_screenshot(shot1)
        assert is_screenshot(shot2)
        assert not is_screenshot(tmp_path / "plain_document.pdf")

        dest1, cat1 = triage_file(shot1, inbox_dir, system_dir)
        dest2, cat2 = triage_file(shot2, inbox_dir, system_dir)

        assert cat1 == "system_screenshots"
        assert dest1.parent == system_dir.resolve()
        assert dest1.exists()

        assert cat2 == "system_screenshots"
        assert dest2.parent == system_dir.resolve()
        assert dest2.exists()
