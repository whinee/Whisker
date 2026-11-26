"""Morning Job Queue: Email-only ingestor, 3-Notch Desperation Dial, XeLaTeX compiler, and WhiskerDesktop launcher."""

from __future__ import annotations

import email
import html
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from email.message import EmailMessage
from enum import Enum
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from ..clinical.latex_packet import escape_latex


class DesperationNotch(Enum):
    """3-Notch Desperation Dial settings for job filtering."""

    NOTCH_1_SELECTIVE = ("notch_1_selective", 0.75)
    NOTCH_2_BALANCED = ("notch_2_balanced", 0.50)
    NOTCH_3_SURVIVAL = ("notch_3_survival", 0.25)

    def __init__(self, key: str, threshold: float) -> None:
        self.key = key
        self.threshold = threshold

    @classmethod
    def from_value(cls, val: DesperationNotch | float | str) -> DesperationNotch:
        """Parse notch from integer (1, 2, 3), float (0.75, 0.5, 0.25), or string."""
        if isinstance(val, DesperationNotch):
            return val
        if val in (1, "1", "notch_1", "selective", 0.75, "75%"):
            return cls.NOTCH_1_SELECTIVE
        if val in (2, "2", "notch_2", "balanced", 0.50, "50%"):
            return cls.NOTCH_2_BALANCED
        if val in (3, "3", "notch_3", "survival", 0.25, "25%"):
            return cls.NOTCH_3_SURVIVAL
        raise ValueError(f"Unknown DesperationNotch value: {val}")


PRINCIPLE_BLOCKLIST: tuple[str, ...] = (
    "pogo",
    "philippine offshore gaming",
    "gambling",
    "casino",
    "sportsbook",
    "betting",
    "crypto",
    "web3",
    "nft",
    "blockchain",
    "tokenomics",
    "defi",
    "memecoin",
    "unpaid internship",
    "volunteer developer",
    "for equity only",
    "uncompensated",
    "keystroke logging",
    "keystroke monitor",
    "time doctor",
    "hubstaff",
    "crossover",
    "employee surveillance",
    "personal machine spyware",
)


@dataclass
class JobListing:
    """Structured job lead extracted from email alerts."""

    id: str
    title: str
    company: str
    location: str = ""
    platform: str = "other"
    url: str = ""
    salary: str | None = None
    description: str = ""
    raw_snippet: str = ""
    match_score: float = 0.0
    date_received: datetime | None = None


def is_blocked_by_principles(
    text: str, custom_blocklist: list[str] | None = None
) -> tuple[bool, str | None]:
    """Check if job description or title violates the core principle blocklist."""
    combined_blocklist = list(PRINCIPLE_BLOCKLIST)
    if custom_blocklist:
        combined_blocklist.extend(custom_blocklist)
    normalized = text.lower()
    for pattern in combined_blocklist:
        if re.search(r"\b" + re.escape(pattern.lower()) + r"\b", normalized):
            return True, pattern
    return False, None


