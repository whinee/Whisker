# Domain Specification 3: `41.44 WhiskerFleet` (Ansible + `chezmoi`) & `i3wm` Workspace Topology

- **Status:** Ratified / Binding
- **Governing Interviews:** Specification Interviews 002, 003, & 004 (`2c`, `Q3.1`–`Q3.2`, `Q3.19`–`Q3.22`, `Q3.24`, `Q3.39`, `Q4.13`–`Q4.15`, `Q4.47`–`Q4.49`), Product Requirements (`REQ-HW-03`, `REQ-HW-04`, `REQ-EXEC-03`), and System Architecture (`architecture.md` §3 & §6)

---

## 1. Repository Identity & `$HOME` vs. `/` Division of Labor

- **Repository:** `41.44 WhiskerFleet` (exact PascalCase title, no dashes; internal CLI/docs `kebab-case`, Python modules `snake_case`).
- **`chezmoi` Owns `$HOME`:** Manages user dotfiles (`~/.config/i3/`, `~/.config/kitty/`, `~/.config/rofi/`, `~/.config/dunst/`, `~/.config/easyeffects/`, shell configs, `.gitconfig`), templates host-specific outputs/workspaces via `.chezmoi.toml.tmpl`, and encrypts `.private.schema.yaml` via `age`.
- **Live Dotfile Backup Watcher:** A systemd user daemon (`inotifywait` with **5-second debounce**) automatically commits and backs up saved `$HOME` dotfile changes to `1TB HDD 1` on `030` and private Gitea (`08004_gitea`).
- **Ansible Owns `/` (System & Hardware):** Manages OS packages, systemd units, Docker/Komodo prerequisites, NetBird, udev rules, and microcode/GPU drivers automatically via `ansible_facts`:
  - **AMD Profile (`204` `cezanne-shiroi-neko`, `003` `cezanne-kuro-neko`):** `amd-ucode`, `amd_pstate=active`, Radeon Vega `mesa-va-drivers`.
  - **Intel Profile (`200` `yoga-akai-neko`):** `intel-microcode`, `thermald`, `tlp`, Intel Iris Xe VA-API, touchscreen/trackpad rules.
  - **ARM64 Profile (`212` `whiskerframe`):** Raspberry Pi OS 64-bit packages and serial/SPI overlays (hardware firmware deferred to `P01.9008`).
- **Windows Family PC (`P01.21.203` `acer-shiroi-fukurou`):** Excluded by default (`hosts: all:!acer-shiroi-fukurou`) so family files are untouched during autonomous runs, but **never restricted** when Lyra explicitly targets `203`.

---

## 2. Canonical `i3wm` Dual-Monitor Workspace Map (`P01.21.204`)

- **Screen 2 (Secondary Monitor):**
  - **`WS 1` (Comms & Audio Hub):** `WhiskerMusic` (YouTube Music, Spotify Web, Jellyfin), **`WhiskerChat`** (Discord [themed via browser CSS with Lyra's blurple/pastel palette], Facebook Messenger, Telegram), and **`WhiskerMail`** (Gmail, ProtonMail).
  - **`WS 9` (Background Utilities):** `EasyEffects`, system monitors (`btop`), background tools.
- **Screen 1 (Primary Monitor):**
  - **`WS 2` (External Work & University):** Work/School Firefox profile (`firefox -P work --class FirefoxWork`).
  - **`WS 3` (Personal & Engineering Cockpit):** Personal Firefox profile (`firefox -P personal --class FirefoxPersonal`), **Orca IDE**, and **`WhiskerDesktop`** (`WhiskerWork` + `WhiskerCode`). *Do NOT autostart external VS Code.*
  - **`WS 6` (NSFW):** Dedicated private workspace on Screen 1.
  - **`WS 8` (Media & Shows):** Dedicated entertainment workspace on Screen 1.
- **Flex Workspaces:** `WS 4, 5, 7, 10` remain unassigned for ad-hoc tasks.
- **Privacy Boss-Key (`Pause` Button):** Remap the hardware **`Pause`** key via `i3` / `xdotool` to immediately mute system audio, pause `WS 6` and `WS 8` media playback, and switch both monitors to `WS 2` and `WS 1`.

---

## 3. Mobile Audio Hardware Bridge & Laptop Parity Management (`REQ-HW-03`, `REQ-HW-04`)

### 3.1 PipeWire-scrcpy Mobile Audio Bridge (`REQ-HW-03`)
- **Status:** Completed (Live Host / Systemd user service `phone-mic.service`).
- **Architecture:** Runs on `P01.21.204` (`cezanne-shiroi-neko`), establishing a headless `scrcpy` audio capture stream over TCP/IP to mobile phone `P01.21.205` (`tapas-aoi-neko` via `10.0.0.206:5555`).
- **PipeWire Routing:** Audio routes into a dedicated virtual loopback source (`phone_mic`), exposing the phone microphone as a native Linux PulseAudio/PipeWire recording device available to Obsidian voice recorder, faster-whisper, and browser calls.
- **Resilience:** Managed under systemd user supervisor (`Restart=always`, `RestartSec=5s`) with automatic reconnect if the phone drops off the local Wi-Fi.

### 3.2 Ansible Workstation & Laptop Parity (`REQ-HW-04`)
- **Parity Invariant:** Laptop `P01.21.200` (`yoga-akai-neko`) maintains functional and toolchain parity with primary desktop `P01.21.204`. Every shell alias, Python/uv environment, just runner, and developer toolchain matches across both machines.
- **Automated Pre-Execution Safety Backups:** Before Ansible playbooks run against `200` or `204`, an automated pre-flight snapshot (Btrfs subvolume snapshot or Borg backup of `/etc` and modified package lists) is captured locally with zero-prompt abort if snapshot creation fails.

---

## 4. Multi-Tier Agent Execution Hierarchy & Concurrency Governance (`REQ-EXEC-03`)

### 4.1 5-Layer Operational Supervision Loop
1. **Layer 0 (Human Operator):** Lyra Phasma provides strategic guidance, reviews quarantined proposals, resolves bubbled triage cards, and executes version bumps (`just bump`).
2. **Layer 1 (Chatbot & Primary Planner):** High-level conversational agent (WhiskerTalk) running on `030` or frontier cloud models, translating human intent into task DAGs.
3. **Layer 2 (Middle Managers):** Bounded coordinator agents responsible for task DAG dispatch, dependency resolution, and question bubbling when ambiguity exceeds 25%.
4. **Layer 3 (Specialized Execution Sub-Agents):** Headless, non-interactive worker agents (`INFRA`, `JDEX`, `FLEET`, `DESK`, `LIFE`, `SEC`) executing strictly bounded coding, linting, and synchronization jobs on client workstations.
5. **Layer 4 (Hardware Daemons):** Persistent, lightweight system daemons (`phone-mic.service`, dotfile watcher, backup governor, audio bridge).

### 4.2 Sub-Agent Concurrency Limits & Blackbox Verification
- **Host Concurrency Ceilings:**
  - Desktop `P01.21.204`: Maximum **3** concurrent sub-agents.
  - Laptop `P01.21.200`: Maximum **2** concurrent sub-agents.
  - Cyberdeck `P01.21.212`: Strictly **1** sequential agent process.
- **Verification Gates:** Autonomous agents must produce deterministic proof of correctness before marking tasks complete: non-interactive test suites passing with `exit code 0`, linter/type-checker clean passes, and strict Gitleaks scans (0 leaks). Peer agents are never trusted on self-reported assertions.
