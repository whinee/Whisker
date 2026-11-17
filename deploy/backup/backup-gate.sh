#!/usr/bin/env bash
# ExecCondition gate for whisker-backup-job.service.
# Exit 0 lets the job run. Exit 1 skips it when the operator has paused backups.
# Missing or unreadable mode file means "on", matching whisker.backup.throttle.read_mode.
set -euo pipefail

dir="${WHISKER_BACKUP_STATE_DIR:-/var/lib/whisker-backup}"
mode="$(head -n 1 "${dir}/mode" 2>/dev/null || true)"
mode="${mode//[[:space:]]/}"

if [[ "$mode" == "pause" ]]; then
  echo "whisker-backup: paused by operator, job skipped" >&2
  exit 1
fi
exit 0
