# Red Team R2 Adversarial Audit: Domain 6 (WhiskerFleet & Verma)

**Auditor**: Red Team R2 worker (Domain 6: WhiskerFleet & Verma)
**Date**: 2026-11-19 (repo clock)
**Branch**: main. Strictly zero new worktrees or branches created. Read-only inspection of disk. Never push or stage code changes.
**Live-Host Credential Quarantine**: Active. Zero live credential unlocks and zero SSH connections to live hosts (`015`, `030`, `036`).
**Standard**: Cartesian Zero-Trust ("Unless You See It, Don't Believe It"). Every specification claim, remediation report claim, and git commit claim was treated as UNVERIFIED / FALSE until empirically reproduced and observed firsthand via live commands, AST/file inspection, and runtime tests.
**Working Repositories**:
- WhiskerFleet: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.44 WhiskerFleet`
- Verma: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.45 Verma`
- Target Report: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/dev/ai/audit/red-team-r2-whiskerfleet-verma.md`

---

## 1. Executive Summary

- **Total Claims / Attack Vectors Audited**: 12
- **BROKEN / INSECURE / DRIFT**: 4 (F1, F2, F3, F4)
- **HELD / VERIFIED**: 7 (H1, H2, H3, H4, H5, H6, H7)
- **UNVERIFIED / OUT-OF-SCOPE BOUNDARY**: 1 (U1)

### Key Findings Overview
1. **EasyEffects Speaker EQ Profile Silently Disabled (`bypass: true`) (Severity: HIGH, F1)**: In `chezmoi/dot_local/share/easyeffects/output/speakers.json:8`, `"bypass": true` is hardcoded on the primary equalizer (`equalizer#1`). When switching from IEMs to speakers via `whisker-easyeffects-switch`, the speaker EQ DSP processing is bypassed entirely, emitting raw uncorrected audio while the switcher reports success.
2. **Missing `VaultLockedError` Handling in Verma `RbwVault` & CLI (Severity: HIGH, F2)**: When the Bitwarden vault is locked, `rbw` writes `error: vault is locked` to stderr and exits with a non-zero exit code. `RbwVault.get()` in `src/vault.py:58-61` blindly catches all non-zero exits and maps them to `SecretNotFoundError`. The distinct exception `VaultLockedError` (defined in `src/exceptions.py:14`) is never raised anywhere in the codebase. As a consequence, CLI calls (`verma run`, `verma get`) return exit code 2 ("not found") instead of reporting locked vault state, and programmatic callers cannot trigger an unlock flow.
3. **`verma run` Token Leak Surface on Encodings & Short Values (Severity: MEDIUM, F3)**: `SecretRedactor` / `BidirectionalRedactor` performs literal substring matching. If a child process prints a secret as base64 (e.g. `echo $SECRET | base64` or basic auth headers), URL-encoded, or hex, `run_redacted()` emits the encoded secret unscrubbed. Furthermore, single-character or short alphanumeric secrets (e.g. password "1") cause catastrophic over-scrubbing across common process output (e.g. `port 8080 id 1` becomes `port 8080 id VERMASECRET001`).
4. **`Vesktop` Package Never Installed by Ansible (Severity: LOW, F4)**: WhiskerFleet manages `dot_local/share/applications/vesktop.desktop` with `--ozone-platform=x11` to prevent screen share failures under i3wm. However, neither `workstation_parity` nor `desktop_i3` installs the `vesktop` binary or repository, leaving the desktop entry orphaned unless manually installed out-of-band by the operator.
5. **Ansible Playbook Syntax and Facts Architecture (HELD, H1 & H2)**: All 4 playbooks (`firewall_deadman.yaml`, `preflight_backup.yaml`, `site.yaml`, `workstation_parity.yaml`) pass `ansible-playbook --syntax-check` with exit code 0. Zero deprecated top-level `ansible_*` fact lookups remain in task code; all references use modern `ansible_facts[...]` dictionary access.
6. **Docker Package Hygiene (HELD, H3)**: Fedora hosts target official Docker CE repository packages (`docker-ce`, `docker-ce-cli`, `containerd.io`, `docker-compose-plugin`), eliminating conflict with Fedora upstream `moby-engine`.
7. **Verma Mandatory `--only` Allowlist (HELD, H4)**: `verma run` strictly enforces `--only <keys>`. Missing or empty `--only` immediately fails with exit code 2 or 3, blocking child process execution.

