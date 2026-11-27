"""Bidirectional PII redaction engine with alphanumeric surrogate tokens for LaTeX and JSON safety."""

from __future__ import annotations

import hashlib
import ipaddress
import json
import logging
import os
import re
import unicodedata
from collections import defaultdict
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, Self

logger = logging.getLogger(__name__)

DEFAULT_PRIVACY_AUDIT_LOG = Path("docs/dev/ai/audit/privacy-audit-log.jsonl")

DEFAULT_LAN_NETWORKS: tuple[ipaddress.IPv4Network, ...] = (
    ipaddress.IPv4Network("10.0.0.0/8"),
    ipaddress.IPv4Network("172.16.0.0/12"),
    ipaddress.IPv4Network("192.168.0.0/16"),
    ipaddress.IPv4Network("100.64.0.0/10"),
    ipaddress.IPv4Network("127.0.0.0/8"),
    ipaddress.IPv4Network("169.254.0.0/16"),
)

IPV4_PATTERN: re.Pattern[str] = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])\.){3}(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])(?:\/(?:3[0-2]|[12]?[0-9]))?\b"
)

EMAIL_PATTERN: re.Pattern[str] = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

PHONE_PATTERN: re.Pattern[str] = re.compile(
    r"(?<!\d)(?:(?:\+63|0063|\(\+63\))[\s.-]?(?:\(0\))?9\d{2}[\s.-]?\d{3}[\s.-]?\d{4}\b|09\d{2}[\s.-]?\d{3}[\s.-]?\d{4}\b|\(09\d{2}\)[\s.-]?\d{3}[\s.-]?\d{4}\b|(?:\+63|0063|\(\+63\))[\s.-]?(?:\(0\))?[2-8]\d?[\s.-]?\d{3,4}[\s.-]?\d{4}\b|(?:\(0[2-8]\d?\)[\s.-]?|0[2-8]\d?[\s.-])\d{3,4}[\s.-]?\d{4}\b|\+[1-9]\d{0,2}[\s.-]?(?:\(\d{1,4}\)[\s.-]?|\d{1,4}[\s.-]?){1,3}\d{3,4}\b)"
)

SECRET_PATTERN: re.Pattern[str] = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|ASIA[0-9A-Z]{16}|gh[opsr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,}|glpat-[A-Za-z0-9_-]{20,}|xox[baprs]-[A-Za-z0-9_-]{20,}|[0-9a-fA-F]{64}|eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+|(?i:bearer\s+[A-Za-z0-9._~+/-]{16,}))\b|(?<![A-Za-z0-9/+=])[A-Za-z0-9/+=]{40}(?![A-Za-z0-9/+=])"
)

CATEGORY_ALIASES: dict[str, str] = {
    "EMAIL": "USER_EMAIL",
    "USER_EMAIL": "USER_EMAIL",
    "IP": "LAN_IP",
    "LAN_IP": "LAN_IP",
    "PHONE": "PHONE_NUM",
    "PHONE_NUM": "PHONE_NUM",
    "NAME": "USER_GOV_NAME",
    "GOV_NAME": "USER_GOV_NAME",
    "USER_GOV_NAME": "USER_GOV_NAME",
    "SECRET": "API_SECRET",
    "API_SECRET": "API_SECRET",
}

HOMOGLYPH_MAP: dict[str, str] = {
    "а": "a", "с": "c", "е": "e", "о": "o", "р": "p", "ѕ": "s", "х": "x", "у": "y", "і": "i", "ј": "j", "ԛ": "q", "ԁ": "d", "ԝ": "w",
    "А": "A", "В": "B", "С": "C", "Е": "E", "Н": "H", "І": "I", "Ј": "J", "К": "K", "М": "M", "О": "O", "Р": "P", "Ѕ": "S", "Т": "T", "Х": "X", "Ү": "Y", "Ԛ": "Q", "Ԝ": "W",
    "α": "a", "β": "b", "γ": "y", "ε": "e", "ι": "i", "κ": "k", "ν": "v", "ο": "o", "ρ": "p", "τ": "t", "υ": "u", "χ": "x", "ω": "w",
    "Α": "A", "Β": "B", "Γ": "r", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I", "Κ": "K", "Μ": "M", "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T", "Υ": "Y", "Χ": "X",
}

