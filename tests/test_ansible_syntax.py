"""Ansible playbooks and workstation parity verification suite.

Validates syntax check via ansible-playbook CLI, docker-ce vs moby-engine guards,
pre-flight Btrfs/Borg hooks (REQ-HW-04), and workstation inventory parity (P01.21.204 and P01.21.200).
"""

from __future__ import annotations

import glob
import os
import shutil
import subprocess
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
DEPLOY_ANSIBLE = REPO_ROOT / "deploy" / "ansible"
INVENTORY_FILE = DEPLOY_ANSIBLE / "inventory" / "hosts.yaml"
PLAYBOOKS_DIR = DEPLOY_ANSIBLE / "playbooks"
ROLES_DIR = DEPLOY_ANSIBLE / "roles"


def test_ansible_playbooks_syntax_check() -> None:
    """Runs ansible-playbook --syntax-check across all deploy/ansible/playbooks/*.yaml."""
    ansible_bin = shutil.which("ansible-playbook")
    assert (
        ansible_bin is not None
    ), "ansible-playbook executable not found on system PATH"

    playbook_files = sorted(glob.glob(str(PLAYBOOKS_DIR / "*.yaml")))
    assert len(playbook_files) > 0, f"No playbooks found in {PLAYBOOKS_DIR}"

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
        cmd,
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, (
        f"ansible-playbook --syntax-check failed (code {result.returncode}):\n"
        f"STDOUT:\n{result.stdout}\n"
        f"STDERR:\n{result.stderr}"
    )


def test_docker_ce_vs_moby_engine_guard() -> None:
    """Verifies Docker CE tasks install official Docker CE and contain explicit moby-engine guards."""
    tasks_file = ROLES_DIR / "docker_ce" / "tasks" / "main.yaml"
    assert tasks_file.is_file(), f"Docker CE tasks file missing: {tasks_file}"

    with tasks_file.open(encoding="utf-8") as f:
        tasks = yaml.safe_load(f)

    assert isinstance(tasks, list), "Docker CE tasks must be a list"

    found_moby_guard = False
    found_moby_assert = False
    found_moby_absent = False
    found_docker_ce_repo = False
    found_docker_ce_packages = False

    expected_packages = {
        "docker-ce",
        "docker-ce-cli",
        "containerd.io",
        "docker-buildx-plugin",
        "docker-compose-plugin",
    }

    for task in tasks:
        # Check command/rpm queries for moby-engine
        cmd_obj = task.get("ansible.builtin.command") or task.get("command")
        if cmd_obj and isinstance(cmd_obj, dict):
            cmd_str = cmd_obj.get("cmd", "")
            if "moby-engine" in cmd_str:
                found_moby_guard = True
        elif isinstance(cmd_obj, str) and "moby-engine" in cmd_obj:
            found_moby_guard = True

        # Check assert guard
        assert_obj = task.get("ansible.builtin.assert") or task.get("assert")
        if assert_obj and isinstance(assert_obj, dict):
            that_conds = assert_obj.get("that", [])
            for cond in that_conds:
                if "moby_engine" in cond or "moby-engine" in cond:
                    found_moby_assert = True

        # Check package absent guard
        dnf_obj = task.get("ansible.builtin.dnf") or task.get("dnf")
        if dnf_obj and isinstance(dnf_obj, dict):
            pkg_name = dnf_obj.get("name")
            pkg_state = dnf_obj.get("state")
            if pkg_name == "moby-engine" and pkg_state == "absent":
                found_moby_absent = True

        # Check official Docker CE repo addition
        get_url_obj = task.get("ansible.builtin.get_url") or task.get("get_url")
        if get_url_obj and isinstance(get_url_obj, dict):
            dest = get_url_obj.get("dest", "")
            url = get_url_obj.get("url", "")
            if (
                "docker-ce.repo" in dest
                or "download.docker.com" in url
                or "docker_ce_repo" in url
            ):
                found_docker_ce_repo = True

        # Check official Docker CE package installation
        if dnf_obj and isinstance(dnf_obj, dict):
            names = dnf_obj.get("name")
            if (isinstance(names, list) and set(names) == expected_packages) or (
                isinstance(names, str) and "docker_ce_packages" in names
            ):
                found_docker_ce_packages = True

    assert (
        found_moby_guard
    ), "Guard checking moby-engine package presence must exist in docker_ce tasks"
    assert (
        found_moby_assert
    ), "Explicit assert guard verifying moby-engine is NOT installed must exist in docker_ce tasks"
    assert (
        found_moby_absent
    ), "Task ensuring moby-engine package is absent must exist in docker_ce tasks"
    assert (
        found_docker_ce_repo
    ), "Task adding official Docker CE repository must exist in docker_ce tasks"
    assert (
        found_docker_ce_packages
    ), "Task installing official Docker CE packages must exist in docker_ce tasks"

    # Also check defaults for exact official package list
    defaults_file = ROLES_DIR / "docker_ce" / "defaults" / "main.yaml"
    assert defaults_file.is_file(), f"Docker CE defaults file missing: {defaults_file}"
    with defaults_file.open(encoding="utf-8") as f:
        defaults = yaml.safe_load(f)

    fedora_pkgs = set(defaults.get("docker_ce_packages_fedora", []))
    assert expected_packages.issubset(
        fedora_pkgs
    ), f"Missing required official packages in defaults: {expected_packages - fedora_pkgs}"


