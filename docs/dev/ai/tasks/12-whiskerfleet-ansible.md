# Workstream: WhiskerFleet Ansible & Host Parity

Target Domain File: `docs/dev/ai/tasks/12-whiskerfleet-ansible.md`
Total Tasks: 15

---

- [x] **FLEET-001** (`deploy/ansible/playbooks/workstation_parity.yaml`): Implement bidirectional workstation parity playbook reconciling P01.21.204 desktop and P01.21.200 laptop
  - *Verification:* `uv run pytest tests/test_ansible_syntax.py`
- [x] **FLEET-002** (`deploy/ansible/backup_hook.sh`): Implement Btrfs subvolume pre-execution snapshot wrapper creating read-only snapshots before mutation
  - *Verification:* `bash -n deploy/ansible/backup_hook.sh`
- [x] **FLEET-003** (`deploy/ansible/roles/docker_ce/tasks/main.yaml`): Add Fedora dnf guard enforcing docker-ce installation and removing moby-engine conflicts
  - *Verification:* `uv run pytest tests/test_ansible_syntax.py`
- [x] **FLEET-004** (`deploy/ansible/roles/workstation_parity/tasks/main.yaml`): Implement automated configuration drift detection reporting diverged packages and dotfiles
  - *Verification:* `uv run pytest tests/test_ansible_syntax.py`
- [x] **FLEET-005** (`deploy/ansible/inventory/hosts.yaml`): Configure workstation host group inventory with P01.21.204 and P01.21.200 connection variables
  - *Verification:* `uv run pytest tests/test_ansible_syntax.py`
- [x] **FLEET-006** (`deploy/ansible/backup_hook.sh`): Add automatic snapshot rollback function restoring prior Btrfs subvolume on failed playbook execution
  - *Verification:* `bash -n deploy/ansible/backup_hook.sh`
- [x] **FLEET-007** (`deploy/ansible/roles/common/tasks/main.yaml`): Synchronize unified developer toolchain packages (uv, just, git, ripgrep, fzf, jq) across nodes
  - *Verification:* `uv run pytest tests/test_ansible_syntax.py`
- [x] **FLEET-008** (`deploy/ansible/roles/docker_ce/tasks/main.yaml`): Enable and start docker.service with systemd user linger and group permissions for lyra
  - *Verification:* `uv run pytest tests/test_ansible_syntax.py`
- [x] **FLEET-009** (`deploy/ansible/playbooks/preflight_backup.yaml`): Author standalone preflight backup playbook triggering local Btrfs and /etc archive snapshots
  - *Verification:* `uv run pytest tests/test_ansible_syntax.py`
- [x] **FLEET-010** (`deploy/ansible/roles/workstation_parity/tasks/main.yaml`): Implement chezmoi dotfile state reconciliation ensuring ~/.config parity between 204 and 200
  - *Verification:* `uv run pytest tests/test_ansible_syntax.py`
- [x] **FLEET-011** (`deploy/ansible/roles/preflight_snapshot/tasks/main.yaml`): Add disk space pre-check asserting minimum 5GB available before snapshot creation
  - *Verification:* `uv run pytest tests/test_ansible_syntax.py`
- [x] **FLEET-012** (`deploy/ansible/playbooks/workstation_parity.yaml`): Add tag-based selective execution allowing --tags packages, --tags config, or --tags security
  - *Verification:* `uv run pytest tests/test_ansible_syntax.py`
- [x] **FLEET-013** (`deploy/ansible/ansible.cfg`): Enforce strict host key checking, SSH multiplexing (ControlMaster), and YAML stdout callback format
  - *Verification:* `uv run pytest tests/test_ansible_syntax.py`
- [x] **FLEET-014** (`deploy/ansible/roles/workstation_parity/tasks/main.yaml`): Generate Markdown drift audit report saved to docs/dev/ai/audit/fleet-drift-latest.md
  - *Verification:* `uv run pytest tests/test_ansible_syntax.py`
- [x] **FLEET-015** (`tests/test_ansible_syntax.py`): Comprehensive test suite verifying playbooks syntax, inventory structure, role defaults, and backup hooks
  - *Verification:* `uv run pytest tests/test_ansible_syntax.py`
