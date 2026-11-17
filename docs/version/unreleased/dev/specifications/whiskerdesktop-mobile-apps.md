# Domain Specification 4: `WhiskerDesktop`, `WhiskerMusic`, `WhiskerMobile`, & `hibi.garden`

- **Status:** Ratified / Binding
- **Governing Interviews:** Specification Interviews 002, 003, & 004 (`Q6.1`–`Q6.2`, `Q3.05`–`Q3.06`, `Q3.23`, `Q3.25`, `Q4.11`–`Q4.20`)

---

## 1. `WhiskerDesktop` (Castlabs Electron Widevine Shell)

- **Runtime:** Built on **Castlabs Electron** (ECS Widevine DRM enabled) supporting both **in-app split-screen panes** and **native multi-window spawning** with distinct X11 `WM_CLASS` hints for `i3wm`.
- **Embedded IDE (`WhiskerCode`):** Runs local `openvscode-server` / `Code-OSS` bound to `127.0.0.1` inside a dedicated `WhiskerDesktop` pane with full `direnv` / `uv` terminal inheritance, paired with a `.vsix` sideloader (`whisker ide install-ext <id>`) for official VS Code Marketplace extensions. External VS Code remains lightly integrated via WebSocket.
- **Orca IDE Integration:** Surfaces Orca IDE supervision alongside `WhiskerWork` on `WS 3`.
- **Unified Comms (`WhiskerChat` & `WhiskerMail`):** Isolated Electron `persist:` partitions hosting **Discord** (with injected blurple/pastel custom CSS), **Facebook Messenger**, **Telegram**, **Gmail**, and **ProtonMail**.

---

## 2. `WhiskerMusic` (`>= 3` Plays or Liked `FLAC` Auto-Downloader)

- **Sources & Controls:** Wraps YouTube Music, Spotify Web (`open.spotify.com`), and Jellyfin with native **MPRIS2 / `playerctl`** bindings.
- **Smart Offline Acquisition Rule:**
  - Tracks play history in `whisker_music.db`. A listen counts only when **at least 50% of the track** plays without skipping or thumbs-down.
  - Whenever **`play_count >= 3` OR the user explicitly clicks Like**, a background worker downloads the audio via **`yt-dlp` with SponsorBlock** (stripping non-music segments) in **`FLAC` format** (with embedded tags/cover art) into Lyra's `P01` music library and syncs it to `205` (`tapas-aoi-neko`) for zero-data commute playback.
- **Dislike Purge & Blacklist:** Pressing Thumbs-Down/Dislike on any previously downloaded song immediately purges the local `FLAC` file from PC and phone (`205`) and adds the track ID to the permanent `disliked_tracks` blacklist.
- **`EasyEffects` Audio Profile Switching:** Automatically switches `EasyEffects` presets when output changes between **headphones/IEMs** and **speakers** (plus a 1-click toggle button).

---

## 3. `WhiskerMobile` (`P01.21.205` `tapas-aoi-neko`) & `hibi.garden`

- **`WhiskerMobile`:** Authored in **SvelteKit 5 + Ionic Capacitor** (sharing 100% of Svelte 5 runes and M3 blurple tokens) with a native Android **`MANAGE_EXTERNAL_STORAGE` / SAF bridge** reading `/storage/emulated/0/systems/` directly offline (`P01d` notes, active coursework/presentations/PDFs, and downloaded `FLAC` tracks).
- **`hibi.garden` Integration:** Plain-text **Markdown and LaTeX only** (Typst rejected). Hooked to `WhDaml` indexing and background `latexmk -xelatex` compilation with live PDF preview.
