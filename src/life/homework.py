"""PDF-Only Homework Assistant: Clean-room academic writer compiling directly via latexmk -xelatex to PDF (strictly zero .docx)."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class HomeworkMode(str, Enum):
    """Academic writing mode enforcing dual-mode scaffolding vs routine generation."""

    THESIS_FORMAL = "thesis_formal"
    ROUTINE_COURSEWORK = "routine_coursework"


@dataclass
class CourseworkSubmission:
    """Academic coursework data container featuring the personal experience seed box."""

    title: str
    course_code: str
    assignment_name: str
    student_name: str = "Lyra Phasma"
    mode: HomeworkMode = HomeworkMode.ROUTINE_COURSEWORK
    personal_experience_seed: str = ""
    sections: list[tuple[str, str]] = field(default_factory=list)
    abstract_or_summary: str = ""
    references: list[str] = field(default_factory=list)


BANNED_EXTENSIONS: tuple[str, ...] = (".docx", ".doc", ".rtf", ".odt")


def validate_clean_room_format(file_path: Path | str) -> None:
    """Enforce the strictly zero .docx policy across all academic deliverables."""
    path_obj = Path(file_path)
    suffix = path_obj.suffix.lower()
    if suffix in BANNED_EXTENSIONS or ".docx" in path_obj.name.lower():
        raise ValueError(
            f"Strictly zero .docx policy: academic writing only exports directly to PDF via latexmk -xelatex. Rejected format: {suffix}"
        )


LATEX_COURSEWORK_TEMPLATE = r"""\documentclass[11pt,a4paper]{article}
\usepackage{geometry}
\geometry{left=1in,right=1in,top=1in,bottom=1in}
\usepackage{fontspec}
\usepackage{amsmath,amssymb}
\usepackage{hyperref}
\usepackage{enumitem}

\title{\textbf{<COURSE_CODE>: <ASSIGNMENT_NAME>}\\[0.25em]\large <TITLE>}
\author{\textbf{<STUDENT_NAME>}}
\date{\today}

\begin{document}
\maketitle

<ABSTRACT_BLOCK>

<SEED_BOX_BLOCK>

<SECTIONS_BLOCK>

<REFERENCES_BLOCK>

\end{document}
"""


class HomeworkAssistant:
    """Clean-room academic writer compiling directly to PDF via XeLaTeX."""

    @staticmethod
    def _escape_latex(text: str) -> str:
        """Escape standard LaTeX special characters."""
        chars = {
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
        pattern = re.compile("|".join(re.escape(k) for k in chars))
        return pattern.sub(lambda m: chars[m.group(0)], text)

    def generate_latex(self, submission: CourseworkSubmission) -> str:
        """
        Generate complete XeLaTeX source code.
        In THESIS_FORMAL mode, inserts structural [WRITE: ...] hollow blocks to prevent AI slop.
        In ROUTINE_COURSEWORK mode, produces comprehensive solutions.
        Injects the personal experience seed box into the paper context.
        """
        source = LATEX_COURSEWORK_TEMPLATE
        source = source.replace("<COURSE_CODE>", self._escape_latex(submission.course_code))
        source = source.replace("<ASSIGNMENT_NAME>", self._escape_latex(submission.assignment_name))
        source = source.replace("<TITLE>", self._escape_latex(submission.title))
        source = source.replace("<STUDENT_NAME>", self._escape_latex(submission.student_name))

        if submission.abstract_or_summary:
            abstract_text = self._escape_latex(submission.abstract_or_summary)
            abstract_block = f"\\begin{{abstract}}\n{abstract_text}\n\\end{{abstract}}\n"
        else:
            abstract_block = ""
        source = source.replace("<ABSTRACT_BLOCK>", abstract_block)

        seed_box_block = ""
        if submission.personal_experience_seed:
            clean_seed = self._escape_latex(submission.personal_experience_seed)
            seed_box_block = (
                "\\section*{Personal Perspective \\& Contextual Grounding}\n"
                "\\begin{quote}\n"
                f"\\textit{{{clean_seed}}}\n"
                "\\end{quote}\n"
            )
        source = source.replace("<SEED_BOX_BLOCK>", seed_box_block)

        sections_code: list[str] = []
        for sec_title, sec_prompt in submission.sections:
            escaped_title = self._escape_latex(sec_title)
            if submission.mode == HomeworkMode.THESIS_FORMAL:
                guidance = f"[WRITE: {sec_prompt.strip()}]"
                if submission.personal_experience_seed:
                    guidance += f"\n% Seed grounding: {submission.personal_experience_seed.strip()}"
                sections_code.append(f"\\section{{{escaped_title}}}\n{guidance}\n")
            else:
                body_escaped = self._escape_latex(sec_prompt)
                sections_code.append(f"\\section{{{escaped_title}}}\n{body_escaped}\n")

        source = source.replace("<SECTIONS_BLOCK>", "\n".join(sections_code))

        if submission.references:
            ref_items = "\n".join(f"    \\item {self._escape_latex(ref)}" for ref in submission.references)
            ref_block = f"\\section*{{References}}\n\\begin{{enumerate}}\n{ref_items}\n\\end{{enumerate}}"
        else:
            ref_block = ""
        source = source.replace("<REFERENCES_BLOCK>", ref_block)

        return source

    def compile_pdf(self, submission: CourseworkSubmission, output_pdf: Path | str, timeout: int = 60) -> Path:
        """
        Compile submission directly into PDF via latexmk -xelatex.
        Enforces strict zero .docx policy.
        """
        validate_clean_room_format(output_pdf)
        pdf_path = Path(output_pdf).resolve()
        if pdf_path.suffix.lower() != ".pdf":
            raise ValueError(f"Output path must have .pdf extension, got: {pdf_path.name}")

        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        latex_code = self.generate_latex(submission)

        latexmk_bin = shutil.which("latexmk")
        if not latexmk_bin:
            raise FileNotFoundError("latexmk executable not found in PATH")

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            tex_file = tmp_path / "submission.tex"
            tex_file.write_text(latex_code, encoding="utf-8")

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
            compiled_pdf = tmp_path / "submission.pdf"
            if result.returncode != 0 or not compiled_pdf.exists():
                raise RuntimeError(
                    f"Academic XeLaTeX compilation failed with exit code {result.returncode}:\n{result.stdout}\n{result.stderr}"
                )

            shutil.copy2(compiled_pdf, pdf_path)

        return pdf_path

    def export(self, submission: CourseworkSubmission, target_format: str, output_path: Path | str) -> Path:
        """Export submission enforcing format policy."""
        if target_format.lower().lstrip(".") in ("docx", "doc", "rtf", "odt"):
            raise ValueError("Strictly zero .docx policy: academic writing only exports directly to PDF via latexmk -xelatex.")
        return self.compile_pdf(submission, output_path)
