"""Career & Opportunity Automation: Job parsing, ledger enforcement, cover letter generator, headful applier, SQLite tracker, follow-up reminders, rejection sentiment damper, and salary benchmarking."""

from __future__ import annotations

import csv
import email
import html
import io
import re
import shutil
import sqlite3
import subprocess
import threading
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from enum import Enum
from pathlib import Path
from typing import Any, ClassVar
from urllib.parse import urlsplit


class HallucinatedSkillError(ValueError):
    """Raised when an unverified or hallucinated skill is claimed against the immutable qualifications ledger."""


@dataclass(frozen=True)
class PersonalQualificationsLedger:
    """
    Immutable personal qualifications ledger.
    Guarantees that only vetted, verified skills and credentials can be included in generated job artifacts.
    Rejects any unverified or hallucinated skill assertions.
    """

    _verified_skills: tuple[str, ...]

    def __init__(self, verified_skills: Any = None) -> None:
        skills_tuple: tuple[str, ...]
        if verified_skills is None:
            skills_tuple = (
                "Python",
                "FastAPI",
                "Pydantic",
                "SQLModel",
                "PostgreSQL",
                "Linux",
                "Bash",
                "Docker",
                "XeLaTeX",
                "Git",
                "Infrastructure Automation",
                "Self-Hosted Architecture",
                "Data Privacy Act (RA 10173)",
                "AsyncIO",
                "SQLite",
            )
        else:
            skills_tuple = tuple(
                str(s).strip() for s in verified_skills if str(s).strip()
            )
        object.__setattr__(self, "_verified_skills", skills_tuple)

    @property
    def verified_skills(self) -> tuple[str, ...]:
        """Return immutable tuple of verified qualifications."""
        return self._verified_skills

    def is_verified(self, skill: str) -> bool:
        """Check if a specific skill exists in the verified ledger (case-insensitive)."""
        target = skill.strip().lower()
        return any(s.lower() == target for s in self._verified_skills)

    def validate_skills(self, claimed_skills: Any) -> list[str]:
        """Validate claimed skills against the ledger. Raises HallucinatedSkillError on any hallucination."""
        verified: list[str] = []
        for s in claimed_skills:
            clean = str(s).strip()
            if not self.is_verified(clean):
                raise HallucinatedSkillError(
                    f"Rejected hallucinated skill: '{clean}' is not present in the immutable personal qualifications ledger."
                )
            verified.append(clean)
        return verified

    def filter_skills(self, candidate_skills: Any) -> tuple[list[str], list[str]]:
        """Filter skills into verified and rejected hallucinated lists."""
        verified: list[str] = []
        rejected: list[str] = []
        for s in candidate_skills:
            clean = str(s).strip()
            if self.is_verified(clean):
                verified.append(clean)
            else:
                rejected.append(clean)
        return verified, rejected

    def validate_freeform_text(
        self, text: str, disallowed_skills: list[str] | None = None
    ) -> None:
        """Scan freeform text blocks to prevent smuggling unverified skills."""
        if disallowed_skills:
            for s in disallowed_skills:
                if re.search(
                    rf"\b{re.escape(str(s).strip())}\b", text, flags=re.IGNORECASE
                ):
                    raise HallucinatedSkillError(
                        f"Rejected hallucinated skill in free-form field: '{s}'"
                    )

    def validate_candidate_data(self, candidate_data: dict[str, Any]) -> None:
        """Validate candidate skills and ensure no unverified skills are smuggled through free-form fields."""
        raw_skills = candidate_data.get("skills", [])
        self.validate_skills(raw_skills)
        disallowed = (
            candidate_data.get("disallowed_skills")
            or candidate_data.get("unverified_skills")
            or []
        )
        if disallowed:
            freeform_blocks = [
                str(candidate_data.get("summary", "")),
                str(candidate_data.get("experience", "")),
                str(candidate_data.get("projects", "")),
            ]
            self.validate_freeform_text(" ".join(freeform_blocks), disallowed)


@dataclass
class JobOpening:
    """Structured job opening lead extracted from notification alerts."""

    id: str
    title: str
    company: str
    platform: str
    url: str
    salary: str | None = None
    requirements: list[str] = field(default_factory=list)
    description: str = ""
    raw_text: str = ""
    date_received: datetime = field(default_factory=lambda: datetime.now(UTC))


