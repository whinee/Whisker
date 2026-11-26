"""Unit and integration tests for Whisker security: PenTester, Verma rbw secrets, and deadman firewall."""

from __future__ import annotations

import sys
import time
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from whisker.security import (
    DeadmanFirewallManager,
    FirewallHealthCheckFailedError,
    NetworkFenceConfig,
    NetworkFenceManager,
    PenTester,
    PortFloodDetectedError,
    RemoteScanBlockedError,
    SecretNotFoundError,
    SessionKeyManager,
    Severity,
    TargetZone,
    VermaSecretsManager,
)
from whisker.security.fences import (
    DEFAULT_GATEWAY_IP,
    DEFAULT_SESSION_IDLE_TIMEOUT_SECONDS,
    LAN_SUBNET,
    NETBIRD_SUBNET,
    SessionKeyExpiredError,
)

# ==============================================================================
# 1. PenTester Scanner Tests: Mock Endpoints, Rate Limiting, VPS Abuse Guards
# ==============================================================================


def test_pentester_scan_reverse_proxy_misconfigurations() -> None:
    """Verify PenTester detects missing security headers, plain HTTP transport, and exposed admin panels."""
    scanner = PenTester()

    # 1. Scan plain HTTP endpoint
    findings_http = scanner.scan_reverse_proxy(
        "http://lyra-on.top/home", simulated_headers={}
    )
    ids = {f.id for f in findings_http}
    assert "VULN-PROXY-001" in ids  # Plain HTTP
    assert "VULN-HEADER-X_FRAME_OPTIONS" in ids
    assert "VULN-HEADER-CONTENT_SECURITY_POLICY" in ids
    assert "VULN-HEADER-STRICT_TRANSPORT_SECURITY" in ids

    # 2. Scan exposed unauthenticated admin panel
    findings_admin = scanner.scan_reverse_proxy(
        "https://lyra-on.top/admin",
        simulated_headers={"Content-Type": "text/html"},
        simulated_status=200,
    )
    admin_ids = {f.id for f in findings_admin}
    assert "VULN-AUTH-EXPOSED-ADMIN" in admin_ids
    critical_findings = [f for f in findings_admin if f.severity == Severity.CRITICAL]
    assert len(critical_findings) == 1
    assert "Authentik" in critical_findings[0].remediation


def test_pentester_scan_authentik_and_komodo_deployments() -> None:
    """Verify PenTester identifies public WAN exposure for Authentik admin and Komodo Periphery (port 8120)."""
    scanner = PenTester()

    # Authentik public admin test
    auth_findings = scanner.scan_authentik_endpoints(
        "https://015.lyra-on.top",
        exposed_outposts=["komodo-outpost", "backrest-outpost"],
    )
    auth_ids = {f.id for f in auth_findings}
    assert "VULN-AUTHENTIK-PUBLIC-ADMIN" in auth_ids
    assert "VULN-AUTHENTIK-OUTPOST-KOMODO-OUTPOST" in auth_ids

    # Komodo periphery exposed on public WAN test
    komodo_findings = scanner.scan_komodo_deployment(
        "45.114.119.98",
        open_ports=[8120, 8000],
        is_public_wan=True,
    )
    komodo_ids = {f.id for f in komodo_findings}
    assert "VULN-KOMODO-PERIPHERY-EXPOSED" in komodo_ids
    assert "VULN-KOMODO-CORE-PUBLIC" in komodo_ids
    periphery_vuln = next(
        f for f in komodo_findings if f.id == "VULN-KOMODO-PERIPHERY-EXPOSED"
    )
    assert periphery_vuln.severity == Severity.CRITICAL
    assert "deadman" in periphery_vuln.remediation.lower()


