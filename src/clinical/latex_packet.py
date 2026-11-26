"""Automated XeLaTeX template generator and compiler for clinical psychiatrist packets."""

from __future__ import annotations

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


def escape_latex(text: str) -> str:
    """Escape special LaTeX control characters to prevent syntax compilation errors."""
    if not text:
        return ""
    replacements: list[tuple[str, str]] = [
        ("\\", r"\textbackslash{}"),
        ("&", r"\&"),
        ("%", r"\%"),
        ("$", r"\$"),
        ("#", r"\#"),
        ("_", r"\_"),
        ("{", r"\{"),
        ("}", r"\}"),
        ("~", r"\textasciitilde{}"),
        ("^", r"\textasciicircum{}"),
    ]
    for old, new in replacements:
        text = text.replace(old, new)
    return text


_PAPER_OPTIONS: dict[str, str] = {"a4": "a4paper", "letter": "letterpaper"}


def _paper_option(paper_size: str) -> str:
    """Map ``"a4"`` or ``"letter"`` to the documentclass paper option. Other values raise ValueError."""
    key = paper_size.strip().lower()
    if key not in _PAPER_OPTIONS:
        raise ValueError(f"Unsupported paper size '{paper_size}'; use 'a4' or 'letter'")
    return _PAPER_OPTIONS[key]


class PsychiatristPacketGenerator:
    """Generates source-cited XeLaTeX clinical summary packets and compiles them to PDF via latexmk."""

    def __init__(self, template_name: str = "psychiatrist-packet.tex") -> None:
        self.template_name = template_name

    def generate_latex(
        self,
        card: WhiskerWorkReviewCard,
        appointment: Appointment,
        medications: list[Medication],
        mood_stats: MoodStatistics,
        adherence_stats: AdherenceStatistics,
        side_effects_summary: SideEffectSummary,
        patient_lived_name: str = "Lyra Phasma",
        paper_size: str = "a4",
    ) -> str:
        """
        Build a clean, accessible, source-cited XeLaTeX document string.

        ``paper_size`` is ``"a4"`` or ``"letter"``. Excludes any fields marked as is_redacted by the patient in WhiskerWork.
        Preserves audit annotations and displays source citations for each metric block.
        """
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
        general_notes = escape_latex(card.general_annotations.strip())
        general_notes_block = (
            f"\\noindent\\textbf{{Patient Pre-Visit Observations:}}\\\\\n{general_notes}\n\\vspace{{3mm}}"
            if general_notes
            else "\\textit{No supplemental patient notes recorded.}"
        )

        # Edited observations audit notes
        audit_items: list[str] = []
        for f in active_fields:
            if f.is_edited:
                label_esc = escape_latex(f.label)
                orig_esc = escape_latex(str(f.original_value))
                edit_esc = escape_latex(str(f.edited_value))
                annot_esc = (
                    escape_latex(f.annotation)
                    if f.annotation
                    else "Annotated by patient"
                )
                audit_items.append(
                    f"\\item \\textbf{{{label_esc}}}: Adjusted from \\textit{{{orig_esc}}} to \\textbf{{{edit_esc}}}. ({annot_esc})"
                )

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
    ) -> Path:
        """
        Compile the generated XeLaTeX source string using latexmk -xelatex into a final clinical PDF packet.

        Returns absolute path to the generated PDF document.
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
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0 or not pdf_path.exists():
            log_path = out_dir / f"{base_name}.log"
            log_excerpt = (
                log_path.read_text(encoding="utf-8", errors="replace")[-2000:]
                if log_path.exists()
                else res.stderr
            )
            raise RuntimeError(
                f"latexmk -xelatex compilation failed with code {res.returncode}:\n{log_excerpt}"
            )

        if not keep_intermediates:
            for ext in [".aux", ".fls", ".fdb_latexmk", ".log", ".xdv", ".out"]:
                aux_file = out_dir / f"{base_name}{ext}"
                if aux_file.exists():
                    aux_file.unlink()

        return pdf_path.resolve()
