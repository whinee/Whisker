# BACKUP-01 and CLOUD-01 Repo-Side Report

Status: repo-side deliverables written. No host changes made on `030` or `036`. No push.

## Gates

- `INFRA-00`: `/tmp/infra-00-vzdump-verified` present. Archive `vzdump-qemu-300-2026_11_18-04_46_31.vma.zst`, 59752231936 bytes, `zstd_test=OK`, `vzdump_exit=0`.
- Approval: operator override cleared the NEEDS APPROVAL ballot items for BACKUP-01 and CLOUD-01.
- Host gate: no live mutation on `030` or `036` until the coordinator confirms the host and the Pulsed Media endpoint.

## Placeholders (not confirmed)

- Pulsed Media endpoint: `sftp:PULSED_USER@PULSED_HOST:/restic`.
- Restic key source: `/etc/whisker-backup/restic.key`, created on the host, never in the repo.
- Authentik OIDC client ID and secret for OpenCloud: not generated.
- `036`: not in `INVENTORY.md`. Unknown whether it is a real host or a typo for `030`.
- Ladder image: `ghcr.io/everywall/ladder:latest` is a placeholder. Pin a reviewed digest before deploy.

## Files

Backup and governor:
- `src/backup/__init__.py`
- `src/backup/__main__.py`
- `src/backup/governor.py`: governor loop and `throttle` subcommand.
- `src/backup/throttle.py`: mode state and pure decision function (`on`/`off`/`pause`).
- `tests/test_backup_throttle.py`: 10 tests, passing.

Deploy tree (`deploy/backup/`):
- `restic-backup.sh`: per-repo encrypted backup, writes SHA-256 manifest outside the repo.
- `restic-canary.sh`: samples files from the latest snapshot and checks SHA-256.
- `whisker-backup-governor.service`: runs the governor.
- `whisker-backup-job.service`: oneshot job, `Nice=19`, `IOSchedulingClass=idle`.
- `whisker-canary-codebase.service` and `.timer`: weekly.
- `whisker-canary-general.service` and `.timer`: monthly.
- `backup.env.example`: all placeholders, no secrets.

Cloud (`deploy/cloud/ladder/`):
- `compose.yaml`: loopback bind `127.0.0.1:8130`, read-only root, `cap_drop: ALL`, `no-new-privileges`, joins `whisker-net`.

Spec:
- `docs/dev/specifications/backup-review-card.md`: 6-month human-gated review card and purge rules.

## Verification

- `bash -n` passes on both restic scripts.
- `pytest tests/test_backup_throttle.py`: 10 passed.
- `python -m whisker.backup --help` runs.

## Known gaps

1. `whisker backup throttle` is not wired into the real CLI. The working form today is `python -m whisker.backup throttle <mode>`. `src/cli.py` and `pyproject.toml` have uncommitted changes from another session, so I did not edit them. Adding a `backup` subparser that calls `whisker.backup.governor.main` is one short change for that session to make.
2. `systemctl set-property --runtime` on a oneshot job unit that is not running may fail. The governor only sets it while the job runs. Confirm on the host before relying on it.
3. The governor needs root for `systemctl` and an X session for `xprintidle`. `xprintidle` is not installed on this machine (see `INVENTORY.md`). Without it, the governor uses load only.
4. Review-card wiring to WhiskerWork is specified but not built. The spec points at `/api/v1/work/tasks`.
5. Unrelated: `tests/test_music.py::test_blacklist_clears_state_and_returns_file_to_purge` fails. It predates this work.

## Next steps (blocked on coordinator)

1. Confirm host for `036`, or confirm it means `030`.
2. Confirm the Pulsed Media endpoint and place the restic key on the host.
3. Provide the Authentik OIDC client for OpenCloud.
4. Then deploy in this order: restic repos, governor, canary timers, ladder, OpenCloud spaces, copyparty archive.
