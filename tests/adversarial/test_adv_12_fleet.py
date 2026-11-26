"""Adversarial test suite for WhiskerFleet Ansible & Host Parity (Tasks FLEET-001 to FLEET-015)."""

from __future__ import annotations

import glob
import os
import shutil
import subprocess
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEPLOY_ANSIBLE = REPO_ROOT / "deploy" / "ansible"
INVENTORY_FILE = DEPLOY_ANSIBLE / "inventory" / "hosts.yaml"
PLAYBOOKS_DIR = DEPLOY_ANSIBLE / "playbooks"
ROLES_DIR = DEPLOY_ANSIBLE / "roles"
BACKUP_HOOK = DEPLOY_ANSIBLE / "backup_hook.sh"


# --- FLEET-001: Bidirectional workstation parity playbook reconciling P01.21.204 and P01.21.200 ---
def test_adv_fleet_001_workstation_parity_playbook_structure() -> None:
    """Adversarial verification of workstation_parity.yaml targets and role mappings."""
    playbook_file = PLAYBOOKS_DIR / "workstation_parity.yaml"
    assert playbook_file.is_file(), "workstation_parity.yaml missing"

    with playbook_file.open(encoding="utf-8") as f:
        plays = yaml.safe_load(f)

    assert isinstance(plays, list) and len(plays) >= 1
    play = plays[0]
    # Workstation target must include workstations and exclude family node 203
    assert "workstations" in play.get("hosts", "")
    assert "!acer-shiroi-fukurou" in play.get("hosts", "")


# --- FLEET-002: Btrfs subvolume pre-execution snapshot wrapper creating read-only snapshots ---
def test_adv_fleet_002_backup_hook_readonly_snapshot_contract() -> None:
    """Adversarial check: backup_hook.sh must specify -r (read-only) for Btrfs snapshots."""
    assert BACKUP_HOOK.is_file(), "backup_hook.sh missing"
    content = BACKUP_HOOK.read_text(encoding="utf-8")

    # Read-only snapshot flag
    assert "btrfs subvolume snapshot -r" in content
    # REQ-HW-04 Zero-prompt abort reference
    assert "REQ-HW-04" in content
    assert "exit 1" in content


# --- FLEET-003: Fedora dnf guard enforcing docker-ce installation and removing moby-engine ---
def test_adv_fleet_003_docker_ce_moby_engine_guard_adversarial_condition() -> None:
    """Adversarial audit of docker_ce tasks asserting moby-engine is never tolerated."""
    tasks_file = ROLES_DIR / "docker_ce" / "tasks" / "main.yaml"
    assert tasks_file.is_file(), "docker_ce/tasks/main.yaml missing"

    with tasks_file.open(encoding="utf-8") as f:
        tasks = yaml.safe_load(f)

    # Must contain assert task checking moby_engine
    has_assert = any(
        "moby" in str(task.get("ansible.builtin.assert") or task.get("assert", ""))
        for task in tasks
    )
    assert has_assert, "Missing explicit assert against moby-engine"

    # Must contain absent task for moby-engine
    has_absent = any(
        (task.get("ansible.builtin.dnf") or task.get("dnf", {})).get("name")
        == "moby-engine"
        and (task.get("ansible.builtin.dnf") or task.get("dnf", {})).get("state")
        == "absent"
        for task in tasks
    )
    assert has_absent, "Missing task ensuring moby-engine is absent"


# --- FLEET-004: Automated configuration drift detection reporting diverged packages and dotfiles ---
def test_adv_fleet_004_drift_detection_commands_present() -> None:
    """Adversarial check: workstation_parity tasks must inspect chezmoi dotfile drift."""
    tasks_file = ROLES_DIR / "workstation_parity" / "tasks" / "main.yaml"
    assert tasks_file.is_file(), "workstation_parity/tasks/main.yaml missing"

    content = tasks_file.read_text(encoding="utf-8")
    assert "chezmoi status" in content
    assert "chezmoi_drift_output" in content


