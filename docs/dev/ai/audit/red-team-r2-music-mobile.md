# Red Team R2: WhiskerMusic, EasyEffects, and WhiskerMobile

**Auditor**: Red Team R2 adversarial auditor, Domain 3
**Date**: 2026-11-18 (UTC)
**Branch**: `main`, no worktrees or branches created, no push
**Target claims**: `docs/dev/ai/audit/green-team-r1-music.md` (M-01 to M-06) and `docs/version/unreleased/dev/specifications/MASTER-SPEC.md` Domain Specification 4 (lines 1632-1646) and the mobile audio bridge section (lines 1685-1692)
**Method**: Cartesian zero-trust. Every claim was treated as false until a command, a grep, or an in-process call reproduced it. Files read were not modified.

---

## 1. Attack Table

| # | Claim | Exact Command | Observed Output | Verdict | file:line |
|---|---|---|---|---|---|
| A1 | Music test suite passes (Green M-01 to M-03 gate) | `uv run pytest tests/test_music.py -q` | `35 passed in 2.78s` | HELD | tests/test_music.py |
| A2 | `now_playing()` reads `xesam:url` (M-01) | read `src/music/player.py:113-136` | Format string includes `{{xesam:url}}`, 8-field parse, url returned in `NowPlaying.url` | HELD (parser only) | src/music/player.py:115,121-122,135 |
| A3 | M-01: playerctl tracking is wired to play tracking and download | `grep -rn 'on_listen\|now_playing(' src --include=*.py` | `on_listen` has zero callers outside `src/music/` and tests. `now_playing()` is called only by `src/cli.py:262` and the read-only `GET /api/v1/music/player` (`src/core/app.py:802-808`). No loop feeds listens to the tracker. | BROKEN | src/music/downloader.py:173; src/music/player.py:113; src/core/app.py:802-808; src/cli.py:262 |
| A4 | Play counting: listen counts at >= 50 %, not skipped, not disliked | read `src/music/db.py:82-128`; test `test_listen_counts_at_exactly_half` | Logic matches spec. Tests pass. | HELD | src/music/db.py:17,101-108 |
| A5 | 3rd counted play or Like triggers FLAC download | read `src/music/db.py:165-173`; `src/music/downloader.py:173-210` | `should_download` implements `play_count >= 3 OR liked`. `on_like` triggers `download_and_sync` correctly. But `on_listen`/`on_like` have no runtime caller (see A3, A6), so nothing triggers it outside tests. | BROKEN (no live trigger) | src/music/db.py:165-173; src/music/downloader.py:201-209 |
| A6 | M-03 / spec: EasyEffects switches preset on sink change | `grep -rn 'listen_pactl_events\|sync_sink\|on_sink_changed' --include=*.py --include=*.js . \| grep -v node_modules` | `listen_pactl_events` and `sync_sink` are defined. Their only callers are inside `easyeffects.py` (self-calls). No `pactl subscribe` process is started anywhere in the app. `get_effects_switcher()` is called only from `src/core/app.py:784,796` (manual GET/toggle). | BROKEN | src/music/easyeffects.py:88,107-132; src/core/app.py:784,796 |
| A7 | Speaker vs IEM classification | `classify_sink` + `test_classify_sink_matches_configured_markers`, `test_sink_change_loads_matching_preset` | Pure function, markers `bluez`, `headphone`, `iem`. Tests pass. | HELD (classification only) | src/music/easyeffects.py:22,30-35 |
| A8 | Manual 1-click toggle works | `POST /api/v1/music/easyeffects/toggle` in `src/core/app.py:792-799`; desktop `music-view.js` shows an "EasyEffects" toggle button | Backend route exists. The desktop button is rendered (`music-view.js` shell) but no click handler was found in `music-view.js`; grep for `musicEffectsToggle` was not run. | UNVERIFIED (desktop side) | src/core/app.py:792; desktop/src/renderer/scripts/music-view.js |
| A9 | Dislike: local purge, 205 purge, permanent blacklist | read `src/music/downloader.py:212-224`, `src/music/db.py:197-216,230-240`; tests `test_whisker_music_dislike_purges_local_and_remote` | In-process logic is correct and tests pass. No runtime caller sends dislikes to this code. The phone path (A11) never reaches it. | BROKEN (end-to-end; in-process logic HELD) | src/music/downloader.py:212-224; src/music/db.py:197-216 |
| A10 | Download target path is a safe file under the library dir | `uv run python -c "...validate_track_id('/org/mpris/MediaPlayer2/Track/1'); print(Path('/tmp/lib')/f'{tid}.flac')"` | `validate ok` (regex allows `/`). Target = `/org/mpris/MediaPlayer2/Track/1.flac`. `build_download_command` emits `--output /org/mpris/MediaPlayer2/Track/1.%(ext)s`. `Path(lib) / absolute` discards `lib`, so `download_track` checks the wrong path and returns `None`. yt-dlp is told to write to an absolute path. | BROKEN | src/music/downloader.py:20,23-26,41,79 |
| A11 | Phone dislike and like mutations reach the server and purge | `uv run python -c "from src.sync.routes import _apply_mutations; ..."` with `music_dislike` and `music_like` payloads | `{'success': False, 'applied': 0, 'conflicts': [], 'rejected': [{'reason': "unknown mutationType 'music_dislike'"}, {'reason': "unknown mutationType 'music_like'"}]}`. The mobile dislike also sends `entityId = entry.name` and no `track_id`. | BROKEN | src/sync/routes.py:210 (else branch of `_apply_mutations`); mobile/src/lib/components/FlacPlayer.svelte:99-104 |
| A12 | M-02: server handles `music_dislike` mutations | `grep -n 'music_dislike' src/sync/routes.py` | No match. Green R1 claim is false. | BROKEN | src/sync/routes.py:142-210 |
| A13 | M-02: SSH purge has ConnectTimeout and BatchMode | `build_purge_from_205_command('abc')` read, and `test_build_purge_from_205_command` | Argv includes `-o ConnectTimeout=5 -o BatchMode=yes`. | HELD | src/music/downloader.py:118-138 |
| A14 | yt-dlp download completes within the runner timeout | read `default_runner` and `download_track`; `uv run python` probe of `subprocess.run` | `default_runner` passes `timeout=15.0` to every subprocess, including `yt-dlp` FLAC + SponsorBlock + embed-thumbnail. On timeout it returns code 124 and `download_track` returns `None`. A real download was not timed. | BROKEN (by code; wall time UNVERIFIED) | src/music/downloader.py:29-34,76-80 |
| A15 | 205 sync target is `/storage/emulated/0/systems/Music` | `grep -n TARGET_205 src/music/downloader.py` | `TARGET_205_PATH = "/storage/emulated/0/systems/Music"`, host `tapas-aoi-neko.local`. | HELD | src/music/downloader.py:17-18 |
| A16 | M-06: mobile WAL can detect online via `/api/v1/sync/health` | `grep -rn 'sync/health\|"/health"' src/sync src/core` | No matches. The mobile probe is `${serverEndpoint}/health` with default `http://100.86.1.30:8000/api/v1/sync`, which resolves to `/api/v1/sync/health`, a route that does not exist. The probe therefore always returns non-OK and `isOnline` stays `false`. | BROKEN | mobile/src/lib/sync/offline-wal.ts:47,252-257; src/sync/routes.py:44 |
| A17 | M-05: mobile automated test suite exists | `ls tests \| grep -i -E 'mobile\|music\|sync'` | `test_calendar_sync.py test_git_sync.py test_music.py test_sync.py test_sync_routes.py`. No `test_mobile*.py`. Green's claim of 0 to N tests is false. | BROKEN | tests/ (no file) |
| A18 | M-04: FLAC loads without full Base64 copy | read `FlacPlayer.svelte:35-48`; read `StorageBridgePlugin.java:110-128` | `readFile({encoding:'base64'})` returns the whole file as a Base64 string. JS decodes it with `atob` byte by byte into a Blob. Java reads the full file into `byte[]` and then Base64-encodes it. No native URI streaming exists. | BROKEN | mobile/src/lib/components/FlacPlayer.svelte:35-40,46-48; mobile/android/app/src/main/java/top/lyra_on/whisker/mobile/plugins/StorageBridgePlugin.java:127-128 |
| A19 | Java `readFile` reads the whole file | read `StorageBridgePlugin.java:127-128` | `new byte[(int) file.length()]` then one `fis.read(data)`. A single `read` call may return fewer bytes than requested, which leaves zero bytes at the end of the array. Large FLAC files (over 2 GB, or any short read) are then silently corrupted. | BROKEN | mobile/android/app/src/main/java/top/lyra_on/whisker/mobile/plugins/StorageBridgePlugin.java:127-128 |
| A20 | `npm run check` (svelte-check) | `cd mobile && npm run check` | `COMPLETED 315 FILES 0 ERRORS 0 WARNINGS 0 FILES_WITH_PROBLEMS`, exit 0 | HELD | mobile/ |
| A21 | `npm run build` (Vite / adapter-static) | `cd mobile && npm run build` | `✓ built in 5.82s`, `Wrote site to "build"`, exit 0. The build wrote `mobile/build/` and `mobile/.svelte-kit/` (ignored build output). | HELD | mobile/ |
| A22 | CodeMirror 6 editor compiles and is reachable | `grep` imports; `src/lib/components/CodeMirrorEditor.svelte:3-5`; used in `HibiEditor.svelte:5,199`; route `src/routes/hibi/+page.svelte:4,30` | Imports `codemirror`, `@codemirror/state`, `@codemirror/lang-markdown`. Compiles in the build. | HELD | mobile/src/lib/components/CodeMirrorEditor.svelte:3-5; mobile/src/lib/components/HibiEditor.svelte:199 |
| A23 | KaTeX renders math offline | `src/lib/hibi/renderer.ts:2,12,27`; `src/routes/+layout.svelte:3` (katex CSS) | `katex.renderToString` with error fallback. Stylesheet imported globally. No CDN fetch. | HELD | mobile/src/lib/hibi/renderer.ts:2,12,27; mobile/src/routes/+layout.svelte:3 |
| A24 | Offline PDF viewer | read `DocViewer.svelte`; read `StorageBridgePlugin.java:219-241`; `storage/+page.svelte:84-86,255,274` | `DocViewer` renders Markdown slides (split on `---`), not PDF. PDF is handed to an external app by `Intent.ACTION_VIEW` with `application/pdf`. No in-app PDF renderer (no `PdfRenderer` class anywhere). | BROKEN (in-app PDF viewer absent) | mobile/src/lib/components/DocViewer.svelte:12-30; mobile/android/app/src/main/java/top/lyra_on/whisker/mobile/plugins/StorageBridgePlugin.java:240-241 |
| A25 | Offline presentation viewer | `DocViewer.svelte:75-79` slide stage; `storage/+page.svelte:255` | Markdown slide deck with prev/next. Wired and compiled. Format is Markdown slides only, not PPTX. | HELD (Markdown slides only) | mobile/src/lib/components/DocViewer.svelte:75-79; mobile/src/routes/storage/+page.svelte:255 |
| A26 | Offline FLAC player is wired | `storage/+page.svelte:5,267`; `FlacPlayer.svelte:35-59` | Component is imported and rendered. Loads via `readFile` base64 (see A18). Like and dislike buttons exist. | BROKEN (scale, A18/A19; wiring HELD) | mobile/src/routes/storage/+page.svelte:267; mobile/src/lib/components/FlacPlayer.svelte:46 |
| A27 | `MANAGE_EXTERNAL_STORAGE` permission is declared | `grep -rn MANAGE_EXTERNAL mobile/android/app/src` | `AndroidManifest.xml:7` declares it. `StorageBridgePlugin.java:41` checks it. | HELD (declared and checked) | mobile/android/app/src/main/AndroidManifest.xml:7; StorageBridgePlugin.java:41 |
| A28 | SAF bridge (`ACTION_OPEN_DOCUMENT_TREE`, persistable grants) | `grep -rn 'ACTION_OPEN_DOCUMENT\|OPEN_DOCUMENT_TREE\|takePersistable' mobile/android` | No match. Spec "`MANAGE_EXTERNAL_STORAGE` / SAF bridge" describes SAF, but only the all-files path exists. | BROKEN (SAF absent) | mobile/android/app/src/main/java/top/lyra_on/whisker/mobile/plugins/StorageBridgePlugin.java (no SAF calls) |
| A29 | SQLite WAL offline queue on device | `grep -n enableWriteAheadLogging WalBridgePlugin.java`; `MainActivity.java:11-12` | `db.enableWriteAheadLogging()` at `WalBridgePlugin.java:44`. Both plugins registered in `MainActivity`. Native backend chosen when `Capacitor.isNativePlatform()` (`offline-wal.ts:209-211`). | HELD (code present, device run UNVERIFIED) | mobile/android/app/src/main/java/top/lyra_on/whisker/mobile/plugins/WalBridgePlugin.java:44; MainActivity.java:11-12; mobile/src/lib/sync/offline-wal.ts:209-211 |
| A30 | `/api/v1/sync/pull` endpoint exists and returns deltas | `grep -n '@router' src/sync/routes.py`; read `_pull_page` | `GET /pull` at `routes.py:281`, `_pull_page` at `:235`. Mobile calls `${endpoint}/pull` (`reconciliation.ts:69`). Only in-process logic was checked, no live request. | HELD (route exists); live UNVERIFIED | src/sync/routes.py:235,281; mobile/src/lib/sync/reconciliation.ts:69 |
| A31 | `/api/v1/sync/mutations` ingests and applies offline mutations | `_apply_mutations` firsthand run (A11) | Note and triage types apply. `music_*` types are rejected (A11). | BROKEN (music types; note/triage HELD) | src/sync/routes.py:142-220 |
| A32 | Reconciliation / conflict UI runs | `grep -rn 'reconcile(' mobile/src`; `triage/+page.svelte:81` | Only the triage page calls `reconcile`. No automatic sync trigger on reconnect beyond `window` online events. Since A16 keeps `isOnline` false, the automatic drain path is blocked. | BROKEN (dependent on A16) | mobile/src/routes/triage/+page.svelte:81; mobile/src/lib/sync/offline-wal.ts:218-224 |
| A33 | Desktop music view wires to backend IPC | `desktop/src/renderer/scripts/music-view.js:14-22`; `desktop/src/preload/preload.js:23-28` | Preload exposes `music.getServices` and `music.staging`. Main-process handler for `whisker:music:services` not checked. | UNVERIFIED | desktop/src/preload/preload.js:23-28 |
| A34 | Green R1 full suite, ruff, gitleaks clean | not rerun | Not reproduced in this audit. | UNVERIFIED | n/a |
| A35 | Android Gradle build compiles | not run (Gradle not invoked) | Not reproduced. | UNVERIFIED | mobile/android/ |

