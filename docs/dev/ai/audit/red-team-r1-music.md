# Red Team Audit Report: Music, Mobile & Audio Subsystems (RT-03)

- **Date:** 2026-11-18
- **Auditor:** Red Team Agent RT-03 (Music, Mobile & Audio)
- **Posture:** Strictly Read-Only Adversarial Refutation & Empirical Code Verification
- **Target Repository:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker`
- **Scope Directories:** `src/music/`, `mobile/`, `scripts/audio/`, `tests/test_music.py`, `tests/test_mobile*.py`
- **Guiding Invariant:** Cartesian Zero-Trust Invariant ("Unless You See It, Don't Believe It")

---

## 1. Executive Summary & Verification Verdict

A comprehensive zero-trust code audit and adversarial refutation was conducted across the WhiskerMusic, WhiskerMobile, and Audio Subsystems.
Every completion claim recorded in project handoff notes (`whisker-project-context-handoff.md`), task registries (`docs/dev/ai/tasks.md`), changelogs (`docs/CHANGELOG.md`), and system specifications (`docs/version/unreleased/dev/specifications/whiskerdesktop-mobile-apps.md`) was empirically tested against the actual code.

### High-Level Verdict: SEVERE DIVERGENCE BETWEEN CLAIMS AND IMPLEMENTATION
While unit tests in `tests/test_music.py` pass (35/35), they pass entirely because all I/O, subprocess execution, database transactions, network sync, and MPRIS playerctl interfaces are stubbed out with mock runners.
When evaluated against runtime conditions, the system exhibits critical architectural gaps:
1. **Disconnected WhiskerMusic Automation:** The automated download pipeline (`play_count >= 3` at `>= 50%` or Liked) is an orphaned backend stub. There is no background daemon, no MPRIS event listener, and no webview DOM listener in WhiskerDesktop to trigger `on_listen` or `on_like`. Furthermore, `PlayerCtl.now_playing()` completely fails to query `xesam:url`, rendering automated acquisition impossible even if invoked.
2. **Asymmetric Dislike & Purge Failures:** When a track is disliked on mobile host `205`, the mobile client enqueues a `music_dislike` mutation in its WAL. However, the server's sync endpoint (`src/sync/routes.py`) silently drops `music_dislike` mutations, neither blacklisting the track in `whisker_music.db` nor purging files on desktop or server `030`. When disliked on desktop, the purge of host `205` uses an un-timeout-guarded SSH call with zero retry queue, dropping remote purges whenever host `205` is asleep or off-network.
3. **Dead-Code EasyEffects Auto-Switcher:** `EffectsSwitcher.on_sink_changed()` is dead code called only in test mocks. No PipeWire or PulseAudio listener (`pactl subscribe`) exists anywhere in the codebase. Auto-switching between speakers and headphones never executes at runtime.
4. **Catastrophic Mobile Audio Playback Architecture:** `FlacPlayer.svelte` reads entire binary FLAC files (30MB to 100MB+) as Base64 strings across the Capacitor bridge, followed by synchronous `atob()` decoding, byte-by-byte JavaScript copying, and Blob conversion in the main thread. This architecture causes catastrophic UI freezing and Out-Of-Memory (OOM) fatal crashes on mobile devices. In web dev/preview mode, it fails with an uncaught `DOMException` due to invalid dummy Base64 in `StorageBridgeWeb`.
5. **Non-Existent Mobile Test Suite:** The requested test suite `tests/test_mobile*.py` does not exist. There are zero automated unit or integration tests for the mobile application.
6. **Broken Online Detection in WhiskerMobile:** `offlineWAL` continuously polls `http://100.86.1.30:8000/api/v1/sync/health`, an endpoint that does not exist in FastAPI backend routes. Consequently, the mobile client permanently identifies as offline, disabling automatic background WAL draining.

---

## 2. Specification Claim Refutation Matrix

