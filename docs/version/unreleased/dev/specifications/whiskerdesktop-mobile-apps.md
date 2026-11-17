# Domain Specification 4: `WhiskerDesktop`, `WhiskerMusic`, `WhiskerMobile`, & `hibi.garden`

- **Status:** Ratified / Binding
- **Governing Interviews:** Specification Interviews 002, 003, & 004 (`Q6.1`–`Q6.2`, `Q3.05`–`Q3.06`, `Q3.23`, `Q3.25`, `Q4.11`–`Q4.20`), Product Requirements (`REQ-EXEC-01`, `REQ-EXEC-02`, `REQ-EXEC-04`, `REQ-MEM-03`, `REQ-MEM-04`), UI Specification (`ui-whiskertalk-whiskerwork.md`), and Design System M3 (`design-system-m3.md`)

---

## 1. `WhiskerDesktop` (Castlabs Electron Widevine Shell)

- **Runtime:** Built on **Castlabs Electron** (ECS Widevine DRM enabled) supporting both **in-app split-screen panes** and **native multi-window spawning** with distinct X11 `WM_CLASS` hints for `i3wm`.
- **Embedded IDE (`WhiskerCode`):** Runs local `openvscode-server` / `Code-OSS` bound to `127.0.0.1` inside a dedicated `WhiskerDesktop` pane with full `direnv` / `uv` terminal inheritance, paired with a `.vsix` sideloader (`whisker ide install-ext <id>`) for official VS Code Marketplace extensions. External VS Code remains lightly integrated via WebSocket.
- **Orca IDE Integration:** Surfaces Orca IDE supervision alongside `WhiskerWork` on `WS 3`.
- **Unified Comms (`WhiskerChat` & `WhiskerMail`):** Isolated Electron `persist:` partitions hosting **Discord** (with injected blurple/pastel custom CSS), **Facebook Messenger**, **Telegram**, **Gmail**, and **ProtonMail**.

---

## 2. `WhiskerTalk`: Conversational Interaction Surface (`REQ-EXEC-01`, `REQ-EXEC-04`)

### 2.1 Interface Architecture & Streaming Protocol
- **Surface:** SvelteKit 5 web interface backed by FastAPI, running locally on `P01.21.204` or accessible over NetBird at `chat.lyra-on.top`.
- **Real-Time Streaming:** Transports token deltas using Server-Sent Events (SSE) via `POST /api/v1/chat/stream`, exposing start/stop/pause controls and dynamic turn regeneration.
- **Durable Storage & Search:** Persists conversation turns in SQLite `chat_history.db` with an FTS5 virtual table indexing conversational turns. Supports non-destructive branching from any historical turn.

### 2.2 Resilient Model Routing & Transparent Failover (`REQ-EXEC-04`)
- **Primary Tier (`lyra-claude-premium`):** Claude 3.5 Sonnet / Opus tier via Anthropic API for nuanced reasoning, code authoring, and complex planning.
- **Secondary Tier (`lyra-gemini-premium`):** Google AI Studio Gemini 1.5 Pro/Flash for high-volume ingestion and transparent failover.
- **Circuit Breaker:** Automatic failover triggers on HTTP 429 (rate-limit), 5xx server errors, or token quota exhaustion, maintaining conversational continuity without user interruption.

---

## 3. `WhiskerWork`: Operational Supervision Kanban & Triage (`REQ-EXEC-02`, `REQ-MEM-03`, `REQ-MEM-04`)

### 3.1 5-Column Kanban Architecture
WhiskerWork provides asynchronous fleet supervision across five operational columns:
1. **Backlog:** Unscheduled tasks, pending feature epics, and parked ideas.
2. **Blocked / Triage:** Tasks requiring human intervention or question bubbling.
3. **Staged Proposals:** Quarantined memory proposals awaiting human review.
4. **In Execution:** Real-time agent runs with live terminal output and progress meters.
5. **Verified Done:** Completed tasks validated with automated test passes and audit proofs.

### 3.2 Question Bubbling & Escalation Interface (`REQ-EXEC-02`)
- **Ambiguity Escalation Gate:** When an executing agent detects decision ambiguity exceeding 25%, autonomous execution halts on that branch.
- **Notification Tray Card:** The agent bubbles a structured question card to WhiskerWork containing:
  - *Context & Impact:* Explicit files touched and architectural trade-offs.
  - *Concrete Options:* 2 to 3 discrete choices with recommended default.
  - *120-Second Micro-Action Timer:* Compact UI enabling instant single-tap resolution.

### 3.3 Quarantined Memory Proposal Review Modal (`REQ-MEM-03`)
- **Storage Location:** Quarantined proposals reside as Markdown files in `00.05 AI/12 memory-proposals/`.
- **Review Modal:** Features a two-column modal:
  - *Left Pane:* Structured proposal summary, extracted facts, confidence score, and source file citations.
  - *Right Pane:* Interactive AI sparring chat where Lyra can converse, critique, and edit the memory draft before manual promotion to active status (`00.05 AI/13 memory-logs/`).

### 3.4 5-Minute Triage Bulletin (`REQ-MEM-04`)
- **Energy-Calibrated Backlog:** Splits parked triage items into low-cognitive (menial wins <= 5 min) and high-cognitive (architectural micro-decisions <= 5 min) cards.
- **Inbox Sorting:** Presents unclassified items in `P01.01 Inbox` as single-tap categorization cards, preventing cognitive overwhelm.

---

## 4. `WhiskerMusic` (`>= 3` Plays or Liked `FLAC` Auto-Downloader)

- **Sources & Controls:** Wraps YouTube Music, Spotify Web (`open.spotify.com`), and Jellyfin with native **MPRIS2 / `playerctl`** bindings.
- **Smart Offline Acquisition Rule:**
  - Tracks play history in `whisker_music.db`. A listen counts only when **at least 50% of the track** plays without skipping or thumbs-down.
  - Whenever **`play_count >= 3` OR the user explicitly clicks Like**, a background worker downloads the audio via **`yt-dlp` with SponsorBlock** (stripping non-music segments) in **`FLAC` format** (with embedded tags/cover art) into Lyra's `P01` music library and syncs it to `205` (`tapas-aoi-neko`) for zero-data commute playback.
- **Dislike Purge & Blacklist:** Pressing Thumbs-Down/Dislike on any previously downloaded song immediately purges the local `FLAC` file from PC and phone (`205`) and adds the track ID to the permanent `disliked_tracks` blacklist.
- **`EasyEffects` Audio Profile Switching:** Automatically switches `EasyEffects` presets when output changes between **headphones/IEMs** and **speakers** (plus a 1-click toggle button).

---

## 5. `WhiskerMobile` (`P01.21.205` `tapas-aoi-neko`) & `hibi.garden`

- **`WhiskerMobile`:** Authored in **SvelteKit 5 + Ionic Capacitor** (sharing 100% of Svelte 5 runes and M3 blurple tokens) with a native Android **`MANAGE_EXTERNAL_STORAGE` / SAF bridge** reading `/storage/emulated/0/systems/` directly offline (`P01d` notes, active coursework/presentations/PDFs, and downloaded `FLAC` tracks).
- **`hibi.garden` Integration:** Plain-text **Markdown and LaTeX only** (Typst rejected). Hooked to `WhDaml` indexing and background `latexmk -xelatex` compilation with live PDF preview.
