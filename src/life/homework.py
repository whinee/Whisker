"""PDF-Only Homework Assistant: Clean-room academic writer compiling directly via latexmk -xelatex to PDF (strictly zero .docx)."""

from __future__ import annotations

import math
import re
import shutil
import struct
import subprocess
import tempfile
import wave
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class HomeworkMode(str, Enum):
    """Academic writing mode enforcing dual-mode scaffolding vs routine generation."""

    THESIS_FORMAL = "thesis_formal"
    ROUTINE_COURSEWORK = "routine_coursework"


@dataclass
class RubricCriterion:
    """University rubric grading criterion."""

    name: str
    points: int = 10
    description: str = ""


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
    rubric: list[RubricCriterion] | list[dict[str, Any]] = field(default_factory=list)
    university: str = "Cavite State University"


BANNED_EXTENSIONS: tuple[str, ...] = (
    ".docx",
    ".doc",
    ".rtf",
    ".odt",
    ".md",
    ".markdown",
    ".txt",
    ".draft",
    ".raw",
)


def validate_clean_room_format(file_path: Path | str) -> None:
    """Enforce the strictly zero .docx and zero raw draft policy across all academic deliverables."""
    path_obj = Path(file_path)
    suffix = path_obj.suffix.lower()
    if suffix != ".pdf" or ".docx" in path_obj.name.lower():
        raise ValueError(
            f"Strictly zero .docx policy: academic writing only exports directly to PDF via latexmk -xelatex (never submit raw drafts). Rejected format: {suffix}"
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
        source = source.replace(
            "<COURSE_CODE>", self._escape_latex(submission.course_code)
        )
        source = source.replace(
            "<ASSIGNMENT_NAME>", self._escape_latex(submission.assignment_name)
        )
        source = source.replace("<TITLE>", self._escape_latex(submission.title))
        source = source.replace(
            "<STUDENT_NAME>", self._escape_latex(submission.student_name)
        )

        if submission.abstract_or_summary:
            abstract_text = self._escape_latex(submission.abstract_or_summary)
            abstract_block = (
                f"\\begin{{abstract}}\n{abstract_text}\n\\end{{abstract}}\n"
            )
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
            ref_items = "\n".join(
                f"    \\item {self._escape_latex(ref)}" for ref in submission.references
            )
            ref_block = f"\\section*{{References}}\n\\begin{{enumerate}}\n{ref_items}\n\\end{{enumerate}}"
        else:
            ref_block = ""
        source = source.replace("<REFERENCES_BLOCK>", ref_block)

        return source

    def compile_pdf(
        self,
        submission: CourseworkSubmission,
        output_pdf: Path | str,
        timeout: int = 60,
    ) -> Path:
        """
        Compile submission directly into PDF via latexmk -xelatex.
        Enforces strict zero .docx policy.
        """
        validate_clean_room_format(output_pdf)
        pdf_path = Path(output_pdf).resolve()
        if pdf_path.suffix.lower() != ".pdf":
            raise ValueError(
                f"Output path must have .pdf extension, got: {pdf_path.name}"
            )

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
            proc = None
            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                stdout, stderr = proc.communicate(timeout=timeout)
                compiled_pdf = tmp_path / "submission.pdf"
                if proc.returncode != 0 or not compiled_pdf.exists():
                    raise RuntimeError(
                        f"Academic XeLaTeX compilation failed with exit code {proc.returncode}:\n{stdout}\n{stderr}"
                    )

                shutil.copy2(compiled_pdf, pdf_path)
            finally:
                if proc is not None:
                    for pipe in (proc.stdout, proc.stderr, proc.stdin):
                        if pipe and not pipe.closed:
                            try:
                                pipe.close()
                            except Exception:
                                pass
                    if proc.poll() is None:
                        try:
                            proc.kill()
                            proc.wait(timeout=1.0)
                        except Exception:
                            pass

        return pdf_path

    def compile_packet(
        self,
        submission: CourseworkSubmission,
        output_pdf: Path | str,
        rubric: list[RubricCriterion] | list[dict[str, Any]] | None = None,
        institution: str | None = None,
        timeout: int = 60,
    ) -> Path:
        """Compile a complete homework packet with rubric evaluation tables directly to PDF via latexmk -xelatex."""
        compiler = LatexPacketCompiler(assistant=self)
        return compiler.compile(
            submission=submission,
            output_pdf=output_pdf,
            rubric=rubric,
            institution=institution,
            timeout=timeout,
        )

    def export(
        self,
        submission: CourseworkSubmission,
        target_format: str,
        output_path: Path | str,
    ) -> Path:
        """Export submission enforcing format policy (never submit raw drafts)."""
        fmt = target_format.lower().lstrip(".")
        if fmt in (
            "docx",
            "doc",
            "rtf",
            "odt",
            "md",
            "markdown",
            "txt",
            "draft",
            "raw",
        ):
            raise ValueError(
                "Strictly zero .docx policy: academic writing only exports directly to PDF via latexmk -xelatex (never submit raw drafts)."
            )
        validate_clean_room_format(output_path)
        return self.compile_pdf(submission, output_path)


class LatexPacketCompiler:
    """Homework LaTeX packet compiler enforcing university rubric formatting and PDF-only exports."""

    def __init__(self, assistant: HomeworkAssistant | None = None) -> None:
        self.assistant = assistant or HomeworkAssistant()

    def generate_packet_latex(
        self,
        submission: CourseworkSubmission,
        rubric: list[RubricCriterion] | list[dict[str, Any]] | None = None,
        institution: str | None = None,
    ) -> str:
        """Generate complete XeLaTeX source code containing the university rubric evaluation block."""
        base_latex = self.assistant.generate_latex(submission)
        active_rubric = rubric if rubric is not None else submission.rubric
        active_institution = institution or getattr(
            submission, "university", "Cavite State University"
        )

        rubric_rows: list[str] = []
        if active_rubric:
            for item in active_rubric:
                if isinstance(item, RubricCriterion):
                    name, pts, desc = item.name, item.points, item.description
                elif isinstance(item, dict):
                    name = item.get("name", "Criterion")
                    pts = item.get("points", 10)
                    desc = item.get("description", "")
                else:
                    name, pts, desc = str(item), 10, ""
                escaped_name = self.assistant._escape_latex(name)
                escaped_desc = self.assistant._escape_latex(desc)
                rubric_rows.append(
                    f"\\textbf{{{escaped_name}}} & {pts} pts & {escaped_desc} \\\\ \\hline"
                )

        escaped_inst = self.assistant._escape_latex(active_institution)
        if rubric_rows:
            table_content = "\n".join(rubric_rows)
            rubric_latex_block = (
                f"\\section*{{{escaped_inst} --- Academic Rubric Evaluation Table}}\n"
                "\\begin{center}\n"
                "\\begin{tabular}{|l|c|p{8cm}|}\n"
                "\\hline\n"
                "\\textbf{Evaluation Criterion} & \\textbf{Weight} & \\textbf{Performance Standard / Notes} \\\\ \\hline\n"
                f"{table_content}\n"
                "\\end{tabular}\n"
                "\\end{center}\n"
                "\\vspace{1em}\n"
            )
        else:
            rubric_latex_block = (
                f"\\section*{{{escaped_inst} --- Submission Rubric Conformance}}\n"
                "\\noindent\\textit{This academic packet adheres strictly to university clean-room formatting standards and academic integrity rules.}\n"
                "\\vspace{1em}\n"
            )

        # Insert before \maketitle or after \maketitle
        if "\\maketitle" in base_latex:
            return base_latex.replace(
                "\\maketitle", f"\\maketitle\n\n{rubric_latex_block}"
            )
        return base_latex + "\n" + rubric_latex_block

    def compile(
        self,
        submission: CourseworkSubmission,
        output_pdf: Path | str,
        rubric: list[RubricCriterion] | list[dict[str, Any]] | None = None,
        institution: str | None = None,
        timeout: int = 60,
    ) -> Path:
        """Compile packet directly into PDF via latexmk -xelatex."""
        validate_clean_room_format(output_pdf)
        pdf_path = Path(output_pdf).resolve()
        if pdf_path.suffix.lower() != ".pdf":
            raise ValueError(
                f"Output path must have .pdf extension, got: {pdf_path.name}"
            )

        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        latex_code = self.generate_packet_latex(
            submission, rubric=rubric, institution=institution
        )

        latexmk_bin = shutil.which("latexmk")
        if not latexmk_bin:
            raise FileNotFoundError("latexmk executable not found in PATH")

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            tex_file = tmp_path / "packet.tex"
            tex_file.write_text(latex_code, encoding="utf-8")

            cmd = [
                latexmk_bin,
                "-xelatex",
                "-interaction=nonstopmode",
                f"-output-directory={tmp_dir}",
                str(tex_file),
            ]
            proc = None
            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                stdout, stderr = proc.communicate(timeout=timeout)
                compiled_pdf = tmp_path / "packet.pdf"
                if proc.returncode != 0 or not compiled_pdf.exists():
                    raise RuntimeError(
                        f"Academic Packet XeLaTeX compilation failed with exit code {proc.returncode}:\n{stdout}\n{stderr}"
                    )

                shutil.copy2(compiled_pdf, pdf_path)
            finally:
                if proc is not None:
                    for pipe in (proc.stdout, proc.stderr, proc.stdin):
                        if pipe and not pipe.closed:
                            try:
                                pipe.close()
                            except Exception:
                                pass
                    if proc.poll() is None:
                        try:
                            proc.kill()
                            proc.wait(timeout=1.0)
                        except Exception:
                            pass

        return pdf_path


@dataclass
class AudioSegment:
    """Segment of an audio recording split at silence boundary."""

    index: int
    start_ms: float
    end_ms: float
    duration_ms: float
    file_path: Path


class LectureAudioSegmenter:
    """Lecture audio segmenter splitting long files at silence boundaries."""

    def __init__(
        self,
        min_silence_duration_ms: int = 500,
        silence_threshold_db: float = -35.0,
        chunk_size_ms: int = 50,
    ) -> None:
        self.min_silence_duration_ms = min_silence_duration_ms
        self.silence_threshold_db = silence_threshold_db
        self.chunk_size_ms = chunk_size_ms

    def segment_audio(
        self,
        audio_path: Path | str,
        output_dir: Path | str,
        min_silence_duration_ms: int | None = None,
        silence_threshold_db: float | None = None,
    ) -> list[AudioSegment]:
        """
        Segment a .wav audio file at silence boundaries, writing segment files to output_dir.
        """
        src_path = Path(audio_path).resolve()
        out_path = Path(output_dir).resolve()
        out_path.mkdir(parents=True, exist_ok=True)

        min_silence = min_silence_duration_ms or self.min_silence_duration_ms
        thresh_db = silence_threshold_db or self.silence_threshold_db

        with wave.open(str(src_path), "rb") as wav:
            nchannels = wav.getnchannels()
            sampwidth = wav.getsampwidth()
            framerate = wav.getframerate()
            nframes = wav.getnframes()
            raw_frames = wav.readframes(nframes)

        if sampwidth != 2:
            # Fallback for non-16bit PCM: write copy as single segment
            target = out_path / f"segment_001{src_path.suffix}"
            shutil.copy2(src_path, target)
            dur = (nframes / framerate) * 1000.0 if framerate else 0.0
            return [
                AudioSegment(
                    index=1, start_ms=0.0, end_ms=dur, duration_ms=dur, file_path=target
                )
            ]

        num_samples = len(raw_frames) // 2
        samples = struct.unpack(f"<{num_samples}h", raw_frames)

        # Combine channels to mono for energy measurement if needed
        if nchannels > 1:
            mono_samples = [
                sum(samples[i : i + nchannels]) // nchannels
                for i in range(0, len(samples), nchannels)
            ]
        else:
            mono_samples = list(samples)

        samples_per_chunk = max(1, int(framerate * (self.chunk_size_ms / 1000.0)))
        total_chunks = len(mono_samples) // samples_per_chunk

        chunk_is_silence: list[bool] = []
        for c in range(total_chunks):
            chunk = mono_samples[c * samples_per_chunk : (c + 1) * samples_per_chunk]
            if not chunk:
                chunk_is_silence.append(True)
                continue
            rms = math.sqrt(sum(s * s for s in chunk) / len(chunk))
            db = 20.0 * math.log10(rms / 32768.0) if rms > 0.0 else -100.0
            chunk_is_silence.append(db < thresh_db)

        # Identify contiguous silent regions meeting min_silence threshold
        chunks_needed = max(1, int(min_silence / self.chunk_size_ms))
        silent_intervals: list[tuple[int, int]] = []
        silence_start: int | None = None

        for idx, is_sil in enumerate(chunk_is_silence):
            if is_sil and silence_start is None:
                silence_start = idx
            elif not is_sil and silence_start is not None:
                if (idx - silence_start) >= chunks_needed:
                    silent_intervals.append((silence_start, idx))
                silence_start = None
        if (
            silence_start is not None
            and (len(chunk_is_silence) - silence_start) >= chunks_needed
        ):
            silent_intervals.append((silence_start, len(chunk_is_silence)))

        # Split audio into non-silent regions
        split_points = [0]
        for s_start, s_end in silent_intervals:
            mid = (s_start + s_end) // 2
            split_points.append(mid)
        split_points.append(total_chunks)
        split_points = sorted(set(split_points))

        segments: list[AudioSegment] = []
        seg_idx = 1

        for i in range(len(split_points) - 1):
            c_from = split_points[i]
            c_to = split_points[i + 1]
            if c_to <= c_from:
                continue

            frame_start = c_from * samples_per_chunk
            frame_end = min(nframes, c_to * samples_per_chunk)
            byte_start = frame_start * nchannels * sampwidth
            byte_end = frame_end * nchannels * sampwidth
            seg_bytes = raw_frames[byte_start:byte_end]

            if not seg_bytes:
                continue

            # Verify segment contains non-silent audio
            seg_mono = mono_samples[frame_start:frame_end]
            if seg_mono:
                seg_rms = math.sqrt(sum(s * s for s in seg_mono) / len(seg_mono))
                seg_db = (
                    20.0 * math.log10(seg_rms / 32768.0) if seg_rms > 0.0 else -100.0
                )
                if seg_db < thresh_db and len(segments) > 0:
                    continue  # skip pure-silence segment

            seg_path = out_path / f"segment_{seg_idx:03d}.wav"
            with wave.open(str(seg_path), "wb") as seg_wav:
                seg_wav.setnchannels(nchannels)
                seg_wav.setsampwidth(sampwidth)
                seg_wav.setframerate(framerate)
                seg_wav.writeframes(seg_bytes)

            start_ms = (frame_start / framerate) * 1000.0
            end_ms = (frame_end / framerate) * 1000.0
            segments.append(
                AudioSegment(
                    index=seg_idx,
                    start_ms=start_ms,
                    end_ms=end_ms,
                    duration_ms=end_ms - start_ms,
                    file_path=seg_path,
                )
            )
            seg_idx += 1

        # Fallback if no non-silent segments produced
        if not segments:
            seg_path = out_path / "segment_001.wav"
            shutil.copy2(src_path, seg_path)
            dur = (nframes / framerate) * 1000.0 if framerate else 0.0
            segments.append(
                AudioSegment(
                    index=1,
                    start_ms=0.0,
                    end_ms=dur,
                    duration_ms=dur,
                    file_path=seg_path,
                )
            )

        return segments


@dataclass
class CourseMilestone:
    """Structured university course exam or assessment milestone."""

    course_code: str
    title: str
    date: str
    weight_percent: float = 0.0
    milestone_type: str = "exam"
    description: str = ""


class SyllabusParser:
    """Parses university syllabus Markdown into structured course exam milestones."""

    EXAM_KEYWORDS: tuple[str, ...] = (
        "exam",
        "examination",
        "midterm",
        "prelim",
        "finals",
        "final exam",
        "quiz",
        "defense",
        "milestone",
        "capstone",
        "presentation",
        "assessment",
    )

    def parse(self, syllabus_md: str, course_code: str = "") -> list[CourseMilestone]:
        """Extract exam milestones from markdown tables or bulleted lists."""
        milestones: list[CourseMilestone] = []
        active_code = course_code

        # Attempt to discover course code in header if not passed
        if not active_code:
            code_match = re.search(r"\b([A-Z]{2,4}\s*\d{3,4})\b", syllabus_md)
            if code_match:
                active_code = code_match.group(1).replace(" ", "")
            else:
                active_code = "COURSE"

        lines = syllabus_md.splitlines()

        # Parse markdown tables: | Week/Date | Assessment | Weight | Description |
        in_table = False
        table_headers: list[str] = []

        for line in lines:
            stripped = line.strip()
            if stripped.startswith("|") and stripped.endswith("|"):
                cells = [c.strip() for c in stripped.strip("|").split("|")]
                if not in_table:
                    in_table = True
                    table_headers = [c.lower() for c in cells]
                    continue
                if all(re.match(r"^:?-+:?$", c) for c in cells):
                    continue  # divider row

                row_dict = dict(zip(table_headers, cells, strict=False))
                row_str = " ".join(cells).lower()

                # Check if row is an exam/assessment milestone
                if any(kw in row_str for kw in self.EXAM_KEYWORDS):
                    title = ""
                    date_val = ""
                    weight_val = 0.0
                    desc = ""

                    for k, v in row_dict.items():
                        if any(
                            term in k
                            for term in (
                                "title",
                                "event",
                                "assessment",
                                "milestone",
                                "topic",
                            )
                        ):
                            title = v
                        elif any(
                            term in k for term in ("date", "schedule", "week", "due")
                        ):
                            date_val = v
                        elif any(term in k for term in ("weight", "percent", "grade")):
                            pct_match = re.search(r"(\d+(?:\.\d+)?)", v)
                            if pct_match:
                                weight_val = float(pct_match.group(1))
                        elif "desc" in k or "note" in k:
                            desc = v

                    if not title and len(cells) >= 2:
                        title = cells[1]
                    if not date_val and len(cells) >= 1:
                        date_val = cells[0]

                    m_type = "exam"
                    if "midterm" in title.lower():
                        m_type = "midterm"
                    elif "final" in title.lower():
                        m_type = "final"
                    elif "quiz" in title.lower():
                        m_type = "quiz"

                    milestones.append(
                        CourseMilestone(
                            course_code=active_code,
                            title=title,
                            date=date_val,
                            weight_percent=weight_val,
                            milestone_type=m_type,
                            description=desc,
                        )
                    )
            else:
                in_table = False

                # Check bulleted list items: - Midterm Exam: 2026-10-15 (25%)
                if stripped.startswith(("-", "*")) and any(
                    kw in stripped.lower() for kw in self.EXAM_KEYWORDS
                ):
                    clean_line = stripped.lstrip("-* ").strip()
                    weight_match = re.search(r"\(?(\d+(?:\.\d+)?)\s*%\)?", clean_line)
                    weight_val = float(weight_match.group(1)) if weight_match else 0.0

                    date_match = re.search(
                        r"(\d{4}-\d{2}-\d{2}|[A-Za-z]+\s+\d{1,2}(?:,\s+\d{4})?)",
                        clean_line,
                    )
                    date_val = date_match.group(1) if date_match else "TBD"

                    # Remove weight and date from line to get title
                    title_part = clean_line
                    if weight_match:
                        title_part = title_part.replace(weight_match.group(0), "")
                    if date_match:
                        title_part = title_part.replace(date_match.group(0), "")
                    title_part = re.sub(r"[:\(\)\-\*]", " ", title_part).strip()

                    m_type = "exam"
                    if "midterm" in clean_line.lower():
                        m_type = "midterm"
                    elif "final" in clean_line.lower():
                        m_type = "final"
                    elif "quiz" in clean_line.lower():
                        m_type = "quiz"

                    milestones.append(
                        CourseMilestone(
                            course_code=active_code,
                            title=title_part or "Examination Milestone",
                            date=date_val,
                            weight_percent=weight_val,
                            milestone_type=m_type,
                            description=clean_line,
                        )
                    )

        return milestones


def parse_syllabus_milestones(
    syllabus_md: str, course_code: str = ""
) -> list[CourseMilestone]:
    """Helper function to parse university syllabus markdown into structured course exam milestones."""
    return SyllabusParser().parse(syllabus_md, course_code=course_code)


@dataclass
class BibTeXValidationResult:
    """Result of BibTeX citation validation verifying required author and DOI fields."""

    is_valid: bool
    total_entries: int
    missing_authors: list[str]
    missing_dois: list[str]
    entries: list[dict[str, Any]]
    errors: list[str] = field(default_factory=list)


class BibTeXValidator:
    """BibTeX citation validator checking for missing DOI and author fields."""

    def validate(self, bibtex_content: str) -> BibTeXValidationResult:
        """Parse BibTeX entries and verify presence of author and DOI."""
        entries: list[dict[str, Any]] = []
        missing_authors: list[str] = []
        missing_dois: list[str] = []
        errors: list[str] = []

        entry_pattern = re.compile(r"@(\w+)\s*\{\s*([^,]+),([\s\S]*?)(?=\n@|\Z)")
        for match in entry_pattern.finditer(bibtex_content):
            entry_type = match.group(1).lower()
            cite_key = match.group(2).strip()
            body = match.group(3)

            fields: dict[str, str] = {}
            field_pattern = re.compile(
                r'(\w+)\s*=\s*(?:\{([^{}]*)\}|"([^"]*)"|([^\s,]+))'
            )
            for f_match in field_pattern.finditer(body):
                f_name = f_match.group(1).lower()
                f_val = f_match.group(2) or f_match.group(3) or f_match.group(4) or ""
                fields[f_name] = f_val.strip()

            entry_dict = {
                "type": entry_type,
                "key": cite_key,
                "fields": fields,
            }
            entries.append(entry_dict)

            # Check author field
            author_val = fields.get("author", "").strip()
            if not author_val:
                missing_authors.append(cite_key)
                errors.append(
                    f"BibTeX entry '{cite_key}' is missing required 'author' field."
                )

            # Check doi field
            doi_val = fields.get("doi", "").strip()
            if not doi_val:
                missing_dois.append(cite_key)
                errors.append(
                    f"BibTeX entry '{cite_key}' is missing required 'doi' field."
                )

        is_valid = (
            bool(entries) and (len(missing_authors) == 0) and (len(missing_dois) == 0)
        )

        return BibTeXValidationResult(
            is_valid=is_valid,
            total_entries=len(entries),
            missing_authors=missing_authors,
            missing_dois=missing_dois,
            entries=entries,
            errors=errors,
        )


def validate_bibtex_citations(bibtex_content: str) -> BibTeXValidationResult:
    """Helper function to validate BibTeX citations for missing DOI and author fields."""
    return BibTeXValidator().validate(bibtex_content)
