"""Unit tests for BidirectionalRedactor PII redaction engine."""

from __future__ import annotations

import json
import re

from whisker import BidirectionalRedactor


def test_plain_text_round_trip() -> None:
    """Verify round-trip token replacement and restitution across plain text."""
    redactor = BidirectionalRedactor(
        custom_entities={"Jeremy Vien G. Arriola": "USER_GOV_NAME"}
    )
    original_text = (
        "Developer Jeremy Vien G. Arriola reported that node 10.0.0.204 and mesh node 100.86.0.15 "
        "can be reached at whinyaan@gmail.com or via phone +63 917 123 4567. "
        "Public DNS 8.8.8.8 remains external."
    )
    redacted_text, context = redactor.redact(original_text)

    assert "Jeremy Vien G. Arriola" not in redacted_text
    assert "10.0.0.204" not in redacted_text
    assert "100.86.0.15" not in redacted_text
    assert "whinyaan@gmail.com" not in redacted_text
    assert "+63 917 123 4567" not in redacted_text
    assert "8.8.8.8" in redacted_text

    assert "VAR_USER_GOV_NAME_001" in redacted_text
    assert "VAR_LAN_IP_001" in redacted_text
    assert "VAR_LAN_IP_002" in redacted_text
    assert "VAR_USER_EMAIL_001" in redacted_text
    assert "VAR_PHONE_NUM_001" in redacted_text

    assert context["VAR_USER_GOV_NAME_001"] == "Jeremy Vien G. Arriola"
    assert context["VAR_LAN_IP_001"] == "10.0.0.204"
    assert context["VAR_LAN_IP_002"] == "100.86.0.15"
    assert context["VAR_USER_EMAIL_001"] == "whinyaan@gmail.com"
    assert context["VAR_PHONE_NUM_001"] == "+63 917 123 4567"

    restored_text = redactor.restore(redacted_text, context)
    assert restored_text == original_text


def test_alphanumeric_tokens_no_brackets() -> None:
    """Verify surrogate tokens are strictly alphanumeric identifiers with underscores and NEVER contain brackets."""
    redactor = BidirectionalRedactor(
        custom_entities={
            "Client Corporation": "CLIENT_NAME",
            "Project Secret": "CONFIDENTIAL",
        }
    )
    sample_text = (
        "Client Corporation initiated Project Secret with contact user@example.org "
        "on subnet 10.0.0.0/24 calling 09171234567."
    )
    redacted_text, context = redactor.redact(sample_text)

    assert "[" not in redacted_text
    assert "]" not in redacted_text

    for token in context:
        assert "[" not in token
        assert "]" not in token
        assert re.match(r"^VAR_[A-Z0-9_]+$", token) is not None

    for token in redactor.mapping:
        assert "[" not in token
        assert "]" not in token
        assert re.match(r"^VAR_[A-Z0-9_]+$", token) is not None


def test_latex_document_round_trip() -> None:
    """Verify lossless round-trip across XeLaTeX documents without syntax corruption."""
    redactor = BidirectionalRedactor(
        custom_entities={"Jeremy Vien G. Arriola": "USER_GOV_NAME"}
    )
    latex_document = r"""\documentclass[11pt,a4paper]{article}
\usepackage{fontspec}
\usepackage{hyperref}

\title{System Architecture and Security Dossier}
\author{Jeremy Vien G. Arriola}
\date{2026-11-08}

\begin{document}
\maketitle

\section{Network Topology and Node Endpoints}
The central workstation is situated at \texttt{10.0.0.204} with NetBird mesh assigned to \texttt{100.86.0.15}.
For administrative incidents, contact \href{mailto:whinyaan@gmail.com}{\texttt{whinyaan@gmail.com}}
or dial direct mobile dispatch at \textbf{+63 917 123 4567}.

\begin{equation}
    \Delta f(x) = \sum_{i=1}^{n} \lambda_i x_i + \text{LAN}_{\text{safe}}
\end{equation}

Public fallback nameservers are resolved at \texttt{1.1.1.1}.
\end{document}"""

    redacted_latex, context = redactor.redact(latex_document)

    assert (
        "[" not in redacted_latex or r"\documentclass[11pt,a4paper]" in redacted_latex
    )
    assert "Jeremy Vien G. Arriola" not in redacted_latex
    assert "10.0.0.204" not in redacted_latex
    assert "whinyaan@gmail.com" not in redacted_latex
    assert "+63 917 123 4567" not in redacted_latex
    assert "1.1.1.1" in redacted_latex

    assert "VAR_USER_GOV_NAME_001" in redacted_latex
    assert "VAR_LAN_IP_001" in redacted_latex
    assert "VAR_USER_EMAIL_001" in redacted_latex
    assert "VAR_PHONE_NUM_001" in redacted_latex

    restored_latex = redactor.restore(redacted_latex, context)
    assert restored_latex == latex_document