def test_pentester_scan_homelab_ports() -> None:
    """Verify non-HTTP homelab ports (22, 445, 2049, 2222, 8005) trigger WAN warnings."""
    scanner = PenTester()
    findings = scanner.scan_homelab_ports(
        "45.114.119.98",
        open_ports=[22, 445, 2049, 2222, 8005, 8015],
        is_public_wan=True,
    )
    port_ids = {f.id for f in findings}
    assert "VULN-PORT-22-EXPOSED" in port_ids
    assert "VULN-PORT-445-EXPOSED" in port_ids
    assert "VULN-PORT-2049-EXPOSED" in port_ids
    assert "VULN-PORT-2222-EXPOSED" in port_ids
    assert "VULN-PORT-8005-EXPOSED" in port_ids
    assert "VULN-PORT-8015-EXPOSED" in port_ids


def test_pentester_network_fences_rate_limiting_lan_and_netbird() -> None:
    """Verify rate-limiting on LAN 10.0.0.0/24 and NetBird 100.86.0.0/16 subnets."""
    config = NetworkFenceConfig(
        lan_rate_limit_per_second=20.0,
        netbird_rate_limit_per_second=20.0,
    )
    fence = NetworkFenceManager(config=config)

    # Classify targets correctly
    assert fence.classify_target("10.0.0.30") == TargetZone.LAN
    assert fence.classify_target("http://10.0.0.3:8006") == TargetZone.LAN
    assert fence.classify_target("100.86.0.15") == TargetZone.NETBIRD
    assert fence.classify_target("https://100.86.0.30:8443") == TargetZone.NETBIRD

    # Test rate-limiting applies delay on rapid consecutive requests
    zone_1, delay_1 = fence.acquire_permission("10.0.0.30")
    assert zone_1 == TargetZone.LAN
    assert delay_1 == 0.0

    zone_2, delay_2 = fence.acquire_permission("10.0.0.30")
    assert zone_2 == TargetZone.LAN
    assert delay_2 > 0.0  # Throttle applied due to rapid consecutive calls
    assert fence.throttled_calls[TargetZone.LAN] == 2

    # Verify NetBird pacing
    nb_zone_1, nb_delay_1 = fence.acquire_permission("100.86.0.15")
    assert nb_zone_1 == TargetZone.NETBIRD
    assert nb_delay_1 == 0.0

    nb_zone_2, nb_delay_2 = fence.acquire_permission("100.86.0.15")
    assert nb_zone_2 == TargetZone.NETBIRD
    assert nb_delay_2 > 0.0
    assert fence.throttled_calls[TargetZone.NETBIRD] == 2


def test_pentester_vps_abuse_guard_throttling() -> None:
    """Verify VPS abuse guards enforce concurrency limits and request throttling."""
    config = NetworkFenceConfig(
        vps_max_concurrency=2,
        vps_request_delay_seconds=0.05,
        vps_hosts=("015", "45.114.119.98", "lyra-on.top"),
    )
    fence = NetworkFenceManager(config=config)

    assert fence.classify_target("https://lyra-on.top/api") == TargetZone.VPS
    assert fence.classify_target("http://45.114.119.98:8120") == TargetZone.VPS
    assert fence.classify_target("015") == TargetZone.VPS

    # Rapid requests to VPS should trigger delay
    zone_1, delay_1 = fence.acquire_permission("https://lyra-on.top/admin")
    assert zone_1 == TargetZone.VPS
    assert delay_1 == 0.0

    zone_2, delay_2 = fence.acquire_permission("https://lyra-on.top/status")
    assert zone_2 == TargetZone.VPS
    assert delay_2 >= 0.04  # Throttled by vps_request_delay_seconds
    assert fence.throttled_calls[TargetZone.VPS] == 2
    assert fence.total_throttle_delay_seconds >= 0.04


# ==============================================================================
# 2. Output Contract Tests: Versioned Markdown & Zero SQLite Writes
# ==============================================================================