| Item / Spec Claim | Claimed Status | Empirical Audit Verdict | Primary Evidence & Root Cause |
| :--- | :--- | :--- | :--- |
| `SRC-010-23`: Auto-download FLAC at `play_count >= 3` (`>= 50%`) or Liked union via `yt-dlp` + SponsorBlock | `done` (`tasks.md:198`) | **REFUTED (FALSE)** | Logic exists only as isolated functions in `downloader.py` called by test mocks. No runtime daemon or UI bridge invokes `on_listen` or `on_like`. `PlayerCtl` omits `xesam:url`. TrackID validation regex crashes on all MPRIS D-Bus object paths and Spotify URIs. |
| `SRC-010-23`: SponsorBlock strips non-music segments | `done` (`tasks.md:198`) | **REFUTED (PARTIAL / DEFECTIVE)** | `SPONSORBLOCK_CATEGORIES` is hardcoded to `"intro,outro"`, omitting `music_offtopic` (the canonical SponsorBlock category for dialogue/skits in music videos). yt-dlp SponsorBlock fails on non-YouTube sources (Spotify, Jellyfin). |
| `SRC-010-24`: Dislike purges local files on desktop and host `205`, and blacklists permanently | `partial` (`tasks.md:199`) | **REFUTED (CRITICAL ASYMMETRY)** | Disliking on mobile (`205`) enqueues `music_dislike`, but server `src/sync/routes.py` lines 148-150 silently drops it. Desktop dislike uses blocking SSH without timeout or persistence queue for offline mobile hosts. |
| `SRC-010-25`: Offline FLAC playback fallback on phone `205` and desktop `204` | `partial` (`tasks.md:200`) | **REFUTED (CRITICAL DEFECT)** | Desktop has no offline fallback player logic in `player.py`. Mobile reads 50MB+ FLACs into memory as Base64 strings causing Android OOM crashes; web preview throws uncaught `atob` `DOMException`. |
| `SRC-010-26`: EasyEffects auto-detection and 1-click toggle | `partial` (`tasks.md:201`) | **REFUTED (DEAD CODE)** | `on_sink_changed()` is not connected to any PipeWire or PulseAudio listener. Auto-detection never fires on hardware change. Manual toggle permanently overrides detection without reset mechanism. |
| Test Suite: `tests/test_mobile*.py` | Claimed in Task Prompt | **REFUTED (MISSING)** | File does not exist. Zero test files exist for mobile offline WAL, SAF bridge, or FLAC player. |
| Persistence: Unified metadata & Alembic migration for `src/music/db.py` | `done` (`tasks.md:28`) | **REFUTED (DIALECT INCOMPATIBILITY)** | `src/music/db.py` executes raw SQLite dialect queries (`INSERT OR IGNORE`, `INSERT OR REPLACE`) that fail immediately with syntax errors on PostgreSQL. |

---

## 3. Deep-Dive Findings by Domain

### Domain 1: Download Automation & Format Constraints (`src/music/`)

#### Defect 1.1: MPRIS Track ID Regex Rejects Real-World D-Bus and Spotify URIs
- **Affected File:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/music/downloader.py` (lines 29-30, 114-115)
- **Severity:** High
- **Description:**
  `build_download_command` and `build_purge_from_205_command` validate `track_id` with:
  ```python
  if not track_id.replace("-", "").replace("_", "").isalnum():
      raise ValueError(f"unsafe track id: {track_id!r}")
  ```
  In MPRIS2 specifications, Chromium, Spotify, and Jellyfin assign D-Bus object paths or standard URIs as `mpris:trackid`, such as `/org/mpris/MediaPlayer2/track/1` or `spotify:track:4cOdK2wGLETKBW3PvgPWqT`. Because these identifiers contain slashes (`/`), colons (`:`), and dots (`.`), the validation check unconditionally raises `ValueError: unsafe track id`.
- **Reproduction:**
  ```bash
  uv run python -c '
  from whisker.music.downloader import build_download_command
  from pathlib import Path
  build_download_command("https://example.com", Path("/tmp"), "spotify:track:4cOdK2wGLETKBW3PvgPWqT")
  '
  ```
  Result: `ValueError: unsafe track id: 'spotify:track:4cOdK2wGLETKBW3PvgPWqT'`

#### Defect 1.2: SponsorBlock Fails to Remove Music Video Dialogue Skits (`music_offtopic` Omitted)
- **Affected File:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/music/downloader.py` (line 14)
- **Severity:** Medium
- **Description:**
  `SPONSORBLOCK_CATEGORIES` is defined as `"intro,outro"`.
  According to the official SponsorBlock and yt-dlp specification, non-music sections, narrative skits, spoken dialogues, and pauses in music videos are categorized under `music_offtopic`.
  Because `music_offtopic` is omitted from the `--sponsorblock-remove` flag, narrative intros and dialogue skits are preserved in downloaded FLAC files, directly violating the requirement that non-music segments be stripped.
  Furthermore, `yt-dlp` SponsorBlock integration is YouTube-specific. When applied to Spotify Web or Jellyfin streams, SponsorBlock extraction either warns or fails, while Spotify Web Widevine streams cannot be fetched by yt-dlp at all.

