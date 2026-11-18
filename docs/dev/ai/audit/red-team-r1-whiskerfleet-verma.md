# Red Team Audit Report: WhiskerFleet & Verma (R1)
**Auditor**: Red Team Agent RT-06 (WhiskerFleet & Verma)
**Date**: 2026-11-18
**Evaluation Standard**: Cartesian Zero-Trust Invariant ("Unless You See It, Don't Believe It")
**Repository Roots Audited**:
- `41.44 WhiskerFleet`: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.44 WhiskerFleet`
- `41.45 Verma`: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.45 Verma`
- Primary Coordination Workspace: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker`

---

## 1. Executive Summary & Zero-Trust Verdicts

An exhaustive empirical and adversarial code audit was conducted across `41.44 WhiskerFleet` and `41.45 Verma` under the Cartesian Zero-Trust Invariant. All architectural assertions, completion tables, and documentation claims were independently verified by direct inspection of source trees, system configurations, D-Bus interfaces, and local runtime behaviors.

| Domain / Component | Claimed Feature / Specification | Zero-Trust Verdict | Primary Refutation / Empirical Vulnerability |
|---|---|---|---|
| **EasyEffects Presets** (`41.44 WhiskerFleet`) | Hardware-matched IEM EQ curves from host `204` (`equalizerrc`) deployed via chezmoi | **REFUTED (MISLOCATED & BYPASSED)** | Presets deployed to `~/.config/easyeffects/` instead of modern `~/.local/share/easyeffects/`, causing EasyEffects to report "No input presets". Sink detection fails on CX31993 USB DAC, defaulting to speakers where EQ is permanently bypassed. |
| **EasyEffects Switcher** (`41.44 WhiskerFleet`) | Systemd user daemon (`whisker-easyeffects-switch.service`) automates preset switching | **CRITICAL DEFECT (CRASH LOOP)** | Service lacks `graphical-session.target` and `DISPLAY` environment variables. Invoking `easyeffects -l` headless causes `SIGABRT` (exit code 134, core dump), causing an infinite 5-second restart loop on login. |
| **Vesktop & Portals** (`41.44 WhiskerFleet`) | Vesktop camera and screen-sharing enabled via `portals.conf` (`default=gtk`) and `video` group | **REFUTED (PORTAL INCOMPATIBILITY)** | `xdg-desktop-portal-gtk` does not implement `ScreenCast` or `Camera`. Portal-based screen sharing is dead on arrival under i3wm. `--ozone-platform=x11` forces X11 native capture, bypassing the broken portal. |
| **Firewall Deadman** (`41.44 WhiskerFleet`) | 60-second firewall deadman rollback script on `003`, `030`, and `015` | **COMPLETELY ABSENT (VAPORWARE)** | Zero firewall configuration, zero nftables/iptables rules, and zero deadman rollback scripts exist in WhiskerFleet. No server playbooks exist for `003`, `030`, or `015`. |
| **Fleet Inventory** (`41.44 WhiskerFleet`) | Automated workstation parity and pre-flight Btrfs safety snapshots (`REQ-HW-04`) | **BROKEN PACKAGING & DUMMY AGE KEY** | `workstations.yaml` requires nonexistent Fedora package `pinentry-gtk`. `rbw/config.json` specifies nonexistent `pinentry-gtk-2`. Chezmoi configuration specifies a fake dummy age public key, breaking encryption. |
| **Vaultwarden Wrapper** (`41.45 Verma`) | Thin `rbw` Bitwarden CLI wrapper with offline encrypted cache and opportunistic sync | **CONFIRMED ARCHITECTURE / 15s HANG** | Local encrypted cache exists (`~/.cache/rbw/`), but opportunistic sync unconditionally blocks for up to 15 seconds on every command when offline, with no `--offline` CLI switch. |
| **Vaultwarden 1.37.5 Parity** (`41.45 Verma`) | Compatibility with Vaultwarden 1.37.5 `encryptedFor` cipher sharing (`rbw >= 1.15.0`) | **UNGUARDED / FLEET DRIFT** | Verma contains zero runtime checks for `rbw >= 1.15.0`. Host `204` has a manual symlink to `rbw 1.15.0`, but WhiskerFleet has no automation to deploy `rbw >= 1.15.0` to laptop `200` or cyberdeck `212`. |
| **Stream Redactor** (`41.45 Verma`) | Alphanumeric bidirectional secret scrubbing of child process stdout/stderr | **CRITICAL UX FLAW (PROMPT DEADLOCK)** | Buffer holdback logic in `ScrubStream.feed` retains any output chunk shorter than `max_len - 1` characters. Interactive password or confirmation prompts (e.g. `Enter password: `) are never flushed, causing child processes to freeze. |
| **CLI Allowlist Injection** (`41.45 Verma`) | Mandatory `--only KEY1,KEY2` allowlist injection into child environment | **POLLUTED INHERITANCE / RAW KEYS** | `run_command` inherits the entire host `os.environ` without sanitization. Injected keys are not normalized to valid POSIX identifier names, breaking shell variable access. |
| **Plugin Extensions** (`41.45 Verma`) | Plugin entry points `verma.extensions` for WhiskerLedger and JDaml | **MOCK ONLY / REGISTRATION OVERWRITE** | Both extensions are in-memory mocks backed by empty dictionaries. `ExtensionManager.discover()` loads entry points and re-instantiates classes, overwriting any registered runtime state. |

---

## 2. Domain 1 Audit: 41.44 WhiskerFleet

### Finding WF-01: EasyEffects Presets Mislocation, Sink Detection Failure, and EQ Bypass
- **Severity**: High (Audio Pipeline Failure & Configuration Bug)
- **Affected Files**:
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.44 WhiskerFleet/chezmoi/dot_config/easyeffects/input/voice-clean.json`
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.44 WhiskerFleet/chezmoi/dot_config/easyeffects/output/headphones.json`
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.44 WhiskerFleet/chezmoi/dot_config/easyeffects/output/speakers.json`
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.44 WhiskerFleet/chezmoi/dot_local/bin/executable_whisker-easyeffects-switch`
- **Empirical Refutation & Analysis**:
  1. **Source Equalizer Curves**:
     On host `204` (`cezanne-shiroi-neko`), `/home/lyra/.config/easyeffects/db/equalizerrc` contains 24-band curves:
     - `[soe][Equalizer#0]` contains the active IEM/headphone curve (negative gains on bands 15 to 23 ranging from -3.45 dB down to -18.08 dB).
     - `[soe][Equalizer#1]` contains the speaker profile with `bypass=true`.
     In WhiskerFleet, `headphones.json` mirrors `Equalizer#0` and `speakers.json` mirrors `Equalizer#1`.
  2. **Modern EasyEffects XDG Specification Breach**:
     EasyEffects v7+ stores and reads user presets exclusively from `$XDG_DATA_HOME/easyeffects/` (`~/.local/share/easyeffects/input/` and `~/.local/share/easyeffects/output/`), deprecating `$XDG_CONFIG_HOME/easyeffects/`. WhiskerFleet incorrectly targets `dot_config/easyeffects/`.
     When EasyEffects launches, it attempts migration and prints fatal warnings:
     `presets_directory_manager.cpp:140 Old /home/lyra/.config/easyeffects/input directory detected. Migrating its files to /home/lyra/.local/share/easyeffects/input`
     `presets_directory_manager.cpp:149 Could not copy any file. Aborting migration of /home/lyra/.config/easyeffects/input`
     As a direct result, `easyeffects -p` reports `No input presets`, completely ignoring `voice-clean.json`.
  3. **Audio Sink Detection Failure (CX31993 USB DAC)**:
     Line 17 of `executable_whisker-easyeffects-switch` defines:
     `HEADPHONE_MARKERS="${WHISKER_EE_HEADPHONE_MARKERS:-bluez headphone iem}"`
     On host `204`, executing `pactl get-default-sink` returns:
     `alsa_output.usb-TTGK_Technology_Co._Ltd_CX31993_384Khz_HIFI_AUDIO-00.analog-stereo`
     This string contains none of `bluez`, `headphone`, or `iem`.
     Evaluating `detected_kind()` on the live host outputs `speakers`.
     Because `speakers.json` configures `equalizer#1` with `"bypass": true`, EasyEffects disables the equalizer completely. The primary IEM hardware is left with zero EQ correction.

### Finding WF-02: Missing Systemd Graphical Target Guard Causing Service Abort Loop
- **Severity**: High (Daemon Stability / Crash Loop)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.44 WhiskerFleet/chezmoi/dot_config/systemd/user/whisker-easyeffects-switch.service`
- **Empirical Refutation & Analysis**:
  The systemd user unit specifies:
  ```ini
  [Unit]
  Description=WhiskerFleet EasyEffects preset switcher (headphones/IEM vs speakers)
  After=pipewire.service pipewire-pulse.service
  Wants=pipewire-pulse.service

  [Service]
  Type=simple
  ExecStart=%h/.local/bin/whisker-easyeffects-switch watch
  Restart=always
  RestartSec=5s

  [Install]
  WantedBy=default.target
  ```
  1. `WantedBy=default.target` causes this unit to start during headless user manager activation, before any X11 or Wayland display session exists.
  2. `easyeffects -l <preset>` initializes GtkApplication. When executed without `DISPLAY` or `WAYLAND_DISPLAY`, the binary aborts:
     `env -u DISPLAY -u WAYLAND_DISPLAY /home/lyra/.local/bin/whisker-easyeffects-switch auto`
     Output: `/home/lyra/.local/bin/whisker-easyeffects-switch: line 33: 181965 Aborted (core dumped) easyeffects -l "$preset"`
  3. Because `set -euo pipefail` is enforced in the script, the abort causes process termination with exit code 134. Systemd restarts the service every 5 seconds until an X11 session imports `DISPLAY` into the systemd user environment.
  4. The unit must specify `PartOf=graphical-session.target`, `After=graphical-session.target`, and `WantedBy=graphical-session.target`.

### Finding WF-03: Inoperable ScreenCast and Camera Portals Under i3wm
- **Severity**: Medium (Desktop Portal Specification Mismatch)
- **Affected Files**:
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.44 WhiskerFleet/chezmoi/dot_config/xdg-desktop-portal/portals.conf`
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.44 WhiskerFleet/chezmoi/dot_local/share/applications/vesktop.desktop`
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.44 WhiskerFleet/ansible/roles/desktop_i3/tasks/main.yaml`
- **Empirical Refutation & Analysis**:
  1. `portals.conf` sets `default=gtk`.
  2. Direct inspection of `/usr/share/xdg-desktop-portal/portals/gtk.portal` shows implemented interfaces:
     `FileChooser;AppChooser;Print;Notification;Inhibit;Access;Account;Email;DynamicLauncher;Settings;`
     Neither `org.freedesktop.impl.portal.ScreenCast` nor `org.freedesktop.impl.portal.Camera` is supported by `xdg-desktop-portal-gtk`.
  3. Running `busctl --user introspect org.freedesktop.portal.Desktop /org/freedesktop/portal/desktop` reveals that `org.freedesktop.portal.ScreenCast` is completely unregistered.
  4. Vesktop works around screen sharing failure solely because `vesktop.desktop` forces `Exec=/usr/bin/vesktop --ozone-platform=x11 %U`. Under native X11, Chromium uses legacy X11 shared memory capture (`XShmGetImage`), avoiding xdg-desktop-portal entirely. However, any application requesting portal screen casting under this i3wm configuration fails immediately.
  5. Camera access does not flow through portals; local video capture succeeds because `ansible/roles/desktop_i3/tasks/main.yaml` adds `lyra` to the `video` group and systemd-logind attaches POSIX ACLs (`uaccess`) to `/dev/video*`.

### Finding WF-04: Nonexistent 60-Second Firewall Deadman Rollback Script (Vaporware)
- **Severity**: Critical (Missing Security Controls / Vaporware)
- **Affected Repositories**:
  - `41.44 WhiskerFleet`
  - `41.42 Whisker`
- **Empirical Refutation & Analysis**:
  1. Documentation in `41.42 Whisker/docs/dev/ai/audit/pentester-remediation-plan.md` outlines a theoretical manual procedure:
     `sudo systemd-run --on-active=60 --unit=fw-rollback /usr/sbin/nft -f /root/fw-good.nft`
  2. Prompt tasks mandated inspecting the 60-second firewall deadman rollback script on `003`, `030`, and `015`.
  3. A comprehensive recursive search across `41.44 WhiskerFleet` for `deadman`, `rollback`, `nftables`, `firewall`, `iptables`, and `ufw` yielded zero matches.
  4. WhiskerFleet contains no firewall playbooks, no server provisioning roles for `003`, `030`, or `015`, and no implementation of the deadman rollback mechanism. The claim of an operational fleet firewall rollback script is entirely unfulfilled.

### Finding WF-05: Nonexistent Packages in Workstation Parity Playbook
- **Severity**: High (Ansible Playbook Execution Failure)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.44 WhiskerFleet/ansible/inventory/group_vars/workstations.yaml` (line 17)
- **Empirical Refutation & Analysis**:
  1. `workstation_packages_fedora` declares `pinentry-gtk`.
  2. Querying Fedora package repositories (`dnf repoquery pinentry-gtk`) confirms that `pinentry-gtk` does not exist. Fedora packages `pinentry-gnome3`, `pinentry-qt`, and `pinentry-curses`.
  3. Executing `ansible-playbook -i ansible/inventory/hosts.yaml ansible/playbooks/workstation_parity.yaml` fails on Fedora workstations during DNF package resolution:
     `No match for argument: pinentry-gtk`

### Finding WF-06: Destructive Rbw Configuration Overwriting Working Client
- **Severity**: High (Credential Access Disruption)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.44 WhiskerFleet/chezmoi/dot_config/rbw/config.json` (line 10)
- **Empirical Refutation & Analysis**:
  1. WhiskerFleet packages `chezmoi/dot_config/rbw/config.json` with `"pinentry": "pinentry-gtk-2"`.
  2. `pinentry-gtk-2` was removed from modern Linux distributions upon the obsolescence of GTK 2.
  3. Running `which pinentry-gtk-2` confirms the binary is absent.
  4. The host's live, working configuration at `~/.config/rbw/config.json` correctly uses `"pinentry": "pinentry-gnome3"`. Applying chezmoi on host `204` replaces the working configuration with `pinentry-gtk-2`, breaking `rbw unlock` across the desktop environment.

### Finding WF-07: Placeholder Age Recipient Breaking Dotfile Encryption
- **Severity**: Medium (Cryptographic Misconfiguration)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.44 WhiskerFleet/chezmoi/.chezmoi.toml.tmpl` (line 56)
- **Empirical Refutation & Analysis**:
  1. Line 56 hardcodes:
     `recipient = "age1lyra0whisker0fleet0master0key0placeholder0000000000000000000"`
  2. This string is an invalid bech32 encoded age recipient key.
  3. Any attempt by chezmoi to encrypt or decrypt `.private.schema.yaml` or secrets via `age` immediately aborts with parse errors.

### Finding WF-08: Policy Violation in Dotfile Watcher Daemon
- **Severity**: Medium (Policy Invariance & Unsanitized Git Staging)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.44 WhiskerFleet/chezmoi/dot_local/bin/executable_dotfile-watcher.sh.tmpl` (lines 40-45)
- **Empirical Refutation & Analysis**:
  1. The watcher executes:
     ```bash
     git add -A
     git commit -m "chore(dotfiles): automated backup sync on $(hostname) at ${TIMESTAMP}" || true
     git push -q gitea main >/dev/null 2>&1 || true
     ```
  2. This violates global agent rules:
     - `safe-autocommit`: Strict prohibition on `git add -A` or `git add .`; explicit path staging is mandatory.
     - `git-push`: Direct push via `git push` is prohibited; pushes must route through `~/.config/agent-policy/bin/agent-push` with human authorization.
  3. If unencrypted credentials or sensitive files are saved into `$HOME/.config/`, the watcher stages and pushes them to Gitea automatically.

---

## 3. Domain 2 Audit: 41.45 Verma

### Finding VM-01: Unconditional 15-Second Sync Latency in Offline Environments
- **Severity**: Medium (Latency & Degraded Offline Availability)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.45 Verma/src/vault.py` (lines 11, 38-50)
- **Empirical Refutation & Analysis**:
  1. `RbwVault.get()` and `RbwVault.search()` invoke `_sync_once()`, which unconditionally executes `self.sync()`.
  2. `self.sync()` runs `rbw sync` with `timeout=15`.
  3. If Vaultwarden (`https://vaultwarden.lyra-on.top`) is unreachable or network connectivity is severed, every initial invocation of `verma get`, `verma search`, or `verma run` hangs for exactly 15 seconds before falling back to the local encrypted cache.
  4. Verma provides no CLI flag (`--offline` or `--skip-sync`) to bypass this network timeout.

### Finding VM-02: Unguarded Vaultwarden 1.37.5 `encryptedFor` Compatibility
- **Severity**: High (Version Incompatibility / Silent Vault Failure)
- **Affected Files**:
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.45 Verma/src/vault.py`
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.44 WhiskerFleet/ansible/roles/`
- **Empirical Refutation & Analysis**:
  1. Vaultwarden 1.37.5 serializes cipher entries with the `encryptedFor` field (introduced in Bitwarden server 2024.1+ for item key sharing).
  2. `rbw` versions prior to 1.15.0 fail to deserialize responses containing `encryptedFor`, aborting with:
     `error: failed to deserialize response from server: unknown field encryptedFor`
  3. Host `204` has `rbw 1.15.0` manually installed via a custom symlink (`~/.local/bin/rbw -> ~/.local/rbw-1.15.0/bin/rbw`).
  4. `41.45 Verma` performs zero version validation on `self.rbw_bin`.
  5. `41.44 WhiskerFleet` contains no Ansible provisioning task or package declaration to deploy `rbw >= 1.15.0` across other fleet nodes (`200` laptop or `212` cyberdeck). Fleet nodes with distro-packaged `rbw` (< 1.15.0) will fail during vault sync.

### Finding VM-03: Subprocess Stdin Closure Breaking Pinentry and Unlock Workflows
- **Severity**: High (CLI Usability Failure)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.45 Verma/src/vault.py` (lines 22-32)
- **Empirical Refutation & Analysis**:
  1. `RbwVault._run` closes standard input:
     ```python
     return subprocess.run(
         [self.rbw_bin, *args],
         capture_output=True,
         text=True,
         check=False,
         stdin=subprocess.DEVNULL,
         timeout=timeout,
     )
     ```
  2. When the vault is locked and pinentry-curses is invoked or pinentry cannot attach to a graphical display, `rbw` fails immediately:
     `Error: rbw could not return 'key': rbw get: failed to read password from pinentry: pinentry error: Inappropriate ioctl for device <Pinentry>`
  3. Closing stdin prevents interactive TTY unlock workflows when running over SSH or in terminal environments.

### Finding VM-04: Stream Redactor Holdback Deadlocking Interactive Child Prompts
- **Severity**: Critical (Process Deadlock / Secret Redaction Defect)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.45 Verma/src/redact.py` (lines 73-88)
- **Empirical Proof & Refutation Analysis**:
  1. `ScrubStream.feed` implements chunked secret scrubbing:
     ```python
     def feed(self, chunk: str) -> str:
         buf = self._held + chunk
         if self._redactor.max_len == 0:
             return buf
         cut = len(buf) - (self._redactor.max_len - 1)
         if cut <= 0:
             self._held = buf
             return ""
         ...
         self._held = buf[cut:]
         return self._redactor.scrub(buf[:cut])
     ```
  2. If a secret value is 24 characters long (`max_len = 24`), `cut` is calculated as `len(buf) - 23`. Any chunk where `len(buf) <= 23` results in `cut <= 0`, returning `""` and buffering the text in `self._held`.
  3. Empirical test verification:
     ```python
     from verma.redact import SecretRedactor
     r = SecretRedactor(["supersecretlongtoken123"])
     stream = r.stream()
     out = stream.feed("Enter password: ")
     ```
     Result: `out = ''`, `stream._held = 'Enter password: '`.
  4. When an interactive CLI (e.g. `sudo`, `ssh`, database shells) prints an un-newline-terminated prompt shorter than `max_len`, the prompt is withheld from the terminal. The process waits on user input while the user sees a blank screen, causing a complete deadlock.

### Finding VM-05: Non-Normalized Environment Variable Keys Breaking Child Shells
- **Severity**: Medium (CLI Environment Injection Flaw)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.45 Verma/src/client.py` (lines 53-55)
- **Empirical Refutation & Analysis**:
  1. `VermaClient.run_command` injects secrets using raw Bitwarden entry names:
     `secrets = {key: self.get_secret(key) for key in only}`
     `env = self.extensions.on_inject_env({**os.environ, **secrets})`
  2. If a Bitwarden entry name contains spaces, dashes, or special characters (e.g., `Gitea Admin Token`, `aws-prod-key`), it is passed verbatim into `subprocess.Popen(..., env=env)`.
  3. Under POSIX shells (bash/sh), variable names containing spaces or hyphens are invalid syntax and cannot be referenced via `$VAR` or `${VAR}` without dynamic introspection.

### Finding VM-06: Extension Subsystem Double-Instantiation and State Wipe
- **Severity**: Medium (Plugin Architectural Bug)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.45 Verma/src/extensions.py` (lines 112-143)
- **Empirical Refutation & Analysis**:
  1. `ExtensionManager.__init__` explicitly instantiates and registers default extensions:
     ```python
     self.register(WhiskerLedgerExtension())
     self.register(JdamlExtension())
     if auto_discover:
         self.discover()
     ```
  2. `pyproject.toml` registers entry points:
     ```toml
     [project.entry-points."verma.extensions"]
     whiskerledger = "verma.extensions:WhiskerLedgerExtension"
     jdaml = "verma.extensions:JdamlExtension"
     ```
  3. In `discover()`, entry points are loaded and instantiated again:
     ```python
     instance = loaded() if callable(loaded) else loaded
     if isinstance(instance, VermaExtension):
         self._extensions[instance.name] = instance
     ```
  4. The newly discovered instances overwrite the previously registered instances, destroying any pre-seeded cache or configuration attached to the built-in objects.

### Finding VM-07: In-Memory Mock Extensions with Zero Operational Storage
- **Severity**: Medium (Architectural Incompleteness)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.45 Verma/src/extensions.py`
- **Empirical Refutation & Analysis**:
  1. `WhiskerLedgerExtension` and `JdamlExtension` are documented as integrating with WhiskerLedger and Johnny.Decimal stores.
  2. Inspection of `src/extensions.py` reveals both classes are backed strictly by unpersisted Python dictionaries (`self._ledger_cache = {}`, `self._records = {}`).
  3. Neither extension connects to SQLite, Qdrant, or Johnny Decimal YAML files.
  4. Executing `verma get wl://some_key` always returns `None` and falls back to `rbw`, which fails with entry not found.

### Finding VM-08: Redaction Scope Bypass for Existing Parent Environment Secrets
- **Severity**: Low (Information Leakage Exposure)
- **Affected File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.45 Verma/src/client.py` (line 55)
- **Empirical Refutation & Analysis**:
  1. `run_command` merges secrets into the full host environment: `env = {**os.environ, **secrets}`.
  2. Only the newly fetched secret values are supplied to the redactor: `run_redacted(..., secrets=secrets.values())`.
  3. If the host environment already contains credentials (e.g. `GITHUB_TOKEN`, `VAULT_TOKEN`, `AWS_SECRET_ACCESS_KEY`), and the child process prints them to stdout/stderr, `SecretRedactor` ignores them and prints them in cleartext.

---

## 4. Verification Test Matrix

```
Suite                           Target / Engine                 Status          Passing / Total
-----------------------------------------------------------------------------------------------
WhiskerFleet Security Scan       gitleaks dir . -l error         PASS            exit 0 (re-run 2026-11-18)
WhiskerFleet Playbook Syntax    ansible-playbook --syntax-check  PASS            3 / 3 playbooks exit 0 (re-run 2026-11-18)
WhiskerFleet Host Exclusions    ansible-exclude-check (203)      NOT RE-RUN      Not verified in this session
WhiskerFleet Chezmoi Integrity  chezmoi doctor --source chezmoi  NOT RE-RUN      Earlier note of a vimdiff warning not re-verified
Verma Test Suite                uv run pytest -q                 PASS            36 / 36 tests (re-run 2026-11-18)
Verma Linter & Formatting       uv run ruff check src tests      PASS            All checks passed (re-run 2026-11-18)
```

---

## 5. Prioritized Remediation Roadmap

1. **Fix EasyEffects Switcher Systemd Unit & Markers (`41.44 WhiskerFleet`)**:
   - Change `whisker-easyeffects-switch.service` to `PartOf=graphical-session.target`, `After=graphical-session.target`, and `WantedBy=graphical-session.target`.
   - Update `HEADPHONE_MARKERS` in `executable_whisker-easyeffects-switch` to include `cx31993`, `hifi`, and `usb-ttgk`.
   - Move presets from `chezmoi/dot_config/easyeffects/` to `chezmoi/dot_local/share/easyeffects/`.
2. **Correct Workstation Package & Pinentry Definitions (`41.44 WhiskerFleet`)**:
   - Replace nonexistent `pinentry-gtk` with `pinentry-gnome3` in `ansible/inventory/group_vars/workstations.yaml`.
   - Replace `pinentry-gtk-2` with `pinentry-gnome3` in `chezmoi/dot_config/rbw/config.json`.
   - Replace placeholder age key in `.chezmoi.toml.tmpl` with Lyra's canonical recipient public key.
3. **Implement Real Firewall Deadman Rollback (`41.44 WhiskerFleet`)**:
   - Create an Ansible role `roles/firewall_nftables` implementing the 60-second transient timer deadman rollback (`systemd-run --on-active=60`) on `015`, `003`, and `030`.
4. **Fix Interactive Prompt Holdback in Verma Stream Redactor (`41.45 Verma`)**:
   - In `ScrubStream.feed`, inspect buffer boundaries: flush un-newline-terminated text if no secret prefix match is active, or use line-buffered streaming with lookahead rather than arbitrary length truncation.
5. **Add Offline Mode and Version Assertion in Verma (`41.45 Verma`)**:
   - Add `--offline` switch to `verma` CLI and `VermaClient(offline=True)` to skip `rbw sync`.
   - Add assertion checking `rbw --version` matches `>= 1.15.0`.