ZERO_WIDTH_CHARS: frozenset[str] = frozenset({
    "​", "‌", "‍", "‎", "‏", "﻿", "⁠",
    "‪", "‫", "‬", "‭", "‮", "­",
})


def _build_shadow_mapping(text: str) -> tuple[str, list[int]]:
    """Build normalized shadow string and index mapping back to original text."""
    norm_chars: list[str] = []
    orig_indices: list[int] = []
    for idx, char in enumerate(text):
        if char in ZERO_WIDTH_CHARS:
            continue
        mapped = HOMOGLYPH_MAP.get(char, char)
        decomposed = unicodedata.normalize("NFKD", mapped)
        for dchar in decomposed:
            norm_chars.append(dchar)
            orig_indices.append(idx)
    return "".join(norm_chars), orig_indices


def is_lan_ipv4(
    candidate: str, networks: tuple[ipaddress.IPv4Network, ...] = DEFAULT_LAN_NETWORKS
) -> bool:
    """
    Determine whether an IPv4 address or CIDR subnet belongs to a local or private network.

    Args:
    - candidate (`str`): IPv4 address or CIDR notation string.
    - networks (`tuple[ipaddress.IPv4Network, ...]`, optional): Tuple of allowed LAN/mesh networks. Defaults to `DEFAULT_LAN_NETWORKS`.

    Returns:
    `bool`: True if the candidate is contained within any private or LAN network range, False otherwise.
    """
    try:
        if "/" in candidate:
            net = ipaddress.IPv4Network(candidate, strict=False)
            return any(net.subnet_of(lan) for lan in networks)
        addr = ipaddress.IPv4Address(candidate)
        return any(addr in lan for lan in networks)
    except ValueError:
        return False


def normalize_category(category: str) -> str:
    """
    Normalize category string to uppercase alphanumeric identifier with underscores.

    Args:
    - category (`str`): Raw category name or token prefix.

    Returns:
    `str`: Cleaned category name conforming to programming identifier standards.
    """
    cleaned = category.strip()
    cleaned = cleaned.removeprefix("VAR_")
    upper = re.sub(r"[^A-Za-z0-9]+", "_", cleaned).strip("_").upper()
    return CATEGORY_ALIASES.get(upper, upper or "CUSTOM")


