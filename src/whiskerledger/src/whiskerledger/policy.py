from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)

DEFAULT_PRIVACY_AUDIT_LOG = Path("docs/dev/ai/audit/privacy-audit-log.jsonl")


def get_direct_identifier_patterns() -> tuple[tuple[re.Pattern[str], str], ...]:
    """Compile and return direct identifier regex patterns for RA 10173 research anonymization."""
    base_names = ["Lyra\\s+Phasma", "Jane\\s+Doe", "John\\s+Doe"]
    redact_env = os.environ.get("WHISKER_REDACT_NAMES", "")
    if redact_env:
        for name in redact_env.split(","):
            cleaned = name.strip()
            if cleaned:
                pattern = r"\s+".join(re.escape(part) for part in cleaned.split())
                if pattern not in base_names:
                    base_names.append(pattern)
    name_regex = rf"\b(?:{'|'.join(base_names)})\b"
    return (
        (
            re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
            "USER_EMAIL",
        ),
        (
            re.compile(
                r"(?<!\d)(?:(?:\+63|0063|\(\+63\))[\s.-]?(?:\(0\))?9\d{2}[\s.-]?\d{3}[\s.-]?\d{4}\b|09\d{2}[\s.-]?\d{3}[\s.-]?\d{4}\b|\(09\d{2}\)[\s.-]?\d{3}[\s.-]?\d{4}\b|\+[1-9]\d{0,2}[\s.-]?(?:\(\d{1,4}\)[\s.-]?|\d{1,4}[\s.-]?){1,3}\d{3,4}\b)"
            ),
            "PHONE_NUM",
        ),
        (
            re.compile(
                r"\b(?:sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{36}|Bearer\s+[A-Za-z0-9._~+/-]{20,})\b"
            ),
            "API_SECRET",
        ),
        (
            re.compile(
                r"\b(?:(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])\.){3}(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])(?:\/(?:3[0-2]|[12]?[0-9]))?\b"
            ),
            "LAN_IP",
        ),
        (
            re.compile(
                name_regex,
                re.IGNORECASE,
            ),
            "USER_GOV_NAME",
        ),
        (re.compile(r"\b\d{4}-\d{5}\b"), "STUDENT_ID"),
    )


DIRECT_IDENTIFIER_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    get_direct_identifier_patterns()
)


def anonymize_for_research(
    content: str, metadata: dict[str, Any] | None = None
) -> tuple[str, dict[str, Any]]:
    """Strips all direct personal identifiers and retains de-identified interaction metrics for research under RA 10173."""
    text = content
    counters: dict[str, int] = {}
    for pattern, cat in get_direct_identifier_patterns():

        def repl(match: re.Match[str], category: str = cat) -> str:
            val = counters.get(category, 1)
            counters[category] = val + 1
            return f"VAR_{category}_{val:03d}"

        text = pattern.sub(repl, text)

    metrics: dict[str, Any] = {
        "word_count": len(text.split()),
        "char_count": len(text),
        "anonymized_at": datetime.now(UTC).isoformat(),
        "identifiers_redacted": counters,
    }
    if metadata:
        if "tags" in metadata:
            metrics["tags"] = metadata["tags"]
        if "category" in metadata:
            metrics["category"] = metadata["category"]
    return text, metrics


class RetrievalPurpose(StrEnum):
    SOFTWARE_DEVELOPMENT = "software_development"
    CLINICAL_CARE = "clinical_care"
    PERSONAL_PLANNING = "personal_planning"
    ROUTINE_QUERY = "routine_query"


ROUTINE_PURPOSES: frozenset[str] = frozenset(
    {
        "software_development",
        "coding",
        "routine_query",
        "routine",
        "engineering",
        "dev",
    }
)

CLINICAL_PATH_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(?:00-09\s+System/00\s+Management/05\s+AI/memory/clinical/|20-29\s+Sysadmin/21\s+Devices/000\s+Device\s+Management/05\s+AI/memory/clinical/|10-19\s+Life Admin/11\s+Me[^/]*/11\.1[23][^/]*/|memory/clinical/|clinical/)",
        re.IGNORECASE,
    ),
)

BANKING_PATH_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(?:10-19\s+Life Admin/13\s+Money[^/]*/|40-49\s+Finance/41\s+Banking/|banking|bank_accounts|bank_statements|finance/accounts)",
        re.IGNORECASE,
    ),
)

