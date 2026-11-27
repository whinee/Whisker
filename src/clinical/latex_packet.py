"""Automated XeLaTeX template generator and compiler for clinical psychiatrist packets."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from .models import (
    AdherenceStatistics,
    Appointment,
    Medication,
    MoodStatistics,
    SideEffectSummary,
    SourceCitation,
    WhiskerWorkReviewCard,
)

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


def sanitize_latex_macro_text(text: str) -> str:
    """Sanitize multi-line text to prevent TeX paragraph break errors inside short formatting macros."""
    if not text:
        return ""
    # In TeX, short macros like \textit and \textbf crash with exit code 12 if \n\n (\par) is present
    return re.sub(r"\n\s*\n+", " ", text)


def escape_latex(text: str) -> str:
    """Escape special LaTeX control characters to prevent syntax compilation errors using single-pass regex."""
    if not text:
        return ""
    return _LATEX_REGEX.sub(lambda m: _LATEX_ESCAPES[m.group(0)], text)


_PAPER_OPTIONS: dict[str, str] = {"a4": "a4paper", "letter": "letterpaper"}


def _paper_option(paper_size: str) -> str:
    """Map ``"a4"`` or ``"letter"`` to the documentclass paper option. Other values raise ValueError."""
    key = paper_size.strip().lower()
    if key not in _PAPER_OPTIONS:
        raise ValueError(f"Unsupported paper size '{paper_size}'; use 'a4' or 'letter'")
    return _PAPER_OPTIONS[key]


class PDFPathResult(Path):
    """Subclass of Path augmented with compilation status metadata."""

    success: bool
    exit_code: int

    def __init__(
        self, *args: Any, success: bool = True, exit_code: int = 0, **kwargs: Any
    ) -> None:
        super().__init__(*args)
        self.success = success
        self.exit_code = exit_code


class PsychiatristPacketGenerator:
    """Generates source-cited XeLaTeX clinical summary packets and compiles them to PDF via latexmk."""

    def __init__(self, template_name: str = "psychiatrist-packet.tex") -> None:
        self.template_name = template_name

    def generate_latex(
        self,
        card: WhiskerWorkReviewCard | None = None,
        appointment: Appointment | None = None,
        medications: list[Medication] | None = None,
        mood_stats: MoodStatistics | None = None,
        adherence_stats: AdherenceStatistics | None = None,
        side_effects_summary: SideEffectSummary | None = None,
        patient_lived_name: str = "Lyra Phasma",
        paper_size: str = "a4",
        patient_id: str | None = None,
        appointments: list[Any] | None = None,
        observations: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> str:
        """
        Build a clean, accessible, source-cited XeLaTeX document string.

        ``paper_size`` is ``"a4"`` or ``"letter"``. Excludes any fields marked as is_redacted by the patient in WhiskerWork.
        Preserves audit annotations and displays source citations for each metric block.
        """
        from datetime import UTC, datetime

        if patient_id and patient_lived_name == "Lyra Phasma":
            patient_lived_name = patient_id

        if appointment is None:
            if appointments:
                first_appt = appointments[0]
                if isinstance(first_appt, Appointment):
                    appointment = first_appt
                elif isinstance(first_appt, dict):
                    appointment = Appointment(**first_appt)
                else:
                    appointment = Appointment(
                        appointment_id=str(first_appt),
                        visit_date=datetime.now(UTC),
                        clinician_name="Treating Clinician",
                    )
            else:
                appointment = Appointment(
                    appointment_id="default-appt",
                    visit_date=datetime.now(UTC),
                    clinician_name="Treating Clinician",
                )

        if card is None:
            card = WhiskerWorkReviewCard(appointment_id=appointment.appointment_id)

        if medications is None:
            medications = []

        if mood_stats is None:
            mood_stats = MoodStatistics(
                record_count=0,
                source_citation=SourceCitation(
                    section_name="Mood Valence and Arousal",
                    table_source="clinical_mood_logs",
                    date_range_start="N/A",
                    date_range_end="N/A",
                    record_count=0,
                ),
            )

        if adherence_stats is None:
            adherence_stats = AdherenceStatistics(
                source_citation=SourceCitation(
                    section_name="Medication Adherence",
                    table_source="clinical_medication_logs",
                    date_range_start="N/A",
                    date_range_end="N/A",
                    record_count=0,
                )
            )

        if side_effects_summary is None:
            side_effects_summary = SideEffectSummary(
                source_citation=SourceCitation(
                    section_name="Side Effects Journal",
                    table_source="clinical_side_effect_logs",
                    date_range_start="N/A",
                    date_range_end="N/A",
                    record_count=0,
                )
            )

        paper_option = _paper_option(paper_size)
        visit_date_str = appointment.visit_date.strftime("%B %d, %Y (%H:%M)")
        prep_date_str = card.created_at.strftime("%B %d, %Y")

        # Process review card fields (filtering out redacted items)
        active_fields = [f for f in card.fields if not f.is_redacted]

        # Build medication table rows
        med_rows: list[str] = []
        for med in medications:
            name_esc = escape_latex(med.name)
            dosage_str = escape_latex(f"{med.dosage.amount} {med.dosage.unit}")
            freq_str = escape_latex(
                f"every {med.frequency.every} {med.frequency.unit} ({med.frequency.times_per}x)"
            )
            stats_for_med = adherence_stats.per_medication.get(med.name, {})
            taken_cnt = stats_for_med.get("taken", 0)
            total_cnt = stats_for_med.get("total", 0)
            adh_cell = (
                f"{taken_cnt}/{total_cnt} recorded" if total_cnt > 0 else "No check-ins"
            )
            med_rows.append(f"{name_esc} & {dosage_str} & {freq_str} & {adh_cell} \\\\")

        med_table_body = (
            "\n".join(med_rows)
            if med_rows
            else r"\multicolumn{4}{l}{\textit{No active medications currently registered.}} \\"
        )

        # Build side effects table rows
        se_rows: list[str] = []
        for note, count in side_effects_summary.common_notes:
            note_esc = escape_latex(note)
            se_rows.append(f"{note_esc} & {count} reported event(s) \\\\")
        se_table_body = (
            "\n".join(se_rows)
            if se_rows
            else r"\multicolumn{2}{l}{\textit{Zero adverse side effects logged in this evaluation window.}} \\"
        )

        # Build source citations table rows
        all_citations: list[SourceCitation] = list(card.source_citations)
        cite_rows: list[str] = []
        for cite in all_citations:
            sec_esc = escape_latex(cite.section_name)
            table_esc = escape_latex(cite.table_source)
            range_esc = escape_latex(
                f"{cite.date_range_start} to {cite.date_range_end}"
            )
            count_esc = str(cite.record_count)
            cite_rows.append(
                f"{sec_esc} & {table_esc} & {range_esc} & {count_esc} \\\\"
            )
        citations_table_body = (
            "\n".join(cite_rows)
            if cite_rows
            else r"\multicolumn{4}{l}{\textit{No citations available.}} \\"
        )

        # General annotations
        general_notes = escape_latex(
            sanitize_latex_macro_text(card.general_annotations.strip())
        )
        general_notes_block = (
            f"\\noindent\\textbf{{Patient Pre-Visit Observations:}}\\\\\n{general_notes}\n\\vspace{{3mm}}"
            if general_notes
            else "\\textit{No supplemental patient notes recorded.}"
        )

        # Edited observations audit notes
        audit_items: list[str] = []
        for f in active_fields:
            if f.is_edited:
                label_esc = escape_latex(sanitize_latex_macro_text(f.label))
                orig_esc = escape_latex(
                    sanitize_latex_macro_text(str(f.original_value))
                )
                edit_esc = escape_latex(sanitize_latex_macro_text(str(f.edited_value)))
                annot_esc = (
                    escape_latex(sanitize_latex_macro_text(f.annotation))
                    if f.annotation
                    else "Annotated by patient"
                )
                audit_items.append(
                    f"\\item \\textbf{{{label_esc}}}: Adjusted from \\textit{{{orig_esc}}} to \\textbf{{{edit_esc}}}. ({annot_esc})"
                )

        if observations:
            for obs_k, obs_v in observations.items():
                k_esc = escape_latex(sanitize_latex_macro_text(str(obs_k)))
                v_esc = escape_latex(sanitize_latex_macro_text(str(obs_v)))
                audit_items.append(f"\\item \\textbf{{{k_esc}}}: \\textit{{{v_esc}}}")

        audit_block = ""
        if audit_items:
            items_str = "\n".join(audit_items)
            audit_block = f"\\noindent\\textbf{{Patient WhiskerWork Review Adjustments:}}\n\\begin{{itemize}}[noitemsep]\n{items_str}\n\\end{{itemize}}\n\\vspace{{3mm}}"

        tex_template = f"""\\documentclass[11pt,{paper_option}]{{article}}