---

## 2. Attack and Verification Table

Commands executed from the respective repository roots unless noted.

| # | Inspection Item | Exact Command / Test Probe | Observed Output | Status | file:line |
|---|---|---|---|---|---|
| F1 | WhiskerFleet: EasyEffects Speaker EQ Profile active state | `grep -n '"bypass"' chezmoi/dot_local/share/easyeffects/output/*.json` | `speakers.json:8: "bypass": true`; `headphones.json:8: "bypass": false` | BROKEN (HIGH) | `chezmoi/dot_local/share/easyeffects/output/speakers.json:8` |
| F2 | Verma: rbw locked vault detection & error mapping | `grep -rn 'VaultLockedError' src/ tests/` and inspection of `src/vault.py:58-61` | `VaultLockedError` is only imported in `__init__.py` and defined in `src/exceptions.py:14`. In `src/vault.py:58-61`, any `rbw get` non-zero exit unconditionally raises `SecretNotFoundError`. | BROKEN (HIGH) | `src/vault.py:58-61`, `src/exceptions.py:14` |
| F3 | Verma: BidirectionalRedactor encoding leakage and short-token collisions | `PYTHONPATH=. .venv/bin/python -I -c 'from src.redact import SecretRedactor; import base64; r=SecretRedactor(["hunter2"]); print("b64:", base64.b64encode(b"hunter2").decode() in r.scrub(base64.b64encode(b"hunter2").decode()))'` | `b64: True`. Encoded secret passes through unredacted. For `SecretRedactor(["1"]).scrub("port 8080 id 1")`, outputs `port 8080 id VERMASECRET001`. | BROKEN (MEDIUM) | `src/redact.py:24-40` |
| F4 | WhiskerFleet: Vesktop binary package provisioning | `grep -rnE 'vesktop' ansible/` | 0 occurrences in Ansible packages or tasks. Only exists as a chezmoi desktop launcher in `chezmoi/dot_local/share/applications/vesktop.desktop`. | BROKEN (LOW) | `ansible/roles/desktop_i3/defaults/main.yaml:10-13`, `ansible/inventory/group_vars/workstations.yaml:4-22` |
| H1 | WhiskerFleet: Ansible Playbook Syntax across all playbooks | `for p in ansible/playbooks/*.yaml; do ANSIBLE_CONFIG=ansible/ansible.cfg ansible-playbook --syntax-check -i ansible/inventory/hosts.yaml "$p"; done` | All 4 playbooks exit 0 cleanly with zero parse errors. | HELD | `ansible/playbooks/*.yaml` |
| H2 | WhiskerFleet: Modern `ansible_facts[...]` dictionary access | `grep -rnE '\{\{ *ansible_(os_family\|distribution\|architecture\|processor)' ansible/` | 0 occurrences of deprecated top-level variable interpolation. All tasks use `ansible_facts["..."]`. | HELD | `ansible/roles/*/tasks/main.yaml` |
| H3 | WhiskerFleet: Fedora package management (`docker-ce` vs `moby-engine`) | Inspection of `ansible/roles/common/tasks/main.yaml:19-33` and `ansible/roles/common/defaults/main.yaml:4-10` | Official repo `https://download.docker.com/linux/fedora/docker-ce.repo` is deployed. Packages installed: `docker-ce`, `docker-ce-cli`, `containerd.io`, `docker-buildx-plugin`, `docker-compose-plugin`. No `moby-engine` references. | HELD | `ansible/roles/common/tasks/main.yaml:19-33` |
| H4 | WhiskerFleet: `.cargo/env` sourcing safety | `cat chezmoi/dot_profile.tmpl` | Line 13: `[ -f "$HOME/.cargo/env" ] && . "$HOME/.cargo/env"` guarded by file existence check. Does not error on systems without Rust. | HELD | `chezmoi/dot_profile.tmpl:13` |
| H5 | WhiskerFleet: XDG desktop portal and Vesktop launch flags | Inspection of `portals.conf`, `vesktop.desktop`, and `i3/config.tmpl:15` | `portals.conf` sets `default=gtk`. `vesktop.desktop` executes `/usr/bin/vesktop --ozone-platform=x11 %U`. `i3/config.tmpl:15` executes `dbus-update-activation-environment --systemd DISPLAY XAUTHORITY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS`. | HELD | `chezmoi/dot_config/xdg-desktop-portal/portals.conf:2`, `chezmoi/dot_local/share/applications/vesktop.desktop:7` |
| H6 | Verma: Mandatory `--only` allowlist enforcement | `.venv/bin/python -m pytest tests/test_cli.py -k test_run_requires_only` | CLI exits 2 if `--only` omitted; exits 3 if `--only` is blank/empty whitespace. Command execution blocked. | HELD | `src/cli.py:27-31, 52-58, 77-78` |
| H7 | Verma: BidirectionalRedactor streaming and reversal safety | Probed via `SecretRedactor.stream()`, `test_client.py:68-80`, and 36 unit tests | Chunk-spanning secrets (split across stream feed boundaries) correctly held in buffer and scrubbed. `unredact()` recovers original secrets losslessly. 36/36 tests pass. | HELD | `src/redact.py:65-94`, `tests/test_client.py:68-80` |
| U1 | WhiskerFleet: Live systemd user service activation on target hardware | Live SSH probe to host `204` or `200` | Quarantined per Zero-Trust instructions (no live host SSH or credential unlocks). Unit file syntax and Ansible enablement task verified statically. | UNVERIFIED | `chezmoi/dot_config/systemd/user/whisker-easyeffects-switch.service` |

