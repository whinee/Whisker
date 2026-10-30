# Sysadmin Notes Audit (Lane D — Phase 0 Read-Only Audit)

- **Date:** 2026-10-30
- **Auditor:** Layer 1 Orchestrator
- **Subject Notes:** `/home/lyra/systems/P01 Lyra Personal/20-29 Sysadmin/20 Sysadmin Management/20.20 Services.md` & `21 Devices/`
- **Scope:** Read-only inspection of host claims against live network and filesystem configuration.

---

## 1. Verified Infrastructure Reality (Local Node: Cezanne Shiroi Neko `10.0.0.204`)

| Item | Claim in Notes / SSH Config | Live Inspection Reality | Classification | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Local IP** | `10.0.0.204/24` | `enp3s0: 10.0.0.204/24`, Gateway: `10.0.0.1` | **CONFIRMED** | Matches network convention. |
| **NetBird VPN** | `100.86.0.204/16` | `wt0: 100.86.0.204/16` | **CONFIRMED** | Active NetBird tunnel interface. |
| **Router** | `10.0.0.1` | Default route via `10.0.0.1 dev enp3s0` | **CONFIRMED** | Active default gateway. |
| **OMV Server** | `cb-omv-main` (`10.0.0.20`) vs `ckn-omv-main` (`10.0.0.30`) | CIFS mounts actively mounted from `//10.0.0.30/` (`ckn-omv-main`) | **CONFIRMED** (Updated) | `10.0.0.20` is stale/retired Chromebox; `10.0.0.30` is the active server providing `1tb-hdd-1`, `500gb-hdd`, `root`, `shared`. |
| **VPS JP1-KWH** | `jp1.vps.863271.xyz:2021` / `2011` | Present in `~/.ssh/config` | **CONFIRMED** | Entrypoint configured for OneDev and admin SSH. |
| **Edge Node** | `21.015 DigitalFyre Kuro Neko` | `lyra-on.top` active domain, `21.014 Metro` confirmed retired | **CONFIRMED** | Stale Metro references triaged in AUDIT.md. |

---

## 2. CIFS & Network Mounts in `/etc/fstab`

Live inspection confirms three active CIFS mounts from `10.0.0.30`:
- `/mnt/ckn-omv-main-1tb-hdd-1`
- `/mnt/ckn-omv-main-500gb-hdd`
- `/mnt/ckn-omv-main-root`

Mounted with `soft, echo_interval=10, actimeo=1, closetimeo=1`.
These network shares are relevant to the desktop freeze issue examined in Diagnostic D1.

---

## 3. Discrepancies & Stale Notes Summary

1. `20.20 Services.md` lists legacy URLs pointing to `cb-omv-main` (`10.0.0.20`); active OMV services reside on `ckn-omv-main` (`10.0.0.30`).
2. SSH aliases in `~/.ssh/config` still include `cb-omv-main` pointing to `10.0.0.20`.
3. Draft of corrected modern sysadmin services will be produced alongside Phase 1 deliverables without touching original notes files.