\\usepackage{{fontspec}}
\\usepackage[margin=18mm]{{geometry}}
\\usepackage{{booktabs}}
\\usepackage{{tabularx}}
\\usepackage{{xcolor}}
\\usepackage{{enumitem}}
\\usepackage{{fancyhdr}}
\\usepackage{{hyperref}}

\\hypersetup{{
    colorlinks=true,
    linkcolor=black,
    urlcolor=black,
    pdftitle={{Clinical Pre-Visit Psychiatrist Packet}},
    pdfauthor={{Whisker Pebble Clinical Suite}}
}}

\\pagestyle{{fancy}}
\\fancyhf{{}}
\\lhead{{\\textbf{{\\small CONFIDENTIAL CLINICAL PACKET}}}}
\\rhead{{\\small Appointment: {escape_latex(visit_date_str)}}}
\\lfoot{{\\footnotesize Whisker Pebble Clinical --- Source-Cited Pre-Visit Summary}}
\\rfoot{{\\footnotesize Page \\thepage}}
\\renewcommand{{\\headrulewidth}}{{0.4pt}}

\\begin{{document}}

\\begin{{center}}
    {{\\LARGE \\textbf{{Pre-Visit Clinical Psychiatric Summary Packet}}}}\\\\[1.5mm]
    {{\\normalsize Prepared via WhiskerWork Review Card Engine | Anti-Guilt Clinical Logging}}\\\\[1mm]
    \\rule{{\\textwidth}}{{0.8pt}}
