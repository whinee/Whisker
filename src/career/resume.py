"""Resume compiler via XeLaTeX and ATS keyword density scanner."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .jobs import PersonalQualificationsLedger


_LATEX_ESCAPES: dict[str, str] = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}
_LATEX_REGEX: re.Pattern[str] = re.compile(r"[\\&%$#_{}~^]")


def escape_latex(text: str) -> str:
    """Escape special LaTeX control characters to prevent syntax compilation errors using single-pass regex."""
    if not text:
        return ""
    return _LATEX_REGEX.sub(lambda m: _LATEX_ESCAPES[m.group(0)], text)


DEFAULT_FALLBACK_TEMPLATE = r"""\documentclass[11pt,a4paper]{article}
\usepackage{fontspec}
\usepackage[margin=18mm]{geometry}
\usepackage{enumitem}
\usepackage{hyperref}
\usepackage{xcolor}

\setlist{nosep}
\pagestyle{empty}

\begin{document}

\begin{center}
    {\LARGE \textbf{<<CANDIDATE_NAME>>}} \\
    \vspace{3pt}
    {\small <<CONTACT_INFO>>}
\end{center}

\vspace{6pt}
\section*{Professional Summary}
<<SUMMARY>>

\vspace{6pt}
\section*{Verified Technical Qualifications}
\begin{itemize}
<<SKILLS_BLOCK>>
\end{itemize}

\vspace{6pt}
\section*{Relevant Experience}
<<EXPERIENCE_BLOCK>>

\vspace{6pt}
\section*{Key Projects}
<<PROJECTS_BLOCK>>

\vspace{6pt}
\section*{Education}
<<EDUCATION_BLOCK>>