#### Defect 1.3: MPRIS `NowPlaying` Metadata Lacks Audio URL
- **Affected File:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/music/player.py` (lines 24-33, 114)
- **Severity:** High
- **Description:**
  `PlayerCtl.now_playing()` reads MPRIS metadata using:
  ```python
  fmt = "{{playerName}}\t{{mpris:trackid}}\t{{title}}\t{{artist}}\t{{mpris:length}}\t{{position}}\t{{status}}"
  ```
  Notice that `xesam:url` is completely omitted from the format string. `NowPlaying` has no `url` attribute.
  In `WhiskerMusic.on_listen`:
  ```python
  if counted and self.tracker.should_download(track_id) and url:
      self.download_and_sync(track_id, url)
  ```
  Because the player controller cannot retrieve the URL from the active player, `url` is always `None` unless manually provided by an external caller. Automatic acquisition never triggers from playback events.

#### Defect 1.4: Floating-Point `NaN` Input in Listen Tracking Causes Database Integrity Crash
- **Affected File:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/music/db.py` (lines 95-116)
- **Severity:** Medium
- **Description:**
  When media players transition between tracks or buffer, MPRIS position queries can return `NaN` or unparseable timestamps. In `a_record_listen`:
  `listened_s` is inserted directly into the `listens` table without checking `math.isfinite(listened_s)`.
  In SQLite and aiosqlite, `float("nan")` is converted to `NULL`. Because `listens.listened_s` is defined as a non-nullable column, the query crashes with `sqlalchemy.exc.IntegrityError: (sqlite3.IntegrityError) NOT NULL constraint failed: listens.listened_s`.
- **Reproduction:**
  ```bash
  uv run python -c '
  from whisker.music.db import PlayTracker
  t = PlayTracker("/tmp/test_nan.db")
  t.record_listen("t1", "ytm", 100.0, float("nan"))
  '
  ```
  Result: `sqlalchemy.exc.IntegrityError: NOT NULL constraint failed: listens.listened_s`

---

### Domain 2: Dislike and Purge Pipeline

#### Defect 2.1: Asymmetric Drop of Mobile Dislike Mutations by Backend Sync Route
- **Affected Files:**
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/sync/routes.py` (lines 88-150)
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/components/FlacPlayer.svelte` (lines 96-112)
- **Severity:** Critical
- **Description:**
  When a user clicks "Dislike and purge" on mobile (`FlacPlayer.svelte`), the app deletes the local file and enqueues a mutation:
  ```typescript
  await offlineWAL.enqueue('music_dislike', entry.name, {
    path: entry.path,
    trackArtist: entry.trackArtist ?? null,
    trackAlbum: entry.trackAlbum ?? null,
    action: 'blacklist_and_purge'
  });
  ```
  When the offline WAL drains to `POST /api/v1/sync/mutations`, `src/sync/routes.py` checks:
  ```python
  if mut_type in {"note_upsert", "file_edit"}:
      # handle note edits
  elif mut_type == "triage_action":
      # handle triage
  else:
      applied_count += 1
  ```
  Any mutation of type `music_dislike` or `music_like` falls into the `else` branch. The server increments `applied_count`, returns `{"success": True, "applied": applied_count}`, and does absolutely nothing.
  The track is never added to `disliked_tracks` in `whisker_music.db`, is never blacklisted, and is never purged from desktop host `204` or server `030`. On the next desktop sync pass, the track is re-synced right back to the phone.

