"""Tests for Career & Opportunity Automation Suite (CAR-001 to CAR-015)."""

from __future__ import annotations

import csv
import io
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from src.career import (
    ATSKeywordDensityScanner,
    CoverLetterGenerator,
    HallucinatedSkillError,
    HeadfulBrowserApplier,
    InterviewPrepGenerator,
    JobAlertEmailParser,
    JobApplicationTracker,
    JobOpening,
    JobRepository,
    PersonalQualificationsLedger,
    PhilippineSalaryBenchmark,
    PortfolioPackager,
    RejectionSentimentDamper,
    RepositoryInfo,
    ResumeCompiler,
    WorkflowState,
)


class TestCareerApplier:
    """Comprehensive test suite for CAR-001 through CAR-015."""

    # CAR-001: Email Parser for Indeed and JobStreet
    def test_car_001_parse_indeed_and_jobstreet_emails(self) -> None:
        parser = JobAlertEmailParser()

        indeed_email = (
            "From: alert@indeed.com\n"
            "Subject: Indeed Job Alert: Python Automation Developer\n\n"
            '<a href="https://ph.indeed.com/viewjob?jk=12345abcdef">Python Automation Developer at KlikCorp</a>\n'
            "Salary: ₱50,000 - ₱80,000 a month\n"
            "Requirements: Python, Linux, Docker, FastAPI\n"
        )
        indeed_jobs = parser.parse_email(indeed_email)
        assert len(indeed_jobs) >= 1
        ind_job = indeed_jobs[0]
        assert ind_job.platform == "indeed"
        assert "Python Automation Developer" in ind_job.title
        assert ind_job.company == "KlikCorp"
        assert ind_job.salary is not None
        assert "50,000" in ind_job.salary
        assert any("Python" in r for r in ind_job.requirements)
        assert "ph.indeed.com" in ind_job.url

        jobstreet_email = (
            "From: jobs@jobstreet.com.ph\n"
            "Subject: JobStreet Alert: Infrastructure Engineer\n\n"
            '<a href="https://www.jobstreet.com.ph/en/job/987654321">Infrastructure Engineer at DataCore Systems</a>\n'
            "Compensation: PHP 60,000 - 90,000 per month\n"
            "Key Requirements: Linux, Bash, PostgreSQL, Git\n"
        )
        jobstreet_jobs = parser.parse_email(jobstreet_email)
        assert len(jobstreet_jobs) >= 1
        js_job = jobstreet_jobs[0]
        assert js_job.platform == "jobstreet"
        assert "Infrastructure Engineer" in js_job.title
        assert js_job.company == "DataCore Systems"
        assert js_job.salary is not None
        assert "60,000" in js_job.salary
        assert any("Linux" in r or "Bash" in r for r in js_job.requirements)
        assert "jobstreet.com.ph" in js_job.url

    # CAR-002: Immutable Personal Qualifications Ledger
    def test_car_002_immutable_personal_qualifications_ledger(self) -> None:
        ledger = PersonalQualificationsLedger()
        assert ledger.is_verified("Python")
        assert ledger.is_verified("fastapi")
        assert ledger.is_verified("Linux")

        valid_skills = ["Python", "FastAPI", "Linux", "Docker"]
        verified = ledger.validate_skills(valid_skills)
        assert len(verified) == 4

        with pytest.raises(HallucinatedSkillError) as exc_info:
            ledger.validate_skills(["Python", "Kubernetes Guru 10x", "Blockchain Sol"])
        assert "Rejected hallucinated skill" in str(exc_info.value)
        assert "Kubernetes Guru 10x" in str(exc_info.value)

        verified_sub, rejected_sub = ledger.filter_skills(
            ["Python", "React Native Master", "Docker"]
        )
        assert "Python" in verified_sub
        assert "Docker" in verified_sub
        assert "React Native Master" in rejected_sub

        with pytest.raises((AttributeError, TypeError)):
            ledger.verified_skills.append("New Fake Skill")  # type: ignore[attr-defined]

    # CAR-003: Tailored Cover Letter Generator
    def test_car_003_tailored_cover_letter_generator(self) -> None:
        ledger = PersonalQualificationsLedger()
        gen = CoverLetterGenerator(ledger=ledger, candidate_name="Lyra Phasma")

        job = JobOpening(
            id="job-1",
            title="Senior Python Backend Engineer",
            company="Nexar Systems",
            platform="indeed",
            url="https://ph.indeed.com/viewjob?jk=1",
            requirements=["Python", "FastAPI", "PostgreSQL", "Linux", "Kubernetes"],
            description="Looking for an engineer to maintain FastAPI microservices on Linux with PostgreSQL databases.",
        )

        cover_letter = gen.generate_cover_letter(job)
        assert cover_letter.candidate_name == "Lyra Phasma"
        assert cover_letter.recipient_company == "Nexar Systems"
        assert cover_letter.job_title == "Senior Python Backend Engineer"

        assert "Python" in cover_letter.matched_skills
        assert "FastAPI" in cover_letter.matched_skills
        assert "Kubernetes" not in cover_letter.matched_skills

        assert "—" not in cover_letter.text
        assert "Dear Nexar Systems Hiring Team," in cover_letter.text
        assert "Nexar Systems" in cover_letter.text
        assert gen.contact_info == "applicant@example.com | github.com/example"
        assert "applicant@example.com | github.com/example" in cover_letter.text
        assert "whinyaan@disroot.org" not in cover_letter.text

    # CAR-004: Headful Browser Popup
    def test_car_004_headful_browser_popup(self) -> None:
        applier = HeadfulBrowserApplier(browser_binary="/usr/bin/echo")
        session = applier.launch_headful_review(
            job_url="https://ph.indeed.com/apply/12345",
            resume_path=Path("/tmp/sample_cv.pdf"),
            dry_run=True,
        )
        assert session.session_id.startswith("app-")
        assert session.job_url == "https://ph.indeed.com/apply/12345"
        assert len(session.browser_command) == 2
        assert session.browser_command[0] == "/usr/bin/echo"

        with pytest.raises(ValueError):
            applier.launch_headful_review(job_url="ftp://invalid.url")

    # CAR-005: Workflow Pause at Final Review/Captcha with 1-Click Approval
    def test_car_005_pause_workflow_and_human_approval(self) -> None:
        applier = HeadfulBrowserApplier(browser_binary="/usr/bin/echo")
        session = applier.launch_headful_review(
            job_url="https://www.jobstreet.com.ph/apply/777",
            dry_run=True,
        )
        assert session.state == WorkflowState.PAUSED_AT_CAPTCHA
        assert session.human_approved is False

        with pytest.raises(PermissionError) as exc_info:
            applier.submit_with_approval(session)
        assert "Human approval gate required" in str(exc_info.value)

        session.approve(captcha_solved=True)
        assert session.human_approved is True
        assert session.state == WorkflowState.APPROVED

        tracker = JobApplicationTracker()
        result = applier.submit_with_approval(
            session,
            tracker=tracker,
            job_details={
                "title": "DevOps Engineer",
                "company": "CyberOps",
                "platform": "jobstreet",
            },
        )
        assert result["status"] == "submitted"
        assert session.state == WorkflowState.SUBMITTED
        assert "application_id" in result

    # CAR-006: SQLite Job Application Tracker
    def test_car_006_sqlite_job_application_tracker(self) -> None:
        tracker = JobApplicationTracker(db_path=":memory:")
        record = tracker.record_application(
            job_id="job-101",
            title="Python Developer",
            company="Acme Corp",
            platform="indeed",
            url="https://indeed.com/view/101",
            salary="₱60,000",
            notes="Submitted with tailored resume",
        )
        assert record["id"].startswith("jobapp-")
        assert record["title"] == "Python Developer"
        assert record["company"] == "Acme Corp"
        assert record["status"] == "submitted"

        fetched = tracker.get_application(record["id"])
        assert fetched is not None
        assert fetched["company"] == "Acme Corp"

        apps = tracker.list_applications(status="submitted")
        assert len(apps) == 1

        updated = tracker.update_status(
            record["id"], status="interviewing", notes="Technical interview scheduled"
        )
        assert updated["status"] == "interviewing"
        assert "Technical interview" in str(updated["notes"])

    def test_e04_job_repository_thread_safety_and_wal(self, tmp_path: Path) -> None:
        db_file = tmp_path / "concurrent_jobs.db"
        repo = JobRepository(db_path=db_file)
        assert hasattr(repo, "_lock")

        with repo._lock, repo._get_connection() as conn:
            timeout = conn.execute("PRAGMA busy_timeout;").fetchone()[0]
            assert timeout == 5000

        def worker(worker_id: int) -> None:
            for i in range(10):
                app = repo.record_application(
                    job_id=f"job-{worker_id}-{i}",
                    title=f"Engineer {worker_id}-{i}",
                    company=f"Company {worker_id}",
                    status="submitted",
                )
                repo.get_application(app["id"])
                repo.update_status(app["id"], status="active")

        threads = [threading.Thread(target=worker, args=(t,)) for t in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        records = repo.list_applications()
        assert len(records) == 50
        repo.close()

    # CAR-007: LaTeX CV Compiler via XeLaTeX
    def test_car_007_latex_cv_compiler(self, tmp_path: Path) -> None:
        compiler = ResumeCompiler()
        candidate = {
            "name": "Lyra Phasma",
            "contact": "applicant@example.com | github.com/example",
            "summary": "Software Developer and Automation Specialist focusing on resilient systems.",
            "skills": ["Python", "FastAPI", "Linux", "Docker", "Git"],
            "experience": [
                {
                    "role": "Software Developer",
                    "company": "Klik-A-Snap",
                    "period": "2023-Present",
                    "details": "Automated pipelines.",
                }
            ],
            "projects": [
                {"title": "Whisker", "description": "Personal cyberdeck assistant."}
            ],
            "education": "BS Computer Science, CvSU",
        }

        latex_src = compiler.render_latex(candidate)
        assert "Lyra Phasma" in latex_src
        assert "Klik-A-Snap" in latex_src
        assert "\\textbf{Python}" in latex_src

        fallback_latex = compiler.render_latex({})
        assert (
            "applicant@example.com | github.com/example | Example City"
            in fallback_latex
        )
        assert "whinyaan@disroot.org" not in fallback_latex

        ledger = PersonalQualificationsLedger()
        bad_candidate = dict(candidate)
        bad_candidate["skills"] = ["Python", "FakeSkillNonExistent"]
        with pytest.raises(HallucinatedSkillError):
            compiler.render_latex(bad_candidate, ledger=ledger)

        pdf_out = tmp_path / "tailored_cv.pdf"
        compiled = compiler.compile(candidate, output_pdf=pdf_out, dry_run=False)
        assert compiled.exists()
        assert compiled.stat().st_size > 0

    # CAR-008: Portfolio Bundle Packager
    def test_car_008_portfolio_artifact_packager(self, tmp_path: Path) -> None:
        packager = PortfolioPackager()
        repos = [
            RepositoryInfo(
                name="whisker",
                repo_url="https://github.com/whinee/whisker",
                live_demo_url="https://whisker.demo.internal.net",
                description="Personal cyberdeck assistant and automation framework.",
                tech_stack=["Python", "FastAPI", "Linux"],
                is_public=True,
            ),
            RepositoryInfo(
                name="secret-internal-tool",
                repo_url="https://github.com/whinee/secret-internal-tool",
                description="Private tooling.",
                is_public=False,
            ),
            RepositoryInfo(
                name="leaked-host-repo",
                repo_url="http://100.86.0.15/repo.git",
                description="Invalid internal address.",
                is_public=True,
            ),
        ]

        bundle = packager.package_portfolio(repos, candidate_name="Lyra Phasma")
        assert len(bundle.verified_repositories) == 1
        assert bundle.verified_repositories[0].name == "whisker"
        assert len(bundle.rejected_repositories) == 2

        json_out = tmp_path / "portfolio.json"
        packager.export_bundle_json(bundle, output_path=json_out)
        assert json_out.exists()
        assert "whisker" in json_out.read_text(encoding="utf-8")

    # CAR-009: Technical Interview Q&A Flashcards
    def test_car_009_technical_interview_flashcards(self) -> None:
        generator = InterviewPrepGenerator()
        tech_stack = ["python", "fastapi", "linux", "postgresql", "docker"]
        cards = generator.generate_flashcards(tech_stack, max_per_tech=2)
        assert len(cards) >= 5

        py_card = next(c for c in cards if c.tech.lower() == "python")
        assert len(py_card.question) > 10
        assert len(py_card.answer) > 10
        assert py_card.difficulty in ("junior", "mid", "senior")

        md_output = generator.export_flashcards_markdown(cards)
        assert "### Technical Interview Q&A Flashcards" in md_output
        assert "—" not in md_output

        json_output = generator.export_flashcards_json(cards)
        assert '"question"' in json_output

    # CAR-010: Rejection Email Sentiment Damper
    def test_car_010_rejection_email_sentiment_damper(self) -> None:
        damper = RejectionSentimentDamper()
        raw_rejection = (
            "Dear Candidate,\n\n"
            "After careful consideration, we regret to inform you that we are not moving forward with your application. "
            "We were deeply impressed by your credentials, however we have decided to pursue other candidates. "
            "Feedback: looking for candidates with more experience with Kubernetes and distributed streaming.\n"
            "We wish you the best of luck in your job search."
        )

        result = damper.analyze_rejection(raw_rejection, company="TechCorp")
        assert result.is_rejection is True
        assert result.company == "TechCorp"
        assert result.sentiment == "neutral"
        assert len(result.constructive_notes) >= 1
        assert any("Kubernetes" in n for n in result.constructive_notes)
        assert "regret to inform" not in result.damped_summary.lower()

        positive_email = (
            "Hello! We would like to invite you for an initial interview this Friday."
        )
        pos_result = damper.analyze_rejection(positive_email, company="GoodCo")
        assert pos_result.is_rejection is False

    # CAR-011: Philippine Tech Salary Benchmark
    def test_car_011_philippine_salary_benchmark(self) -> None:
        bench = PhilippineSalaryBenchmark()

        monthly_php = bench.parse_monthly_salary_php("₱65,000 / month")
        assert monthly_php == 65000.0

        monthly_usd = bench.parse_monthly_salary_php("$2,000 / mo")
        assert monthly_usd == 2000.0 * 58.0

        annual = bench.parse_monthly_salary_php("₱600,000 a year")
        assert annual == 50000.0

        comp_junior = bench.compare_salary("₱35,000", tier="junior")
        assert comp_junior.assessment == "COMPETITIVE"
        assert comp_junior.benchmark_median == 35000.0

        comp_low = bench.compare_salary("₱15,000", tier="junior")
        assert comp_low.assessment == "BELOW_MARKET"
        assert comp_low.diff_percentage < 0

        comp_senior_high = bench.compare_salary("₱200,000", tier="senior")
        assert comp_senior_high.assessment == "ABOVE_MARKET"
        assert comp_senior_high.diff_percentage > 0

    # CAR-012: ATS Keyword Density Scanner
    def test_car_012_ats_keyword_density_scanner(self) -> None:
        scanner = ATSKeywordDensityScanner()
        resume_text = (
            "Lyra Phasma. Software Developer specializing in Python, FastAPI, Linux, Docker, PostgreSQL, and Git. "
            "Built resilient automation tooling and database pipelines using Python and SQLModel."
        )
        job_requirements = ["Python", "FastAPI", "Linux", "Kubernetes", "AWS"]

        result = scanner.scan(resume_text, job_requirements)
        assert "Python" in result.matched_keywords
        assert "FastAPI" in result.matched_keywords
        assert "Kubernetes" in result.missing_keywords
        assert "AWS" in result.missing_keywords
        assert result.match_score == 0.60
        assert result.is_ats_friendly is True
        assert any("Kubernetes" in rec for rec in result.recommendations)

    # CAR-013: GitHub README Markdown Snippet with Verified Live Demo Links
    def test_car_013_github_readme_markdown_snippet(self) -> None:
        packager = PortfolioPackager()
        repos = [
            RepositoryInfo(
                name="whisker",
                repo_url="https://github.com/whinee/whisker",
                live_demo_url="https://whisker.live",
                description="Personal cyberdeck assistant and automation framework.",
                tech_stack=["Python", "FastAPI", "Linux"],
                is_public=True,
            )
        ]
        bundle = packager.package_portfolio(repos, candidate_name="Lyra Phasma")
        snippet = packager.generate_readme_snippet(bundle)

        assert "### Selected Open-Source Projects" in snippet
        assert "- **[whisker](https://github.com/whinee/whisker)**" in snippet
        assert "([Live Demo](https://whisker.live))" in snippet
        assert "—" not in snippet

    # CAR-014: 7-Day Follow-Up Reminder Daemon
    def test_car_014_seven_day_followup_reminder(self) -> None:
        tracker = JobApplicationTracker()
        past_date = datetime.now(UTC) - timedelta(days=8)
        record = tracker.record_application(
            job_id="job-202",
            title="Backend Engineer",
            company="Globex",
            platform="jobstreet",
            applied_at=past_date,
            status="submitted",
        )

        app_id = record["id"]
        due_apps = tracker.get_due_followups(as_of=datetime.now(UTC))
        assert any(a["id"] == app_id for a in due_apps)

        reminder = tracker.generate_followup_reminder(record)
        assert "Follow-up Due: Backend Engineer at Globex" in reminder["title"]
        assert "7 days have elapsed" in reminder["message"]
        assert reminder["action"] == "check_status_or_send_inquiry"

        fresh_record = tracker.record_application(
            job_id="job-303",
            title="Junior DevOps",
            company="Initech",
            platform="indeed",
            applied_at=datetime.now(UTC),
            status="submitted",
        )
        fresh_due = tracker.get_due_followups(as_of=datetime.now(UTC))
        assert not any(a["id"] == fresh_record["id"] for a in fresh_due)

    # CAR-015: Export CSV Endpoint
    def test_car_015_export_csv_endpoint(self, tmp_path: Path) -> None:
        tracker = JobApplicationTracker()
        tracker.record_application(
            job_id="job-401",
            title="Automation Engineer",
            company="Hooli",
            platform="indeed",
            url="https://ph.indeed.com/view/401",
            salary="₱75,000",
            status="submitted",
            notes="First round pending",
        )
        tracker.record_application(
            job_id="job-402",
            title="Python Architect",
            company="Pied Piper",
            platform="jobstreet",
            url="https://jobstreet.com/view/402",
            salary="₱120,000",
            status="interviewing",
            notes="Tech screening done",
        )

        csv_file = tmp_path / "applications.csv"
        csv_text = tracker.export_applications_csv(filepath=csv_file)
        assert csv_file.exists()

        reader = list(csv.DictReader(io.StringIO(csv_text)))
        assert len(reader) == 2
        titles = [row["title"] for row in reader]
        assert "Automation Engineer" in titles
        assert "Python Architect" in titles
        assert reader[0]["salary"] in ("₱75,000", "₱120,000")