class BidirectionalRedactor:
    """
    Bidirectional PII redaction engine replacing sensitive entities with alphanumeric surrogate tokens.

    Ensures zero bracketed surrogate tokens (`[...]`) to maintain compatibility with LaTeX compilers (XeLaTeX) and JSON schema validators.
    Maintains a bidirectional mapping between raw sensitive entities and surrogate tokens, supporting lossless round-trip restitution.
    """

    def __init__(
        self,
        custom_entities: dict[str, Any] | list[Any] | None = None,
        *,
        redact_emails: bool = True,
        redact_lan_ips: bool = True,
        redact_phones: bool = True,
        redact_secrets: bool = True,
        custom_lan_networks: list[str] | tuple[str, ...] | None = None,
    ) -> None:
        """
        Initialize the BidirectionalRedactor engine.

        Args:
        - custom_entities (`dict[str, Any] | list[Any]`, optional): Initial dictionary or list of custom entities to redact.
        - redact_emails (`bool`, optional): Whether to detect and redact email addresses. Defaults to `True`.
        - redact_lan_ips (`bool`, optional): Whether to detect and redact LAN/mesh IPv4 addresses. Defaults to `True`.
        - redact_phones (`bool`, optional): Whether to detect and redact phone numbers. Defaults to `True`.
        - custom_lan_networks (`list[str] | tuple[str, ...]`, optional): Custom list of IPv4 subnets considered LAN/private.
        """
        self.redact_emails = redact_emails
        self.redact_lan_ips = redact_lan_ips
        self.redact_phones = redact_phones
        self.redact_secrets = redact_secrets
        self._raw_to_token: dict[str, str] = {}
        self._token_to_raw: dict[str, str] = {}
        self._counters: dict[str, int] = defaultdict(lambda: 1)
        self._custom_entities: list[tuple[str, str, bool]] = []

        if custom_lan_networks:
            self._lan_networks: tuple[ipaddress.IPv4Network, ...] = tuple(
                ipaddress.IPv4Network(n, strict=False) for n in custom_lan_networks
            )
        else:
            self._lan_networks = DEFAULT_LAN_NETWORKS

        if custom_entities:
            if isinstance(custom_entities, dict):
                for k, v in custom_entities.items():
                    if isinstance(v, (list, tuple, set)):
                        for item in v:
                            self.register_entity(str(item), category=str(k))
                    elif isinstance(v, str):
                        if v.isupper() or v.startswith("VAR_") or v in CATEGORY_ALIASES:
                            self.register_entity(str(k), category=v)
                        elif (
                            k.isupper() or k.startswith("VAR_") or k in CATEGORY_ALIASES
                        ):
                            self.register_entity(str(v), category=k)
                        else:
                            self.register_entity(str(k), category=v)
            elif isinstance(custom_entities, (list, tuple)):
                for item in custom_entities:
                    if isinstance(item, tuple) and len(item) == 2:
                        self.register_entity(str(item[0]), category=str(item[1]))
                    elif isinstance(item, str):
                        self.register_entity(item, category="CUSTOM")

    @property
    def mapping(self) -> dict[str, str]:
        """Return a copy of the token-to-raw mapping dictionary."""
        return dict(self._token_to_raw)

    @property
    def context(self) -> dict[str, str]:
        """Return a copy of the token-to-raw context dictionary."""
        return dict(self._token_to_raw)

    @property
    def reverse_mapping(self) -> dict[str, str]:
        """Return a copy of the raw-to-token mapping dictionary."""
        return dict(self._raw_to_token)

    def _generate_token(self, category: str, text: str = "") -> str:
        """Generate next sequential alphanumeric surrogate token for given category."""
        while True:
            idx = self._counters[category]
            self._counters[category] += 1
            token = f"VAR_{category}_{idx:03d}"
            if text and token in text:
                continue
            return token

    def register_entity(
        self,
        value: str,
        category: str = "CUSTOM",
        *,
        case_sensitive: bool = True,
    ) -> str:
        """
        Register a sensitive term or entity for redaction.

        Args:
        - value (`str`): Sensitive entity text to match and redact.
        - category (`str`, optional): Category descriptor for surrogate token prefix. Defaults to `CUSTOM`.
        - case_sensitive (`bool`, optional): Whether matching is case-sensitive. Defaults to `True`.

        Returns:
        `str`: The surrogate token allocated for this entity.
        """
        norm_cat = normalize_category(category)
        if value not in self._raw_to_token:
            token = self._generate_token(norm_cat)
            self._raw_to_token[value] = token
            self._token_to_raw[token] = value
        else:
            token = self._raw_to_token[value]

        entry = (value, norm_cat, case_sensitive)
        if entry not in self._custom_entities:
            self._custom_entities.append(entry)
        return token

    def register_term(
        self, value: str, category: str = "CUSTOM", *, case_sensitive: bool = True
    ) -> str:
        """Alias for register_entity."""
        return self.register_entity(
            value, category=category, case_sensitive=case_sensitive
        )

    def add_custom_entity(
        self, value: str, category: str = "CUSTOM", *, case_sensitive: bool = True
    ) -> str:
        """Alias for register_entity."""
        return self.register_entity(
            value, category=category, case_sensitive=case_sensitive
        )

    def unregister_entity(self, value: str) -> bool:
        """
        Unregister a previously registered sensitive entity from memory.
        Removes it from _custom_entities and mapping dictionaries.
        Returns True if entity was found and removed, False otherwise.
        """
        removed = False
        self._custom_entities = [
            entry for entry in self._custom_entities if entry[0] != value
        ]
        if value in self._raw_to_token:
            token = self._raw_to_token.pop(value)
            self._token_to_raw.pop(token, None)
            removed = True
        return removed

    def unregister_term(self, value: str) -> bool:
        """Alias for unregister_entity."""
        return self.unregister_entity(value)

    def unregister_pattern(self, pattern: str) -> bool:
        """Alias for unregister_entity."""
        return self.unregister_entity(pattern)

    def reset(self) -> None:
        """Reset internal surrogate mappings and counters."""
        self._raw_to_token.clear()
        self._token_to_raw.clear()
        self._counters.clear()
        self._custom_entities.clear()

    def redact(self, text: str) -> tuple[str, dict[str, str]]:
        """
        Redact sensitive entities from text and replace with alphanumeric surrogate tokens.

        Args:
        - text (`str`): Input string containing sensitive entities.

        Returns:
        `tuple[str, dict[str, str]]`: Tuple of (redacted_text, context_dict).
        """
        if not text:
            return "", {}

        candidates: list[tuple[int, int, str, str]] = []
        shadow_text, orig_indices = _build_shadow_mapping(text)

        for term, cat, case_sens in self._custom_entities:
            if not term:
                continue
            flags = 0 if case_sens else re.IGNORECASE
            prefix = r"\b" if term[0].isalnum() else ""
            suffix = r"\b" if term[-1].isalnum() else ""
            pattern = re.compile(prefix + re.escape(term) + suffix, flags=flags)
            for m in pattern.finditer(text):
                candidates.append((m.start(), m.end(), m.group(0), cat))
            if shadow_text:
                norm_term, _ = _build_shadow_mapping(term)
                if norm_term and norm_term != term:
                    norm_pattern = re.compile(prefix + re.escape(norm_term) + suffix, flags=flags)
                    for m in norm_pattern.finditer(shadow_text):
                        c_start = orig_indices[m.start()]
                        c_end = orig_indices[m.end() - 1] + 1
                        candidates.append((c_start, c_end, text[c_start:c_end], cat))

        if self.redact_emails:
            for m in EMAIL_PATTERN.finditer(text):
                candidates.append((m.start(), m.end(), m.group(0), "USER_EMAIL"))
            if shadow_text:
                for m in EMAIL_PATTERN.finditer(shadow_text):
                    c_start = orig_indices[m.start()]
                    c_end = orig_indices[m.end() - 1] + 1
                    candidates.append((c_start, c_end, text[c_start:c_end], "USER_EMAIL"))

        if self.redact_lan_ips:
            for m in IPV4_PATTERN.finditer(text):
                ip_cand = m.group(0)
                if is_lan_ipv4(ip_cand, self._lan_networks):
                    candidates.append((m.start(), m.end(), ip_cand, "LAN_IP"))
            if shadow_text:
                for m in IPV4_PATTERN.finditer(shadow_text):
                    if is_lan_ipv4(m.group(0), self._lan_networks):
                        c_start = orig_indices[m.start()]
                        c_end = orig_indices[m.end() - 1] + 1
                        candidates.append((c_start, c_end, text[c_start:c_end], "LAN_IP"))

        if self.redact_phones:
            for m in PHONE_PATTERN.finditer(text):
                candidates.append((m.start(), m.end(), m.group(0), "PHONE_NUM"))
            if shadow_text:
                for m in PHONE_PATTERN.finditer(shadow_text):
                    c_start = orig_indices[m.start()]
                    c_end = orig_indices[m.end() - 1] + 1
                    candidates.append((c_start, c_end, text[c_start:c_end], "PHONE_NUM"))

        if self.redact_secrets:
            for m in SECRET_PATTERN.finditer(text):
                candidates.append((m.start(), m.end(), m.group(0), "API_SECRET"))
            if shadow_text:
                for m in SECRET_PATTERN.finditer(shadow_text):
                    c_start = orig_indices[m.start()]
                    c_end = orig_indices[m.end() - 1] + 1
                    candidates.append((c_start, c_end, text[c_start:c_end], "API_SECRET"))

        candidates.sort(key=lambda c: (-(c[1] - c[0]), c[0]))

        selected: list[tuple[int, int, str, str]] = []
        for cand_item in candidates:
            c_start, c_end, _, _ = cand_item
            overlap = False
            for s_sel, e_sel, _, _ in selected:
                if not (c_end <= s_sel or e_sel <= c_start):
                    overlap = True
                    break
            if not overlap:
                selected.append(cand_item)

        selected.sort(key=lambda c: c[0])

        result_parts: list[str] = []
        context_dict: dict[str, str] = {}
        last_idx = 0

        for match_start, match_end, raw_str, category in selected:
            result_parts.append(text[last_idx:match_start])

            token: str | None = self._raw_to_token.get(raw_str)
            if token is not None:
                text_without_match = text[:match_start] + text[match_end:]
                if re.search(r"\b" + re.escape(token) + r"\b", text_without_match):
                    self._token_to_raw.pop(token, None)
                    token = None

            if token is None:
                norm_cat = normalize_category(category)
                token = self._generate_token(norm_cat, text=text)
                self._raw_to_token[raw_str] = token
                self._token_to_raw[token] = raw_str

            result_parts.append(token)
            context_dict[token] = raw_str
            last_idx = match_end

        result_parts.append(text[last_idx:])
        redacted_text = "".join(result_parts)
        return redacted_text, context_dict

    def restore(self, text: str, context: dict[str, str] | None = None) -> str:
        """
        Restore surrogate tokens back into original sensitive entities.

        Args:
        - text (`str`): Redacted text containing surrogate tokens.
        - context (`dict[str, str]`, optional): Token-to-entity mapping dictionary. Defaults to internal mapping.

        Returns:
        `str`: Restored text with sensitive entities reconstituted.
        """
        if not text:
            return ""

        lookup: dict[str, str]
        if context is None:
            lookup = dict(self._token_to_raw)
        else:
            if not context:
                return text
            has_token_keys = any(re.match(r"^VAR_[A-Za-z0-9_]+$", k) for k in context)
            has_token_vals = any(
                re.match(r"^VAR_[A-Za-z0-9_]+$", v)
                for v in context.values()
                if isinstance(v, str)
            )
            if not has_token_keys and has_token_vals:
                lookup = {v: k for k, v in context.items() if isinstance(v, str)}
            else:
                lookup = dict(context)

        if not lookup:
            return text

        sorted_tokens = sorted(lookup.keys(), key=len, reverse=True)
        pattern_parts = [r"\b" + re.escape(t) + r"\b" for t in sorted_tokens]
        restore_pattern = re.compile("|".join(pattern_parts))

        return restore_pattern.sub(lambda m: lookup[m.group(0)], text)