\end{document}
"""


class ResumeCompiler:
    """
    CAR-007: Compiles tailored 1-page CV using dev/templates/cv/resume_template.tex via XeLaTeX.
    Enforces candidate ledger verification so hallucinated skills are rejected before LaTeX compilation.
    """

    def __init__(self, template_path: Path | str | None = None) -> None:
        canonical_path = Path("dev/templates/cv/resume_template.tex")
        if template_path:
            p = Path(template_path)
            self.template_source = (
                p.read_text(encoding="utf-8")
                if p.exists()
                else DEFAULT_FALLBACK_TEMPLATE
            )
        elif canonical_path.exists():
            self.template_source = canonical_path.read_text(encoding="utf-8")
        else:
            self.template_source = DEFAULT_FALLBACK_TEMPLATE

    def render_latex(
        self,
        candidate_data: dict[str, Any],
        ledger: PersonalQualificationsLedger | None = None,
    ) -> str:
        """
        Render LaTeX source from template and candidate data.
        Validates skills against immutable qualifications ledger if provided.
        """
        raw_skills = candidate_data.get(
            "skills", ["Python", "FastAPI", "Linux", "Docker", "Git"]
        )
        if ledger:
            if hasattr(ledger, "validate_candidate_data"):
                ledger.validate_candidate_data(candidate_data)
            else:
                ledger.validate_skills(raw_skills)

        name = escape_latex(str(candidate_data.get("name", "Lyra Phasma")))
        contact = escape_latex(
            str(
                candidate_data.get(
                    "contact",
                    "whinyaan@disroot.org | github.com/whinee | Dasmariñas, PH",
                )
            )
        )
        summary = escape_latex(
            str(
                candidate_data.get(
                    "summary",
                    "Software Developer and Automation Specialist focusing on resilient Python backends, self-hosted infrastructure, and LaTeX documentation.",
                )
            )
        )

        skills_items = "\n".join(
            f"    \\item \\textbf{{{escape_latex(str(s))}}}" for s in raw_skills
        )

        exp = candidate_data.get(
            "experience",
            [
                {
                    "role": "Software Developer (Automation & Infra)",
                    "company": "Klik-A-Snap Photography Services",
                    "period": "2023 - Present",
                    "details": "Automated student ID production and self-hosted infrastructure pipelines.",
                }
            ],
        )
        if isinstance(exp, list):
            exp_lines: list[str] = []
            for item in exp:
                if isinstance(item, dict):
                    r = escape_latex(str(item.get("role", "")))
                    c = escape_latex(str(item.get("company", "")))
                    p = escape_latex(str(item.get("period", "")))
                    d = escape_latex(str(item.get("details", "")))
                    exp_lines.append(
                        f"\\textbf{{{r}}} at \\textit{{{c}}} ({p})\\\\\n{d}\\vspace{{3pt}}"
                    )
                else:
                    exp_lines.append(escape_latex(str(item)))
            exp_block = "\n".join(exp_lines)
        else:
            exp_block = escape_latex(str(exp))

        projects = candidate_data.get(
            "projects",
            [
                {
                    "title": "Whisker",
                    "description": "Open-source personal cyberdeck and assistant framework.",
                }
            ],
        )
        if isinstance(projects, list):
            proj_lines: list[str] = []
            for item in projects:
                if isinstance(item, dict):
                    t = escape_latex(str(item.get("title", "")))
                    d = escape_latex(str(item.get("description", "")))
                    proj_lines.append(f"\\textbf{{{t}}}: {d}\\vspace{{3pt}}")
                else:
                    proj_lines.append(escape_latex(str(item)))
            proj_block = "\n".join(proj_lines)
        else:
            proj_block = escape_latex(str(projects))

        edu = candidate_data.get(
            "education",
            "BS Computer Science, Cavite State University (CvSU) - Main Campus",
        )
        edu_block = escape_latex(str(edu))

        rendered = self.template_source
        rendered = rendered.replace("<<CANDIDATE_NAME>>", name)
        rendered = rendered.replace("<<CONTACT_INFO>>", contact)
        rendered = rendered.replace("<<SUMMARY>>", summary)
        rendered = rendered.replace("<<SKILLS_BLOCK>>", skills_items)
        rendered = rendered.replace("<<EXPERIENCE_BLOCK>>", exp_block)
        rendered = rendered.replace("<<PROJECTS_BLOCK>>", proj_block)
        rendered = rendered.replace("<<EDUCATION_BLOCK>>", edu_block)

        keywords = candidate_data.get("keywords")
        if keywords:
            if isinstance(keywords, list):
                kw_items = "\n".join(
                    f"    \\item \\textbf{{{escape_latex(str(k))}}}" for k in keywords
                )
                rendered = rendered.replace("<<KEYWORDS_BLOCK>>", kw_items)
                rendered = rendered.replace(
                    "<<KEYWORDS>>", ", ".join(escape_latex(str(k)) for k in keywords)
                )
            else:
                rendered = rendered.replace("<<KEYWORDS>>", escape_latex(str(keywords)))

        return rendered

    def compile(
        self,
        candidate_data: dict[str, Any],
        output_pdf: Path | str,
        ledger: PersonalQualificationsLedger | None = None,
        dry_run: bool = False,
        timeout: int = 60,
    ) -> Path:
        """
        Compile candidate data into 1-page PDF using latexmk -xelatex.
        Returns resolved Path to the generated PDF.
        """
        output_path = Path(output_pdf).resolve()
        if output_path.suffix.lower() != ".pdf":
            raise ValueError(f"Output must be a .pdf file, got: {output_path.name}")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        latex_src = self.render_latex(candidate_data, ledger=ledger)

        if dry_run:
            output_path.write_bytes(b"%PDF-1.5 [Mock Tailored Resume Dry-Run Output]")
            return output_path

        latexmk_bin = shutil.which("latexmk")
        if not latexmk_bin:
            raise FileNotFoundError(
                "latexmk binary not found in PATH for XeLaTeX compilation"
            )

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            tex_file = tmp_path / "resume.tex"
            tex_file.write_text(latex_src, encoding="utf-8")

            cmd = [
                latexmk_bin,
                "-xelatex",
                "-interaction=nonstopmode",
                f"-output-directory={tmp_dir}",
                str(tex_file),
            ]
            res = subprocess.run(
                cmd, check=False, capture_output=True, text=True, timeout=timeout
            )
            compiled_pdf = tmp_path / "resume.pdf"
            if res.returncode != 0 or not compiled_pdf.exists():
                raise RuntimeError(
                    f"XeLaTeX compilation failed with exit code {res.returncode}:\n{res.stdout}\n{res.stderr}"
                )

            shutil.copy2(compiled_pdf, output_path)

        return output_path


@dataclass
class ATSScanResult:
    """CAR-012: ATS Keyword density scanner result."""

    matched_keywords: list[str]
    missing_keywords: list[str]
    keyword_frequencies: dict[str, int]
    density_scores: dict[str, float]
    match_score: float
    is_ats_friendly: bool
    recommendations: list[str]


class ATSKeywordDensityScanner:
    """
    CAR-012: ATS keyword density scanner verifying resume includes core job requirements
    without artificial overstuffing.
    """

    @staticmethod
    def _clean_text(raw_text: str) -> str:
        """Strip LaTeX markup and punctuation for clean tokenization."""
        text = re.sub(r"\\[a-zA-Z]+(?:\[[^\]]*\])?(?:\{[^\}]*\})?", " ", raw_text)
        text = re.sub(r"[{}\\$%&_~^]", " ", text)
        return text.lower()

    def scan(
        self,
        resume_text: str,
        job_requirements: list[str] | tuple[str, ...],
        target_match_threshold: float = 0.60,
    ) -> ATSScanResult:
        """Scan resume text against job requirements and compute keyword density and coverage."""
        cleaned = self._clean_text(resume_text)
        words = re.findall(r"\b[a-z0-9_-]+\b", cleaned)
        total_words = max(1, len(words))

        matched_keywords: list[str] = []
        missing_keywords: list[str] = []
        frequencies: dict[str, int] = {}
        densities: dict[str, float] = {}
        recommendations: list[str] = []

        for req in job_requirements:
            clean_req = req.strip()
            if not clean_req:
                continue
            req_lower = clean_req.lower()

            count = len(re.findall(r"\b" + re.escape(req_lower) + r"\b", cleaned))
            frequencies[clean_req] = count
            density = round(count / total_words, 4)
            densities[clean_req] = density

            if count > 0:
                matched_keywords.append(clean_req)
                if density > 0.05:
                    recommendations.append(
                        f"Keyword '{clean_req}' has high density ({density * 100:.1f}%). Moderate repetition to avoid ATS spam penalty."
                    )
            else:
                missing_keywords.append(clean_req)
                recommendations.append(
                    f"Add missing core job requirement: '{clean_req}'."
                )

        match_score = round(len(matched_keywords) / max(1, len(job_requirements)), 2)
        is_friendly = match_score >= target_match_threshold

        return ATSScanResult(
            matched_keywords=matched_keywords,
            missing_keywords=missing_keywords,
            keyword_frequencies=frequencies,
            density_scores=densities,
            match_score=match_score,
            is_ats_friendly=is_friendly,
            recommendations=recommendations,
        )