class JobAlertEmailParser:
    """Parser for job notification emails from Indeed and JobStreet."""

    @staticmethod
    def _extract_body_text(msg: EmailMessage | Any) -> str:
        """Extract plain text or decoded HTML body from an email message."""
        body_parts: list[str] = []
        if hasattr(msg, "is_multipart") and msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                if content_type in ("text/plain", "text/html"):
                    payload = part.get_payload(decode=True)
                    if isinstance(payload, bytes):
                        charset = part.get_content_charset() or "utf-8"
                        body_parts.append(payload.decode(charset, errors="replace"))
                    elif payload:
                        body_parts.append(str(payload))
        elif hasattr(msg, "get_payload"):
            payload = msg.get_payload(decode=True)
            if payload and isinstance(payload, bytes):
                charset = msg.get_content_charset() or "utf-8"
                body_parts.append(payload.decode(charset, errors="replace"))
            else:
                body_parts.append(str(msg.get_payload() or ""))
        else:
            body_parts.append(str(msg))
        return "\n".join(body_parts)

    def parse_email(
        self, raw_email_or_text: str | bytes, headers: dict[str, str] | None = None
    ) -> list[JobOpening]:
        """Parse raw RFC822 email or formatted text into structured JobOpening objects for Indeed & JobStreet."""
        from_header = ""
        subject = ""
        if isinstance(raw_email_or_text, bytes):
            msg = email.message_from_bytes(raw_email_or_text)
            body = self._extract_body_text(msg)
            from_header = msg.get("From", "")
            subject = msg.get("Subject", "")
        else:
            if "From:" in raw_email_or_text and "Subject:" in raw_email_or_text:
                msg = email.message_from_string(raw_email_or_text)
                body = self._extract_body_text(msg)
                from_header = msg.get("From", "")
                subject = msg.get("Subject", "")
            else:
                body = raw_email_or_text
                from_header = headers.get("From", "") if headers else ""
                subject = headers.get("Subject", "") if headers else ""

        sender_lower = from_header.lower()
        subject_lower = subject.lower()
        body_lower = body.lower()

        is_jobstreet = (
            "jobstreet" in sender_lower
            or "jobstreet" in subject_lower
            or "jobstreet.com" in body_lower
            or "jobstreet.com.ph" in body_lower
        )
        is_indeed = (
            "indeed" in sender_lower
            or "indeed" in subject_lower
            or "indeed.com" in body_lower
        )

        if is_jobstreet:
            return self._parse_jobstreet_email(body, subject)
        if is_indeed:
            return self._parse_indeed_email(body, subject)
        return self._parse_generic_email(body, subject)

    def _parse_jobstreet_email(self, body: str, subject: str) -> list[JobOpening]:
        """Parse JobStreet alert notification email."""
        openings: list[JobOpening] = []
        cleaned_body = html.unescape(body)

        html_links = re.findall(
            r'<a[^>]+href=["\'](https?://[a-zA-Z0-9.-]*jobstreet\.[a-zA-Z.]+/?[^"\']*)["\'][^>]*>(.*?)</a>',
            cleaned_body,
            re.IGNORECASE | re.DOTALL,
        )
        if html_links:
            for idx, (url, raw_text) in enumerate(html_links, start=1):
                clean_title = re.sub(r"<[^>]+>", " ", raw_text).strip()
                if (
                    not clean_title
                    or len(clean_title) < 3
                    or "unsubscribe" in clean_title.lower()
                    or "privacy" in clean_title.lower()
                ):
                    continue
                company_match = re.search(r"at\s+([A-Za-z0-9\s&.,-]+)", clean_title)
                company = (
                    company_match.group(1).strip()
                    if company_match
                    else "JobStreet Employer"
                )
                salary = self._extract_salary(cleaned_body)
                reqs = self._extract_requirements(cleaned_body)
                openings.append(
                    JobOpening(
                        id=f"js-{idx}-{int(datetime.now(UTC).timestamp())}",
                        title=clean_title,
                        company=company,
                        platform="jobstreet",
                        url=url.split("?")[0],
                        salary=salary,
                        requirements=reqs,
                        description=clean_title,
                        raw_text=cleaned_body,
                    )
                )

        if not openings:
            title = subject
            for prefix in (
                "JobStreet Alert:",
                "JobStreet Job Alert:",
                "New jobs on JobStreet:",
            ):
                if title.lower().startswith(prefix.lower()):
                    title = title[len(prefix) :].strip()
            title_match = re.search(
                r"(?:title|position|role):\s*([^\n\r]+)", cleaned_body, re.IGNORECASE
            )
            company_match = re.search(
                r"(?:company|employer|at):\s*([^\n\r]+)", cleaned_body, re.IGNORECASE
            )
            url_match = re.search(
                r"(https?://[^\s\"'<>]*jobstreet\.[^\s\"'<>]+)",
                cleaned_body,
                re.IGNORECASE,
            )
            salary = self._extract_salary(cleaned_body)
            reqs = self._extract_requirements(cleaned_body)
            openings.append(
                JobOpening(
                    id=f"js-text-1-{int(datetime.now(UTC).timestamp())}",
                    title=(
                        title_match.group(1).strip()
                        if title_match
                        else (title or "Software Developer")
                    ),
                    company=(
                        company_match.group(1).strip()
                        if company_match
                        else "JobStreet Employer"
                    ),
                    platform="jobstreet",
                    url=(
                        url_match.group(1).strip()
                        if url_match
                        else "https://www.jobstreet.com.ph"
                    ),
                    salary=salary,
                    requirements=reqs,
                    description=cleaned_body.strip(),
                    raw_text=cleaned_body,
                )
            )
        return openings

    def _parse_indeed_email(self, body: str, subject: str) -> list[JobOpening]:
        """Parse Indeed alert notification email."""
        openings: list[JobOpening] = []
        cleaned_body = html.unescape(body)

        html_links = re.findall(
            r'<a[^>]+href=["\'](https?://[a-zA-Z0-9.-]*indeed\.[a-zA-Z.]+/?[^"\']*)["\'][^>]*>(.*?)</a>',
            cleaned_body,
            re.IGNORECASE | re.DOTALL,
        )
        if html_links:
            for idx, (url, raw_text) in enumerate(html_links, start=1):
                clean_title = re.sub(r"<[^>]+>", " ", raw_text).strip()
                if (
                    not clean_title
                    or len(clean_title) < 3
                    or "unsubscribe" in clean_title.lower()
                    or "manage" in clean_title.lower()
                ):
                    continue
                company_match = re.search(r"at\s+([A-Za-z0-9\s&.,-]+)", clean_title)
                company = (
                    company_match.group(1).strip()
                    if company_match
                    else "Indeed Employer"
                )
                salary = self._extract_salary(cleaned_body)
                reqs = self._extract_requirements(cleaned_body)
                openings.append(
                    JobOpening(
                        id=f"ind-{idx}-{int(datetime.now(UTC).timestamp())}",
                        title=clean_title,
                        company=company,
                        platform="indeed",
                        url=url.split("?")[0],
                        salary=salary,
                        requirements=reqs,
                        description=clean_title,
                        raw_text=cleaned_body,
                    )
                )

        if not openings:
            title = subject
            for prefix in ("Indeed Job Alert:", "Indeed Alert:", "New jobs for"):
                if title.lower().startswith(prefix.lower()):
                    title = title[len(prefix) :].strip()
            title_match = re.search(
                r"(?:job title|title|position):\s*([^\n\r]+)",
                cleaned_body,
                re.IGNORECASE,
            )
            company_match = re.search(
                r"(?:company|employer|at):\s*([^\n\r]+)", cleaned_body, re.IGNORECASE
            )
            url_match = re.search(
                r"(https?://[^\s\"'<>]*indeed\.[^\s\"'<>]+)",
                cleaned_body,
                re.IGNORECASE,
            )
            salary = self._extract_salary(cleaned_body)
            reqs = self._extract_requirements(cleaned_body)
            openings.append(
                JobOpening(
                    id=f"ind-text-1-{int(datetime.now(UTC).timestamp())}",
                    title=(
                        title_match.group(1).strip()
                        if title_match
                        else (title or "Software Engineer")
                    ),
                    company=(
                        company_match.group(1).strip()
                        if company_match
                        else "Indeed Employer"
                    ),
                    platform="indeed",
                    url=(
                        url_match.group(1).strip()
                        if url_match
                        else "https://ph.indeed.com"
                    ),
                    salary=salary,
                    requirements=reqs,
                    description=cleaned_body.strip(),
                    raw_text=cleaned_body,
                )
            )
        return openings

    def _parse_generic_email(self, body: str, subject: str) -> list[JobOpening]:
        """Fallback parser for generic notification emails."""
        cleaned_body = html.unescape(body)
        title_match = re.search(
            r"(?:job title|title|position|role):\s*([^\n\r]+)",
            cleaned_body,
            re.IGNORECASE,
        )
        company_match = re.search(
            r"(?:company|employer|at):\s*([^\n\r]+)", cleaned_body, re.IGNORECASE
        )
        url_match = re.search(r"(https?://[^\s\"'<>]+)", cleaned_body)
        salary = self._extract_salary(cleaned_body)
        reqs = self._extract_requirements(cleaned_body)
        return [
            JobOpening(
                id=f"gen-1-{int(datetime.now(UTC).timestamp())}",
                title=(
                    title_match.group(1).strip()
                    if title_match
                    else (subject or "Developer Opening")
                ),
                company=(
                    company_match.group(1).strip()
                    if company_match
                    else "Hiring Company"
                ),
                platform="other",
                url=url_match.group(1).strip() if url_match else "",
                salary=salary,
                requirements=reqs,
                description=cleaned_body.strip(),
                raw_text=cleaned_body,
            )
        ]

    def _extract_salary(self, text: str) -> str | None:
        """Extract salary or compensation string from text."""
        patterns = [
            r"(?:salary|compensation|pay|rate):\s*([^\n\r<]+)",
            r"([₱$]|(?:PHP|USD))\s*[\d,]+(?:\s*-\s*(?:[₱$]|(?:PHP|USD))?\s*[\d,]+)?(?:\s*(?:per|/|a)\s*(?:month|mo|year|yr|hour|hr))?",
            r"[\d,]+(?:\s*-\s*[\d,]+)?\s*(?:PHP|USD)(?:\s*(?:per|/|a)\s*(?:month|mo|year|yr))?",
        ]
        for pat in patterns:
            match = re.search(pat, text, re.IGNORECASE)
            if match:
                res = match.group(1 if "(" in pat else 0).strip()
                if len(res) >= 3:
                    return res
        return None

    def _extract_requirements(self, text: str) -> list[str]:
        """Extract requirement keywords or listed qualifications."""
        reqs: list[str] = []
        req_section = re.search(
            r"(?:requirements|qualifications|skills|key requirements):\s*(.*?)(?=\n\n|\n[A-Z][a-zA-Z\s]+:|$)",
            text,
            re.IGNORECASE | re.DOTALL,
        )
        if req_section:
            section_text = req_section.group(1)
            lines = re.split(r"[\n\r;•\-\*]+", section_text)
            for line in lines:
                cleaned = line.strip()
                if 2 <= len(cleaned) <= 80 and not cleaned.lower().startswith("http"):
                    reqs.append(cleaned)

        known_keywords = (
            "python",
            "fastapi",
            "sqlmodel",
            "postgresql",
            "sqlite",
            "linux",
            "bash",
            "docker",
            "xelatex",
            "latex",
            "git",
            "asyncio",
            "rest",
            "pydantic",
            "playwright",
            "redis",
            "automation",
            "ci/cd",
            "restic",
            "tailscale",
            "netbird",
        )
        lower_text = text.lower()
        for kw in known_keywords:
            if re.search(r"\b" + re.escape(kw) + r"\b", lower_text) and not any(
                kw == r.lower() for r in reqs
            ):
                reqs.append(kw.title() if len(kw) > 3 else kw.upper())
        return reqs