StrictDataRedactor = BidirectionalRedactor


class System(StrEnum):
    """Tri-system entities whose data must stay isolated from each other."""

    P01 = "P01"  # personal
    K11 = "K11"  # client photography and IDs
    R41 = "R41"  # corporate SME software


OVERRIDE_NAME = "override_until_session_close"


class BoundaryViolation(PermissionError):
    """Raised when access crosses from one tri-system entity to another without an override."""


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


def append_privacy_audit_log(
    entry: dict[str, Any], audit_log_path: Path | None = None
) -> dict[str, Any]:
    resolved = resolve_audit_log_path(audit_log_path)
    try:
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
    except OSError as exc:
        logger.warning("Could not append to privacy audit log: %s", exc)
        return entry


class BoundaryGuard:
    """
    Session-scoped gate for cross-system data access between P01, K11, and R41.

    Same-system access always passes. Cross-system access is refused unless
    `override_until_session_close()` was called on this guard. Leaving the guard's
    `with` block (or calling `close_session()`) drops the override.
    """

    def __init__(self) -> None:
        self._override_active = False
        self.audit_log: list[dict[str, Any]] = []

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close_session()

    @property
    def override_active(self) -> bool:
        """True while the session override is in effect."""
        return self._override_active

    def override_until_session_close(self) -> None:
        """Allow cross-system access for the rest of this session."""
        self._override_active = True

    def close_session(self) -> None:
        """End the session and clear the override."""
        self._override_active = False

    def log_violation(
        self,
        accessor: System,
        owner: System,
        context: str = "",
        operation: str = "cross_system_access",
        audit_log_path: Path | None = None,
    ) -> dict[str, Any]:
        """Record an unauthorized cross-system access attempt."""
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event": "boundary_violation_blocked",
            "statutory_basis": "RA 10173 Section 11 & Multi-Entity Boundary Isolation",
            "accessor": (
                accessor.value if isinstance(accessor, System) else str(accessor)
            ),
            "owner": owner.value if isinstance(owner, System) else str(owner),
            "operation": operation,
            "context": context,
            "action": "blocked",
            "required_token": OVERRIDE_NAME,
            "warning": (
                f"BOUNDARY WARNING: {accessor} is accessing {owner} data. "
                f"Cross-system access is refused without {OVERRIDE_NAME}."
            ),
        }
        self.audit_log.append(entry)
        append_privacy_audit_log(entry, audit_log_path)
        logger.warning(
            "Boundary violation blocked: accessor=%s owner=%s operation=%s context=%s",
            accessor,
            owner,
            operation,
            context,
        )
        return entry

    def check(
        self,
        accessor: System,
        owner: System,
        context: str = "",
        operation: str = "cross_system_access",
        audit_log_path: Path | None = None,
    ) -> None:
        """
        Raise BoundaryViolation when `accessor` reads `owner` data across systems without an override.

        Args:
        - accessor (`System`): System the caller acts for.
        - owner (`System`): System that owns the data being accessed.
        - context (`str`, optional): Descriptive context of the request or target resource.
        - operation (`str`, optional): Type of operation (e.g. 'http_request', 'file_read').
        - audit_log_path (`Path`, optional): Override destination for audit log jsonl.
        """
        if accessor == owner or self._override_active:
            return
        self.log_violation(
            accessor,
            owner,
            context=context,
            operation=operation,
            audit_log_path=audit_log_path,
        )
        raise BoundaryViolation(
            f"BOUNDARY WARNING: {accessor} is accessing {owner} data. "
            f"Cross-system access is refused without {OVERRIDE_NAME}."
        )


