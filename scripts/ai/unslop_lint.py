#!/usr/bin/env python3
"""scripts/ai/unslop_lint.py

Anti-AI-slop prose and documentation scanner for Whisker.

Detects AI slop, boilerplate signposting, chatbot formulas, canned buzzwords,
and unauthorized copy markers across Markdown documentation and docstrings.
Supports an advisory scan (default, reports markers) and a strict gate (--strict,
exits 1 on slop findings).
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

# Canned AI buzzwords, filler verbs, and empty signposting patterns.
SLOP_PATTERNS: list[tuple[str, str, str]] = [
    (r"(?i)\bdelve\b", "delve", "AI filler verb: 'delve' (use specific verb)"),
    (r"(?i)\btapestry\b", "tapestry", "AI metaphor: 'tapestry'"),
    (r"(?i)\bseamlessly\b", "seamlessly", "Canned buzzword: 'seamlessly'"),
    (r"(?i)\bcutting-edge\b", "cutting-edge", "Canned buzzword: 'cutting-edge'"),
    (r"(?i)\bgame-changer\b", "game-changer", "Canned buzzword: 'game-changer'"),
    (r"(?i)\brevolutionary\b", "revolutionary", "Canned buzzword: 'revolutionary'"),
    (r"(?i)\btestament\s+to\b", "testament to", "AI formula: 'testament to'"),
    (r"(?i)\bbeacon\s+of\b", "beacon of", "AI formula: 'beacon of'"),
    (r"(?i)\bplethora\s+of\b", "plethora of", "AI filler: 'plethora of'"),
    (r"(?i)\bembark\s+on\b", "embark on", "AI filler: 'embark on'"),
    (r"(?i)\bharness(?:ing)?\s+the\s+power\s+of\b", "harness the power of", "AI cliché: 'harness the power of'"),
    (r"(?i)\bunleash(?:ing)?\s+the\s+power\s+of\b", "unleash the power of", "AI cliché: 'unleash the power of'"),
    (r"(?i)\bhope\s+this\s+helps\b", "hope this helps", "Chatbot closer: 'hope this helps'"),
    (r"(?i)\blet\s+me\s+know\s+if\s+you\b", "let me know if you", "Chatbot closer: 'let me know if you'"),
    (r"(?i)\bas\s+an\s+ai\b", "as an ai", "AI self-reference: 'as an AI'"),
    (r"(?i)\blet's\s+dive\s+in\b", "let's dive in", "Signposting cliché: 'let\\'s dive in'"),
    (r"(?i)\bhere's\s+what\s+you\s+need\s+to\s+know\b", "here's what you need to know", "Signposting cliché"),
    (r"(?i)\bwithout\s+further\s+ado\b", "without further ado", "Signposting cliché: 'without further ado'"),
    (r"(?i)\bin\s+conclusion\b", "in conclusion", "Chatbot closing signpost: 'in conclusion'"),
    (r"(?i)\bhonestly\?|real\s+talk\b", "fake candid opener", "Fake-candid opener: 'Honestly?' / 'Real talk'"),
]

EM_DASH_PATTERN = (r"—", "em-dash", "Forbidden em dash character '—' (use hyphen, parentheses, or colon)")

DEFAULT_TARGETS = ["docs/version/unreleased", "docs/dev/specifications"]
EXCLUDE_DIRS = {".git", ".venv", "__pycache__", "node_modules", "site", ".pytest_cache", ".ruff_cache"}


@dataclass
class SlopFinding:
    file_path: Path
    line_number: int
    matched_text: str
    rule_name: str
    message: str
    context: str


def scan_file(path: Path, check_em_dash: bool = False) -> list[SlopFinding]:
    """Scan a single markdown or text file for anti-slop violations."""
    findings: list[SlopFinding] = []
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return findings

    patterns = list(SLOP_PATTERNS)
    if check_em_dash:
        patterns.append(EM_DASH_PATTERN)

    for line_idx, line in enumerate(content.splitlines(), start=1):
        # Ignore code blocks or markdown link urls if they look like links
        stripped = line.strip()
        if stripped.startswith(("```", "http://", "https://")):
            continue

        for regex, rule_name, message in patterns:
            match = re.search(regex, line)
            if match:
                findings.append(
                    SlopFinding(
                        file_path=path,
                        line_number=line_idx,
                        matched_text=match.group(0),
                        rule_name=rule_name,
                        message=message,
                        context=line.strip()[:100],
                    )
                )
    return findings


def scan_target(target: Path, check_em_dash: bool = False) -> list[SlopFinding]:
    """Scan a file or recursively scan a directory for slop markers."""
    findings: list[SlopFinding] = []
    if target.is_file():
        if target.suffix.lower() in (".md", ".txt", ".rst"):
            findings.extend(scan_file(target, check_em_dash=check_em_dash))
        return findings

    if not target.is_dir():
        return findings

    for child in sorted(target.rglob("*.md")):
        if any(part in EXCLUDE_DIRS for part in child.parts):
            continue
        findings.extend(scan_file(child, check_em_dash=check_em_dash))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Whisker Anti-Slop Prose & Documentation Scanner")
    parser.add_argument("targets", nargs="*", default=DEFAULT_TARGETS, help="Files or directories to scan")
    parser.add_argument("--strict", action="store_true", help="Exit code 1 if slop findings are detected")
    parser.add_argument("--em-dash", action="store_true", help="Also flag em-dash characters (—)")
    parser.add_argument("--quiet", action="store_true", help="Suppress per-finding details, print summary only")
    args = parser.parse_args(argv)

    all_findings: list[SlopFinding] = []
    scanned_count = 0

    for raw_target in args.targets:
        p = Path(raw_target)
        if not p.exists():
            continue
        scanned_count += 1
        all_findings.extend(scan_target(p, check_em_dash=args.em_dash))

    if not args.quiet:
        for f in all_findings:
            print(f"[SLOP] {f.file_path}:{f.line_number} [{f.rule_name}] {f.message}")
            print(f"       Line: {f.context}")

    count = len(all_findings)
    status_label = "CLEAN" if count == 0 else f"{count} SLOP MARKERS"
    print(f"=== Anti-Slop Scan: {status_label} (scanned {scanned_count} targets) ===")

    if args.strict and count > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