@dataclass
class CoverLetter:
    """Tailored cover letter matching candidate ledger qualifications against job requirements."""

    candidate_name: str
    recipient_company: str
    job_title: str
    matched_skills: list[str]
    text: str


class CoverLetterGenerator:
    """Generates tailored cover letter draft matching verified qualifications against job descriptions."""

    def __init__(
        self,
        ledger: PersonalQualificationsLedger,
        candidate_name: str = "Lyra Phasma",
        contact_info: str = "applicant@example.com | github.com/example",
        experience_summary: str = "Software Developer specializing in resilient infrastructure automation, self-hosted systems, and Python backends.",
    ) -> None:
        self.ledger = ledger
        self.candidate_name = candidate_name
        self.contact_info = contact_info
        self.experience_summary = experience_summary

    def generate_cover_letter(
        self, job: JobOpening | dict[str, Any], custom_notes: str | None = None
    ) -> CoverLetter:
        """
        Generate a concise, tailored cover letter.
        Only verified qualifications from the ledger are matched; hallucinated skills are rejected.
        """
        if isinstance(job, JobOpening):
            title = job.title
            company = job.company
            requirements = job.requirements
            description = job.description
        else:
            title = str(job.get("title", "Software Developer"))
            company = str(job.get("company", "Hiring Team"))
            requirements = list(job.get("requirements", []))
            description = str(job.get("description", ""))

        target_text = f"{title} {description} {' '.join(requirements)}".lower()

        matched_skills: list[str] = []
        for verified_skill in self.ledger.verified_skills:
            if verified_skill.lower() in target_text or any(
                r.lower() in verified_skill.lower() for r in requirements
            ):
                matched_skills.append(verified_skill)

        if not matched_skills:
            matched_skills = [
                s
                for s in self.ledger.verified_skills
                if s.lower() in ("python", "linux", "git", "bash")
            ][:3]

        skills_list_str = ", ".join(matched_skills)
        date_str = datetime.now(UTC).strftime("%B %d, %Y")

        paragraphs: list[str] = [
            f"{self.candidate_name}\n{self.contact_info}\n{date_str}\n\nHiring Team\n{company}\n",
            f"Dear {company} Hiring Team,\n\nI am writing to express my focused interest in the {title} position. With direct engineering background in {self.experience_summary.lower()} I offer proven competence in building reliable and auditable software.",
            f"Reviewing the requirements for {title}, my background directly aligns across: {skills_list_str}. In my past work, I have prioritized system resilience, clean interface boundaries, zero-trust verification, and reproducible automation.",
        ]

        if custom_notes:
            clean_notes = custom_notes.strip()
            paragraphs.append(
                f"Regarding specific context for this role: {clean_notes}"
            )

        paragraphs.append(
            f"I welcome the opportunity to discuss how my background in {skills_list_str} can support {company}'s engineering objectives. Thank you for your time and consideration.\n\nSincerely,\n{self.candidate_name}"
        )

        full_text = "\n\n".join(paragraphs)
        return CoverLetter(
            candidate_name=self.candidate_name,
            recipient_company=company,
            job_title=title,
            matched_skills=matched_skills,
            text=full_text,
        )