def test_preflight_btrfs_borg_hooks() -> None:
    """Verifies automated pre-flight Btrfs snapshot and Borg backup hooks with zero-prompt abort per REQ-HW-04."""
    tasks_file = ROLES_DIR / "preflight_snapshot" / "tasks" / "main.yaml"
    assert tasks_file.is_file(), f"Preflight snapshot tasks file missing: {tasks_file}"

    with tasks_file.open(encoding="utf-8") as f:
        tasks = yaml.safe_load(f)

    assert isinstance(tasks, list), "Preflight snapshot tasks must be a list"

    found_package_manifest = False
    found_fstype_check = False
    found_btrfs_hook = False
    found_btrfs_abort = False
    found_borg_hook = False
    found_borg_abort = False

    for item in tasks:
        # Check standard tasks
        shell_obj = item.get("ansible.builtin.shell") or item.get("shell")
        if shell_obj and isinstance(shell_obj, dict):
            cmd = shell_obj.get("cmd", "")
            if "rpm -qa" in cmd or "dpkg -l" in cmd:
                found_package_manifest = True

        cmd_obj = item.get("ansible.builtin.command") or item.get("command")
        if cmd_obj and isinstance(cmd_obj, dict):
            cmd = cmd_obj.get("cmd", "")
            if "findmnt" in cmd and "FSTYPE" in cmd:
                found_fstype_check = True

        # Check blocks for Btrfs and Borg hooks
        block_tasks = item.get("block")
        rescue_tasks = item.get("rescue")

        if block_tasks and isinstance(block_tasks, list):
            for b_task in block_tasks:
                b_cmd_obj = b_task.get("ansible.builtin.command") or b_task.get(
                    "command"
                )
                if b_cmd_obj and isinstance(b_cmd_obj, dict):
                    b_cmd = b_cmd_obj.get("cmd", "")
                    if "btrfs subvolume snapshot" in b_cmd:
                        found_btrfs_hook = True
                    if "borg create" in b_cmd:
                        found_borg_hook = True

        if rescue_tasks and isinstance(rescue_tasks, list):
            for r_task in rescue_tasks:
                fail_obj = r_task.get("ansible.builtin.fail") or r_task.get("fail")
                if fail_obj and isinstance(fail_obj, dict):
                    msg = fail_obj.get("msg", "")
                    if "Btrfs" in msg and "abort" in msg.lower() and "REQ-HW-04" in msg:
                        found_btrfs_abort = True
                    if "Borg" in msg and "abort" in msg.lower() and "REQ-HW-04" in msg:
                        found_borg_abort = True

    assert (
        found_package_manifest
    ), "Task capturing installed package manifests must exist"
    assert found_fstype_check, "Task checking filesystem type via findmnt must exist"
    assert (
        found_btrfs_hook
    ), "Pre-flight Btrfs snapshot command hook must exist in preflight_snapshot tasks"
    assert (
        found_btrfs_abort
    ), "Zero-prompt abort on Btrfs snapshot failure (REQ-HW-04) must exist in rescue block"
    assert (
        found_borg_hook
    ), "Pre-flight Borg backup command hook must exist in preflight_snapshot tasks"
    assert (
        found_borg_abort
    ), "Zero-prompt abort on Borg backup failure (REQ-HW-04) must exist in rescue block"


