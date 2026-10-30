# Desktop Reliability Diagnostic & Proposals (Lane D / D1 — Phase 0)

- **Date:** 2026-10-30
- **Auditor:** Layer 1 Orchestrator
- **Subject:** Obsidian Flatpak, Bubblewrap, Thunar, CIFS Mount Freezes
- **Classification:** Read-Only Audit & Tier M Proposed Interventions

---

## 1. Problem Statement

Obsidian Flatpak hangs or fails to launch when remote OMV CIFS shares (`//10.0.0.30/*` mounted at `/mnt/...`) are offline or unreachable. Local file managers (Thunar) and file dialogs exhibit unresponsiveness under identical conditions.

---

## 2. Live Findings & Root Cause Analysis

1. **Bubblewrap Version & Flatpak Sandbox:**
   - Host `bwrap` is `0.12.0`.
   - Flatpak app `md.obsidian.Obsidian` has sandbox filesystem permission `filesystems=...;/mnt;...`.
   - Under Flatpak/bubblewrap architecture (see upstream bubblewrap issue #541), when a sandbox initializes, bubblewrap binds or stats configured mount points (`/mnt`). If an entry under `/mnt` is an unreachable network mount (CIFS/NFS), kernel stat calls block until network timeout, freezing sandbox initialization or causing the GUI to hang entirely.
2. **Mount Architecture in `/etc/fstab`:**
   - Mounts currently use `/mnt/ckn-omv-main-*`.
   - Any app granted global `/mnt` access will hit kernel blockades when `10.0.0.30` drops.
3. **Recent Files Workaround Status:**
   - Previous clearing of Obsidian `Recent Files` / workspace cache alleviated immediate startup triggers within the Electron layer, but did **not** fix the bubblewrap/mount-point kernel freeze when `/mnt` is probed.

---

## 3. Tier M Remediation Proposals (For Approval)

### Option 1 (Recommended): Constrain Flatpak Filesystem Scope
Instead of giving Obsidian blanket access to `/mnt`, restrict permissions to local working trees and only explicitly mounted paths, or use Flatpak user override:
```sh
# Exact command:
flatpak override --user --nofilesystem=/mnt md.obsidian.Obsidian
flatpak override --user --filesystem=/home/lyra md.obsidian.Obsidian
```
- **Pros:** 100% user-space, zero root risk, prevents Obsidian from ever hanging on unreachable `/mnt` CIFS shares.
- **Rollback:** `flatpak override --user --reset md.obsidian.Obsidian`

### Option 2: Systemd Automount with Aggressive Timeout
Configure `x-systemd.automount,x-systemd.idle-timeout=60,x-systemd.device-timeout=5s` in `/etc/fstab` for CIFS mounts.
- **Pros:** Mounts only on access, drops when idle, unblocks system boot.
- **Cons:** Requires `sudo` edit to `/etc/fstab`.

---

## 4. Phone Mic as a Service Diagnostic (D2)

The current manual script:
```sh
bash -c 'pkill -x pw-loopback; sleep 1; pw-loopback -n phone_mic_loop --capture-props="media.class=Audio/Sink node.name=phone_mic node.description=PhoneMic" --playback-props="media.class=Audio/Source node.name=phone_mic_src node.description=PhoneMicSource" & LOOP=$!; trap "kill $LOOP" EXIT; adb -d tcpip 5555; sleep 2; until adb connect 10.0.0.206:5555 | grep -q connected; do sleep 1; done; PULSE_SINK=phone_mic PIPEWIRE_NODE=phone_mic scrcpy -s 10.0.0.206:5555 --no-video --no-window --audio-source=mic'
```

### Proposed Tier M User Service:
A clean systemd user service (`~/.config/systemd/user/phone-mic.service`) with `Restart=always` and `RestartSec=5s`, split into an idempotent runner script. Proposal is ready for Step 4 / Phase 1 execution upon approval.
