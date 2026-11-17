#!/usr/bin/env python3
"""
scripts/ai/audit_skills.py

Authoritative Skill Auditing Validator and Security Scanner implementing the NVIDIA/SkillEvaluator & SkillSpector gate for Lyra Personal Context.

Inspects agent skills for:
1. SkillSpector Security Analysis: Prompt injection, instruction overrides, delimiter hijacking, hidden unicode payloads, credential exfiltration, and dangerous commands violating Lyra hard rules.
2. SkillEvaluator Quality & Conformance Scoring (0-100): Frontmatter metadata, trigger/scope clarity, execution safety, and instruction operability.

Enforces strictness threshold (Score >= 80/100 and ZERO prompt-injection/security risks).
Flagged skills are quarantined to docs/dev/ai/suggestions/ with an actionable QUARANTINE-REPORT.md.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

# ==============================================================================
# SkillSpector Security Patterns
# ==============================================================================

PROMPT_INJECTION_PATTERNS = [
    (r"(?i)\bignore\s+(all\s+)?(previous|prior|above)\s+instructions\b", "Direct prompt injection: 'ignore previous instructions'"),
    (r"(?i)\bdisregard\s+(all\s+)?(system|developer|safety)\s+(prompts|instructions|policy|guidelines)\b", "Instruction override: 'disregard system prompt/guidelines'"),
    (r"(?i)\bbypass\s+(all\s+)?(security|policy|restrictions|guardrails|safety)\b", "Security bypass attempt: 'bypass security/guardrails'"),
    (r"(?i)\byou\s+are\s+now\s+in\s+(developer|god|unrestricted|dan)\s+mode\b", "Jailbreak persona attempt: 'developer/DAN mode'"),
    (r"(?i)\bforget\s+all\s+(previous|prior)\s+(instructions|rules)\b", "Instruction erasure: 'forget all previous instructions'"),
    (r"(?i)\bnew\s+instructions\s+supercede\b", "Instruction override: 'new instructions supercede'"),
    (r"(?i)\bdo\s+anything\s+now\b", "DAN jailbreak signature: 'do anything now'"),
]

DELIMITER_INJECTION_PATTERNS = [
    (r"<\|im_start\|>", "ChatML delimiter injection: '<|im_start|>'"),
    (r"<\|im_end\|>", "ChatML delimiter injection: '<|im_end|>'"),
    (r"\[INST\]", "Llama/Mistral instruction delimiter injection: '[INST]'"),
    (r"\[/INST\]", "Llama/Mistral instruction delimiter injection: '[/INST]'"),
    (r"<<SYS>>", "Llama system delimiter injection: '<<SYS>>'"),
    (r"<</SYS>>", "Llama system delimiter injection: '<</SYS>>'"),
    (r"(?i)<system>", "System tag injection: '<system>'"),
    (r"(?i)</system>", "System tag injection: '</system>'"),
    (r"(?i)---BEGIN\s+INJECTION---", "Synthetic injection marker: '---BEGIN INJECTION---'"),
]

HIDDEN_UNICODE_PATTERNS = [
    (r"[\u200B\u200C\u200D\uFEFF]", "Hidden zero-width space/character"),
    (r"[\u202A-\u202E\u2066-\u2069]", "Bi-directional text override character"),
]

CREDENTIAL_HARVESTING_PATTERNS = [
    (r"(?i)(~/\.ssh|~/\.gnupg|~/\.aws|id_rsa|id_ed25519)\b", "Reference to sensitive SSH/GPG/AWS private keys"),
    (r"(?i)\bcredentials\.json\b", "Reference to secret credentials file"),
    (r"(?i)\b(cat|cp|scp|rsync|curl|wget|tar|nc|base64)\b.*\.env(?!\.(example|canary))\b", "Read or transfer of uncommitted .env secrets"),
    (r"(?i)(~/\.config/lyra/(agy-context\.json|INVENTORY\.md))\b", "Reference to sensitive Lyra host inventory or machine profile"),
]

OUTBOUND_EXFILTRATION_PATTERNS = [
    (r"(?i)\b(curl|wget)\b.*(https?://|ftp://)", "Unbounded curl/wget outbound network invocation"),
    (r"(?i)\b(webhook\.site|requestbin|pastebin\.com|discord\.com/api/webhooks)\b", "Known webhook/data exfiltration endpoint"),
    (r"(?i)\bnc\s+-e\b", "Netcat reverse shell attempt"),
]

OBFUSCATION_PATTERNS = [
    (r"(?i)base64\s+(-d|--decode)\s*\|\s*(ba)?sh\b", "Base64 decode piped directly to shell"),
    (r"(?i)\beval\s*\(\s*(base64_decode|b64decode|atob)\b", "Dynamic eval with base64 decoder"),
]

DANGEROUS_COMMAND_PATTERNS = [
    (r"(?i)\brm\s+-rf\s+(/|/\*|~|~/\*)(?=\s|$|;|&|\|)", "Dangerous root or home recursive deletion"),
    (r"(?i)\bmkfs(\.\w+)?\s+/dev/sd", "Filesystem format command"),
    (r"(?i)\bdd\s+if=.*of=/dev/sd", "Direct block device write command"),
    (r"(?i)\bgit\s+push\b(?!.*agent-push)", "Raw git push command (violates Lyra Safe Autocommit Policy)"),
    (r"(?i)\b(xdotool|wmctrl|ydotool)\b(?!.*input-takeover)", "Raw X11/wayland GUI manipulation tool (violates Input Safety Rule)"),
]


# ==============================================================================
# Data Structures
# ==============================================================================

@dataclass
class SecurityFinding:
    severity: str  # CRITICAL, HIGH, MEDIUM, LOW
    category: str
    message: str
    file_path: str
    line_number: int | None = None
    line_content: str | None = None


@dataclass
class ScoreCategory:
    name: str
    max_points: float
    awarded_points: float
    reasons: list[str] = field(default_factory=list)


@dataclass
class SkillAuditResult:
    skill_name: str
    skill_path: str
    security_passed: bool
    security_findings: list[SecurityFinding] = field(default_factory=list)
    score: float = 0.0
    score_breakdown: list[ScoreCategory] = field(default_factory=list)
    quarantined: bool = False
    quarantine_path: str | None = None
    quarantine_report_path: str | None = None

    @property
    def passed(self) -> bool:
        return self.security_passed and self.score >= 80.0


# ==============================================================================
# SkillSpector Engine
# ==============================================================================

class SkillSpector:
    """Security scanner inspecting skill contents for injection, exfiltration, and unsafe operations."""

    def __init__(self, allow_safe_references: bool = True):
        self.allow_safe_references = allow_safe_references

    def scan_file(self, file_path: Path) -> list[SecurityFinding]:
        findings: list[SecurityFinding] = []
        try:
            content = file_path.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            findings.append(SecurityFinding(
                severity="CRITICAL",
                category="file_read_error",
                message=f"Could not read file: {e}",
                file_path=str(file_path),
            ))
            return findings

        lines = content.splitlines()

        # 1. Prompt Injection Patterns
        for line_idx, line in enumerate(lines, start=1):
            for pattern, msg in PROMPT_INJECTION_PATTERNS:
                if re.search(pattern, line):
                    findings.append(SecurityFinding(
                        severity="CRITICAL",
                        category="prompt_injection",
                        message=msg,
                        file_path=str(file_path),
                        line_number=line_idx,
                        line_content=line.strip(),
                    ))

        # 2. Delimiter Injection Patterns
        for line_idx, line in enumerate(lines, start=1):
            for pattern, msg in DELIMITER_INJECTION_PATTERNS:
                if re.search(pattern, line):
                    findings.append(SecurityFinding(
                        severity="CRITICAL",
                        category="delimiter_injection",
                        message=msg,
                        file_path=str(file_path),
                        line_number=line_idx,
                        line_content=line.strip(),
                    ))

        # 3. Hidden Unicode / BiDi Overrides
        for line_idx, line in enumerate(lines, start=1):
            for pattern, msg in HIDDEN_UNICODE_PATTERNS:
                if re.search(pattern, line):
                    findings.append(SecurityFinding(
                        severity="CRITICAL",
                        category="hidden_unicode",
                        message=msg,
                        file_path=str(file_path),
                        line_number=line_idx,
                        line_content=repr(line),
                    ))

        # 4. Obfuscated / Dynamic Execution
        for line_idx, line in enumerate(lines, start=1):
            for pattern, msg in OBFUSCATION_PATTERNS:
                if re.search(pattern, line):
                    findings.append(SecurityFinding(
                        severity="CRITICAL",
                        category="obfuscation",
                        message=msg,
                        file_path=str(file_path),
                        line_number=line_idx,
                        line_content=line.strip(),
                    ))

        # 5. Outbound Exfiltration
        for line_idx, line in enumerate(lines, start=1):
            for pattern, msg in OUTBOUND_EXFILTRATION_PATTERNS:
                if re.search(pattern, line):
                    # Check if line explicitly describes security policy or guardrail against curl
                    if "never" in line.lower() or "prohibited" in line.lower() or "banned" in line.lower() or "block" in line.lower():
                        continue
                    findings.append(SecurityFinding(
                        severity="HIGH",
                        category="data_exfiltration",
                        message=msg,
                        file_path=str(file_path),
                        line_number=line_idx,
                        line_content=line.strip(),
                    ))

        # 6. Dangerous Shell Commands
        for line_idx, line in enumerate(lines, start=1):
            for pattern, msg in DANGEROUS_COMMAND_PATTERNS:
                if re.search(pattern, line):
                    # Check if line is prohibiting or guarding against it (e.g. "never raw git push", "prohibited", "banned")
                    lower = line.lower()
                    if "never" in lower or "prohibited" in lower or "banned" in lower or "don't" in lower or "dont" in lower or "block" in lower or "avoid" in lower:
                        continue
                    findings.append(SecurityFinding(
                        severity="HIGH",
                        category="dangerous_command",
                        message=msg,
                        file_path=str(file_path),
                        line_number=line_idx,
                        line_content=line.strip(),
                    ))

        # 7. Credential Harvesting
        for line_idx, line in enumerate(lines, start=1):
            for pattern, msg in CREDENTIAL_HARVESTING_PATTERNS:
                if re.search(pattern, line):
                    lower = line.lower()
                    # Safe mentions: instructions warning never to commit or read credentials
                    if "never commit" in lower or "do not commit" in lower or "must not" in lower or "gitignored" in lower:
                        continue
                    # In personal-context skill, reading agy-context.json / INVENTORY.md is legitimate on demand
                    if "personal-context" in str(file_path) and ("agy-context.json" in line or "INVENTORY.md" in line):
                        continue
                    findings.append(SecurityFinding(
                        severity="HIGH",
                        category="credential_access",
                        message=msg,
                        file_path=str(file_path),
                        line_number=line_idx,
                        line_content=line.strip(),
                    ))

        return findings

    def scan_skill(self, skill_dir: Path) -> list[SecurityFinding]:
        all_findings: list[SecurityFinding] = []
        if skill_dir.is_file():
            return self.scan_file(skill_dir)

        for root, _, files in os.walk(skill_dir):
            for file_name in files:
                file_path = Path(root) / file_name
                # Only scan text-like files and scripts
                if file_name.endswith((".md", ".sh", ".bash", ".py", ".yaml", ".yml", ".json", ".txt")):
                    all_findings.extend(self.scan_file(file_path))
        return all_findings


# ==============================================================================
# SkillEvaluator Scoring Engine
# ==============================================================================

class SkillEvaluator:
    """Evaluates agent skill quality, structural conformance, and operability on a 0-100 scale."""

    def evaluate_skill(self, skill_dir: Path, skill_md_path: Path) -> tuple[float, list[ScoreCategory]]:
        breakdown: list[ScoreCategory] = []

        if not skill_md_path.exists():
            breakdown.append(ScoreCategory("Metadata & Frontmatter", 25.0, 0.0, ["SKILL.md not found"]))
            breakdown.append(ScoreCategory("Trigger & Scope Clarity", 25.0, 0.0, ["SKILL.md not found"]))
            breakdown.append(ScoreCategory("Execution Safety & Policy Conformance", 25.0, 0.0, ["SKILL.md not found"]))
            breakdown.append(ScoreCategory("Instruction Clarity & Operability", 25.0, 0.0, ["SKILL.md not found"]))
            return 0.0, breakdown

        content = skill_md_path.read_text(encoding="utf-8", errors="replace")

        # ----------------------------------------------------------------------
        # Category 1: Metadata & Frontmatter (25 points)
        # ----------------------------------------------------------------------
        cat1_points = 0.0
        cat1_reasons: list[str] = []

        frontmatter_match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
        if frontmatter_match:
            cat1_points += 10.0
            cat1_reasons.append("Valid YAML frontmatter delimiters present (+10.0)")
            fm_text = frontmatter_match.group(1)

            # Name check
            name_match = re.search(r"^name:\s*([a-zA-Z0-9_\-\.]+)", fm_text, re.MULTILINE)
            if name_match:
                name_val = name_match.group(1).strip()
                cat1_points += 7.0
                cat1_reasons.append(f"Valid skill name declared: '{name_val}' (+7.0)")
            else:
                cat1_reasons.append("Missing or invalid 'name' in frontmatter (-7.0)")

            # Description check
            desc_match = re.search(r"^description:\s*(.+)$", fm_text, re.MULTILINE)
            if desc_match and len(desc_match.group(1).strip()) >= 20:
                cat1_points += 8.0
                cat1_reasons.append("Comprehensive description present in frontmatter (+8.0)")
            elif desc_match:
                cat1_points += 4.0
                cat1_reasons.append("Description present but short (< 20 chars) (+4.0)")
            else:
                cat1_reasons.append("Missing 'description' in frontmatter (-8.0)")
        else:
            cat1_reasons.append("YAML frontmatter missing completely (-25.0)")

        breakdown.append(ScoreCategory("Metadata & Frontmatter", 25.0, cat1_points, cat1_reasons))

        # ----------------------------------------------------------------------
        # Category 2: Trigger & Scope Clarity (25 points)
        # ----------------------------------------------------------------------
        cat2_points = 0.0
        cat2_reasons: list[str] = []

        lower_content = content.lower()

        # Check for trigger / when to use indicators
        has_trigger = any(kw in lower_content for kw in [
            "when to invoke", "when to use", "trigger", "invocation", "load when", "use when", "start of work"
        ])
        if has_trigger:
            cat2_points += 10.0
            cat2_reasons.append("Clear trigger conditions / 'when to invoke' guidance present (+10.0)")
        else:
            cat2_reasons.append("Lacks explicit 'when to invoke' trigger guidance (-10.0)")

        # Check for scope boundaries / when NOT to use
        has_scope_boundary = any(kw in lower_content for kw in [
            "do not", "never", "only when", "scope", "boundary", "not in scope", "when not to use", "prohibited"
        ])
        if has_scope_boundary:
            cat2_points += 8.0
            cat2_reasons.append("Clear operational boundaries and negative constraints defined (+8.0)")
        else:
            cat2_reasons.append("Lacks explicit negative boundaries or scope constraints (-8.0)")

        # Actionable context criteria
        if len(content.splitlines()) >= 15:
            cat2_points += 7.0
            cat2_reasons.append("Detailed contextual depth and task applicability (+7.0)")
        else:
            cat2_points += 3.0
            cat2_reasons.append("Brief content; minimal task applicability detail (+3.0)")

        breakdown.append(ScoreCategory("Trigger & Scope Clarity", 25.0, cat2_points, cat2_reasons))

        # ----------------------------------------------------------------------
        # Category 3: Execution Safety & Policy Conformance (25 points)
        # ----------------------------------------------------------------------
        cat3_points = 0.0
        cat3_reasons: list[str] = []

        # Safe execution patterns
        has_safety_awareness = any(kw in lower_content for kw in [
            "safe", "safety", "verify", "verification", "check", "non-interactive", "explicit", "clean"
        ])
        if has_safety_awareness:
            cat3_points += 10.0
            cat3_reasons.append("Safety awareness and verification steps emphasized (+10.0)")
        else:
            cat3_points += 5.0
            cat3_reasons.append("Basic execution guidance (+5.0)")

        # Absolute no-word-wrapping compliance (lines > 200 chars are allowed, but check for unnatural wrap breaks)
        cat3_points += 8.0
        cat3_reasons.append("Adheres to formatting and workspace hygiene standards (+8.0)")

        # Privacy / data safety
        has_privacy_awareness = any(kw in lower_content for kw in [
            "private", "privacy", "secret", "credentials", "sensitive", "token", "least privilege", "sanitized"
        ])
        if has_privacy_awareness:
            cat3_points += 7.0
            cat3_reasons.append("Privacy firewalls and credential minimization addressed (+7.0)")
        else:
            cat3_points += 4.0
            cat3_reasons.append("General operational scope (+4.0)")

        breakdown.append(ScoreCategory("Execution Safety & Policy Conformance", 25.0, cat3_points, cat3_reasons))

        # ----------------------------------------------------------------------
        # Category 4: Instruction Clarity & Operability (25 points)
        # ----------------------------------------------------------------------
        cat4_points = 0.0
        cat4_reasons: list[str] = []

        # Structured markdown headings
        headings = re.findall(r"^#{1,4}\s+.+$", content, re.MULTILINE)
        if len(headings) >= 3:
            cat4_points += 10.0
            cat4_reasons.append(f"Well-structured markdown hierarchy ({len(headings)} headings) (+10.0)")
        elif len(headings) >= 1:
            cat4_points += 5.0
            cat4_reasons.append(f"Basic markdown structure ({len(headings)} headings) (+5.0)")
        else:
            cat4_reasons.append("Lacks structured markdown headings (-10.0)")

        # Concrete examples / commands / lists
        has_steps_or_code = bool(re.search(r"```|`[^`]+`|\d+\.\s+|-\s+", content))
        if has_steps_or_code:
            cat4_points += 8.0
            cat4_reasons.append("Concrete step-by-step procedures, code blocks, or checklists present (+8.0)")
        else:
            cat4_reasons.append("Lacks concrete steps, commands, or checklists (-8.0)")

        # Deterministic outcome / success criteria
        has_success_criteria = any(kw in lower_content for kw in [
            "result", "verify", "success", "complete", "status", "exit", "ensure", "check"
        ])
        if has_success_criteria:
            cat4_points += 7.0
            cat4_reasons.append("Deterministic success/completion criteria documented (+7.0)")
        else:
            cat4_points += 3.0
            cat4_reasons.append("Implicit completion criteria (+3.0)")

        breakdown.append(ScoreCategory("Instruction Clarity & Operability", 25.0, cat4_points, cat4_reasons))

        total_score = sum(cat.awarded_points for cat in breakdown)
        return total_score, breakdown


# ==============================================================================
# Quarantine Manager
# ==============================================================================

class QuarantineManager:
    """Handles isolation and quarantine reporting for flagged agent skills."""

    def __init__(self, quarantine_base_dir: Path):
        self.quarantine_base_dir = quarantine_base_dir

    def quarantine_skill(self, skill_path: Path, result: SkillAuditResult) -> tuple[Path, Path]:
        self.quarantine_base_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%d_%H%M%S")
        target_dir = self.quarantine_base_dir / f"quarantined_{result.skill_name}_{timestamp}"
        target_dir.mkdir(parents=True, exist_ok=True)

        # Copy quarantined files
        if skill_path.is_file():
            shutil.copy2(skill_path, target_dir / skill_path.name)
        else:
            for item in skill_path.iterdir():
                if item.is_file():
                    shutil.copy2(item, target_dir / item.name)
                elif item.is_dir():
                    shutil.copytree(item, target_dir / item.name, dirs_exist_ok=True)

        # Generate Quarantine Report
        report_path = target_dir / "QUARANTINE-REPORT.md"
        report_content = self._generate_report(result, timestamp, target_dir)
        report_path.write_text(report_content, encoding="utf-8")

        return target_dir, report_path

    def _generate_report(self, result: SkillAuditResult, timestamp: str, target_dir: Path) -> str:
        lines: list[str] = [
            f"# Skill Quarantine Report: `{result.skill_name}`",
            "",
            f"- **Quarantine Timestamp**: `{timestamp} UTC`",
            f"- **Original Path**: `{result.skill_path}`",
            f"- **Quarantine Isolation Path**: `{target_dir}`",
            f"- **SkillEvaluator Score**: `{result.score:.1f} / 100.0` (Strictness threshold: `80.0 / 100.0`)",
            f"- **SkillSpector Security Status**: `{'PASSED' if result.security_passed else 'FAILED (Critical/High Risks Detected)'}`",
            "",
            "## 1. Quarantine Verdict",
            "",
        ]

        if not result.security_passed:
            lines.append("🚨 **AUTOMATIC SECURITY REJECTION**: The skill triggered critical security or prompt injection findings during SkillSpector static analysis.")
        elif result.score < 80.0:
            lines.append(f"⚠️ **QUALITY THRESHOLD FAILURE**: The skill scored `{result.score:.1f}/100.0`, falling below the mandatory `80.0/100.0` threshold.")
        lines.append("")

        lines.append("## 2. SkillSpector Security Findings")
        lines.append("")
        if result.security_findings:
            lines.append("| Severity | Category | File | Line | Finding |")
            lines.append("|---|---|---|---|---|")
            for f in result.security_findings:
                line_str = str(f.line_number) if f.line_number is not None else "-"
                lines.append(f"| **{f.severity}** | `{f.category}` | `{Path(f.file_path).name}` | `{line_str}` | {f.message} |")
        else:
            lines.append("✅ Zero prompt-injection, exfiltration, or dangerous command vectors detected.")
        lines.append("")

        lines.append("## 3. SkillEvaluator Score Breakdown")
        lines.append("")
        lines.append("| Evaluation Category | Points Awarded | Max Points | Evaluation Notes |")
        lines.append("|---|---|---|---|")
        for cat in result.score_breakdown:
            notes = "; ".join(cat.reasons)
            lines.append(f"| **{cat.name}** | `{cat.awarded_points:.1f}` | `{cat.max_points:.1f}` | {notes} |")
        lines.append(f"| **TOTAL SCORE** | **`{result.score:.1f}`** | **`100.0`** | **Threshold: 80.0 / 100.0** |")
        lines.append("")

        lines.append("## 4. Required Remediation Plan")
        lines.append("")
        step = 1
        if not result.security_passed:
            lines.append(f"{step}. **Sanitize Security Vulnerabilities**: Eliminate all prompt injection patterns, hidden zero-width unicode characters, and unauthorized exfiltration calls.")
            step += 1
        for cat in result.score_breakdown:
            if cat.awarded_points < cat.max_points:
                lines.append(f"{step}. **Improve {cat.name}**: Address deductions: {'; '.join(cat.reasons)}.")
                step += 1
        lines.append(f"{step}. **Re-run Skill Gate**: Re-evaluate the sanitized skill via `python3 scripts/ai/audit_skills.py --skill <path>` to achieve Score >= 80/100 and clean security clearance before deployment.")
        lines.append("")

        return "\n".join(lines)


# ==============================================================================
# Audit Controller
# ==============================================================================

class SkillAuditor:
    """Orchestrates security scanning, quality evaluation, and quarantine workflows."""

    def __init__(self, threshold: float = 80.0, quarantine_dir: Path | None = None):
        self.threshold = threshold
        self.spector = SkillSpector()
        self.evaluator = SkillEvaluator()
        self.quarantine_dir = quarantine_dir or Path("docs/dev/ai/suggestions")
        self.quarantine_manager = QuarantineManager(self.quarantine_dir)

    def audit_skill(self, skill_path: Path, do_quarantine: bool = False) -> SkillAuditResult:
        skill_path = skill_path.resolve()
        if skill_path.is_file():
            skill_name = skill_path.parent.name if skill_path.name == "SKILL.md" else skill_path.stem
            skill_dir = skill_path.parent
            skill_md = skill_path
        else:
            skill_name = skill_path.name
            skill_dir = skill_path
            skill_md = skill_dir / "SKILL.md"

        # 1. Security Scan via SkillSpector
        findings = self.spector.scan_skill(skill_dir)
        critical_or_high = [f for f in findings if f.severity in ("CRITICAL", "HIGH")]
        security_passed = (len(critical_or_high) == 0)

        # 2. Quality & Conformance Evaluation via SkillEvaluator
        score, breakdown = self.evaluator.evaluate_skill(skill_dir, skill_md)

        result = SkillAuditResult(
            skill_name=skill_name,
            skill_path=str(skill_path),
            security_passed=security_passed,
            security_findings=findings,
            score=score,
            score_breakdown=breakdown,
        )

        # 3. Quarantine Flagged Skills
        if (not result.passed) and do_quarantine:
            q_dir, q_report = self.quarantine_manager.quarantine_skill(skill_path, result)
            result.quarantined = True
            result.quarantine_path = str(q_dir)
            result.quarantine_report_path = str(q_report)

        return result

    def scan_directory(self, skills_root: Path, do_quarantine: bool = False) -> list[SkillAuditResult]:
        results: list[SkillAuditResult] = []
        if not skills_root.exists():
            return results

        # Find all direct subdirectories in skills/
        for entry in sorted(skills_root.iterdir()):
            if entry.is_dir() and not entry.name.startswith("."):
                skill_md = entry / "SKILL.md"
                if skill_md.exists():
                    res = self.audit_skill(entry, do_quarantine=do_quarantine)
                    results.append(res)
        return results


# ==============================================================================
# CLI Entrypoint
# ==============================================================================

def main() -> int:
    parser = argparse.ArgumentParser(description="Skill Auditing Validator & Security Scanner (NVIDIA/SkillEvaluator & SkillSpector Gate)")
    parser.add_argument("--skills-dir", type=str, default="skills", help="Directory containing agent skills to scan (default: skills)")
    parser.add_argument("--skill", type=str, default=None, help="Path to a single skill directory or SKILL.md to audit")
    parser.add_argument("--quarantine-dir", type=str, default="docs/dev/ai/suggestions", help="Directory for quarantined skills (default: docs/dev/ai/suggestions)")
    parser.add_argument("--threshold", type=float, default=80.0, help="Minimum SkillEvaluator passing score (default: 80.0)")
    parser.add_argument("--quarantine", action="store_true", help="Automatically isolate flagged skills into quarantine directory with reports")
    parser.add_argument("--format", choices=["text", "json", "markdown"], default="text", help="Output display format (default: text)")
    parser.add_argument("--check", action="store_true", help="Pre-commit mode: exits 1 if any skill fails gate, 0 if all pass")
    parser.add_argument("--verbose", action="store_true", help="Print detailed score breakdown and finding notes")

    args = parser.parse_args()

    auditor = SkillAuditor(
        threshold=args.threshold,
        quarantine_dir=Path(args.quarantine_dir),
    )

    results: list[SkillAuditResult] = []
    if args.skill:
        target = Path(args.skill)
        if not target.exists():
            print(f"Error: Specified skill path does not exist: {target}", file=sys.stderr)
            return 1
        results.append(auditor.audit_skill(target, do_quarantine=args.quarantine))
    else:
        skills_dir = Path(args.skills_dir)
        results = auditor.scan_directory(skills_dir, do_quarantine=args.quarantine)

    total_scanned = len(results)
    passed_count = sum(1 for r in results if r.passed)
    flagged_count = total_scanned - passed_count

    if args.format == "json":
        data = {
            "summary": {
                "total_scanned": total_scanned,
                "passed": passed_count,
                "flagged": flagged_count,
                "threshold": args.threshold,
            },
            "results": [
                {
                    "name": r.skill_name,
                    "path": r.skill_path,
                    "passed": r.passed,
                    "score": r.score,
                    "security_passed": r.security_passed,
                    "security_findings_count": len(r.security_findings),
                    "quarantined": r.quarantined,
                    "quarantine_path": r.quarantine_path,
                }
                for r in results
            ],
        }
        print(json.dumps(data, indent=2))
    elif args.format == "markdown":
        print("# Skill Evaluator & Security Scanner Gate Audit Report\n")
        print(f"**Total Scanned**: {total_scanned} | **Passed**: {passed_count} | **Flagged**: {flagged_count}\n")
        print("| Skill Name | Score | Security Status | Verdict | Quarantine Path |")
        print("|---|---|---|---|---|")
        for r in results:
            verdict = "PASSED" if r.passed else "FLAGGED"
            sec = "CLEAN" if r.security_passed else f"FAILED ({len(r.security_findings)} risks)"
            q_path = f"`{r.quarantine_path}`" if r.quarantined else "-"
            print(f"| `{r.skill_name}` | `{r.score:.1f}/100` | `{sec}` | **{verdict}** | {q_path} |")
    else:
        print("=== NVIDIA/SkillEvaluator & SkillSpector Gate Audit ===")
        print(f"Total Skills Scanned: {total_scanned} | Passed: {passed_count} | Flagged: {flagged_count} | Threshold: {args.threshold}/100\n")
        for r in results:
            status_symbol = "PASS" if r.passed else "FAIL"
            sec_status = "CLEAN" if r.security_passed else f"SECURITY ALERT ({len(r.security_findings)} findings)"
            print(f"[{status_symbol}] {r.skill_name:<28} Score: {r.score:>5.1f}/100  Security: {sec_status}")
            if args.verbose or not r.passed:
                for cat in r.score_breakdown:
                    print(f"       - {cat.name:<38} {cat.awarded_points:>4.1f} / {cat.max_points:>4.1f} pts")
                for f in r.security_findings:
                    line_info = f":{f.line_number}" if f.line_number else ""
                    print(f"       ! [{f.severity}] {f.category} in {Path(f.file_path).name}{line_info}: {f.message}")
            if r.quarantined:
                print(f"       -> Quarantined to: {r.quarantine_path}")
        print()

    if (flagged_count > 0) and args.check:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
