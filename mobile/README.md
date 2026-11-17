# WhiskerMobile

WhiskerMobile is the mobile client for `P01.21.205 tapas-aoi-neko`, providing offline-first access to Lyra's personal system trees, the `hibi.garden` plain-text Markdown and LaTeX notebook, and an offline write-ahead mutation queue synchronized over NetBird (`100.86.0.0/16`) to homelab server `030` (`ckn-omv-main`).

## 1. Architecture Overview

- **Frontend Core:** SvelteKit 5 + Vite, utilizing Svelte 5 runes (`$state`, `$derived`, `$effect`, `$props`).
- **Target Runtime:** Ionic Capacitor Android runtime with SPA fallback (`@sveltejs/adapter-static`).
- **Design System:** Material Design 3 (M3) semantic roles synthesized with Cute Level 10 blurple base and pastel accents (`#191a28`, `#ae89ff`, `#fd7da6`, `#75beff`, `#f8e789`).
- **Offline Storage:** Native Android Storage Access Framework (SAF) & `MANAGE_EXTERNAL_STORAGE` bridge accessing `/storage/emulated/0/systems/` directly without network dependence.
- **Offline WAL Engine:** Local SQLite / IndexedDB write-ahead mutation log buffering task status transitions, note edits, and triage resolutions for automatic replay when reconnecting to `030` over NetBird mesh VPN.
- **Notebook Surface:** `hibi.garden` Markdown and KaTeX math rendering engine with offline live preview.

## 2. Directory Structure

```text
mobile/
├── android/                         # Native Android Capacitor wrapper project
│   ├── app/
│   │   ├── src/main/
│   │   │   ├── AndroidManifest.xml  # Declares MANAGE_EXTERNAL_STORAGE & SAF permissions
│   │   │   ├── java/top/lyra_on/whisker/mobile/
│   │   │   │   ├── MainActivity.java
│   │   │   │   └── plugins/StorageBridgePlugin.java
│   │   │   └── res/
│   │   └── build.gradle
│   ├── build.gradle
│   └── settings.gradle
├── src/
│   ├── app.html
│   ├── app.d.ts
│   ├── lib/
│   │   ├── components/
│   │   │   ├── Header.svelte        # NetBird mesh status and WAL drain trigger
│   │   │   ├── NavBar.svelte        # Mobile touch-friendly bottom navigation
│   │   │   └── HibiEditor.svelte    # Markdown + LaTeX split editor and live preview
│   │   ├── hibi/
│   │   │   └── renderer.ts          # Marked + KaTeX rendering pipeline
│   │   ├── plugins/
│   │   │   ├── storage-bridge.ts    # Capacitor plugin TypeScript interface
│   │   │   └── storage-bridge-web.ts# Web development & fallback virtual filesystem
│   │   ├── sync/
│   │   │   └── offline-wal.ts       # Write-ahead log and NetBird mesh replay manager
│   │   └── theme/
│   │       └── tokens.css           # M3 & Cute Level 10 blurple/pastel CSS tokens
│   └── routes/
│       ├── +layout.ts               # Prerender = true, SSR = false (Capacitor SPA)
│       ├── +layout.svelte           # Shell with safe-area insets and navigation
│       ├── +page.svelte             # Overview dashboard
│       ├── storage/+page.svelte     # Native SAF file browser for /storage/emulated/0/systems/
│       ├── hibi/+page.svelte        # hibi.garden note editor
│       └── triage/+page.svelte      # 5-minute triage bulletin and WAL inspector
├── capacitor.config.ts              # Capacitor app metadata and Android scheme configuration
├── svelte.config.js                 # Static adapter configuration with index.html fallback
└── vite.config.ts
```

## 3. Storage Systems Bridge (`/storage/emulated/0/systems/`)

The native Android bridge (`StorageBridgePlugin.java`) utilizes `MANAGE_EXTERNAL_STORAGE` to provide zero-latency local filesystem access to:
1. `P01d` notes and daily logs (`/storage/emulated/0/systems/P01d/`).
2. Active coursework, presentations, and PDFs (`/storage/emulated/0/systems/30-39 Education/`).
3. Auto-acquired FLAC audio files downloaded via the `>= 3` plays or Liked rule (`/storage/emulated/0/systems/Music/`).

In non-Android environments (development and preview), `StorageBridgeWeb` provides an in-memory virtual filesystem with IndexedDB / LocalStorage persistence.

## 4. Offline SQLite Write-Ahead Log & NetBird Synchronization

When working offline during transit or disconnected commutes:
1. All mutations (`task_status`, `note_upsert`, `triage_action`, `file_edit`) are queued in the local WAL database.
2. Each record contains an idempotent unique ID, monotonic timestamp, payload, and retry counter.
3. Upon reconnection to the NetBird mesh subnet (`100.86.0.0/16`), the governor drains the queue against homelab server `030` (`http://100.86.1.30:8000/api/v1/sync`).

## 5. Development & Verification Commands

```bash
# Typecheck and validate Svelte runes
just mobile-check

# Build production static bundle for Capacitor
just mobile-build
```