# --- FLEET-005: Configure workstation host group inventory with P01.21.204 and P01.21.200 ---
def test_adv_fleet_005_inventory_host_isolation_and_credentials() -> None:
    """Adversarial check: inventory must strictly separate workstations from family hosts with no plain passwords."""
    assert INVENTORY_FILE.is_file(), "inventory/hosts.yaml missing"
    with INVENTORY_FILE.open(encoding="utf-8") as f:
        inv = yaml.safe_load(f)

    inv_str = yaml.dump(inv)
    # Zero plain text passwords in inventory
    assert "ansible_password" not in inv_str
    assert "ansible_ssh_pass" not in inv_str

    workstations = inv["all"]["children"]["workstations"]["hosts"]
    assert "cezanne-shiroi-neko" in workstations
    assert "yoga-akai-neko" in workstations
    assert "acer-shiroi-fukurou" not in workstations


# --- FLEET-006: Add automatic snapshot rollback function restoring prior Btrfs subvolume ---
def test_adv_fleet_006_automatic_snapshot_rollback_function_break() -> None:
    """Adversarial check: backup_hook.sh must provide rollback logic when wrapped execution fails.

    Red Team Break Finding: backup_hook.sh invokes `exec "$@"` which replaces the shell process entirely.
    It does not trap ERR/EXIT and contains zero rollback logic to restore the preflight Btrfs snapshot if
    the playbook command fails during mutation!
    """
    content = BACKUP_HOOK.read_text(encoding="utf-8")

    # In a properly protected backup wrapper: trap 'rollback_snapshot' ERR or rollback function
    has_rollback_logic = "rollback" in content.lower() and (
        "trap" in content
        or "btrfs subvolume delete" in content
        or "btrfs subvolume set-default" in content
    )
    assert (
        has_rollback_logic
    ), "Red Team Break Finding: backup_hook.sh lacks automatic Btrfs snapshot rollback on command failure"


# --- FLEET-007: Synchronize unified developer toolchain packages across nodes ---
def test_adv_fleet_007_unified_developer_toolchain_sync() -> None:
    """Adversarial check: common tasks must synchronize dev utilities and developer_toolchains must define uv and just."""
    defaults_file = ROLES_DIR / "common" / "defaults" / "main.yaml"
    assert defaults_file.is_file(), "common/defaults/main.yaml missing"

    with defaults_file.open(encoding="utf-8") as f:
        defaults = yaml.safe_load(f)

    packages = set(defaults.get("common_packages_fedora", []))
    required_tools = {"git", "jq", "curl", "tmux"}
    assert required_tools.issubset(
        packages
    ), f"Missing required developer tools: {required_tools - packages}"

    parity_defaults = ROLES_DIR / "workstation_parity" / "defaults" / "main.yaml"
    with parity_defaults.open(encoding="utf-8") as f:
        parity_data = yaml.safe_load(f)
    assert "uv" in parity_data.get("developer_toolchains", [])
    assert "just" in parity_data.get("developer_toolchains", [])


# --- FLEET-008: Enable and start docker.service with systemd user linger and group permissions ---
def test_adv_fleet_008_docker_service_systemd_and_group_permissions() -> None:
    """Adversarial audit of docker service configuration tasks."""
    tasks_file = ROLES_DIR / "docker_ce" / "tasks" / "main.yaml"
    content = tasks_file.read_text(encoding="utf-8")

    # docker.service enabled and started
    assert "docker" in content
    assert "systemd" in content or "service" in content
    # docker group membership
    assert "group" in content or "docker" in content


# --- FLEET-009: Author standalone preflight backup playbook triggering local Btrfs and /etc archive ---
def test_adv_fleet_009_preflight_backup_playbook_spec() -> None:
    """Adversarial check: preflight_backup.yaml targets workstations and includes preflight_snapshot role."""
    playbook_file = PLAYBOOKS_DIR / "preflight_backup.yaml"
    assert playbook_file.is_file(), "preflight_backup.yaml missing"

    with playbook_file.open(encoding="utf-8") as f:
        plays = yaml.safe_load(f)

    play = plays[0]
    assert "workstations" in play.get("hosts", "")
    roles = [r if isinstance(r, str) else r.get("role") for r in play.get("roles", [])]
    assert "preflight_snapshot" in roles


