# INFRA-00 Audit Report: VM 300 vzdump & Storage Verification

- Date: 2026-11-18
- Operator/Subagent: subagent-01-infra-vzdump
- Target Hypervisor: P01.21.003 (cezanne-kuro-neko / 10.0.0.3)
- Target Storage Guest: P01.21.030 (ckn-omv-main / 10.0.0.30)
- Signal Marker: `/tmp/infra-00-vzdump-verified`

## 1. Reachability & Initial State

- Host `10.0.0.3` (`cezanne-kuro-neko`): Reachable via non-interactive SSH with key auth.
- Host `10.0.0.30` (`ckn-omv-main`): Reachable via SSH (host key accepted via `-o StrictHostKeyChecking=accept-new`).
- VPN addresses `100.86.0.3` (No route to host) and `100.86.0.30`. LAN path used (`10.0.0.3` / `10.0.0.30`).
- Proxmox storage status (`pvesm status` on 003):
  - `local` (dir, `/var/lib/vz`): Total 98,497,780 KiB, Used 12,885,276 KiB, Available 80,562,956 KiB (13.08% used).
  - `local-lvm` (lvmthin): Total 354,275,328 KiB, Used 232,369,187 KiB, Available 121,906,140 KiB (65.59% used).
- Physical disk passthrough topology:
  - ST1000DM010-2EP102 (`sdc`, 931.5G, serial ZN1AYCZC) with partition `sdc1` (btrfs) is passed through directly to VM 300 (`ckn-omv-main`) via `scsi4: /dev/disk/by-id/ata-ST1000DM010-2EP102_ZN1AYCZC,backup=0`.
  - Hitachi HDT725050VLA360 (`sdb`, 465.8G) is also passed through as `scsi2` (`backup=0`).
  - Because `sdc1` is mounted and managed inside VM 300, hypervisor-level mounting of `sdc1` was prohibited by coordinator directive to avoid filesystem corruption.

## 2. 1TB HDD 1 Space Audit (Inside VM 300)

- Mountpoint: `/export/1tb-hdd-1` (`/dev/sdc1`, btrfs)
- Total size: 932 GB
- Used: 579 GB (63%)
- Available: 348 GB
- Top consumers (`du -h --max-depth=3 /export/1tb-hdd-1 | sort -rh | head -20`):
  - `576G /export/1tb-hdd-1`
  - `294G /export/1tb-hdd-1/K11 Klik-A-Snap`
  - `275G /export/1tb-hdd-1/K11 Klik-A-Snap/90-99 Portfolio of Outputs`
  - `273G /export/1tb-hdd-1/P01 Lyra Personal`
  - `105G /export/1tb-hdd-1/P01 Lyra Personal/20-29 Sysadmin`
  - `103G /export/1tb-hdd-1/P01 Lyra Personal/20-29 Sysadmin/21 Devices`
  - `81G /export/1tb-hdd-1/P01 Lyra Personal/60-69 Media`
  - `53G /export/1tb-hdd-1/K11 Klik-A-Snap/90-99 Portfolio of Outputs/90 Area management ⚙️`
  - `53G /export/1tb-hdd-1/K11 Klik-A-Snap/90-99 Portfolio of Outputs/9022 Emmanuel Resurreccion Congressional Integrated High School ID`
  - `51G /export/1tb-hdd-1/P01 Lyra Personal/00-09 System`
  - `47G /export/1tb-hdd-1/P01 Lyra Personal/00-09 System/01 Inbox`
  - `46G /export/1tb-hdd-1/P01 Lyra Personal/60-69 Media/61 Multimedia`
  - `35G /export/1tb-hdd-1/P01 Lyra Personal/60-69 Media/69 Porn`
  - `35G /export/1tb-hdd-1/K11 Klik-A-Snap/90-99 Portfolio of Outputs/9017 Gregoria de Jesus ES School ID 2025`
  - `35G /export/1tb-hdd-1/K11 Klik-A-Snap/90-99 Portfolio of Outputs/9012 Malagasang 1 ES School ID 2025`
  - `33G /export/1tb-hdd-1/K11 Klik-A-Snap/90-99 Portfolio of Outputs/9019 Himamaylan National High School ID`
  - `24G /export/1tb-hdd-1/P01 Lyra Personal/130-139 Server Archive/31 Programs Data`
  - `24G /export/1tb-hdd-1/P01 Lyra Personal/130-139 Server Archive`
  - `24G /export/1tb-hdd-1/K11 Klik-A-Snap/90-99 Portfolio of Outputs/9023 Nabua National High School ID`
  - `23G /export/1tb-hdd-1/K11 Klik-A-Snap/90-99 Portfolio of Outputs/9018 Buhay na Tubig ES School ID 2025`

## 3. vzdump Execution & Verification

- Command: `vzdump 300 --mode snapshot --compress zstd --dumpdir /var/lib/vz/dump`
- Destination directory: `/var/lib/vz/dump` on `003` (Proxmox host `local` volume, 77 GB available before job)
- VM Status: Running (`ckn-omv-main`, 64G boot disk `local-lvm:vm-300-disk-0`)
- Excluded disks: `scsi2` (500GB raw), `scsi4` (1TB raw) via `backup=no` VM configuration
- Backup start time: 2026-11-18 04:46:31
- Backup end time: 2026-11-18 04:50:13 (duration: 3 minutes 42 seconds)
- Transferred: 64.00 GiB in 221 seconds (296.5 MiB/s)
- Exit code: 0
- Resulting archive:
  - Path: `/var/lib/vz/dump/vzdump-qemu-300-2026_11_18-04_46_31.vma.zst`
  - Compressed size: 27.33 GB (28 GB on disk)
  - Integrity check: `zstd -t /var/lib/vz/dump/vzdump-qemu-300-2026_11_18-04_46_31.vma.zst` returned valid stream: 59,752,231,936 bytes uncompressed.

## 4. Verification Gate Passed

- `/tmp/infra-00-vzdump-verified` written on local host.
- Host-mutating subagents are unblocked to proceed with INFRA-00 and subsequent operations.