def detect_system_from_path(path: str | Path) -> System | None:
    """Detect tri-system entity (P01/K11/R41) from file or directory path."""
    p_str = str(path).replace("\\", "/")
    parts = [part.casefold() for part in Path(p_str).parts]
    lower_str = p_str.casefold()

    for sys_enum in (System.K11, System.R41, System.P01):
        s_val = sys_enum.value.casefold()
        if (
            any(s_val in part for part in parts)
            or f"systems/{s_val}" in lower_str
            or f"/{s_val}/" in lower_str
            or f"/{s_val} " in lower_str
        ):
            return sys_enum
    return None


SENSITIVE_HOST_PREFIXES: tuple[str, ...] = (
    "/etc",
    "/proc",
    "/sys",
    "/dev",
    "/root",
    "/boot",
    "/var",
)


def check_file_boundary(
    file_path: str | Path,
    current_system: System,
    guard: BoundaryGuard,
    audit_log_path: Path | None = None,
) -> None:
    """Verify that reading file_path does not cross system boundaries without an active override."""
    resolved = Path(file_path).resolve()
    resolved_str = str(resolved)
    if any(
        resolved_str == prefix or resolved_str.startswith(f"{prefix}/")
        for prefix in SENSITIVE_HOST_PREFIXES
    ) or any(s in resolved_str for s in ("/.ssh", "/.gnupg", "/.aws")):
        raise BoundaryViolation(f"Access to sensitive host path forbidden: {file_path}")

    target_system = detect_system_from_path(file_path)
    if target_system is not None and target_system != current_system:
        guard.check(
            accessor=current_system,
            owner=target_system,
            context=str(file_path),
            operation="file_read",
            audit_log_path=audit_log_path,
        )


def safe_read_file(
    file_path: str | Path,
    current_system: System,
    guard: BoundaryGuard,
    audit_log_path: Path | None = None,
) -> str:
    """Perform a boundary-checked file read, blocking cross-system reads without an active override."""
    check_file_boundary(file_path, current_system, guard, audit_log_path=audit_log_path)
    return Path(file_path).read_text(encoding="utf-8")