class WorkflowState(Enum):
    """Lifecycle state machine for headful application submission."""

    INITIALIZED = "initialized"
    NAVIGATED = "navigated"
    PAUSED_AT_CAPTCHA = "paused_at_captcha"
    APPROVED = "approved"
    SUBMITTED = "submitted"
    REJECTED = "rejected"
    FAILED = "failed"


@dataclass
class JobApplicationRecord:
    """Structured record of a tracked job application."""

    id: str
    job_id: str
    title: str
    company: str
    platform: str
    url: str
    salary: str | None
    status: str
    applied_at: str
    follow_up_date: str
    notes: str

    def __getitem__(self, item: str) -> Any:
        return getattr(self, item)

    def get(self, item: str, default: Any = None) -> Any:
        return getattr(self, item, default)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "job_id": self.job_id,
            "title": self.title,
            "company": self.company,
            "platform": self.platform,
            "url": self.url,
            "salary": self.salary,
            "status": self.status,
            "applied_at": self.applied_at,
            "follow_up_date": self.follow_up_date,
            "notes": self.notes,
        }


@dataclass
class ApplicationWorkflowSession:
    """State tracking for a headful browser application session."""

    session_id: str
    job_url: str
    resume_path: Path | str | None
    state: WorkflowState = WorkflowState.INITIALIZED
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    human_approved: bool = False
    captcha_solved: bool = False
    browser_command: list[str] = field(default_factory=list)
    process: Any | None = None

    @property
    def url(self) -> str:
        """Alias for job_url."""
        return self.job_url

    def is_process_running(self) -> bool:
        """Check if browser process is actively running."""
        if self.process is None:
            return False
        return self.process.poll() is None

    def poll_process(self) -> int | None:
        """Poll browser process lifecycle for abnormal exit."""
        if self.process is not None:
            code = self.process.poll()
            if code is not None and code != 0:
                raise RuntimeError(
                    f"Headful browser process terminated abnormally with exit code {code}"
                )
            return int(code) if code is not None else None
        return None

    def pause_at_captcha(self) -> None:
        """Pause the workflow at final review/captcha screen."""
        self.state = WorkflowState.PAUSED_AT_CAPTCHA

    def approve(self, captcha_solved: bool = True) -> None:
        """Execute 1-click human approval."""
        self.human_approved = True
        self.captcha_solved = captcha_solved
        self.state = WorkflowState.APPROVED