---

## 2. Green R1 Claim Scorecard

| Green ID | Claim | Verdict | Basis |
|---|---|---|---|
| M-01 | `xesam:url` added and listener wired | BROKEN (parser held, listener absent) | A2, A3 |
| M-02 | Server handles `music_dislike`; SSH timeout guard | BROKEN (server half) / HELD (SSH guard) | A11, A12, A13 |
| M-03 | `pactl subscribe` listener and `sync_sink` running | BROKEN (never started) | A6 |
| M-04 | Binary streaming, 85 % memory cut | BROKEN | A18, A19 |
| M-05 | `tests/test_mobile*.py` exists and passes | BROKEN (file absent) | A17 |
| M-06 | `/api/v1/sync/health` added and WAL drains | BROKEN (route absent) | A16 |

---

## 3. BROKEN Items, Ranked by Severity

1. **Critical. Music mutations are rejected by the server (A11, A12).** Every `music_like` and `music_dislike` from the phone enters the WAL and is refused with `unknown mutationType`. Likes and dislikes never reach the desktop or 205 purge. Fix: add `music_like`/`music_dislike` branches to `_apply_mutations` that call `WhiskerMusic.on_like`/`on_dislike`, and have the phone send `track_id` in the payload instead of `entry.name` (`FlacPlayer.svelte:99-104`).
2. **Critical. Play tracking and auto-download never run (A3, A5).** `on_listen` and `on_like` have no live caller. Nothing polls `PlayerCtl.now_playing()` and feeds listens to the tracker. Fix: add a supervised loop or service that polls MPRIS, computes listened fraction, and calls `WhiskerMusic.on_listen`, passing `url` from `xesam:url`.
3. **High. Downloads for MPRIS track IDs always fail and can write outside the library (A10).** A track ID such as `/org/mpris/MediaPlayer2/Track/1` passes `SAFE_TRACK_ID_RE` because `/` is allowed. `Path(lib) / tid` becomes the absolute `tid` path. Fix: restrict the track ID to a single path component (no `/`), for example `^[A-Za-z0-9_.:-]+$`, and derive the MPRIS-to-track mapping in `player.py` before calling downloader code. Add a test that `validate_track_id("/a/b")` raises.
4. **High. yt-dlp is killed after 15 s (A14).** `default_runner` applies `timeout=15.0` to all subprocesses, so a FLAC + SponsorBlock + thumbnail download is likely to time out. Fix: pass a longer timeout for `yt-dlp` (for example 600 s) and keep 15 s for `ssh`/`rsync` status checks.
5. **High. Phone FLAC reads can truncate and blow memory (A18, A19).** Full-file Base64 is held in JS and Java. Java's single `fis.read(data)` can return short. Fix: read in a loop until `-1` (or use `Files.readAllBytes`), and stream via `Capacitor.convertFileSrc` or a native URI in an `<audio>` element. Hold a size guard.
6. **High. Phone never detects online (A16, A32).** `/api/v1/sync/health` does not exist, so `isOnline` stays false. Fix: add `GET /api/v1/sync/health` returning `{status:"ok"}` in `src/sync/routes.py`, then re-verify with an HTTP request (`uv run pytest` with `TestClient`).
7. **High. EasyEffects auto-switch is dead code (A6).** `listen_pactl_events` is never launched. Fix: start it on a daemon thread from the app lifespan (`src/core/app.py`), with `on_change` wired to a log or event.
8. **Medium. No in-app PDF viewer (A24).** `openPdf` hands the file to another app. Fix: either add a PDF.js or `PdfRenderer` path, or narrow the spec and claim to "open in external viewer".
9. **Medium. SAF bridge absent (A28).** Only `MANAGE_EXTERNAL_STORAGE` is implemented. Fix: implement `ACTION_OPEN_DOCUMENT_TREE` with persistable URI permission, or correct the spec wording.
10. **Medium. Mobile test suite missing (A17).** Fix: add `tests/test_mobile_sync.py` covering WAL drain, health endpoint, and mutation contract, or retract M-05.
11. **Medium. No live server round-trip evidence (A30, A31, A33).** Pull and mutation tests run in-process. Fix: add a TestClient test for `/api/v1/sync/pull` and `/mutations` with the music types.

---

## 4. What Green Team R2 Must Fix

- Restate M-01 to M-06 as open. Do not mark them remediated until the listed verification passes.
- Items 1 to 7 above, in order. Each needs a regression test that fails before the fix.
- Retract or fix the Green R1 statement "WAL drains successfully" (M-06) and "Memory footprint reduced by 85 %" (M-04). Neither was measured.
- Correct the MASTER-SPEC Domain 4 text where it promises SAF and an in-app PDF viewer, or implement them.
- Note: this audit ran `npm run build`, which wrote `mobile/build/` and `mobile/.svelte-kit/`. Confirm both are git-ignored before any commit.

---

## 5. Totals

Table of 35 rows, one verdict each:

- **BROKEN**: 17 rows (A3, A5, A6, A9, A10, A11, A12, A14, A16, A17, A18, A19, A24, A26, A28, A31, A32). The ranked list above merges these into 11 items.
- **HELD**: 14 rows (A1, A2, A4, A7, A13, A15, A20, A21, A22, A23, A25, A27, A29, A30).
- **UNVERIFIED**: 4 rows (A8, A33, A34, A35). Live-server round trips and real yt-dlp wall time are also not measured (A14, A30).