---

## 3. Forensic Analysis of Findings

### Finding F1 (HIGH): EasyEffects Speaker EQ Profile Hardcoded to `bypass: true`
- **Location**: `41.44 WhiskerFleet/chezmoi/dot_local/share/easyeffects/output/speakers.json:8`
- **Evidence**:
  ```json
  {
      "output": {
          "blocklist": [],
          "plugins_order": [
              "equalizer#1"
          ],
          "equalizer#1": {
              "bypass": true,
              "num-bands": 24,
  ...
  ```
- **Analysis**:
  While `headphones.json` has `"bypass": false` (active EQ curves for IEM/headphones), `speakers.json` has `"bypass": true` on its sole configured plugin (`equalizer#1`).
  When `whisker-easyeffects-switch` detects an onboard audio or speaker sink and executes `easyeffects -l speakers`, EasyEffects loads a profile that immediately bypasses the equalizer filter block. The speaker profile is inert and fails to apply any room or desk equalization curves.
- **Remediation**:
  In `chezmoi/dot_local/share/easyeffects/output/speakers.json`, change `"bypass": true` to `"bypass": false`.

---

### Finding F2 (HIGH): Verma `RbwVault` Collapses Vault Locked Errors into `SecretNotFoundError`
- **Location**: `41.45 Verma/src/vault.py:58-61`, `src/exceptions.py:14-15`
- **Evidence**:
  ```python
  # src/vault.py:58-61
          res = self._run(args, GET_TIMEOUT_S)
          if res.returncode != 0:
              detail = res.stderr.strip() or f"exit {res.returncode}"
              raise SecretNotFoundError(f"rbw could not return '{name}': {detail}")
          return res.stdout.removesuffix("\n")
  ```
  And in `src/exceptions.py`:
  ```python
  class VaultLockedError(VermaError):
      """Raised when the vault is locked and no valid session token is provided."""
  ```
- **Analysis**:
  When `rbw` is locked, standard invocation yields `returncode != 0` with stderr containing `error: vault is locked` or `error: daemon is not running`.
  `RbwVault.get()` catches all failures indiscriminately and wraps them in `SecretNotFoundError`.
  Consequently:
  1. `VaultLockedError` is completely dead code (never instantiated or raised anywhere in Verma).
  2. The CLI `verma get <key>` or `verma run --only <key> -- <cmd>` returns exit code 2 (`SecretNotFoundError`) instead of signaling that the user must run `rbw unlock`.
  3. Upstream orchestrators or agents cannot distinguish between a missing secret key and a locked master database.
- **Remediation**:
  In `src/vault.py`, inspect `res.stderr` or `res.returncode`. If `res.stderr` contains `vault is locked` or `locked`, raise `VaultLockedError(f"Vault is locked: {detail}")`. Update `src/cli.py` to catch `VaultLockedError` and return exit code 5 (or dedicated exit status), printing instructions to unlock the vault.

---

