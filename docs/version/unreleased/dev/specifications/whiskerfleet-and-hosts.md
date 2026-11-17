# Domain Specification 3: `41.44 WhiskerFleet` (Ansible + `chezmoi`) & `i3wm` Workspace Topology

- **Status:** Ratified / Binding
- **Governing Interviews:** Specification Interviews 002, 003, & 004 (`2c`, `Q3.1`–`Q3.2`, `Q3.19`–`Q3.22`, `Q3.24`, `Q3.39`, `Q4.13`–`Q4.15`, `Q4.47`–`Q4.49`)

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