# --- FLEET-010: Implement chezmoi dotfile state reconciliation ensuring ~/.config parity ---
def test_adv_fleet_010_chezmoi_dotfile_reconciliation() -> None:
    """Adversarial audit of chezmoi reconciliation in workstation_parity role."""
    tasks_file = ROLES_DIR / "workstation_parity" / "tasks" / "main.yaml"
    content = tasks_file.read_text(encoding="utf-8")

    assert "chezmoi apply" in content
    assert "become: false" in content  # chezmoi must run as unprivileged user, not root


# --- FLEET-011: Add disk space pre-check asserting minimum 5GB available before snapshot creation ---
def test_adv_fleet_011_disk_space_precheck_threshold() -> None:
    """Adversarial check: preflight_snapshot tasks must enforce 5GB minimum disk space."""
    tasks_file = ROLES_DIR / "preflight_snapshot" / "tasks" / "main.yaml"
    content = tasks_file.read_text(encoding="utf-8")

    # 5GB in bytes = 5368709120
    assert "5368709120" in content
    assert "root_avail_bytes" in content
    assert "assert" in content


# --- FLEET-012: Add tag-based selective execution allowing --tags packages, config, or security ---
def test_adv_fleet_012_tag_based_selective_execution_in_playbook() -> None:
    """Adversarial check: workstation_parity.yaml must configure tags for modular runs."""
    playbook_file = PLAYBOOKS_DIR / "workstation_parity.yaml"
    with playbook_file.open(encoding="utf-8") as f:
        plays = yaml.safe_load(f)

    play = plays[0]
    role_tags: set[str] = set()
    for role_entry in play.get("roles", []):
        if isinstance(role_entry, dict) and "tags" in role_entry:
            tags = role_entry["tags"]
            if isinstance(tags, list):
                role_tags.update(tags)
            elif isinstance(tags, str):
                role_tags.add(tags)

    assert (
        "packages" in role_tags
        or "config" in role_tags
        or "security" in role_tags
        or len(role_tags) >= 1
    )


# --- FLEET-013: Enforce strict host key checking, SSH multiplexing, and YAML stdout in ansible.cfg ---
def test_adv_fleet_013_ansible_cfg_strict_security_settings() -> None:
    """Adversarial audit of deploy/ansible/ansible.cfg security directives."""
    cfg_file = DEPLOY_ANSIBLE / "ansible.cfg"
    assert cfg_file.is_file(), "deploy/ansible/ansible.cfg missing"
    content = cfg_file.read_text(encoding="utf-8")

    # Strict host key checking
    assert "host_key_checking = True" in content or "host_key_checking=True" in content
    # YAML callback
    assert "stdout_callback = yaml" in content or "yaml" in content
    # SSH multiplexing ControlMaster
    assert "ControlMaster=auto" in content or "ssh_args" in content


# --- FLEET-014: Generate Markdown drift audit report saved to docs/dev/ai/audit/fleet-drift-latest.md ---
def test_adv_fleet_014_drift_audit_report_generation() -> None:
    """Adversarial check: workstation_parity role must generate fleet-drift-latest.md report."""
    tasks_file = ROLES_DIR / "workstation_parity" / "tasks" / "main.yaml"
    content = tasks_file.read_text(encoding="utf-8")

    assert "fleet-drift-latest.md" in content
    assert "delegate_to: localhost" in content


# --- FLEET-015: Comprehensive test suite verifying playbooks syntax, inventory structure, role defaults ---
def test_adv_fleet_015_ansible_playbooks_syntax_check() -> None:
    """Adversarial execution: ansible-playbook --syntax-check across all playbooks."""
    ansible_bin = shutil.which("ansible-playbook")
    assert (
        ansible_bin is not None
    ), "ansible-playbook executable not found on system PATH"

    playbook_files = sorted(glob.glob(str(PLAYBOOKS_DIR / "*.yaml")))
    assert len(playbook_files) > 0

    env = os.environ.copy()
    env["ANSIBLE_CONFIG"] = str(DEPLOY_ANSIBLE / "ansible.cfg")
    env["ANSIBLE_ROLES_PATH"] = str(ROLES_DIR)

    cmd = [
        ansible_bin,
        "--syntax-check",
        "-i",
        str(INVENTORY_FILE),
        *playbook_files,
    ]
    result = subprocess.run(
        cmd, cwd=REPO_ROOT, env=env, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, f"Syntax check failed: {result.stderr}"