def test_json_document_round_trip() -> None:
    """Verify lossless round-trip across serialized JSON payloads and strict json.loads/dumps parsing."""
    redactor = BidirectionalRedactor(
        custom_entities={"Jeremy Vien G. Arriola": "USER_GOV_NAME"}
    )
    original_data = {
        "operator": {
            "name": "Jeremy Vien G. Arriola",
            "email": "whinyaan@gmail.com",
            "phone": "+63 917 123 4567",
        },
        "infrastructure": {
            "gateway": "10.0.0.1",
            "internal_subnet": "10.0.0.0/24",
            "mesh_vpn": "100.86.0.0/16",
            "public_dns": "8.8.8.8",
        },
        "flags": {"verified": True, "attempts": 3},
    }

    json_raw = json.dumps(original_data, indent=2)
    redacted_json, context = redactor.redact(json_raw)

    parsed_redacted = json.loads(redacted_json)
    assert parsed_redacted["operator"]["name"] == "VAR_USER_GOV_NAME_001"
    assert parsed_redacted["operator"]["email"] == "VAR_USER_EMAIL_001"
    assert parsed_redacted["operator"]["phone"] == "VAR_PHONE_NUM_001"
    assert parsed_redacted["infrastructure"]["gateway"] == "VAR_LAN_IP_001"
    assert parsed_redacted["infrastructure"]["internal_subnet"] == "VAR_LAN_IP_002"
    assert parsed_redacted["infrastructure"]["mesh_vpn"] == "VAR_LAN_IP_003"
    assert parsed_redacted["infrastructure"]["public_dns"] == "8.8.8.8"

    restored_json = redactor.restore(redacted_json, context)
    assert restored_json == json_raw
    assert json.loads(restored_json) == original_data


def test_lan_ipv4_detection_and_cidr() -> None:
    """Verify LAN IPv4 detection handles RFC 1918, CGNAT/NetBird mesh, and excludes public IPs and semver."""
    redactor = BidirectionalRedactor()
    text = (
        "Private IPs: 10.0.0.1, 10.0.0.0/24, 192.168.1.50, 172.16.0.10, 100.86.0.15, 100.86.0.0/16. "
        "Public IPs: 8.8.8.8, 208.67.222.222. "
        "Non-IP numbers: version 0.1.0, release 1.0.0, date 2026-11-08."
    )
    redacted, context = redactor.redact(text)

    assert "10.0.0.1" not in redacted
    assert "10.0.0.0/24" not in redacted
    assert "192.168.1.50" not in redacted
    assert "172.16.0.10" not in redacted
    assert "100.86.0.15" not in redacted
    assert "100.86.0.0/16" not in redacted

    assert "8.8.8.8" in redacted
    assert "208.67.222.222" in redacted
    assert "0.1.0" in redacted
    assert "1.0.0" in redacted
    assert "2026-11-08" in redacted

    restored = redactor.restore(redacted, context)
    assert restored == text


def test_phone_number_formats() -> None:
    """Verify redaction across Philippine mobile, landline, and international phone formats."""
    redactor = BidirectionalRedactor()
    phones = [
        "+639171234567",
        "+63 917 123 4567",
        "+63-917-123-4567",
        "09171234567",
        "0917-123-4567",
        "0917 123 4567",
        "(0917) 123-4567",
        "(+63) 917-123-4567",
        "02-8123-4567",
        "+1 (555) 123-4567",
        "+44 20 7946 0958",
    ]
    text = "Directory:\n" + "\n".join(f"- Phone: {p}" for p in phones)
    redacted, context = redactor.redact(text)

    for p in phones:
        assert p not in redacted

    assert len(context) == len(phones)
    for token in context:
        assert token.startswith("VAR_PHONE_NUM_")

    restored = redactor.restore(redacted, context)
    assert restored == text


def test_email_redaction() -> None:
    """Verify redaction across varied email formats."""
    redactor = BidirectionalRedactor()
    emails = [
        "whinyaan@gmail.com",
        "first.middle.last@subdomain.example.org",
        "ops+tag123@enterprise.co.uk",
    ]
    text = f"Contact us at {emails[0]}, {emails[1]}, or {emails[2]}."
    redacted, context = redactor.redact(text)

    for e in emails:
        assert e not in redacted

    restored = redactor.restore(redacted, context)
    assert restored == text


def test_custom_entity_precedence_and_overlapping() -> None:
    """Verify longer custom entities take precedence over substrings and avoid partial corruption."""
    redactor = BidirectionalRedactor()
    redactor.register_entity("Klik-A-Snap Photography Services", category="CLIENT_FULL")
    redactor.register_entity("Klik-A-Snap", category="CLIENT_SHORT")
    redactor.register_entity("SnapID", category="PRODUCT")

    text = "Contract with Klik-A-Snap Photography Services regarding Klik-A-Snap deployment of SnapID platform."
    redacted, context = redactor.redact(text)

    assert "Klik-A-Snap Photography Services" not in redacted
    assert "VAR_CLIENT_FULL_001" in redacted
    assert "VAR_CLIENT_SHORT_001" in redacted
    assert "VAR_PRODUCT_001" in redacted

    restored = redactor.restore(redacted, context)
    assert restored == text


