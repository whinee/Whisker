# WhiskerDesktop Application Guide

WhiskerDesktop is the primary workstation and operational supervision desktop shell for Whisker, built on Castlabs Electron with Widevine DRM support. It integrates conversational AI, fleet supervision Kanban, an embedded Code-OSS IDE workbench, and communication partitions into an unified shell.

---

## 1. Runtime Architecture & Widevine DRM

WhiskerDesktop runs on Castlabs Electron (ECS), an Electron distribution that includes Google Widevine Content Decryption Module (CDM) support. This permits DRM-protected audio and video streaming (Spotify Web, Netflix, DRM media) directly within desktop webviews without third-party browser popups.

### Configuration
Castlabs Electron is configured in `desktop/.npmrc` to download binaries from the official Castlabs release mirror:
```ini
electron_mirror=https://github.com/castlabs/electron-releases/releases/download/
```

During startup (`desktop/src/main/main.js`), the main process configures Chromium switches to register Widevine CDM:
```javascript
app.commandLine.appendSwitch('no-verify-widevine-cdm');
app.commandLine.appendSwitch('enable-features', 'WidevineCdm');
```

---

## 2. In-App Split-Screen & Native Window Spawning for i3wm

WhiskerDesktop supports two window presentation models:

### 2.1 In-App Multi-Pane Layout
The primary container window hosts multiple resizable panes with a draggable splitter. The layout mode is configurable via CLI flags:

- `split-horizontal`: Horizontal split with WhiskerWork Kanban on top and WhiskerCode / WhiskerTalk below.
- `split-vertical`: Vertical side-by-side split (Work on left, Code/Chat on right).
- `single-work`: Full-window view dedicated to WhiskerWork supervision.
- `single-code`: Full-window view dedicated to the embedded Code-OSS workbench.
- `single-chat`: Full-window view dedicated to WhiskerTalk conversational turns.

Launch with:
```bash
whisker desktop --mode split-horizontal
```

### 2.2 Native Multi-Window Spawning with X11 WM_CLASS Hints
For tiling window managers such as `i3wm`, WhiskerDesktop spawns independent native windows carrying designated X11 `WM_CLASS` properties. These allow i3wm to route windows to designated workspaces automatically:

| Window Type | X11 WM_CLASS | Target i3wm Workspace | Purpose |
| :--- | :--- | :--- | :--- |
| **WhiskerWork** | `WhiskerWork` | `WS 3` (Cockpit) | Agent fleet Kanban, question bubbling, and telemetry |
| **WhiskerChat** | `WhiskerChat` | `WS 1` (Comms Hub) | Unified communications webviews and mail |
| **WhiskerCode** | `WhiskerCode` | `WS 3` (Cockpit) | Embedded Code-OSS development workbench |
| **WhiskerMusic** | `WhiskerMusic` | `WS 1` (Comms Hub) | Music player and playback controls |

Spawn a specific native window directly:
```bash
whisker desktop --window-type WhiskerWork
```

---

## 3. Embedded IDE Workbench (`WhiskerCode`)

WhiskerDesktop embeds an unprivileged `openvscode-server` or `Code-OSS` instance running on `127.0.0.1:9888` directly inside the workbench pane.

### Workspace Environment Inheritance
Integrated terminal instances spawned inside WhiskerCode inherit the host workspace environment:
- **Python Virtualenv:** Automatic detection of `.venv/bin/activate`, `VIRTUAL_ENV`, and `UV_PROJECT_ENVIRONMENT`.
- **Direnv Integration:** Runs `direnv export json` on workspace load, ensuring all project-level environment variables are present.
- **PATH Precedence:** Prepends `.venv/bin`, `~/.local/bin`, and `~/.cargo/bin` to terminal PATH.

---

## 4. VSIX Extension Sideloader Utility

Whisker provides a command-line tool to download and sideload official Visual Studio Marketplace `.vsix` extensions without proprietary marketplace restrictions or Microsoft account requirements.

### Usage

Install an extension by its marketplace identifier:
```bash
whisker ide install-ext ms-python.python
whisker ide install-ext charliermarsh.ruff
```

Simulate installation without modifying files:
```bash
whisker ide install-ext charliermarsh.ruff --dry-run
```

Target a specific extensions directory:
```bash
whisker ide install-ext ms-python.python --extensions-dir ~/.vscode-oss/extensions
```

---

## 5. Unified Communications Partitions (`WhiskerChat`)

WhiskerChat houses messaging platforms in isolated Electron `persist:` session partitions. Each service runs in its own cookie jar, cache directory, and process boundary:

- **Discord** (`persist:whisker-discord`): Injected with custom CSS matching Lyra's aesthetic: base canvas `#191a28`, primary lavender `#ae89ff`, secondary pink `#fd7da6`, and tertiary blue `#75beff`.
- **Facebook Messenger** (`persist:whisker-messenger`).
- **Telegram Web** (`persist:whisker-telegram`).
- **Gmail** (`persist:whisker-gmail`).
- **ProtonMail** (`persist:whisker-protonmail`).

---

## 6. Orca IDE Supervision View

Alongside the WhiskerWork Kanban, WhiskerDesktop renders live Orca IDE telemetry on `WS 3`:
- Active Git worktrees and current feature branches.
- Real-time subagent task execution status, model assignments, and token usage.
- Worker heartbeat monitoring and circuit breaker triggers.

---

## 7. Verification & Automated Testing

Verify the desktop shell configuration and IPC communication channels:

```bash
# Run the Node.js test suite
node --test desktop/tests/test_desktop_config.js desktop/tests/test_desktop_ipc.js

# Run the CLI and sideloader test suite
uv run pytest tests/test_whisker_cli.py
```