### Finding F3 (MEDIUM): `BidirectionalRedactor` Does Not Redact Transformed/Encoded Secrets and Over-Scrubs Short Values
- **Location**: `41.45 Verma/src/redact.py:24-40`
- **Evidence**:
  ```python
  r = SecretRedactor(["hunter2"])
  import base64
  raw = "Basic " + base64.b64encode(b"user:hunter2").decode()
  scrubbed = r.scrub(raw)
  # Result: raw secret remains visible in base64: Basic dXNlcjpodW50ZXIy
  ```
  ```python
  r_short = SecretRedactor(["1", "2"])
  print(r_short.scrub("Connected to 127.0.0.1:8080 (worker 2)"))
  # Result: 'Connected to VERMASECRET00127.0.0.VERMASECRET001:8080 (worker VERMASECRET002)'
  ```
- **Analysis**:
  1. *Encoding Leakage*: Developer tooling, HTTP clients (curl), and Git tools frequently base64-encode authorization headers (`Authorization: Basic ...` or `Bearer ...`) or URL-encode tokens. `SecretRedactor` only matches raw plaintext strings. Any process output containing base64 or URL-encoded secret fragments completely leaks in stdout/stderr.
  2. *Short-Token Aggressive Over-Scrubbing*: Because `--only` can be passed any string, if an environment secret is short (e.g. numeric ID `1` or `staging`), `SecretRedactor` replaces all occurrences of that string across timestamps, ports, IP addresses, and log levels.
- **Remediation**:
  1. Add an optional helper in `SecretRedactor` to register common encodings (e.g., URL-encoded, base64 variants) for secrets of length >= 6.
  2. Enforce a minimum entropy/length threshold (e.g. len >= 4) for strings submitted to `SecretRedactor`, or emit a warning if a single-digit or common word secret is registered.

---

### Finding F4 (LOW): Vesktop Desktop File Provisioned Without Binary Package Installation
- **Location**: `41.44 WhiskerFleet/chezmoi/dot_local/share/applications/vesktop.desktop`, `ansible/inventory/group_vars/workstations.yaml`
- **Evidence**:
  `chezmoi/dot_local/share/applications/vesktop.desktop` defines:
  ```desktop
  Exec=/usr/bin/vesktop --ozone-platform=x11 %U
  ```
  However, search across `ansible/roles/` and `ansible/inventory/group_vars/` shows no package installation task for `vesktop` (neither via RPM, COPR, Flathub, nor manual binary drop).
- **Analysis**:
  WhiskerFleet accurately solves the X11 screen capture issue under i3wm by providing the override launcher file. However, from a cold install of a Fedora workstation (`204` or `200`), running `just apply-workstation` will deploy the launcher but `/usr/bin/vesktop` will be missing unless installed manually.
- **Remediation**:
  Document the COPR repository (`vencord/vesktop`) or add a package installation task to `ansible/roles/desktop_i3/tasks/main.yaml` to ensure `/usr/bin/vesktop` is present when `workstation_parity` runs.

---

## 4. Verification of Remediations and Core Mechanisms

### 4.1 WhiskerFleet: Ansible Playbook Syntax and Facts Architecture (HELD)
All 4 playbooks were tested against `ansible/inventory/hosts.yaml` using Ansible 2.22.0b2:
- `ansible/playbooks/firewall_deadman.yaml`: Syntax OK (exit 0)
- `ansible/playbooks/preflight_backup.yaml`: Syntax OK (exit 0)
- `ansible/playbooks/site.yaml`: Syntax OK (exit 0)
- `ansible/playbooks/workstation_parity.yaml`: Syntax OK (exit 0)

All roles (`common`, `desktop_i3`, `amd_hardware`, `intel_hardware`, `arm_hardware`, `preflight_snapshot`, `firewall_deadman`) adhere to `ansible_facts["..."]` dictionary syntax (e.g., `ansible_facts["os_family"] == 'RedHat'`, `ansible_facts["architecture"] == 'aarch64'`). Zero deprecated top-level variable lookups exist.