def test_workstation_parity_inventory_and_playbooks() -> None:
    """Verifies workstation inventory defines 204 and 200, excludes family 203, and playbooks enforce parity."""
    assert INVENTORY_FILE.is_file(), f"Inventory file missing: {INVENTORY_FILE}"
    with INVENTORY_FILE.open(encoding="utf-8") as f:
        inv = yaml.safe_load(f)

    all_children = inv.get("all", {}).get("children", {})
    assert "workstations" in all_children, "Inventory must contain 'workstations' group"
    workstation_hosts = all_children["workstations"].get("hosts", {})

    # Verify P01.21.204 desktop (cezanne-shiroi-neko)
    assert (
        "cezanne-shiroi-neko" in workstation_hosts
    ), "cezanne-shiroi-neko missing from workstations"
    host_204 = workstation_hosts["cezanne-shiroi-neko"]
    assert host_204.get("ansible_host") == "10.0.0.204"
    assert host_204.get("device_id") == "204"

    # Verify P01.21.200 laptop (yoga-akai-neko)
    assert (
        "yoga-akai-neko" in workstation_hosts
    ), "yoga-akai-neko missing from workstations"
    host_200 = workstation_hosts["yoga-akai-neko"]
    assert host_200.get("ansible_host") == "10.0.0.200"
    assert host_200.get("device_id") == "200"

    # Verify family group contains P01.21.203 (acer-shiroi-fukurou)
    assert "family" in all_children, "Inventory must contain 'family' group"
    family_hosts = all_children["family"].get("hosts", {})
    assert (
        "acer-shiroi-fukurou" in family_hosts
    ), "acer-shiroi-fukurou missing from family group"
    host_203 = family_hosts["acer-shiroi-fukurou"]
    assert host_203.get("ansible_host") == "10.0.0.203"
    assert host_203.get("device_id") == "203"

    # Verify workstation_parity.yaml targets workstations and excludes 203
    parity_playbook = PLAYBOOKS_DIR / "workstation_parity.yaml"
    assert parity_playbook.is_file(), f"Parity playbook missing: {parity_playbook}"
    with parity_playbook.open(encoding="utf-8") as f:
        parity_plays = yaml.safe_load(f)

    assert isinstance(parity_plays, list) and len(parity_plays) > 0
    main_play = parity_plays[0]
    hosts_target = main_play.get("hosts", "")
    assert (
        "workstations" in hosts_target
    ), "workstation_parity.yaml must target workstations group"
    assert (
        "!acer-shiroi-fukurou" in hosts_target
    ), "workstation_parity.yaml must exclude family host acer-shiroi-fukurou"

    role_names: set[str] = set()
    for role_entry in main_play.get("roles", []):
        if isinstance(role_entry, dict):
            role_names.add(role_entry.get("role", ""))
        elif isinstance(role_entry, str):
            role_names.add(role_entry)

    assert (
        "workstation_parity" in role_names
    ), "workstation_parity role must be present in parity playbook"
    assert (
        "preflight_snapshot" in role_names
    ), "preflight_snapshot role must be present in parity playbook"
    assert (
        "docker_ce" in role_names
    ), "docker_ce role must be present in parity playbook"

    # Verify preflight_backup.yaml targets workstations and excludes 203
    backup_playbook = PLAYBOOKS_DIR / "preflight_backup.yaml"
    assert (
        backup_playbook.is_file()
    ), f"Preflight backup playbook missing: {backup_playbook}"
    with backup_playbook.open(encoding="utf-8") as f:
        backup_plays = yaml.safe_load(f)

    assert isinstance(backup_plays, list) and len(backup_plays) > 0
    backup_play = backup_plays[0]
    backup_hosts = backup_play.get("hosts", "")
    assert (
        "workstations" in backup_hosts
    ), "preflight_backup.yaml must target workstations group"
    assert (
        "!acer-shiroi-fukurou" in backup_hosts
    ), "preflight_backup.yaml must exclude family host acer-shiroi-fukurou"


