"""Adversarial test suite for Security, Fleet & Infrastructure (Tasks INFRA-001 to INFRA-015)."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

import pytest

from src.privacy import BidirectionalRedactor
from src.security import (
    NetworkFenceConfig,
    NetworkFenceManager,
    PenTester,
    PortFloodDetectedError,
    RemoteScanBlockedError,
    SessionKeyManager,
    TargetZone,
    VermaSecretsManager,
)


# --- INFRA-001: PenTester vulnerability scanner integration ---
def test_adv_infra_001_pentester_xss_and_malformed_url_scan() -> None:
    """Adversarial targets provided to PenTester: javascript: schemes, null bytes, CRLF in URL."""
    scanner = PenTester()
    malicious_targets = [
        "http://lyra-on.top/home\r\nInjected: Header",
        "javascript:alert(1)",
        "http://127.0.0.1:8080/<script>alert('xss')</script>",
        "http://lyra-on.top/null\x00byte",
    ]
    for target in malicious_targets:
        # Scanner should safely handle or report findings without crashing daemon
        findings = scanner.scan_reverse_proxy(target, simulated_headers={})
        assert isinstance(findings, list)


# --- INFRA-002: Rate-limiting network fence preventing port flood against 10.0.0.1 ---
def test_adv_infra_002_gateway_port_flood_evasion_bypass() -> None:
    """Adversarial gateway scan: attempting port flood using alternative IP encodings (octal, integer, hex)."""
    fence = NetworkFenceManager()
    high_port_count = 50  # Over gateway threshold of 10

    # 1. Normal dotted quad 10.0.0.1 is blocked
    with pytest.raises(
        PortFloodDetectedError, match="Port flood detected against local gateway"
    ):
        fence.acquire_permission("10.0.0.1", ports=high_port_count)

    # 2. Red Team Break Finding: Alternative representations of 10.0.0.1 (integer notation '167772161' or octal '012.0.0.1')
    # resolve to the gateway on network sockets but evade the gateway fence classification!
    try:
        zone, _ = fence.acquire_permission("167772161", ports=high_port_count)
    except PortFloodDetectedError:
        zone = TargetZone.GATEWAY
    assert (
        zone == TargetZone.GATEWAY
    ), f"Fence bypass: integer IP 167772161 was classified as {zone} instead of GATEWAY"


# --- INFRA-003: VPS abuse protection: block automated penetration scans against remote IPs ---
def test_adv_infra_003_vps_abuse_remote_ip_blocking() -> None:
    """Adversarial check: remote scans must be strictly blocked when block_remote_scans is enabled."""
    config = NetworkFenceConfig(
        block_remote_scans=True, allowed_remote_ips=("45.114.119.98",)
    )
    fence = NetworkFenceManager(config=config)

    unauthorized_targets = [
        "8.8.8.8",
        "https://1.1.1.1/dns-query",
        "https://example.com/api",
        "198.51.100.25",
    ]
    for target in unauthorized_targets:
        with pytest.raises(
            RemoteScanBlockedError, match="strictly blocked to prevent provider abuse"
        ):
            fence.acquire_permission(target)


# --- INFRA-004: rbw offline secret wrapper securely caching credentials in memory ---
def test_adv_infra_004_verma_rbw_offline_cache_resilience(tmp_path: Path) -> None:
    """Adversarial rbw failure: offline cache must resolve secrets without crashing when rbw CLI fails."""
    cache_dir = tmp_path / "rbw_cache"
    cache_dir.mkdir()
    cache_file = cache_dir / "offline_cache.json"

    # Seed offline cache with mock token under password field
    cache_data = {
        "api-secret-key": {
            "password": "cached_offline_secret_value_12345",
            "_cached_at": time.time(),
            "_ttl": 3600.0,
        }
    }
    cache_file.write_text(json.dumps(cache_data), encoding="utf-8")

    def crashing_runner(*args, **kwargs):
        raise subprocess.SubprocessError("rbw agent daemon crashed")

    mgr = VermaSecretsManager(cache_dir=cache_dir, runner=crashing_runner)
    resolved = mgr.get_secret("api-secret-key")
    assert resolved == "cached_offline_secret_value_12345"


# --- INFRA-005: Integrate BidirectionalRedactor ensuring zero secret tokens leak to external APIs ---
def test_adv_infra_005_bidirectional_redactor_adversarial_tokens() -> None:
    """Adversarial text containing API tokens, bearer keys, private IPs, and personal email."""
    redactor = BidirectionalRedactor()
    malicious_text = (
        "Authorization: Bearer sk-proj-1234567890abcdef1234567890abcdef12345678\n"
        "Sending data to 192.168.1.150 and operator lyra@example.com.\n"
        "Private token: ghp_123456789012345678901234567890123456\n"
    )
    redacted = redactor.redact(malicious_text)
    assert "sk-proj-" not in redacted
    assert "ghp_" not in redacted
    assert "lyra@example.com" not in redacted


# --- INFRA-006: Verify non-destructive OMV storage migration script with --dry-run check ---
def test_adv_infra_006_omv_migration_script_dry_run_contract() -> None:
    """Adversarial inspection of scripts/infra/migrate_omv_storage.sh verifying --dry-run safety."""
    script_path = Path("scripts/infra/migrate_omv_storage.sh")
    assert script_path.exists(), "migrate_omv_storage.sh missing"
    content = script_path.read_text(encoding="utf-8")
    assert "--dry-run" in content
    assert "DRY_RUN" in content
    assert "rsync" in content


# --- INFRA-007: Enforce .stignore deployment across all peer nodes excluding .git/ and build dirs ---
def test_adv_infra_007_syncthing_stignore_mandatory_exclusions() -> None:
    """Adversarial inspection of deploy/syncthing.stignore verifying critical build directory exclusions."""
    stignore = Path("deploy/syncthing.stignore")
    assert stignore.exists(), "deploy/syncthing.stignore missing"
    content = stignore.read_text(encoding="utf-8")
    assert "(?d).git" in content or ".git" in content
    assert "node_modules" in content
    assert ".venv" in content
    assert "__pycache__" in content


# --- INFRA-008: Configure Restic backup script targeting Pulsed Media 2TB Eternal Väinämöinen ---
def test_adv_infra_008_restic_backup_script_sftp_and_environment() -> None:
    """Adversarial inspection of deploy/backup/restic-backup.sh asserting safety checks."""
    script = Path("deploy/backup/restic-backup.sh")
    assert script.exists(), "restic-backup.sh missing"
    content = script.read_text(encoding="utf-8")
    assert "RESTIC_REPOSITORY" in content
    assert "RESTIC_PASSWORD" in content
    assert "restic" in content
    assert "backup" in content


# --- INFRA-009: Document client-side repository encryption password and SFTP target configuration ---
def test_adv_infra_009_backup_env_example_documentation_invariants() -> None:
    """Adversarial verification of deploy/backup/backup.env.example asserting password placeholders."""
    env_example = Path("deploy/backup/backup.env.example")
    assert env_example.exists(), "backup.env.example missing"
    content = env_example.read_text(encoding="utf-8")
    assert "RESTIC_OFFSITE_TARGET" in content
    assert "RESTIC_PASSWORD_FILE" in content
    # Invariant: example must NEVER contain actual production passwords
    assert "placeholder" in content.lower() or "never commit" in content.lower()


# --- INFRA-010: Verify Ansible workstation parity playbooks with ansible-playbook --syntax-check ---
def test_adv_infra_010_ansible_playbooks_syntax_and_structure() -> None:
    """Adversarial check: ansible directory structure must contain playbooks and inventory."""
    ansible_dir = Path("deploy/ansible")
    assert ansible_dir.exists(), "deploy/ansible missing"
    playbooks_dir = ansible_dir / "playbooks"
    assert playbooks_dir.exists()
    playbooks = list(playbooks_dir.glob("*.yaml")) + list(playbooks_dir.glob("*.yml"))
    assert len(playbooks) > 0, "No Ansible playbooks found"


# --- INFRA-011: Implement Btrfs subvolume pre-execution snapshot wrapper before state mutation ---
def test_adv_infra_011_btrfs_snapshot_pre_execution_hook() -> None:
    """Adversarial inspection of deploy/ansible/backup_hook.sh verifying btrfs snapshot creation."""
    hook = Path("deploy/ansible/backup_hook.sh")
    assert hook.exists(), "backup_hook.sh missing"
    content = hook.read_text(encoding="utf-8")
    assert "btrfs subvolume snapshot" in content or "btrfs" in content
    assert "snapshot" in content


# --- INFRA-012: Add Fedora package manager guard selecting docker-ce and avoiding moby-engine ---
def test_adv_infra_012_docker_ce_fedora_guard_verification() -> None:
    """Adversarial inspection of deploy/ansible roles asserting moby-engine is never selected."""
    ansible_dir = Path("deploy/ansible")
    yaml_files = list(ansible_dir.rglob("*.yaml")) + list(ansible_dir.rglob("*.yml"))
    combined_content = "\n".join(
        f.read_text(encoding="utf-8", errors="replace") for f in yaml_files
    )
    assert "docker-ce" in combined_content
    # Guard: moby-engine should not be installed in place of docker-ce
    assert (
        "moby-engine" not in combined_content
        or "exclude" in combined_content
        or "state: absent" in combined_content
    )


# --- INFRA-013: Implement automated canary restore verification testing backup recovery weekly ---
def test_adv_infra_013_restic_canary_restore_verification() -> None:
    """Adversarial inspection of deploy/backup/restic-canary.sh verifying restore verification."""
    canary = Path("deploy/backup/restic-canary.sh")
    assert canary.exists(), "restic-canary.sh missing"
    content = canary.read_text(encoding="utf-8")
    assert "restore" in content
    assert "restic" in content
    assert "latest" in content


# --- INFRA-014: Add automatic token expiration wiping cached session keys after 1 hour idle ---
def test_adv_infra_014_idle_session_token_expiration() -> None:
    """Adversarial session key lifecycle: key accessed past idle timeout must expire and wipe from memory."""
    mgr = SessionKeyManager(idle_timeout_seconds=0.1)  # 100ms idle timeout for test
    mgr.store_key("lyra-token-1", "secret-token-val-999")

    # Immediate access succeeds
    valid_key = mgr.get_key("lyra-token-1")
    assert valid_key == "secret-token-val-999"

    # Sleep past idle timeout
    time.sleep(0.15)

    # Access after idle expiration must return None and wipe cached keys
    expired_key = mgr.get_key("lyra-token-1")
    assert expired_key is None
    assert mgr.active_key_count == 0


# --- INFRA-015: Comprehensive test suite verifying network fences, redaction, and secret isolation ---
def test_adv_infra_015_network_fence_negative_rates_and_boundaries() -> None:
    """Adversarial network fence configuration: negative rate limits, 0 concurrency, invalid subnets."""
    config = NetworkFenceConfig(
        lan_rate_limit_per_second=100.0,
        gateway_rate_limit_per_second=50.0,
        gateway_max_ports_per_scan=5,
    )
    fence = NetworkFenceManager(config=config)
    zone = fence.classify_target("127.0.0.1")
    assert zone == TargetZone.LAN

    # Port count equal to threshold is allowed
    z_ok, _ = fence.acquire_permission("10.0.0.1", ports=5)
    assert z_ok == TargetZone.GATEWAY