### 4.2 WhiskerFleet: Docker CE Package Source (HELD)
In `ansible/roles/common/tasks/main.yaml:19-33`:
```yaml
- name: Add Docker CE repository on Fedora
  ansible.builtin.get_url:
    url: https://download.docker.com/linux/fedora/docker-ce.repo
    dest: /etc/yum.repos.d/docker-ce.repo
    mode: "0644"
  when: ansible_facts["os_family"] == 'RedHat'

- name: Install Docker prerequisites on Fedora
  ansible.builtin.dnf:
    name: "{{ docker_prerequisites_fedora }}"
    state: present
  when: ansible_facts["os_family"] == 'RedHat'
```
Where `docker_prerequisites_fedora` targets `docker-ce`, `docker-ce-cli`, `containerd.io`, `docker-buildx-plugin`, and `docker-compose-plugin`. This directly prevents conflicts with the default Fedora `moby-engine` package.

### 4.3 WhiskerFleet: Cargo Environment Sourcing (HELD)
In `chezmoi/dot_profile.tmpl:13`:
```sh
[ -f "$HOME/.cargo/env" ] && . "$HOME/.cargo/env"
```
The sourcing is conditional on file presence, ensuring shells spawn cleanly on systems where the Rust toolchain has not yet been provisioned.

### 4.4 WhiskerFleet: Audio and Portal Architecture (HELD with F1 caveat)
1. **Portal Configuration**: `chezmoi/dot_config/xdg-desktop-portal/portals.conf` correctly sets `default=gtk` for i3 desktop sessions.
2. **Vesktop Flag**: `chezmoi/dot_local/share/applications/vesktop.desktop` executes `/usr/bin/vesktop --ozone-platform=x11 %U`. This circumvents `xdg-desktop-portal`'s lack of `org.freedesktop.impl.portal.ScreenCast` under i3 and forces native X11 shared memory capture (`XShmGetImage`).
3. **Audio Preset Switcher**: `whisker-easyeffects-switch` inspects `pactl get-default-sink` against markers `bluez headphone iem cx31993 hifi usb-ttgk`. It properly aborts without GUI failure if neither `DISPLAY` nor `WAYLAND_DISPLAY` is exported.
4. **Desktop Environment D-Bus Integration**: `chezmoi/dot_config/i3/config.tmpl:15` executes `dbus-update-activation-environment --systemd DISPLAY XAUTHORITY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS`, allowing systemd user services to talk to the active X11 display.

### 4.5 Verma: Mandatory `--only` Allowlist (HELD)
In `src/cli.py:26-31` and `src/client.py:46-55`:
The `run` subcommand requires `--only`.
- Omission of `--only`: Argparse aborts with exit code 2.
- Whitespace or empty value (`--only " , "`): Aborts with exit code 3 (`VermaError: --only must name at least one key`).
- Only allowlisted keys are injected into the subprocess environment (`env = self.extensions.on_inject_env({**os.environ, **secrets})`).

### 4.6 Verma: Redaction and Stream Scrubbing (HELD with F3 caveat)
`ScrubStream` in `src/redact.py:65-95`:
- Uses a sliding holdback window (`self._redactor.max_len - 1`) to catch secrets that span chunk boundaries when output is buffered.
- Verified via live probe: secret `hunter2secret` split into `"pre hunter2"` and `"secret post"` was successfully caught and scrubbed to `"pre VERMASECRET001 post"`.
- `unredact()` correctly inverts tokens back to secret values.
- All 36 automated unit tests pass in 1.51s.

---

## 5. Priority Remediation List for Green Team R2

1. **Fix EasyEffects Speaker EQ Profile (Finding F1)**:
   - Edit `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.44 WhiskerFleet/chezmoi/dot_local/share/easyeffects/output/speakers.json:8`.
   - Set `"bypass": false`.
2. **Implement Locked Vault Detection in Verma (Finding F2)**:
   - In `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.45 Verma/src/vault.py:58-61`:
     Inspect `res.stderr`. If `"vault is locked"` is present, raise `VaultLockedError`.
   - In `src/cli.py`, catch `VaultLockedError` and return exit code 5 with actionable error output (`"Error: Vault is locked. Run 'rbw unlock' first."`).
   - Add unit test in `tests/test_vault.py` confirming `VaultLockedError` is raised on locked vault output.
3. **Harden Secret Redaction against Encodings and Collisions (Finding F3)**:
   - In `src/redact.py`, add secret length validation or registration of base64 representations for secrets with `len >= 6`.
4. **Provision Vesktop Package in Ansible (Finding F4)**:
   - Add COPR repository or package install step for `vesktop` in `ansible/roles/desktop_i3/tasks/main.yaml`.