#### Defect 2.2: Mobile Dislike Enqueues Filename Instead of Track Identifier
- **Affected File:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/components/FlacPlayer.svelte` (line 99)
- **Severity:** High
- **Description:**
  `FlacPlayer.svelte` invokes `offlineWAL.enqueue('music_dislike', entry.name, ...)`.
  `entry.name` is the on-disk filename (e.g. `Kikagaku-Moyo-Tree-Smoke.flac`).
  The WhiskerMusic database indexes tracks by their canonical `track_id` (e.g. `vid_01` or `hit_01`). Even if the backend did parse `music_dislike`, querying `disliked_tracks` or `tracks` by filename rather than `track_id` fails to match the existing track record.

#### Defect 2.3: Unbounded Synchronous SSH Block on Offline Host 205
- **Affected Files:**
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/music/downloader.py` (lines 119, 131, 199-204)
- **Severity:** High
- **Description:**
  When `WhiskerMusic.on_dislike(track_id)` is invoked, it calls `purge_from_205(track_id)`:
  ```python
  def build_purge_from_205_command(track_id: str, ...) -> list[str]:
      ...
      return ["ssh", target_host, f"rm -f {shlex.quote(remote_path)}"]
  ```
  The command is executed synchronously via `subprocess.run` without an explicit connection timeout or `ConnectTimeout` SSH option.
  Device `205` is a mobile phone on Wi-Fi (`tapas-aoi-neko.local`). When the phone is sleeping, away from the LAN, or disconnected, the SSH command hangs the caller synchronously for the full system TCP timeout (typically 120 seconds).
  Moreover, if the command fails, `WhiskerMusic` has no retry mechanism or persistent queue for remote purges; the failure is silently discarded, leaving the blacklisted file on the phone indefinitely.

#### Defect 2.4: Sync Queue Filename Mismatch Causes Infinite Sync Retry Loop
- **Affected File:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/music/downloader.py` (lines 230-241)
- **Severity:** Medium
- **Description:**
  In `WhiskerMusic.sync_pending()`:
  ```python
  for file_path_str in self.tracker.pending_sync():
      p = Path(file_path_str)
      if p.exists():
          track_id = p.stem
          if sync_to_205(p, ...):
              self.tracker.mark_synced(track_id)
  ```
  `sync_queue` is keyed by `track_id`. `self.tracker.mark_synced(track_id)` executes:
  `DELETE FROM sync_queue WHERE track_id = ?`.
  If a file was stored with a filename different from its `track_id`, `p.stem != track_id`.
  `mark_synced` deletes zero rows. The file remains in `sync_queue` forever, causing `sync_pending()` to re-rsync the file on every single execution.
  Additionally, if the file was deleted from disk (`p.exists()` is False), it is skipped without being cleared from `sync_queue`, permanently stranding orphaned records.

#### Defect 2.5: SQLite Dialect Keywords Break PostgreSQL Persistence
- **Affected File:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/music/db.py` (lines 43, 179, 205)
- **Severity:** High
- **Description:**
  `PlayTracker` methods issue raw SQL queries using SQLite-exclusive clauses:
  - Line 43: `INSERT OR IGNORE INTO tracks ...`
  - Line 179: `INSERT OR REPLACE INTO sync_queue ...`
  - Line 205: `INSERT OR REPLACE INTO disliked_tracks ...`
  When `WHISKER_DATABASE_URL` is set to PostgreSQL (`postgresql+psycopg://`), as mandated by `MASTER-SPEC.md §2.1` and `sync-and-storage.md §1`, psycopg/PostgreSQL rejects `INSERT OR IGNORE` and `INSERT OR REPLACE` with a syntax error (`syntax error at or near "OR"`). PostgreSQL requires `ON CONFLICT DO NOTHING` or `ON CONFLICT (...) DO UPDATE`.