FORBIDDEN_QUERY_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(?:00-09\s+System/00\s+Management/05\s+AI/memory/clinical/|memory/clinical/|\b(?:clinical\s+care|psychiatry|psychiatric|therapy|prescription|medication|diagnosis|clinical\s+notes?)\b)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:10-19\s+Life Admin/13\s+Money[^/]*|\b(?:bank\s+accounts?|banking\s+records?|bank\s+statements?|account\s+numbers?|routing\s+numbers?|sensitive\s+banking)\b)",
        re.IGNORECASE,
    ),
)


class ScopeAccessDeniedError(PermissionError):
    """Raised when retrieval violates purpose-scoped Access Control Lists under RA 10173."""


def resolve_audit_log_path(override_path: Path | None = None) -> Path:
    if override_path is not None:
        return override_path
    env_path = os.environ.get("WHISKER_PRIVACY_AUDIT_LOG")
    if env_path:
        return Path(env_path)
    cur = Path.cwd()
    candidate = cur / DEFAULT_PRIVACY_AUDIT_LOG
    if candidate.parent.exists():
        return candidate
    for parent in cur.parents:
        cand = parent / DEFAULT_PRIVACY_AUDIT_LOG
        if cand.parent.exists():
            return cand
    return cur / DEFAULT_PRIVACY_AUDIT_LOG


def record_audit_log_entry(
    entry: dict[str, Any], audit_log_path: Path | None = None
) -> dict[str, Any]:
    resolved = resolve_audit_log_path(audit_log_path)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    raw_payload = json.dumps(entry, sort_keys=True, ensure_ascii=False)
    entry_hash = hashlib.sha256(raw_payload.encode("utf-8")).hexdigest()
    record = {
        **entry,
        "entry_sha256": entry_hash,
    }
    with resolved.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


class PurposeScopeACL:
    """Enforces purpose specification Access Control Lists (ACLs) for retrieval under RA 10173."""

    @staticmethod
    def is_clinical_scope(
        source_path: str, tags: list[str] | None = None, title: str = ""
    ) -> bool:
        norm_path = source_path.replace("\\", "/").strip("/")
        if any(pat.search(norm_path) for pat in CLINICAL_PATH_PATTERNS):
            return True
        if tags and any(
            str(t).casefold() in {"clinical", "psychiatric", "therapy", "medical"}
            for t in tags
        ):
            return True
        if "clinical" in title.casefold() or "psychiatric" in title.casefold():
            return True
        return False

    @staticmethod
    def is_banking_scope(
        source_path: str, tags: list[str] | None = None, title: str = ""
    ) -> bool:
        norm_path = source_path.replace("\\", "/").strip("/")
        if any(pat.search(norm_path) for pat in BANKING_PATH_PATTERNS):
            return True
        if tags and any(
            str(t).casefold()
            in {"banking", "bank", "bank-records", "sensitive-banking"}
            for t in tags
        ):
            return True
        if "banking" in title.casefold() or "bank account" in title.casefold():
            return True
        return False

    @classmethod
    def is_scope_forbidden(
        cls,
        purpose: str,
        source_path: str,
        tags: list[str] | None = None,
        title: str = "",
    ) -> bool:
        norm_purpose = purpose.strip().casefold()
        if norm_purpose in ROUTINE_PURPOSES:
            if cls.is_clinical_scope(source_path, tags, title):
                return True
            if cls.is_banking_scope(source_path, tags, title):
                return True
        return False

    @classmethod
    def check_scope_access(
        cls,
        purpose: str,
        source_path: str,
        tags: list[str] | None = None,
        title: str = "",
        audit_log_path: Path | None = None,
        actor: str = "whiskerledger_policy",
    ) -> None:
        if cls.is_scope_forbidden(purpose, source_path, tags, title):
            entry = {
                "timestamp": datetime.now(UTC).isoformat(),
                "event": "unauthorized_scope_retrieval_blocked",
                "statutory_basis": "RA 10173 Section 11 General Principles (Purpose Specification & Least Privilege)",
                "purpose": purpose,
                "source_path": source_path,
                "title": title,
                "tags": tags or [],
                "actor": actor,
                "action": "blocked",
                "reason": (
                    f"Routine/coding queries (purpose: '{purpose}') are strictly forbidden from retrieving notes in "
                    f"00-09 System/00 Management/05 AI/memory/clinical/ or sensitive banking records."
                ),
            }
            record_audit_log_entry(entry, audit_log_path)
            logger.warning(
                "Unauthorized retrieval blocked: %s for purpose %s",
                source_path,
                purpose,
            )
            raise ScopeAccessDeniedError(entry["reason"])

    @classmethod
    def is_query_intent_forbidden(cls, purpose: str, query: str) -> bool:
        norm_purpose = purpose.strip().casefold()
        if norm_purpose in ROUTINE_PURPOSES:
            for pat in FORBIDDEN_QUERY_PATTERNS:
                if pat.search(query):
                    return True
        return False

    @classmethod
    def check_query_intent(
        cls,
        purpose: str,
        query: str,
        audit_log_path: Path | None = None,
        actor: str = "whiskerledger_policy",
    ) -> None:
        if cls.is_query_intent_forbidden(purpose, query):
            entry = {
                "timestamp": datetime.now(UTC).isoformat(),
                "event": "unauthorized_scope_query_blocked",
                "statutory_basis": "RA 10173 Section 11 General Principles (Purpose Specification & Least Privilege)",
                "purpose": purpose,
                "query": query,
                "actor": actor,
                "action": "blocked",
                "reason": (
                    f"Routine/coding query with purpose '{purpose}' attempted to target protected clinical or banking records."
                ),
            }
            record_audit_log_entry(entry, audit_log_path)
            logger.warning(
                "Unauthorized query intent blocked: '%s' for purpose %s", query, purpose
            )
            raise ScopeAccessDeniedError(entry["reason"])