def test_preflight_backup_hook_script() -> None:
    """Verifies deploy/ansible/backup_hook.sh exists, is executable, and enforces REQ-HW-04 pre-flight Btrfs snapshots."""
    hook_path = DEPLOY_ANSIBLE / "backup_hook.sh"
    assert hook_path.is_file(), f"backup_hook.sh missing: {hook_path}"
    assert os.access(
        hook_path, os.X_OK
    ), f"backup_hook.sh must be executable: {hook_path}"

    # Syntax check
    syntax_proc = subprocess.run(
        ["bash", "-n", str(hook_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert (
        syntax_proc.returncode == 0
    ), f"backup_hook.sh syntax check failed: {syntax_proc.stderr}"

    content = hook_path.read_text(encoding="utf-8")
    assert (
        "btrfs subvolume snapshot -r" in content
    ), "backup_hook.sh must contain read-only Btrfs snapshot command"
    assert (
        "REQ-HW-04" in content
    ), "backup_hook.sh must reference REQ-HW-04 zero-prompt abort standard"

    # Verify execution with --dry-run
    dry_run_proc = subprocess.run(
        [str(hook_path), "--dry-run"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert (
        dry_run_proc.returncode == 0
    ), f"backup_hook.sh --dry-run failed: {dry_run_proc.stderr}"


def test_fleet_advanced_invariants() -> None:
    """Verifies FLEET-011 disk space pre-check, FLEET-012 tag execution, FLEET-013 ssh ControlMaster, and FLEET-014 drift report."""
    # FLEET-011: Preflight snapshot disk space pre-check
    tasks_file = ROLES_DIR / "preflight_snapshot" / "tasks" / "main.yaml"
    with tasks_file.open(encoding="utf-8") as f:
        tasks = yaml.safe_load(f)
    found_disk_check = False
    for task in tasks:
        assert_obj = task.get("ansible.builtin.assert") or task.get("assert")
        if assert_obj and isinstance(assert_obj, dict):
            conds = assert_obj.get("that", [])
            for c in conds:
                if "5368709120" in str(c):
                    found_disk_check = True
    assert (
        found_disk_check
    ), "Disk space check asserting 5GB minimum (FLEET-011) must exist in preflight_snapshot tasks"

    # FLEET-012: Tag-based selective execution
    parity_playbook = PLAYBOOKS_DIR / "workstation_parity.yaml"
    with parity_playbook.open(encoding="utf-8") as f:
        parity_plays = yaml.safe_load(f)
    roles = parity_plays[0].get("roles", [])
    all_tags = set()
    for r in roles:
        if isinstance(r, dict) and "tags" in r:
            all_tags.update(r["tags"])
    assert {"packages", "config", "security"}.issubset(
        all_tags
    ), f"Missing required tags in workstation_parity.yaml: {all_tags}"

    # FLEET-013: ansible.cfg SSH multiplexing and strict host checking
    cfg_text = (DEPLOY_ANSIBLE / "ansible.cfg").read_text(encoding="utf-8")
    assert (
        "host_key_checking = True" in cfg_text
    ), "Strict host key checking must be enabled in ansible.cfg"
    assert (
        "ControlMaster=auto" in cfg_text
    ), "SSH ControlMaster must be configured in ansible.cfg"
    assert (
        "result_format = yaml" in cfg_text
        or "stdout_callback = ansible.builtin.default" in cfg_text
    )

    # FLEET-014: Drift audit report task
    parity_tasks_file = ROLES_DIR / "workstation_parity" / "tasks" / "main.yaml"
    with parity_tasks_file.open(encoding="utf-8") as f:
        parity_tasks = yaml.safe_load(f)
    found_drift_report = False
    for task in parity_tasks:
        copy_obj = task.get("ansible.builtin.copy") or task.get("copy")
        if copy_obj and isinstance(copy_obj, dict):
            dest = copy_obj.get("dest", "")
            if "fleet-drift-latest.md" in dest:
                found_drift_report = True
    assert (
        found_drift_report
    ), "Task generating fleet-drift-latest.md (FLEET-014) must exist in workstation_parity tasks"