---

### Domain 3: EasyEffects Integration and Audio IPC

#### Defect 3.1: Zero Sink Change Listener Wiring (`on_sink_changed` Dead Code)
- **Affected File:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/music/easyeffects.py` (lines 71-74)
- **Severity:** High
- **Description:**
  `EffectsSwitcher.on_sink_changed()` is designed to reset manual overrides and apply the preset corresponding to the new default audio sink.
  However, search across the entire repository confirms that `on_sink_changed` is called only in `tests/test_music.py`.
  There is no PipeWire event loop, no `pactl subscribe` background worker, and no D-Bus signal listener listening for sink changes.
  Plugging in headphones or connecting Bluetooth IEMs never triggers an auto-switch at runtime. The feature is completely inert.

#### Defect 3.2: Manual Toggle Permanently Latches State
- **Affected File:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/music/easyeffects.py` (lines 62-63, 76-86)
- **Severity:** Medium
- **Description:**
  When `toggle()` is executed (via `POST /api/v1/music/easyeffects/toggle` or the desktop UI button):
  `self._manual` is set to the opposite `OutputKind`.
  In `active_kind()`:
  ```python
  return self._manual if self._manual is not None else self.detected_kind()
  ```
  `self._manual` is only cleared inside `on_sink_changed()`. Because `on_sink_changed()` is never called (Defect 3.1), once a user toggles the output preset once, `self._manual` remains set for the remaining lifetime of the server process. `detected_kind()` is permanently ignored.

#### Defect 3.3: Phone Mic Bridge Daemon Crash Loop and Orphaned Loopback Nodes
- **Affected Files:**
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/scripts/audio/phone_mic_bridge.sh` (lines 13-20)
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/scripts/audio/whisker-phone-mic.service`
- **Severity:** Medium
- **Description:**
  `phone_mic_bridge.sh` executes with `set -euo pipefail`.
  Lines 13-16 spawn `pw-loopback &` in the background without capturing its PID.
  Line 18 executes `adb connect "${RESOLVED_IP}:${PHONE_PORT}"`. If ADB over Wi-Fi is disabled on the phone, the subsequent `scrcpy` command exits with error code 1.
  Under `set -e`, the script immediately terminates. Because `whisker-phone-mic.service` specifies `Restart=always` with `RestartSec=3`, systemd restarts the script in a rapid crash loop, repeatedly attempting background loopback creations. Furthermore, the service unit is uninstalled and unmanaged in systemd user units.

---

### Domain 4: Mobile Frontend & Capacitor SAF Architecture (`mobile/`)

#### Defect 4.1: Missing Mobile Test Suite
- **Affected Files:** `tests/test_mobile*.py` (non-existent)
- **Severity:** High
- **Description:**
  The audit prompt mandated running `uv run pytest tests/test_music.py tests/test_mobile*.py`.
  No file matching `tests/test_mobile*.py` exists anywhere in the repository. Furthermore, `mobile/package.json` contains no test runner script (no vitest, jest, or playwright configuration). The entire mobile codebase (offline WAL, SAF bridge, reconciliation client, Svelte UI components) has zero automated test verification.