\\end{{center}}

\\vspace{{-2mm}}
\\noindent
\\begin{{tabularx}}{{\\textwidth}}{{@{{}}l X l X@{{}}}}
    \\textbf{{Patient:}} & {escape_latex(patient_lived_name)} & \\textbf{{Clinician:}} & {escape_latex(appointment.clinician_name)} \\\\
    \\textbf{{Visit Date:}} & {escape_latex(visit_date_str)} & \\textbf{{Facility:}} & {escape_latex(appointment.clinic_location or "Outpatient Consultation")} \\\\
    \\textbf{{Packet Prepared:}} & {escape_latex(prep_date_str)} & \\textbf{{Status:}} & Patient-Verified and Source-Cited \\\\
\\end{{tabularx}}

\\vspace{{3mm}}
\\noindent\\colorbox{{gray!10}}{{\\parbox{{\\dimexpr\\textwidth-2\\fboxsep}}{{
    \\footnotesize\\textbf{{Clinical Notice:}} This clinical summary was compiled from patient daily logs in Whisker Pebble Clinical.
    It supplements clinician consultation and does not replace medical diagnosis, prescriptive titration, or professional psychiatric evaluation.
    Zero streak mechanisms or punitive attendance metrics were used in compiling this record.
}}}}

\\vspace{{4mm}}
\\section*{{1. Patient Notes and WhiskerWork Review Observations}}
{general_notes_block}

{audit_block}

\\vspace{{2mm}}
\\section*{{2. Medication Regimen and Adherence Record}}
\\noindent\\textit{{\\footnotesize Low-friction check-in telemetry without streak counters or absence guilt:}}

\\vspace{{1mm}}
\\noindent
\\begin{{tabularx}}{{\\textwidth}}{{@{{}}l l l r@{{}}}}
    \\toprule
    \\textbf{{Medication Name}} & \\textbf{{Dosage}} & \\textbf{{Schedule}} & \\textbf{{Logged Intakes}} \\\\
    \\midrule
    {med_table_body}
    \\bottomrule
\\end{{tabularx}}

\\vspace{{1.5mm}}
\\noindent{{\\footnotesize \\textbf{{Source Citation:}} {escape_latex(adherence_stats.source_citation.citation_label())}}}

\\vspace{{4mm}}
\\section*{{3. 2D Mood Valence and Arousal Longitudinal Analysis}}
\\noindent\\textit{{\\footnotesize Russell Circumplex 2D Tracking Pad (Valence: --1.0 unpleasant to +1.0 pleasant; Arousal: --1.0 calm/deactivated to +1.0 activated):}}

\\vspace{{1mm}}
\\noindent
\\begin{{tabularx}}{{\\textwidth}}{{@{{}}X r r r r@{{}}}}
    \\toprule
    \\textbf{{Metric Dimension}} & \\textbf{{Mean}} & \\textbf{{Std Dev}} & \\textbf{{Min}} & \\textbf{{Max}} \\\\
    \\midrule
    Mood Valence (Pleasantness) & {mood_stats.mean_valence:.3f} & {mood_stats.stdev_valence:.3f} & {mood_stats.min_valence:.3f} & {mood_stats.max_valence:.3f} \\\\
    Mood Arousal (Activation) & {mood_stats.mean_arousal:.3f} & {mood_stats.stdev_arousal:.3f} & {mood_stats.min_arousal:.3f} & {mood_stats.max_arousal:.3f} \\\\
    \\bottomrule
\\end{{tabularx}}