class HeadfulBrowserApplier:
    """Manages headful browser popup navigation and 1-click human approval gating."""

    def __init__(self, browser_binary: str | None = None) -> None:
        self.browser_binary = (
            browser_binary
            or shutil.which("google-chrome")
            or shutil.which("firefox")
            or shutil.which("xdg-open")
            or "xdg-open"
        )

    def launch_headful_review(
        self,
        job_url: str,
        resume_path: Path | str | None = None,
        dry_run: bool = True,
    ) -> ApplicationWorkflowSession:
        """
        Navigate headful browser to final application page and pause at review/captcha screen.
        Enforces human gating before submission.
        """
        parts = urlsplit(job_url)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise ValueError(f"job_url must be an absolute http(s) URL, got: {job_url}")

        from .portfolio import _is_prohibited_netloc

        if _is_prohibited_netloc(parts.netloc):
            raise ValueError(
                f"job_url references a prohibited internal or private network address: '{job_url}'"
            )

        cmd = [self.browser_binary, job_url]
        proc = None
        if not dry_run:
            proc = subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )

        session = ApplicationWorkflowSession(
            session_id=f"app-{uuid.uuid4().hex[:12]}",
            job_url=job_url,
            resume_path=resume_path,
            state=WorkflowState.NAVIGATED,
            browser_command=cmd,
            process=proc,
        )

        session.pause_at_captcha()
        return session

    def submit_with_approval(
        self,
        session: ApplicationWorkflowSession,
        tracker: JobApplicationTracker | None = None,
        job_details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Finalize submission only if 1-click human approval was explicitly granted.
        Rejects automated submission if human review is pending.
        """
        if not session.human_approved:
            raise PermissionError(
                "Submission blocked: Human approval gate required. Workflow is paused at final review/captcha screen."
            )

        session.state = WorkflowState.SUBMITTED
        result: dict[str, Any] = {
            "session_id": session.session_id,
            "status": "submitted",
            "job_url": session.job_url,
            "submitted_at": datetime.now(UTC).isoformat(),
            "captcha_solved": session.captcha_solved,
        }

        if tracker and job_details:
            record = tracker.record_application(
                job_id=str(job_details.get("job_id", session.session_id)),
                title=str(job_details.get("title", "Application")),
                company=str(job_details.get("company", "Company")),
                platform=str(job_details.get("platform", "web")),
                url=session.job_url,
                salary=job_details.get("salary"),
                status="submitted",
                notes=str(
                    job_details.get("notes", "Submitted via 1-click human approval")
                ),
            )
            result["application_id"] = record["id"]
            result["follow_up_date"] = record["follow_up_date"]

        return result


class JobApplicationTracker:
    """
    SQLite job application tracker with automated 7-day follow-up reminder daemon and CSV export.
    """

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        return self._conn

    def close(self) -> None:
        """Close SQLite database connection."""
        with self._lock:
            if self._conn:
                self._conn.close()

    def _init_db(self) -> None:
        with self._lock, self._get_connection() as conn:
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA busy_timeout = 5000;")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS applications (
                    id TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    company TEXT NOT NULL,
                    platform TEXT,
                    url TEXT,
                    salary TEXT,
                    status TEXT NOT NULL,
                    applied_at TIMESTAMP NOT NULL,
                    follow_up_date TIMESTAMP NOT NULL,
                    notes TEXT
                );
                """)
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_apps_status ON applications(status);"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_apps_followup ON applications(follow_up_date);"
            )
            conn.commit()

    def record_application(
        self,
        job_id: str,
        title: str,
        company: str,
        platform: str = "",
        url: str = "",
        salary: str | None = None,
        status: str = "submitted",
        applied_at: datetime | None = None,
        notes: str = "",
    ) -> JobApplicationRecord:
        """Record submitted job application and schedule follow-up 7 days post-submission."""
        app_id = f"jobapp-{uuid.uuid4().hex[:12]}"
        applied_time = applied_at or datetime.now(UTC)
        follow_up_time = applied_time + timedelta(days=7)

        with self._lock, self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO applications (id, job_id, title, company, platform, url, salary, status, applied_at, follow_up_date, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    app_id,
                    job_id,
                    title,
                    company,
                    platform,
                    url,
                    salary,
                    status,
                    applied_time.isoformat(),
                    follow_up_time.isoformat(),
                    notes,
                ),
            )
            conn.commit()

        app = self.get_application(app_id)
        if not app:
            raise RuntimeError(f"Failed to retrieve recorded application {app_id}")
        return app

    def get_application(self, application_id: str) -> JobApplicationRecord | None:
        """Retrieve single application by ID."""
        with self._lock, self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM applications WHERE id = ?", (application_id,)
            ).fetchone()
            if row:
                return JobApplicationRecord(**dict(row))
        return None

    def list_applications(
        self, status: str | None = None
    ) -> list[JobApplicationRecord]:
        """List applications, optionally filtered by status."""
        with self._lock, self._get_connection() as conn:
            if status:
                cursor = conn.execute(
                    "SELECT * FROM applications WHERE status = ? ORDER BY applied_at DESC",
                    (status,),
                )
            else:
                cursor = conn.execute(
                    "SELECT * FROM applications ORDER BY applied_at DESC"
                )
            return [JobApplicationRecord(**dict(row)) for row in cursor.fetchall()]

    def update_status(
        self, application_id: str, status: str, notes: str | None = None
    ) -> JobApplicationRecord:
        """Update status and optional notes of an application."""
        with self._lock, self._get_connection() as conn:
            if notes is not None:
                conn.execute(
                    "UPDATE applications SET status = ?, notes = ? WHERE id = ?",
                    (status, notes, application_id),
                )
            else:
                conn.execute(
                    "UPDATE applications SET status = ? WHERE id = ?",
                    (status, application_id),
                )
            conn.commit()
        app = self.get_application(application_id)
        if not app:
            raise KeyError(f"Application {application_id} not found")
        return app

    def get_due_followups(
        self, as_of: datetime | None = None
    ) -> list[JobApplicationRecord]:
        """
        CAR-014: Find all active applications where 7 days have elapsed since submission
        and follow-up action is due.
        """
        ref_time = as_of or datetime.now(UTC)
        ref_iso = ref_time.isoformat()
        with self._lock, self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT * FROM applications
                WHERE status IN ('submitted', 'active', 'interviewing')
                AND follow_up_date <= ?
                ORDER BY follow_up_date ASC
                """,
                (ref_iso,),
            )
            return [JobApplicationRecord(**dict(row)) for row in cursor.fetchall()]

    def generate_followup_reminder(
        self, application: JobApplicationRecord | dict[str, Any]
    ) -> dict[str, Any]:
        """Generate structured follow-up reminder payload."""
        app_title = application.get("title", "Role")
        app_company = application.get("company", "Company")
        app_id = application.get("id", "")
        applied_at = application.get("applied_at", "")
        return {
            "application_id": app_id,
            "title": f"Follow-up Due: {app_title} at {app_company}",
            "message": f"7 days have elapsed since your application to {app_company} for {app_title} on {applied_at}. Check portal or send a polite status inquiry.",
            "due_date": application.get("follow_up_date"),
            "action": "check_status_or_send_inquiry",
        }

    def export_applications_csv(self, filepath: Path | str | None = None) -> str:
        """CAR-015: Export all active and historical applications to CSV format."""
        apps = self.list_applications()
        output = io.StringIO()
        fieldnames = [
            "id",
            "job_id",
            "title",
            "company",
            "platform",
            "url",
            "salary",
            "status",
            "applied_at",
            "follow_up_date",
            "notes",
        ]
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        for app in apps:
            writer.writerow({k: app.get(k, "") for k in fieldnames})

        csv_content = output.getvalue()
        if filepath:
            path = Path(filepath)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(csv_content, encoding="utf-8")
        return csv_content


# Alias for repository pattern compatibility
JobRepository = JobApplicationTracker


@dataclass
class RejectionDampeningResult:
    """Anti-guilt sentiment-damped analysis of rejection email."""

    is_rejection: bool
    company: str
    sentiment: str
    constructive_notes: list[str]
    damped_summary: str


class RejectionSentimentDamper:
    """
    CAR-010: Rejection email sentiment damper.
    Strips out demoralizing corporate boilerplate, removes guilt triggers,
    and isolates constructive improvement feedback.
    """

    REJECTION_MARKERS: tuple[str, ...] = (
        "unfortunately",
        "regret to inform",
        "not moving forward",
        "other candidates",
        "unsuccessful",
        "decided to pursue other",
        "will not be moving forward",
        "position has been filled",
        "impressive background, however",
    )

    BOILERPLATE_PATTERNS: tuple[str, ...] = (
        r"after careful consideration[,\s]*",
        r"we were deeply impressed by your credentials[,\s]*however[,\s]*",
        r"we received a large volume of applications[,\s]*",
        r"we wish you the best of luck in your job search[,\s]*",
        r"we will keep your resume on file[,\s]*",
    )

    def analyze_rejection(
        self, text: str, company: str = ""
    ) -> RejectionDampeningResult:
        """Analyze rejection email, extract actionable feedback, and return damped summary."""
        lower_text = text.lower()
        is_rejection = any(marker in lower_text for marker in self.REJECTION_MARKERS)

        if not is_rejection:
            return RejectionDampeningResult(
                is_rejection=False,
                company=company,
                sentiment="neutral",
                constructive_notes=[],
                damped_summary="No rejection detected in communication text.",
            )

        constructive_notes: list[str] = []
        feedback_match = re.search(
            r"(?:feedback|reason|recommendation|looking for|required|experience with)\s*[:\-]?\s*([^\n\r.]+)",
            text,
            re.IGNORECASE,
        )
        if feedback_match:
            candidate_note = feedback_match.group(1).strip()
            if len(candidate_note) > 5 and not any(
                m in candidate_note.lower() for m in self.REJECTION_MARKERS
            ):
                constructive_notes.append(candidate_note)

        skill_matches = re.findall(
            r"(?:more experience with|looking for candidates with)\s+([A-Za-z0-9\s,+/]+)",
            text,
            re.IGNORECASE,
        )
        for s in skill_matches:
            clean_s = s.strip()
            if clean_s:
                constructive_notes.append(f"Suggested skill focus: {clean_s}")

        if not constructive_notes:
            constructive_notes.append(
                "Standard automated corporate boilerplate. Zero technical deficiencies cited."
            )

        notes_str = "; ".join(constructive_notes)
        company_label = company or "Target Company"
        damped_summary = f"Opportunity closed at {company_label}. Negative boilerplate filtered. Actionable takeaway: {notes_str}"

        return RejectionDampeningResult(
            is_rejection=True,
            company=company,
            sentiment="neutral",
            constructive_notes=constructive_notes,
            damped_summary=damped_summary,
        )


@dataclass
class BenchmarkComparison:
    """CAR-011: Philippine tech salary benchmark comparison result."""

    offered_monthly_php: float
    benchmark_min: float
    benchmark_median: float
    benchmark_max: float
    assessment: str  # "BELOW_MARKET", "COMPETITIVE", "ABOVE_MARKET"
    diff_percentage: float
    summary: str


class PhilippineSalaryBenchmark:
    """
    CAR-011: Philippine tech salary benchmark comparison analyzer.
    Compares offered compensation against verified Philippine software rates.
    """

    BENCHMARKS: ClassVar[dict[str, dict[str, float]]] = {
        "junior": {"min": 25000.0, "median": 35000.0, "max": 45000.0},
        "mid": {"min": 45000.0, "median": 65000.0, "max": 85000.0},
        "senior": {"min": 85000.0, "median": 120000.0, "max": 160000.0},
        "lead": {"min": 160000.0, "median": 200000.0, "max": 260000.0},
    }

    USD_TO_PHP_RATE: float = 58.0

    def parse_monthly_salary_php(self, salary_str: str) -> float:
        """Parse raw salary string into monthly PHP estimate."""
        clean = salary_str.replace(",", "").strip()
        is_usd = "usd" in clean.lower() or "$" in clean

        numbers = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", clean)]
        if not numbers:
            raise ValueError(
                f"Could not parse numeric salary figures from '{salary_str}'"
            )

        if len(numbers) >= 2:
            val = (numbers[0] + numbers[1]) / 2.0
        else:
            val = numbers[0]

        if is_usd:
            val *= self.USD_TO_PHP_RATE

        is_annual = (
            "year" in clean.lower()
            or "yr" in clean.lower()
            or "annual" in clean.lower()
            or val > 300000.0
        )
        if is_annual:
            val /= 12.0

        is_hourly = "hour" in clean.lower() or "hr" in clean.lower() or val < 1000.0
        if is_hourly:
            val *= 160.0

        return round(val, 2)

    def compare_salary(
        self,
        offered_salary: str | float,
        role: str = "Software Engineer",
        tier: str = "junior",
    ) -> BenchmarkComparison:
        """Compare offered compensation against Philippine tech benchmarks."""
        if isinstance(offered_salary, (int, float)):
            monthly_val = float(offered_salary)
        else:
            monthly_val = self.parse_monthly_salary_php(str(offered_salary))

        tier_key = tier.lower()
        if tier_key not in self.BENCHMARKS:
            tier_key = "junior"

        bench = self.BENCHMARKS[tier_key]
        b_min = bench["min"]
        b_med = bench["median"]
        b_max = bench["max"]

        diff_pct = round(((monthly_val - b_med) / b_med) * 100.0, 1)

        if monthly_val < b_min:
            assessment = "BELOW_MARKET"
            summary = f"Offered ₱{monthly_val:,.0f}/mo is below Philippine {tier_key} market entry (₱{b_min:,.0f}/mo, {abs(diff_pct):.1f}% below median)."
        elif monthly_val > b_max:
            assessment = "ABOVE_MARKET"
            summary = f"Offered ₱{monthly_val:,.0f}/mo exceeds top-of-bracket Philippine {tier_key} market rate (₱{b_max:,.0f}/mo, +{diff_pct:.1f}% above median)."
        else:
            assessment = "COMPETITIVE"
            summary = f"Offered ₱{monthly_val:,.0f}/mo is competitive within Philippine {tier_key} market rate (₱{b_min:,.0f}-₱{b_max:,.0f}/mo, median ₱{b_med:,.0f})."

        return BenchmarkComparison(
            offered_monthly_php=monthly_val,
            benchmark_min=b_min,
            benchmark_median=b_med,
            benchmark_max=b_max,
            assessment=assessment,
            diff_percentage=diff_pct,
            summary=summary,
        )