#### Defect 4.2: FLAC Audio Loading Memory Churn & Android OOM Crash Hazard
- **Affected File:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/components/FlacPlayer.svelte` (lines 35-52)
- **Severity:** Critical
- **Description:**
  To play an offline FLAC audio file, `FlacPlayer.svelte` executes:
  ```typescript
  const res = await StorageBridge.readFile({ path, encoding: 'base64' });
  objectUrl = URL.createObjectURL(base64ToBlob(res.content, 'audio/flac'));
  ```
  Where `base64ToBlob` runs:
  ```typescript
  function base64ToBlob(b64: string, mime: string): Blob {
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new Blob([bytes], { type: mime });
  }
  ```
  A typical 24-bit/48kHz or 96kHz FLAC file ranges from 30MB to 100MB+.
  1. The native Android Java bridge reads the full file into a `byte[]` and encodes it to a ~70MB Base64 string.
  2. The string is serialized into JSON and transferred across the JavaScript bridge.
  3. `atob()` allocates another 50MB binary string in the V8 heap.
  4. `new Uint8Array(bin.length)` allocates another 50MB buffer.
  5. The JavaScript `for` loop executes 50,000,000 iterations synchronously on the main thread, freezing the mobile UI for several seconds.
  6. `new Blob([bytes])` copies another 50MB.
  Cumulative memory churn per song exceeds 250MB to 350MB of RAM in a single burst, causing Android low-memory killer (LMK) to terminate the app process.
  Capacitor provides `Capacitor.convertFileSrc(path)` or native audio playback precisely to avoid reading media into memory; `StorageBridgePlugin` actually provides `playAudio({ path })` (line 256), but `FlacPlayer.svelte` does not use it.

#### Defect 4.3: Uncaught Exception When Playing Simulated Audio in Web Preview
- **Affected File:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/plugins/storage-bridge-web.ts` (lines 144, 158, 172)
- **Severity:** High
- **Description:**
  In `storage-bridge-web.ts`, the default virtual FLAC files store mock text:
  `content: 'fLaC... [Simulated Binary FLAC 24-bit/48kHz Audio File >= 3 Plays Auto-Acquired]'`
  When a developer runs `npm run dev` or tests on desktop browser, clicking any FLAC track causes `FlacPlayer.svelte` to pass this string to `atob()`.
  Because the text contains spaces, brackets, and non-Base64 characters, `atob()` throws an uncaught `DOMException: Failed to execute 'atob' on 'Window': The string to be decoded is not correctly encoded.`
  Track playback completely crashes in web preview mode.

#### Defect 4.4: Target Path Mismatch Between Downloader Sync and Mobile Storage Bridge
- **Affected Files:**
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/music/downloader.py` (line 17)
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/android/app/src/main/java/top/lyra_on/whisker/mobile/plugins/StorageBridgePlugin.java` (line 26)
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/plugins/storage-bridge-web.ts` (line 17)
- **Severity:** High
- **Description:**
  In `src/music/downloader.py`, the rsync/adb target directory on device 205 is hardcoded as:
  `TARGET_205_PATH = "/storage/emulated/0/Music"`
  However, in `StorageBridgePlugin.java` and `storage-bridge-web.ts`, the root directory scanned by `listSystems()` is:
  `DEFAULT_SYSTEMS_ROOT = "/storage/emulated/0/systems"`
  When FLAC files are synced from the desktop to host 205 via `sync_to_205`, they land in `/storage/emulated/0/Music/`.
  When the user opens WhiskerMobile, `StorageBridge.listSystems()` inspects `/storage/emulated/0/systems/` and subdirectories (`P01d`, `30-39 Education`, `Music` inside `systems`). It never inspects the top-level `/storage/emulated/0/Music/` directory. All synced FLAC files are completely invisible in the mobile app.

#### Defect 4.5: Broken Online Detection Due to Non-Existent Health Endpoint
- **Affected Files:**
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/sync/offline-wal.ts` (lines 47, 252-255)
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/sync/routes.py`
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/app.py`
- **Severity:** High
- **Description:**
  `offlineWAL.checkNetBirdConnection()` polls `${this.state.serverEndpoint}/health`.
  `DEFAULT_030_NETBIRD_URL` is configured as `http://100.86.1.30:8000/api/v1/sync`.
  The resulting URL polled is `http://100.86.1.30:8000/api/v1/sync/health`.
  Inspection of `src/sync/routes.py` and `src/core/app.py` reveals that no `/health` or `/api/v1/sync/health` endpoint exists (the sync router defines only `/mutations` and `/pull`).
  The request returns HTTP 404. Consequently, `res && res.ok` is always false, `this.state.isOnline` remains permanently `false`, and the UI permanently displays "Offline / Standalone WAL Buffer" even when the NetBird connection to 030 is healthy. Automatic draining on mutation enqueue is permanently disabled.