def test_idempotency_of_redaction_and_restoration() -> None:
    """Verify redact and restore operations are strictly idempotent."""
    redactor = BidirectionalRedactor(
        custom_entities={"Jeremy Vien G. Arriola": "USER_GOV_NAME"}
    )
    original = (
        "Hello Jeremy Vien G. Arriola, ping 10.0.0.1 or email whinyaan@gmail.com."
    )

    redacted_1, ctx_1 = redactor.redact(original)
    redacted_2, ctx_2 = redactor.redact(redacted_1)

    assert redacted_1 == redacted_2
    assert ctx_2 == {}

    restored_1 = redactor.restore(redacted_1, ctx_1)
    restored_2 = redactor.restore(restored_1, ctx_1)

    assert restored_1 == original
    assert restored_2 == original


def test_unknown_token_handling() -> None:
    """Verify unknown surrogate tokens in text are preserved without raising errors."""
    redactor = BidirectionalRedactor()
    text_with_unknown = "System output with VAR_UNKNOWN_TOKEN_999 and VAR_EXTERNAL_001 remaining untouched."

    restored_empty_ctx = redactor.restore(text_with_unknown, {})
    assert restored_empty_ctx == text_with_unknown

    restored_nonmatching_ctx = redactor.restore(
        text_with_unknown, {"VAR_DIFFERENT_001": "other"}
    )
    assert restored_nonmatching_ctx == text_with_unknown


def test_context_orientation_and_default_behavior() -> None:
    """Verify restore handles {token: entity}, inverted {entity: token}, and context=None (internal)."""
    redactor = BidirectionalRedactor(
        custom_entities={"Jeremy Vien G. Arriola": "USER_GOV_NAME"}
    )
    text = "Operator Jeremy Vien G. Arriola active."
    redacted, ctx = redactor.redact(text)

    # 1. Standard {token: entity}
    assert redactor.restore(redacted, ctx) == text

    # 2. Inverted {entity: token}
    inverted_ctx = {v: k for k, v in ctx.items()}
    assert redactor.restore(redacted, inverted_ctx) == text

    # 3. Internal state context=None
    assert redactor.restore(redacted) == text


def test_edge_cases() -> None:
    """Verify edge cases: empty strings, no sensitive data, reset."""
    redactor = BidirectionalRedactor()

    # Empty string
    assert redactor.redact("") == ("", {})
    assert redactor.restore("") == ""

    # No sensitive entities
    clean_text = "Standard log line without any credentials or identities."
    redacted, ctx = redactor.redact(clean_text)
    assert redacted == clean_text
    assert ctx == {}
    assert redactor.restore(redacted, ctx) == clean_text

    # Multiple identical entities in single text
    repeat_text = "Contact 10.0.0.1 or 10.0.0.1 twice."
    redacted_repeat, ctx_repeat = redactor.redact(repeat_text)
    assert redacted_repeat == "Contact VAR_LAN_IP_001 or VAR_LAN_IP_001 twice."
    assert redactor.restore(redacted_repeat, ctx_repeat) == repeat_text

    # Reset
    redactor.reset()
    assert len(redactor.mapping) == 0
    assert len(redactor.context) == 0


def test_epoch_timestamp_preservation_and_secret_redaction() -> None:
    """Verify numeric epoch timestamps are not corrupted by phone regex, and API secrets are scrubbed."""
    redactor = BidirectionalRedactor()

    # Epoch timestamp in free text must remain intact
    epoch_text = "Event occurred at ts 1709123456789 and completed at 1709123459999"
    redacted_epoch, ctx_epoch = redactor.redact(epoch_text)
    assert redacted_epoch == epoch_text
    assert ctx_epoch == {}
    assert redactor.restore(redacted_epoch, ctx_epoch) == epoch_text

    # Mixed text containing epoch timestamp, phone numbers, and secrets
    mixed_text = (
        "ts 1709123456789 operator +63 917 123 4567 deployed with key "
        "sk-proj-abc123456789012345678901234 and AWS AKIAIOSFODNN7EXAMPLE "
        "and header Bearer mysecrettoken1234567890"
    )
    redacted, ctx = redactor.redact(mixed_text)
    assert "1709123456789" in redacted
    assert "sk-proj-abc123456789012345678901234" not in redacted
    assert "AKIAIOSFODNN7EXAMPLE" not in redacted
    assert "Bearer mysecrettoken1234567890" not in redacted
    assert "+63 917 123 4567" not in redacted
    assert "VAR_PHONE_NUM_" in redacted
    assert "VAR_API_SECRET_" in redacted

    # Lossless round-trip
    restored = redactor.restore(redacted, ctx)
    assert restored == mixed_text