def test_pentester_output_contract_markdown_and_stdout(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Assert PenTester emits structured versioned Markdown reports and prints to stdout."""
    scanner = PenTester()
    scanner.scan_reverse_proxy("http://lyra-on.top/admin", simulated_status=200)

    report_file = tmp_path / "pentester-audit-report-v1.0.0.md"
    report_md = scanner.emit_report(
        output_path=report_file, version="1.0.0", to_stdout=True
    )

    # Check stdout emission
    captured = capsys.readouterr()
    assert "# P01.9029.11 PenTester Vulnerability Audit Report - v1.0.0" in captured.out
    assert "Output Contract Invariant" in captured.out
    assert "VULN-AUTH-EXPOSED-ADMIN" in captured.out

    # Check Markdown report file content
    assert report_file.exists()
    content = report_file.read_text(encoding="utf-8")
    assert content == report_md
    assert "| `VULN-AUTH-EXPOSED-ADMIN` | **CRITICAL** |" in content
    assert "Remediation" in content
    assert "10.0.0.0/24" in content
    assert "100.86.0.0/16" in content


def test_pentester_strictly_forbids_sqlite_writes(tmp_path: Path) -> None:
    """Verify PenTester NEVER writes findings to SQLite databases and raises contract error."""
    scanner = PenTester()

    # Explicit method refusal
    with pytest.raises(NotImplementedError, match="CRITICAL OUTPUT CONTRACT VIOLATION"):
        scanner.save_to_sqlite("sqlite:///findings.db")

    # Verify no SQLite databases are created on disk during scan and report generation
    db_before = list(tmp_path.glob("*.db")) + list(tmp_path.glob("*.sqlite"))
    assert len(db_before) == 0

    scanner.scan_homelab_ports("10.0.0.30", open_ports=[22, 80], is_public_wan=False)
    report_path = tmp_path / "report.md"
    scanner.emit_report(output_path=report_path, to_stdout=False)

    db_after = list(tmp_path.glob("*.db")) + list(tmp_path.glob("*.sqlite"))
    assert len(db_after) == 0


# ==============================================================================
# 3. Firewall Deadman Rollback Tests: 60s Timer, Rules Preservation, Health Check
# ==============================================================================


def test_firewall_deadman_rollback_arming_and_preservation(tmp_path: Path) -> None:
    """Verify arming of 60s rollback command, /root/fw-good.nft preservation, and cancellation on healthy check."""
    executed_commands: list[list[str]] = []

    def mock_runner(cmd: list[str]) -> MagicMock:
        executed_commands.append(cmd)
        mock_proc = MagicMock()
        mock_proc.stdout = "table inet filter {\n    chain input { type filter hook input priority 0; }\n}"
        mock_proc.returncode = 0
        return mock_proc

    good_nft = tmp_path / "fw-good.nft"
    new_nft = tmp_path / "fw-new.nft"
    new_nft.write_text("table inet filter { chain input { drop; } }", encoding="utf-8")

    mgr = DeadmanFirewallManager(
        good_rules_path=good_nft,
        timeout_seconds=60,
        unit="fw-rollback",
        nft_bin="/usr/sbin/nft",
        runner=mock_runner,
    )

    # Apply with passing health check
    health_checked = False

    def passing_health_check() -> bool:
        nonlocal health_checked
        health_checked = True
        return True

    success = mgr.apply(new_nft, health_check=passing_health_check)
    assert success is True
    assert health_checked is True
    assert mgr.is_rollback_armed is False

    # Verify good rules preserved on disk
    assert good_nft.exists()
    assert "table inet filter" in good_nft.read_text(encoding="utf-8")

    # Verify command execution sequence:
    # 1. nft list ruleset
    # 2. systemd-run --on-active=60 --unit=fw-rollback /usr/sbin/nft -f /path/to/fw-good.nft
    # 3. /usr/sbin/nft -f /path/to/fw-new.nft
    # 4. systemctl stop fw-rollback.timer
    assert executed_commands[0] == ["/usr/sbin/nft", "list", "ruleset"]
    assert executed_commands[1] == [
        "systemd-run",
        "--on-active=60",
        "--unit=fw-rollback",
        "/usr/sbin/nft",
        "-f",
        str(good_nft),
    ]
    assert executed_commands[2] == ["/usr/sbin/nft", "-f", str(new_nft)]
    assert executed_commands[3] == ["systemctl", "stop", "fw-rollback.timer"]


def test_firewall_deadman_retains_rollback_on_health_check_failure(
    tmp_path: Path,
) -> None:
    """Verify deadman rollback timer is NOT canceled when health check fails, leaving rollback armed."""
    executed_commands: list[list[str]] = []

    def mock_runner(cmd: list[str]) -> MagicMock:
        executed_commands.append(cmd)
        mock_proc = MagicMock()
        mock_proc.stdout = "table inet filter {}"
        mock_proc.returncode = 0
        return mock_proc

    good_nft = tmp_path / "fw-good.nft"
    bad_nft = tmp_path / "fw-bad.nft"
    bad_nft.write_text("table inet filter { chain input { drop; } }", encoding="utf-8")

    mgr = DeadmanFirewallManager(
        good_rules_path=good_nft,
        timeout_seconds=60,
        unit="fw-rollback",
        runner=mock_runner,
    )

    # Apply with failing health check (e.g. SSH connectivity lost)
    def failing_health_check() -> bool:
        return False

    with pytest.raises(
        FirewallHealthCheckFailedError,
        match="Rollback timer fw-rollback.timer remains armed",
    ):
        mgr.apply(bad_nft, health_check=failing_health_check)

    # Rollback timer must remain armed!
    assert mgr.is_rollback_armed is True

    # Assert cancel command ["systemctl", "stop", "fw-rollback.timer"] was NEVER executed
    cancel_calls = [cmd for cmd in executed_commands if "stop" in cmd]
    assert len(cancel_calls) == 0


# ==============================================================================
# 4. Verma Secrets Manager & rbw Offline Cache Tests
# ==============================================================================


def test_verma_secrets_offline_cache_fallback(tmp_path: Path) -> None:
    """Verify rbw wrapper falls back seamlessly to local cache when offline or rbw fails."""
    cache_dir = tmp_path / "rbw_cache"
    manager = VermaSecretsManager(
        cache_dir=cache_dir,
        rbw_bin="nonexistent-rbw-binary",
    )

    # Seed offline cache
    manager.set_cached_secret("postgres-master-password", "super-secret-pw-1234")
    manager.set_cached_secret("authentik-token", "auth-token-xyz-5678", field="token")

    # Fetch secrets while CLI is unavailable
    pw = manager.get_secret("postgres-master-password")
    assert pw == "super-secret-pw-1234"

    tok = manager.get_secret("authentik-token", field="token")
    assert tok == "auth-token-xyz-5678"

    # Missing secret raises SecretNotFoundError
    with pytest.raises(
        SecretNotFoundError, match="not available via rbw or offline cache"
    ):
        manager.get_secret("non-existent-secret")


def test_verma_secrets_memory_injection_zero_env_files(tmp_path: Path) -> None:
    """Verify secrets are injected into subprocess memory without authoring any .env files to disk."""
    cache_dir = tmp_path / "rbw_cache"
    run_dir = tmp_path / "working_dir"
    run_dir.mkdir(parents=True, exist_ok=True)

    manager = VermaSecretsManager(cache_dir=cache_dir)
    manager.set_cached_secret(
        "database-url", "postgresql+psycopg://user:pass@10.0.0.30:5432/whisker"
    )

    # Verify no .env before
    assert not (run_dir / ".env").exists()

    cmd = [
        sys.executable,
        "-c",
        'import os; print(f\'DB={os.environ.get("DATABASE_URL", "MISSING")}\')',
    ]

    result = manager.run_with_secrets(
        command=cmd,
        secrets={"DATABASE_URL": "database-url"},
        cwd=run_dir,
    )

    # Verify zero .env authored on disk
    assert not (run_dir / ".env").exists()
    assert result.returncode == 0
    # The output was scrubbed through BidirectionalRedactor:
    assert "postgresql+psycopg://user:pass@10.0.0.30:5432/whisker" not in result.stdout
    assert "VAR_API_SECRET_001" in result.stdout or "VAR_LAN_IP" in result.stdout


def test_verma_secrets_scrubbing_via_bidirectional_redactor(tmp_path: Path) -> None:
    """Verify subprocess stdout/stderr containing secrets, LAN IPs, and emails are scrubbed."""
    cache_dir = tmp_path / "rbw_cache"
    manager = VermaSecretsManager(cache_dir=cache_dir)

    raw_secret = "TESTING_MOCK_SECRET_TOKEN_XYZ_12345"
    manager.set_cached_secret("claude-api-key", raw_secret)

    cmd = [
        sys.executable,
        "-c",
        (
            "import os, sys\n"
            "k = os.environ.get('CLAUDE_API_KEY', '')\n"
            "sys.stdout.write(f'Using key: {k} for server 10.0.0.204 and operator operator@example.com\\n')\n"
            "sys.stderr.write(f'Error trace: leaked key {k}\\n')\n"
        ),
    ]

    output = manager.run_with_secrets(
        command=cmd,
        secrets=["claude-api-key"],
        cwd=tmp_path,
    )

    # Assert raw sensitive values are ABSENT from stdout and stderr
    assert raw_secret not in output.stdout
    assert raw_secret not in output.stderr
    assert "10.0.0.204" not in output.stdout
    assert "operator@example.com" not in output.stdout

    # Assert surrogate alphanumeric tokens are present
    assert "VAR_API_SECRET_" in output.stdout
    assert "VAR_LAN_IP_" in output.stdout
    assert "VAR_USER_EMAIL_" in output.stdout
    assert "VAR_API_SECRET_" in output.stderr

    # Verify context allows lossless restitution
    restored_stdout = manager.redactor.restore(output.stdout, output.context)
    assert raw_secret in restored_stdout
    assert "10.0.0.204" in restored_stdout
    assert "operator@example.com" in restored_stdout


# ==============================================================================
# 5. Network Fence Gateway Protection, VPS Abuse Guards & Idle Expiration Tests
# ==============================================================================


def test_network_fence_local_gateway_rate_limiting_and_port_flood() -> None:
    """Verify rate-limiting network fence prevents port floods against 10.0.0.1 (INFRA-002)."""
    config = NetworkFenceConfig(
        gateway_ip="10.0.0.1",
        gateway_rate_limit_per_second=10.0,
        gateway_max_ports_per_scan=5,
    )
    fence = NetworkFenceManager(config=config)

    # Classification
    assert fence.classify_target("10.0.0.1") == TargetZone.GATEWAY
    assert fence.classify_target("http://10.0.0.1:80") == TargetZone.GATEWAY
    assert fence.classify_target("https://10.0.0.1:443/status") == TargetZone.GATEWAY

    # Rate limiting on rapid consecutive calls
    zone_1, delay_1 = fence.acquire_permission("10.0.0.1")
    assert zone_1 == TargetZone.GATEWAY
    assert delay_1 == 0.0

    zone_2, delay_2 = fence.acquire_permission("10.0.0.1")
    assert zone_2 == TargetZone.GATEWAY
    assert delay_2 > 0.0
    assert fence.throttled_calls[TargetZone.GATEWAY] == 2

    # Port flood check within limit succeeds
    fence.acquire_permission("10.0.0.1", ports=[80, 443])

    # Port flood check exceeding threshold raises PortFloodDetectedError
    with pytest.raises(
        PortFloodDetectedError, match="Port flood detected against local gateway"
    ):
        fence.acquire_permission("10.0.0.1", ports=[21, 22, 23, 25, 80, 443, 8080])

    # Integrated PenTester scan_homelab_ports against 10.0.0.1 also aborts on flood
    scanner = PenTester(fence_config=config)
    with pytest.raises(PortFloodDetectedError, match="Port flood detected"):
        scanner.scan_homelab_ports(
            "10.0.0.1", open_ports=[22, 80, 443, 8000, 8080, 8443]
        )


def test_network_fence_vps_abuse_protection_blocks_remote_scans() -> None:
    """Verify VPS abuse protection blocks automated penetration scans against remote IPs (INFRA-003)."""
    config = NetworkFenceConfig(
        block_remote_scans=True,
        vps_hosts=("015", "45.114.119.98", "lyra-on.top"),
        allowed_remote_ips=("45.114.119.98",),
    )
    fence = NetworkFenceManager(config=config)

    # Scans against unauthorized remote external IPs are blocked immediately
    with pytest.raises(
        RemoteScanBlockedError,
        match="VPS abuse protection: automated penetration scans against remote IP '198.51.100.25' are strictly blocked",
    ):
        fence.acquire_permission("198.51.100.25")

    with pytest.raises(RemoteScanBlockedError, match="VPS abuse protection"):
        fence.acquire_permission("http://8.8.8.8:8080")

    # Scans against authorized VPS host proceed
    zone, _ = fence.acquire_permission("45.114.119.98")
    assert zone == TargetZone.VPS

    # LAN and NetBird are not blocked as remote
    lan_zone, _ = fence.acquire_permission("10.0.0.30")
    assert lan_zone == TargetZone.LAN


def test_session_key_idle_expiration_wipes_keys_after_one_hour() -> None:
    """Verify automatic token expiration wiping cached session keys after 1 hour idle (INFRA-014)."""
    mgr = SessionKeyManager(idle_timeout_seconds=DEFAULT_SESSION_IDLE_TIMEOUT_SECONDS)

    # Store session keys
    mgr.store_key("session_jwt", "test-token-jwt-value")
    mgr.store_key("api_passkey", "ephemeral-passkey-xyz")
    assert mgr.active_key_count == 2
    assert mgr.get_key("session_jwt") == "test-token-jwt-value"
    assert mgr.get_key("api_passkey") == "ephemeral-passkey-xyz"
    assert not mgr.is_expired()

    # Simulate idle elapsed time exceeding 1 hour (3600 seconds)
    mgr._last_active_time = time.monotonic() - 3601.0
    assert mgr.is_expired()

    # Reading key after idle timeout triggers automatic wipe
    assert mgr.get_key("session_jwt") is None
    assert mgr.get_key("api_passkey") is None
    assert mgr.active_key_count == 0

    # Test check_and_wipe_idle directly
    mgr.store_key("reopened_key", "reopened-token-val")
    mgr._last_active_time = time.monotonic() - 3605.0
    wiped = mgr.check_and_wipe_idle()
    assert wiped is True
    assert mgr.active_key_count == 0


def test_verma_secrets_cache_timeout_expiration(tmp_path: Path) -> None:
    """Verify VermaSecretsManager offline cache expires and raises SecretNotFoundError after TTL timeout (INFRA-004)."""
    cache_dir = tmp_path / "rbw_cache"
    manager = VermaSecretsManager(
        cache_dir=cache_dir,
        rbw_bin="nonexistent-rbw",
        cache_ttl_seconds=0.05,
    )

    manager.set_cached_secret("transient-token", "transient-secret-value", ttl=0.05)

    # Immediate fetch succeeds
    assert manager.get_secret("transient-token") == "transient-secret-value"

    # Sleep past TTL
    time.sleep(0.06)

    # Expired secret raises SecretNotFoundError
    with pytest.raises(SecretNotFoundError, match="expired after 0.05s"):
        manager.get_secret("transient-token")


def test_fences_module_direct_import_parity() -> None:
    """Verify src/security/fences.py exports required constants, classes, and subnets."""
    assert DEFAULT_GATEWAY_IP == "10.0.0.1"
    assert DEFAULT_SESSION_IDLE_TIMEOUT_SECONDS == 3600.0
    assert str(LAN_SUBNET) == "10.0.0.0/24"
    assert str(NETBIRD_SUBNET) == "100.86.0.0/16"
    assert issubclass(SessionKeyExpiredError, Exception)