#### Defect 4.6: Remote Delta Pull Uses Relative Path Without Root Prefix in Mobile SAF
- **Affected Files:**
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/sync/reconciliation.ts` (lines 109-114)
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/sync/routes.py` (line 178)
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/android/app/src/main/java/top/lyra_on/whisker/mobile/plugins/StorageBridgePlugin.java` (lines 157-158)
- **Severity:** High
- **Description:**
  When `ReconciliationClient.reconcile()` pulls deltas from `GET /api/v1/sync/pull`, the server provides relative paths (e.g. `P01d/notes.md`).
  `reconciliation.ts` calls `StorageBridge.writeFile({ path: delta.path, content: delta.content })`.
  In `StorageBridgePlugin.java`, `writeFile` constructs `new File(path)` directly. Because `path` is relative (`P01d/notes.md`) rather than prepended with `/storage/emulated/0/systems/`, Android resolves the file relative to the app process root directory (`/`), failing with `EACCES (Permission denied)` or writing to internal sandbox storage rather than external shared storage.

#### Defect 4.7: Mock 5-Minute Triage Data Hardcoded in Svelte State
- **Affected File:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/routes/triage/+page.svelte` (lines 32-60)
- **Severity:** Medium
- **Description:**
  The "5-Minute Triage Bulletin" in WhiskerMobile does not load from any backend API or SQLite database. It is hardcoded as a static JavaScript array (`let triageItems = $state([...])`).
  Furthermore, when the user acts on a triage card, it enqueues a mutation `{ itemId, title, action }`, but backend `resolve_triage` in `src/sync/routes.py` line 141 requires `payload.get("card")` (a full dict with `system`, `file_path`, etc.). The server cannot parse the mobile payload and discards it.

---

## 4. Comprehensive Findings Summary Table

| Finding ID | Component | Affected File & Lines | Severity | Impact Summary |
| :--- | :--- | :--- | :--- | :--- |
| **RT-MUS-01** | WhiskerMusic | `src/music/downloader.py:29, 114` | High | `track_id` validation regex crashes on real-world MPRIS D-Bus object paths and Spotify URIs. |
| **RT-MUS-02** | WhiskerMusic | `src/music/downloader.py:14` | Medium | `SPONSORBLOCK_CATEGORIES` omits `music_offtopic`, retaining non-music dialogue skits. |
| **RT-MUS-03** | WhiskerMusic | `src/music/player.py:24, 114` | High | `PlayerCtl.now_playing()` omits `xesam:url`; automated download cannot resolve source URL. |
| **RT-MUS-04** | WhiskerMusic | `src/music/db.py:95-116` | Medium | Unchecked `NaN`/`Inf` in `record_listen` triggers `IntegrityError` in SQLite persistence. |
| **RT-MUS-05** | WhiskerMusic | `src/sync/routes.py:148-150` | Critical | Server sync route silently drops `music_dislike` mutations, preventing server/desktop purge. |
| **RT-MUS-06** | WhiskerMusic | `mobile/src/lib/components/FlacPlayer.svelte:99` | High | Mobile dislike enqueues raw filename instead of `track_id`, preventing database lookup. |
| **RT-MUS-07** | WhiskerMusic | `src/music/downloader.py:119, 199` | High | Remote purge of host 205 uses un-timeout-guarded SSH, blocking caller when host is asleep. |
| **RT-MUS-08** | WhiskerMusic | `src/music/downloader.py:230-241` | Medium | `sync_pending()` deletes by `p.stem`, looping indefinitely if filename diverges from `track_id`. |
| **RT-MUS-09** | WhiskerMusic | `src/music/db.py:43, 179, 205` | High | Raw SQLite clauses (`INSERT OR IGNORE/REPLACE`) crash when running on PostgreSQL. |
| **RT-MUS-10** | EasyEffects | `src/music/easyeffects.py:71-74` | High | `on_sink_changed()` is uncalled dead code; zero PipeWire/PulseAudio sink listeners exist. |
| **RT-MUS-11** | EasyEffects | `src/music/easyeffects.py:62, 76` | Medium | Manual preset toggle permanently overrides auto-detection without reset mechanism. |
| **RT-MUS-12** | Audio Script | `scripts/audio/phone_mic_bridge.sh:13-20` | Medium | Unsupervised `pw-loopback` processes leak on failure; unhandled adb errors trigger crash loop. |
| **RT-MUS-13** | WhiskerMobile | `tests/test_mobile*.py` | High | Mobile test suite claimed in tasks and prompt is completely non-existent. |
| **RT-MUS-14** | WhiskerMobile | `mobile/src/lib/components/FlacPlayer.svelte:35-49` | Critical | Base64 + Blob memory churn per FLAC file causes mobile UI freezes and Android OOM crashes. |
| **RT-MUS-15** | WhiskerMobile | `mobile/src/lib/plugins/storage-bridge-web.ts:144` | High | Simulated FLAC string is invalid Base64, throwing uncaught `atob` `DOMException` in web mode. |
| **RT-MUS-16** | WhiskerMobile | `src/music/downloader.py:17`, `StorageBridgePlugin.java:26` | High | Path mismatch (`/storage/emulated/0/Music` vs `.../systems`) hides synced tracks on mobile. |
| **RT-MUS-17** | WhiskerMobile | `mobile/src/lib/sync/offline-wal.ts:252` | High | Mobile polls non-existent `/api/v1/sync/health`, causing permanent false offline state. |
| **RT-MUS-18** | WhiskerMobile | `mobile/src/lib/sync/reconciliation.ts:109` | High | Pulled remote deltas use relative paths, failing SAF file writes on native Android. |
| **RT-MUS-19** | WhiskerMobile | `mobile/src/routes/triage/+page.svelte:32` | Medium | 5-minute triage bulletin is hardcoded mock state; payload format incompatible with server. |

