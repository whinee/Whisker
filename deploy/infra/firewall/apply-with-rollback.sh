#!/bin/sh
# SEC-01 / SRC-010-07: apply an nftables allowlist with a 60-second deadman rollback.
#
# Usage: apply-with-rollback.sh <host> <allowlist.nft> <health-check-command>
#
# Order:
#   1. Save the live ruleset to $FW_GOOD (default /root/fw-good.nft), mode 600.
#   2. Arm `systemd-run --on-active=60 --unit=fw-rollback nft -f $FW_GOOD`.
#   3. Apply the allowlist with `nft -f`.
#   4. Run the health check through `sh -c`. Cancel the timer only on exit 0.
#      On failure, print state and exit 1. The timer stays armed and restores
#      the saved ruleset after 60 seconds.

set -euo pipefail

usage() {
	echo "usage: $0 <host> <allowlist.nft> <health-check-command>" >&2
	exit 2
}

[ "$#" -eq 3 ] || usage

host=$1
allowlist=$2
health=$3

[ -n "$host" ] || usage
[ -f "$allowlist" ] || {
	echo "error: allowlist not found: $allowlist" >&2
	exit 2
}

FW_GOOD=${FW_GOOD:-/root/fw-good.nft}
NFT_BIN="$(command -v nft || echo /usr/sbin/nft)"

echo "[$host] saving current ruleset to $FW_GOOD"
umask 077
"$NFT_BIN" list ruleset >"$FW_GOOD"
chmod 600 "$FW_GOOD"

echo "[$host] arming 60s deadman rollback (fw-rollback)"
systemd-run --on-active=60 --unit=fw-rollback "$NFT_BIN" -f "$FW_GOOD"

echo "[$host] applying $allowlist"
if ! "$NFT_BIN" -f "$allowlist"; then
	echo "[$host] FAILED: nft -f rejected $allowlist. Rollback stays armed." >&2
	exit 1
fi

echo "[$host] running health check: $health"
if sh -c "$health"; then
	systemctl stop fw-rollback.timer
	echo "[$host] OK: health check passed, rollback cancelled"
	exit 0
fi

echo "[$host] FAILED: health check exited non-zero. Rollback stays armed and restores $FW_GOOD in 60s." >&2
echo "[$host] current ruleset:" >&2
"$NFT_BIN" list ruleset >&2 || true
exit 1
