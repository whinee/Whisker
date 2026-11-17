"""Tests for scripts/ai/unslop_lint.py (anti-slop prose and documentation scanner)."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts" / "ai"))

import unslop_lint as usl


def test_clean_doc_passes_without_findings(tmp_path: Path) -> None:
    doc = tmp_path / "clean.md"
    doc.write_text(
        "# Architecture Overview\n\n"
        "Whisker routes RPC requests to PostgreSQL via SQLModel.\n"
        "The supervisor restarts failing services within 30 seconds.\n",
        encoding="utf-8",
    )
    findings = usl.scan_file(doc)
    assert len(findings) == 0


def test_buzzwords_and_filler_detected(tmp_path: Path) -> None:
    doc = tmp_path / "sloppy.md"
    doc.write_text(
        "# Intro\n\n"
        "Let's dive in and delve into this rich tapestry of features.\n"
        "Our revolutionary platform works seamlessly as a game-changer.\n"
        "Hope this helps!\n",
        encoding="utf-8",
    )
    findings = usl.scan_file(doc)
    rule_names = {f.rule_name for f in findings}
    assert "delve" in rule_names
    assert "tapestry" in rule_names
    assert "seamlessly" in rule_names
    assert "game-changer" in rule_names
    assert "hope this helps" in rule_names


def test_em_dash_detected_when_flagged(tmp_path: Path) -> None:
    doc = tmp_path / "emdash.md"
    doc.write_text("Whisker — personal life restoration system\n", encoding="utf-8")
    assert len(usl.scan_file(doc, check_em_dash=False)) == 0
    findings = usl.scan_file(doc, check_em_dash=True)
    assert len(findings) == 1
    assert findings[0].rule_name == "em-dash"


def test_main_cli_strict_exit_code(tmp_path: Path) -> None:
    doc = tmp_path / "test.md"
    doc.write_text("We delve into the database.\n", encoding="utf-8")
    assert usl.main([str(doc)]) == 0
    assert usl.main([str(doc), "--strict"]) == 1