---

## 5. Concrete Remediation Plan

To bring the Music, Mobile, and Audio subsystems into compliance with project specifications, the following focused remediations must be applied:

1. **Reconcile Dislike Mutation Ingestion on Server:**
   Update `src/sync/routes.py` to recognize `mutationType == "music_dislike"`. Extract the `track_id`, invoke `PlayTracker.dislike(track_id)`, unlink local desktop/server files, and ensure the track is permanently blacklisted.
2. **Fix Mobile Audio Streaming (Eliminate Base64 Heap Churn):**
   Refactor `FlacPlayer.svelte` to stream audio via `Capacitor.convertFileSrc(entry.path)` into the `<audio>` element or delegate playback to native `StorageBridge.playAudio({ path })`, eliminating `readFile({ encoding: 'base64' })`, `atob()`, and `Blob` conversions.
3. **Harmonize Host 205 Storage Paths:**
   Align `src/music/downloader.py` and `StorageBridgePlugin.java` so that synced audio lands under `/storage/emulated/0/systems/Music` (or ensure `StorageBridge` explicitly scans `/storage/emulated/0/Music` alongside `systems`).
4. **Implement Missing Health Route in Backend:**
   Add `GET /api/v1/sync/health` to `src/sync/routes.py` returning `{"status": "ok", "node": "030"}` so mobile online detection and auto-draining function.
5. **Add PipeWire Sink Monitor for EasyEffects:**
   Implement a lightweight daemon or thread running `pactl subscribe` or monitoring PipeWire D-Bus signals that calls `EffectsSwitcher.on_sink_changed()` when the default sink switches between speakers and headphones/IEMs.
6. **Normalize SQL Syntax for Unified Metadata:**
   Replace `INSERT OR IGNORE` and `INSERT OR REPLACE` in `src/music/db.py` with SQLModel / SQLAlchemy `insert().on_conflict_do_nothing()` / `on_conflict_do_update()` constructs compatible across both SQLite and PostgreSQL.
7. **Add Unit Tests for Mobile Operations:**
   Create `tests/test_mobile_sync.py` covering mutation queueing, WAL ingestion, conflict resolution, and audio path validation.
