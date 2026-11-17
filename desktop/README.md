# WhiskerDesktop: Castlabs Electron Widevine Shell

WhiskerDesktop is the primary workstation and operational supervision desktop shell for the Whisker cyberdeck and home system, built on Castlabs Electron (ECS Widevine DRM enabled).

## Architectural Capabilities

### 1. Castlabs Electron & Widevine DRM
Configured via `.npmrc` to download from Castlabs release mirrors (`https://github.com/castlabs/electron-releases/releases/download/`). Startup switches automatically register Widevine CDM (`--no-verify-widevine-cdm`, `--enable-features=WidevineCdm`) to permit protected audio/video playback (Spotify Web, Netflix, DRM streams) natively in Electron.

### 2. In-App Split-Screen & Native Multi-Window Spawning for i3wm
Supports both consolidated multi-pane layouts and independent window spawning with distinct X11 `WM_CLASS` hints:
- **`WhiskerWork`** (`WM_CLASS=WhiskerWork`): Fleet supervision Kanban board and question bubbling interface routed to `WS 3`.
- **`WhiskerChat`** (`WM_CLASS=WhiskerChat`): Unified communications and webmail client routed to `WS 1`.
- **`WhiskerCode`** (`WM_CLASS=WhiskerCode`): Embedded IDE workbench routed to `WS 3`.
- In-app split-screen pane modes: `split-horizontal`, `split-vertical`, `single-work`, `single-code`, and `single-chat` with draggable splitter.

### 3. Embedded IDE (`WhiskerCode`) & Environment Inheritance
Embeds local `openvscode-server` or `Code-OSS` bound to `127.0.0.1:9888` directly inside the workbench pane. Integrated terminal sessions inherit the host workspace environment:
- Active Python virtual environment (`.venv` detection, `VIRTUAL_ENV`, `UV_PROJECT_ENVIRONMENT`).
- Active direnv exports (`direnv export json` integration).
- PATH precedence for `.venv/bin`, `~/.local/bin`, and `~/.cargo/bin`.

### 4. VSIX Sideloader Utility (`whisker ide install-ext <id>`)
Downloads and sideloads official Visual Studio Code marketplace `.vsix` extensions without proprietary marketplace restrictions:
```bash
whisker ide install-ext ms-python.python
whisker ide install-ext charliermarsh.ruff --dry-run
```

### 5. Orca IDE Supervision View
Monitors and displays live Orca fleet telemetry on `WS 3` alongside the WhiskerWork Kanban:
- Active git worktrees and branch tracking.
- Real-time subagent execution status (model, task ID, state).
- Telemetry heartbeat and workspace alignment.

### 6. Unified Comms (`WhiskerChat` & `WhiskerMail`)
Hosts communication and webmail services in isolated `persist:` session partitions:
- **Discord** (`persist:whisker-discord`): Injected with custom CSS matching Lyra's aesthetic: base canvas `#191a28`, primary lavender `#ae89ff`, secondary pink `#fd7da6`, and tertiary blue `#75beff`.
- **Facebook Messenger** (`persist:whisker-messenger`).
- **Telegram** (`persist:whisker-telegram`).
- **Gmail** (`persist:whisker-gmail`).
- **ProtonMail** (`persist:whisker-protonmail`).

## Verification & Testing

Run the Node.js desktop test suite:
```bash
node --test desktop/tests/test_desktop_config.js desktop/tests/test_desktop_ipc.js
```

Run the Python CLI and sideloader test suite:
```bash
uv run pytest tests/test_whisker_cli.py
```
