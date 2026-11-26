# Workstream: Security, Fleet & Infrastructure

Target Domain File: `docs/dev/ai/tasks/10-infra-security.md`
Total Tasks: 15

---

- [x] **INFRA-001** (`src/security/pentester.py`): Integrate PenTester vulnerability scanner into Whisker Constellation
  - *Verification:* `uv run pytest tests/test_security.py`
- [x] **INFRA-002** (`src/security/fences.py`): Implement rate-limiting network fence preventing port flood against 10.0.0.1
  - *Verification:* `uv run pytest tests/test_security.py`
- [x] **INFRA-003** (`src/security/fences.py`): Add VPS abuse protection: block automated penetration scans against remote IPs
  - *Verification:* `uv run pytest tests/test_security.py`
- [x] **INFRA-004** (`src/security/secrets.py`): Implement rbw offline secret wrapper securely caching credentials in memory
  - *Verification:* `uv run pytest tests/test_security.py`
- [x] **INFRA-005** (`src/security/secrets.py`): Integrate BidirectionalRedactor ensuring zero secret tokens leak to external APIs
  - *Verification:* `uv run pytest tests/test_security.py`
- [x] **INFRA-006** (`scripts/infra/migrate_omv_storage.sh`): Verify non-destructive OMV storage migration script with --dry-run check
  - *Verification:* `bash -n scripts/infra/migrate_omv_storage.sh`
- [x] **INFRA-007** (`deploy/syncthing.stignore`): Enforce .stignore deployment across all peer nodes excluding .git/ and build dirs
  - *Verification:* `test -f deploy/syncthing.stignore`
- [x] **INFRA-008** (`deploy/backup/restic-backup.sh`): Configure Restic backup script targeting Pulsed Media 2TB Eternal Väinämöinen
  - *Verification:* `bash -n deploy/backup/restic-backup.sh`
- [x] **INFRA-009** (`deploy/backup/backup.env.example`): Document client-side repository encryption password and SFTP target configuration
  - *Verification:* `test -f deploy/backup/backup.env.example`
- [x] **INFRA-010** (`deploy/ansible/`): Verify Ansible workstation parity playbooks with ansible-playbook --syntax-check
  - *Verification:* `uv run pytest tests/test_ansible_syntax.py`
- [x] **INFRA-011** (`deploy/ansible/backup_hook.sh`): Implement Btrfs subvolume pre-execution snapshot wrapper before state mutation
  - *Verification:* `uv run pytest tests/test_ansible_syntax.py`
- [x] **INFRA-012** (`deploy/ansible/`): Add Fedora package manager guard selecting docker-ce and avoiding moby-engine
  - *Verification:* `uv run pytest tests/test_ansible_syntax.py`
- [x] **INFRA-013** (`deploy/backup/restic-canary.sh`): Implement automated canary restore verification testing backup recovery weekly
  - *Verification:* `bash -n deploy/backup/restic-canary.sh`
- [x] **INFRA-014** (`src/security/fences.py`): Add automatic token expiration wiping cached session keys after 1 hour idle
  - *Verification:* `uv run pytest tests/test_security.py`
- [x] **INFRA-015** (`tests/test_security.py`): Comprehensive test suite verifying network fences, redaction, and secret isolation
  - *Verification:* `uv run pytest tests/test_security.py`