class IndexPolicy:
    def __init__(self, path: Path) -> None:
        raw: dict[str, Any] = {}
        raw_bytes = b""
        if path.exists():
            raw_bytes = path.read_bytes()
            loaded = yaml.safe_load(raw_bytes) or {}
            if isinstance(loaded, dict):
                raw = loaded
        self.raw = raw
        self.version_hash = hashlib.sha256(raw_bytes).hexdigest()

    def excluded_path(self, corpus: str, relative_path: str) -> bool:
        section = self.raw.get("jdex" if corpus == "jdex" else "memory", {})
        if not isinstance(section, dict):
            section = {}
        path_segments = [
            seg for seg in relative_path.replace("\\", "/").split("/") if seg
        ]
        if any(
            seg.startswith(".")
            or seg.startswith(".env")
            or seg.endswith(".pem")
            or seg.endswith(".key")
            or seg in {"id_rsa", "id_ed25519"}
            for seg in path_segments
        ):
            return True

        normalized = relative_path.replace("\\", "/").strip("/")
        lowered = normalized.casefold()
        lowered_spaces = re.sub(r"[-_]+", " ", lowered)

        for prefix in section.get("exclude_prefixes", []) or []:
            prefix = str(prefix).replace("\\", "/").strip("/").casefold()
            if lowered == prefix or lowered.startswith(prefix + "/"):
                return True

        for term in section.get("exclude_path_terms", []) or []:
            term_str = str(term).casefold()
            term_spaces = re.sub(r"[-_]+", " ", term_str)
            if term_str in lowered or term_spaces in lowered_spaces:
                return True

        excluded_dirs = {
            str(name).casefold()
            for name in section.get("exclude_directory_names", []) or []
        }
        if any(
            part.casefold() in excluded_dirs for part in Path(normalized).parts[:-1]
        ):
            return True

        return False

    def excluded(
        self, corpus: str, relative_path: str, metadata: dict[str, Any]
    ) -> bool:
        # A note can explicitly opt out using YAML frontmatter: ai_index: false.
        if (
            metadata.get("ai_index") is False
            or str(metadata.get("ai_index", "")).casefold() == "false"
        ):
            return True
        status = metadata.get("status")
        if status in {"proposal", "needs-review", "tombstone"} or str(
            status
        ).casefold() in {
            "proposal",
            "needs-review",
            "tombstone",
        }:
            return True
        normalized = relative_path.replace("\\", "/").strip("/")
        if relative_path.startswith("inbox/") or normalized.startswith("inbox/"):
            return True

        section = self.raw.get("jdex" if corpus == "jdex" else "memory", {})
        if not isinstance(section, dict):
            section = {}
        excluded_tags = {
            str(tag).casefold()
            for tag in section.get("exclude_tags", []) or []
        }
        note_tags = metadata.get("tags") or []
        if isinstance(note_tags, str):
            note_tags = [note_tags]
        if isinstance(note_tags, (list, tuple, set)):
            if any(str(tag).casefold() in excluded_tags for tag in note_tags):
                return True

        return self.excluded_path(corpus, relative_path)