\\vspace{{2mm}}
\\noindent
\\begin{{tabularx}}{{\\textwidth}}{{@{{}}l X@{{}}}}
    \\textbf{{Linear Regression Trend:}} & \\textbf{{{escape_latex(mood_stats.regression_trend.upper())}}} (Valence slope: {mood_stats.regression_slope:.6f}, $R^2$: {mood_stats.r_squared:.4f}) \\\\
    \\textbf{{Valence/Arousal Correlation:}} & {f"{mood_stats.correlation_valence_arousal:.3f}" if mood_stats.correlation_valence_arousal is not None else "N/A (insufficient variance)"} \\\\
    \\textbf{{WCAG Accessible Summary:}} & {escape_latex(mood_stats.accessible_summary)} \\\\
\\end{{tabularx}}

\\vspace{{1.5mm}}
\\noindent{{\\footnotesize \\textbf{{Source Citation:}} {escape_latex(mood_stats.source_citation.citation_label())}}}

\\vspace{{4mm}}
\\section*{{4. Side Effects and Somatic Symptoms Journal}}
\\noindent\\textit{{\\footnotesize Matrix journal logs cross-referenced against active medication intake:}}

\\vspace{{1mm}}
\\noindent
\\begin{{tabularx}}{{\\textwidth}}{{@{{}}X r@{{}}}}
    \\toprule
    \\textbf{{Reported Symptom / Somatic Observation}} & \\textbf{{Logged Occurrences}} \\\\
    \\midrule
    {se_table_body}
    \\bottomrule
\\end{{tabularx}}

\\vspace{{1.5mm}}
\\noindent{{\\footnotesize \\textbf{{Source Citation:}} {escape_latex(side_effects_summary.source_citation.citation_label())}}}

\\vspace{{4mm}}
\\section*{{5. Underlying Data Citations and Audit Trail}}
\\noindent\\textit{{\\footnotesize Verification trail linking every metric above to immutable local SQLite database records:}}

\\vspace{{1mm}}
\\noindent
\\begin{{tabularx}}{{\\textwidth}}{{@{{}}l l l r@{{}}}}
    \\toprule
    \\textbf{{Clinical Section}} & \\textbf{{Database Table}} & \\textbf{{Evaluation Date Range}} & \\textbf{{Records}} \\\\
    \\midrule
    {citations_table_body}
    \\bottomrule
\\end{{tabularx}}

\\end{{document}}
"""
        return tex_template

    def compile_pdf(
        self,
        tex_source: str,
        output_dir: Path | str | None = None,
        base_name: str = "psychiatrist-packet",
        keep_intermediates: bool = False,
        timeout: float = 30.0,
        raise_on_error: bool = False,
    ) -> PDFPathResult:
        """
        Compile the generated XeLaTeX source string using latexmk -xelatex into a final clinical PDF packet.

        Returns absolute path to the generated PDF document as a PDFPathResult with success and exit_code attributes.
        """
        out_dir = Path(output_dir) if output_dir is not None else Path("/tmp")
        out_dir.mkdir(parents=True, exist_ok=True)

        tex_path = out_dir / f"{base_name}.tex"
        pdf_path = out_dir / f"{base_name}.pdf"

        # Write tex file
        tex_path.write_text(tex_source, encoding="utf-8")

        # Compile via latexmk -xelatex
        cmd = [
            "latexmk",
            "-xelatex",
            "-interaction=nonstopmode",
            "-halt-on-error",
            f"-output-directory={out_dir!s}",
            str(tex_path),
        ]
        try:
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=False,
                timeout=timeout,
            )
            returncode = res.returncode
            stderr = res.stderr
        except subprocess.TimeoutExpired:
            returncode = 124
            stderr = f"latexmk execution timed out after {timeout} seconds"
        except Exception as exc:
            returncode = 1
            stderr = str(exc)

        if returncode != 0 or not pdf_path.exists():
            log_path = out_dir / f"{base_name}.log"
            log_excerpt = (
                log_path.read_text(encoding="utf-8", errors="replace")[-2000:]
                if log_path.exists()
                else stderr
            )
            if raise_on_error:
                raise RuntimeError(
                    f"latexmk -xelatex compilation failed with code {returncode}:\n{log_excerpt}"
                )
            return PDFPathResult(str(pdf_path), success=False, exit_code=returncode)

        if not keep_intermediates:
            for ext in [".aux", ".fls", ".fdb_latexmk", ".log", ".xdv", ".out"]:
                aux_file = out_dir / f"{base_name}{ext}"
                if aux_file.exists():
                    aux_file.unlink()

        return PDFPathResult(str(pdf_path.resolve()), success=True, exit_code=0)