class JobIngestor:
    """
    Ingest job alerts strictly from email payloads (LinkedIn & Indeed only).
    Zero background DOM scraping is performed to prevent account bans.
    """

    @staticmethod
    def _extract_body_text(msg: EmailMessage | Any) -> str:
        """Extract plain text or decoded HTML body from an email message."""
        body_parts: list[str] = []
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                if content_type in ("text/plain", "text/html"):
                    payload = part.get_payload(decode=True)
                    if payload:
                        charset = part.get_content_charset() or "utf-8"
                        body_parts.append(payload.decode(charset, errors="replace"))
        else:
            payload = msg.get_payload(decode=True)
            if payload:
                charset = msg.get_content_charset() or "utf-8"
                body_parts.append(payload.decode(charset, errors="replace"))
            else:
                body_parts.append(str(msg.get_payload() or ""))
        return "\n".join(body_parts)

    def parse_email(
        self, raw_email_or_text: str | bytes, headers: dict[str, str] | None = None
    ) -> list[JobListing]:
        """
        Parse raw RFC822 email or formatted email text into JobListing objects.
        Explicitly identifies LinkedIn and Indeed email alerts.
        """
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

        platform = "other"
        sender_lower = from_header.lower()
        subject_lower = subject.lower()
        body_lower = body.lower()

        if (
            "linkedin" in sender_lower
            or "linkedin" in subject_lower
            or "linkedin.com/jobs" in body_lower
        ):
            platform = "linkedin"
        elif (
            "indeed" in sender_lower
            or "indeed" in subject_lower
            or "indeed.com" in body_lower
        ):
            platform = "indeed"

        listings: list[JobListing] = []

        if platform == "linkedin":
            listings = self._parse_linkedin_email(body, subject)
        elif platform == "indeed":
            listings = self._parse_indeed_email(body, subject)
        else:
            listings = self._parse_generic_email(body, subject)

        return listings

    def _parse_linkedin_email(self, body: str, subject: str) -> list[JobListing]:
        """Parse job listings from LinkedIn alert email body."""
        listings: list[JobListing] = []
        cleaned_body = html.unescape(body)

        patterns = [
            r'<a[^>]+href=["\'](https?://[a-zA-Z0-9.-]*linkedin\.com/comm/jobs/view/[^"\']+|https?://[a-zA-Z0-9.-]*linkedin\.com/jobs/view/[^"\']+)["\'][^>]*>(.*?)</a>',
            r"(?:Job Title|Role):\s*([^\n\r<]+).*?(?:Company):\s*([^\n\r<]+).*?(https?://[a-zA-Z0-9.-]*linkedin\.com/jobs/view/\d+)",
        ]

        found_links = re.findall(patterns[0], cleaned_body, re.IGNORECASE | re.DOTALL)
        if found_links:
            for idx, (url, raw_text) in enumerate(found_links, start=1):
                clean_title = re.sub(r"<[^>]+>", " ", raw_text).strip()
                if (
                    not clean_title
                    or "unsubscribe" in clean_title.lower()
                    or "view all" in clean_title.lower()
                ):
                    continue
                company_match = re.search(r"at\s+([A-Za-z0-9\s&.,-]+)", clean_title)
                company = (
                    company_match.group(1).strip() if company_match else "LinkedIn Lead"
                )
                listings.append(
                    JobListing(
                        id=f"li-{idx}-{int(datetime.now(UTC).timestamp())}",
                        title=clean_title,
                        company=company,
                        platform="linkedin",
                        url=url.split("?")[0],
                        raw_snippet=clean_title,
                        date_received=datetime.now(UTC),
                    )
                )

        if not listings:
            blocks = re.split(r"\n{2,}|<hr\s*/?>", cleaned_body)
            for idx, block in enumerate(blocks, start=1):
                title_match = re.search(
                    r"(?:title|position|role):\s*([^\n\r]+)", block, re.IGNORECASE
                )
                company_match = re.search(
                    r"(?:company|at):\s*([^\n\r]+)", block, re.IGNORECASE
                )
                url_match = re.search(
                    r"(https?://[^\s\"'<>]*linkedin\.com/[^\s\"'<>]+)",
                    block,
                    re.IGNORECASE,
                )
                if title_match:
                    listings.append(
                        JobListing(
                            id=f"li-text-{idx}",
                            title=title_match.group(1).strip(),
                            company=(
                                company_match.group(1).strip()
                                if company_match
                                else "LinkedIn Lead"
                            ),
                            platform="linkedin",
                            url=url_match.group(1).strip() if url_match else "",
                            description=block.strip(),
                            date_received=datetime.now(UTC),
                        )
                    )

        return listings

    def _parse_indeed_email(self, body: str, subject: str) -> list[JobListing]:
        """Parse job listings from Indeed alert email body."""
        listings: list[JobListing] = []
        cleaned_body = html.unescape(body)

        html_links = re.findall(
            r'<a[^>]+href=["\'](https?://[a-zA-Z0-9.-]*indeed\.com/[^"\']+)["\'][^>]*>(.*?)</a>',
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
                listings.append(
                    JobListing(
                        id=f"ind-{idx}-{int(datetime.now(UTC).timestamp())}",
                        title=clean_title,
                        company="Indeed Lead",
                        platform="indeed",
                        url=url,
                        raw_snippet=clean_title,
                        date_received=datetime.now(UTC),
                    )
                )

        if not listings:
            blocks = re.split(r"\n{2,}|<hr\s*/?>", cleaned_body)
            for idx, block in enumerate(blocks, start=1):
                title_match = re.search(
                    r"(?:job title|title|position):\s*([^\n\r]+)", block, re.IGNORECASE
                )
                company_match = re.search(
                    r"(?:company|employer):\s*([^\n\r]+)", block, re.IGNORECASE
                )
                url_match = re.search(
                    r"(https?://[^\s\"'<>]*indeed\.com/[^\s\"'<>]+)",
                    block,
                    re.IGNORECASE,
                )
                salary_match = re.search(
                    r"(?:salary|compensation):\s*([^\n\r]+)", block, re.IGNORECASE
                )
                if title_match:
                    listings.append(
                        JobListing(
                            id=f"ind-text-{idx}",
                            title=title_match.group(1).strip(),
                            company=(
                                company_match.group(1).strip()
                                if company_match
                                else "Indeed Lead"
                            ),
                            platform="indeed",
                            url=url_match.group(1).strip() if url_match else "",
                            salary=(
                                salary_match.group(1).strip() if salary_match else None
                            ),
                            description=block.strip(),
                            date_received=datetime.now(UTC),
                        )
                    )

        return listings

    def _parse_generic_email(self, body: str, subject: str) -> list[JobListing]:
        """Fallback parser for generic plain text job emails."""
        listings: list[JobListing] = []
        blocks = re.split(r"\n{2,}", body.strip())
        for idx, block in enumerate(blocks, start=1):
            title_match = re.search(
                r"(?:title|position|role):\s*([^\n\r]+)", block, re.IGNORECASE
            )
            company_match = re.search(
                r"(?:company|at):\s*([^\n\r]+)", block, re.IGNORECASE
            )
            url_match = re.search(r"(https?://[^\s\"'<>]+)", block)
            if title_match:
                listings.append(
                    JobListing(
                        id=f"job-{idx}",
                        title=title_match.group(1).strip(),
                        company=(
                            company_match.group(1).strip()
                            if company_match
                            else "Direct Lead"
                        ),
                        platform="other",
                        url=url_match.group(1).strip() if url_match else "",
                        description=block.strip(),
                        date_received=datetime.now(UTC),
                    )
                )
        return listings


DEFAULT_TARGET_SKILLS: tuple[str, ...] = (
    "python",
    "automation",
    "linux",
    "backend",
    "fastapi",
    "infrastructure",
    "devops",
    "bash",
    "postgresql",
    "pydantic",
    "docker",
)


class DesperationDial:
    """
    3-Notch Desperation Dial for filtering job leads.
    Notch 1 (Selective): >= 75% match
    Notch 2 (Balanced): >= 50% match
    Notch 3 (Survival): >= 25% match
    Enforces Principle Blocklist unconditionally across all notches.
    """

    def __init__(
        self,
        notch: DesperationNotch | int | str = DesperationNotch.NOTCH_1_SELECTIVE,
        target_skills: list[str] | tuple[str, ...] = DEFAULT_TARGET_SKILLS,
        custom_blocklist: list[str] | None = None,
    ) -> None:
        self.notch = DesperationNotch.from_value(notch)
        self.target_skills = [s.lower() for s in target_skills]
        self.custom_blocklist = custom_blocklist or []

    def set_notch(self, notch: DesperationNotch | int | str) -> None:
        """Switch active desperation dial notch."""
        self.notch = DesperationNotch.from_value(notch)

    def calculate_match_score(self, job: JobListing) -> float:
        """Calculate match score [0.0 - 1.0] against target skills."""
        if not self.target_skills:
            return 1.0
        combined_text = f"{job.title} {job.description} {job.raw_snippet}".lower()
        matched_count = 0
        for skill in self.target_skills:
            if re.search(r"\b" + re.escape(skill) + r"\b", combined_text):
                matched_count += 1
            elif skill in combined_text:
                matched_count += 0.5
        score = min(1.0, matched_count / max(1, len(self.target_skills) * 0.5))
        return round(score, 3)

    def filter_leads(self, jobs: list[JobListing]) -> list[JobListing]:
        """
        Filter leads according to the active dial notch threshold and Principle Blocklist.
        Returns accepted leads ordered by match score descending.
        """
        accepted_leads: list[JobListing] = []
        for job in jobs:
            text_to_check = (
                f"{job.title} {job.company} {job.description} {job.raw_snippet}"
            )
            blocked, _ = is_blocked_by_principles(text_to_check, self.custom_blocklist)
            if blocked:
                continue

            score = self.calculate_match_score(job)
            job.match_score = score
            if score >= self.notch.threshold:
                accepted_leads.append(job)

        accepted_leads.sort(key=lambda x: x.match_score, reverse=True)
        return accepted_leads


RESUME_XELATEX_TEMPLATE = r"""\documentclass[11pt,a4paper]{article}
\usepackage{geometry}
\geometry{left=1in,right=1in,top=1in,bottom=1in}
\usepackage{fontspec}
\usepackage{hyperref}
\usepackage{enumitem}
\setlist{nosep}

\begin{document}
\pagestyle{empty}

\begin{center}
    {\LARGE \textbf{<CANDIDATE_NAME>}} \\
    \vspace{4pt}
    <CONTACT_INFO>
\end{center}

\vspace{8pt}
\section*{Objective / Tailored Summary}
<TAILORED_SUMMARY>

\section*{Core Technical Skills}
\begin{itemize}
    <SKILLS_ITEMS>
\end{itemize}

\section*{Relevant Experience}
<EXPERIENCE_SECTION>

\section*{Notable Projects}
<PROJECTS_SECTION>

\end{document}
"""


class ResumeCompiler:
    """Compiles job-tailored resume directly via latexmk -xelatex into PDF."""

    def __init__(self, template_str: str | None = None) -> None:
        self.template_str = template_str or RESUME_XELATEX_TEMPLATE

    def render_latex(self, context: dict[str, Any]) -> str:
        """Render XeLaTeX source from template and context dictionary."""
        source = self.template_str
        source = source.replace(
            "<CANDIDATE_NAME>", escape_latex(str(context.get("name", "Lyra Phasma")))
        )
        source = source.replace(
            "<CONTACT_INFO>",
            escape_latex(
                str(
                    context.get("contact", "applicant@example.com | github.com/example")
                )
            ),
        )
        source = source.replace(
            "<TAILORED_SUMMARY>",
            escape_latex(
                str(
                    context.get(
                        "summary",
                        "Software Developer and Automation Specialist focusing on resilient infrastructure and Python systems.",
                    )
                )
            ),
        )

        skills = context.get(
            "skills", ["Python", "FastAPI", "Linux", "Automation", "XeLaTeX"]
        )
        skills_items = "\n    ".join(
            f"\\item \\textbf{{{escape_latex(str(s))}}}" for s in skills
        )
        source = source.replace("<SKILLS_ITEMS>", skills_items)

        experience = context.get(
            "experience",
            "Software Developer @ Klik-A-Snap Photography Services (Automation & Infrastructure)",
        )
        source = source.replace("<EXPERIENCE_SECTION>", escape_latex(str(experience)))

        projects = context.get(
            "projects", "Whisker: Open-source personal cyberdeck & assistant framework."
        )
        source = source.replace("<PROJECTS_SECTION>", escape_latex(str(projects)))

        return source

    def compile(
        self, context: dict[str, Any], output_pdf: Path | str, timeout: int = 60
    ) -> Path:
        """Compile resume to PDF using latexmk -xelatex."""
        output_pdf_path = Path(output_pdf).resolve()
        if output_pdf_path.suffix.lower() != ".pdf":
            raise ValueError(
                f"Resume output must be a PDF file, got: {output_pdf_path.name}"
            )

        output_pdf_path.parent.mkdir(parents=True, exist_ok=True)
        latex_content = self.render_latex(context)

        latexmk_bin = shutil.which("latexmk")
        if not latexmk_bin:
            raise FileNotFoundError("latexmk executable not found in PATH")

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            tex_file = tmp_path / "resume.tex"
            tex_file.write_text(latex_content, encoding="utf-8")

            cmd = [
                latexmk_bin,
                "-xelatex",
                "-interaction=nonstopmode",
                f"-output-directory={tmp_dir}",
                str(tex_file),
            ]
            result = subprocess.run(
                cmd,
                check=False,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            compiled_pdf = tmp_path / "resume.pdf"
            if result.returncode != 0 or not compiled_pdf.exists():
                raise RuntimeError(
                    f"XeLaTeX compilation failed with exit code {result.returncode}:\n{result.stdout}\n{result.stderr}"
                )

            shutil.copy2(compiled_pdf, output_pdf_path)

        return output_pdf_path


class WhiskerDesktopLauncher:
    """Launches WhiskerDesktop browser application tab for 1-click human review / submission."""

    def __init__(self, browser_binary: str | None = None) -> None:
        self.browser_binary = browser_binary

    def build_launch_command(
        self, job_url: str, resume_path: Path | str | None = None
    ) -> list[str]:
        """Construct the execution command for WhiskerDesktop browser tab."""
        parts = urlsplit(job_url)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise ValueError("job_url must be an absolute http:// or https:// URL")
        binary = self.browser_binary or shutil.which("xdg-open") or "firefox"
        args = [binary, job_url]
        return args

    def launch(
        self, job_url: str, resume_path: Path | str | None = None, dry_run: bool = True
    ) -> dict[str, Any]:
        """
        Open the application tab in the browser. In dry_run mode, constructs and validates
        the command without spawning a background GUI process.
        """
        cmd = self.build_launch_command(job_url, resume_path)
        payload = {
            "status": "prepared",
            "job_url": job_url,
            "resume_path": str(resume_path) if resume_path else None,
            "command": cmd,
        }
        if not dry_run:
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            payload["status"] = "launched"
        return payload
