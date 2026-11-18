# Green Team R2: Music and Mobile (GT-03)

**Worker**: GT-03, Domain 3 (WhiskerMusic, EasyEffects, WhiskerMobile)
**Input**: `docs/dev/ai/audit/red-team-r2-music-mobile.md` (findings A3 to A33)
**Branch**: `main`. No push, no worktrees.

Each finding below was reproduced on the current repo before any change. Items the code refuted are marked as such.

## Summary

| ID | Finding | Status |
|---|---|---|
| A10 | MPRIS track ID with `/` passes validation and escapes the library dir | CLOSED |
| A14 | `default_runner` kills yt-dlp at 15 s | CLOSED (wall time of a real download not measured) |
| A19 | Java `readFile` single `fis.read` can short-read | CLOSED (Java not compiled, see open items) |
| A6 / M-03 | EasyEffects `listen_pactl_events` never started | OPEN, blocker: `src/core/app.py` not owned |
| A3, A5 / M-01 | `on_listen`/`on_like` have no runtime caller | OPEN, blocker: wiring in `src/core/app.py` not owned |
| A11, A12 / M-02 | Server rejects `music_like`/`music_dislike` mutations | OPEN, blocker: `src/sync/routes.py` not owned (also modified by another worker) |
| A9 | Dislike end-to-end path | OPEN, depends on A11 |
| A16, A32 / M-06 | `/api/v1/sync/health` route absent | OPEN, blocker: `src/sync/routes.py` not owned |
| A17 / M-05 | No `tests/test_mobile*.py` | OPEN, see reasons below |
| A18, A26 / M-04 | FLAC load copies full file as Base64 through JS | OPEN, not started (see reasons) |
| A24 | No in-app PDF viewer | OPEN, spec wording decision for Lyra |
| A28 | No SAF bridge | OPEN, spec wording decision for Lyra |
| A33 | Desktop music IPC handler unverified | OPEN, desktop domain |

Verdicts from the red team that the code confirmed as HELD (A1, A2, A4, A7, A13, A15, A20 to A23, A25, A27, A29, A30) were not changed.

## A10: track ID escapes the library directory

**Before** (`uv run python`, current repo):
```
validate ok for MPRIS path
['yt-dlp', ..., '--output', '/org/mpris/MediaPlayer2/Track/1.%(ext)s', 'https://x']
target /org/mpris/MediaPlayer2/Track/1.flac
```
New test `test_validate_track_id_rejects_mpris_path_and_slash` failed with `DID NOT RAISE ValueError`.

**Upstream check**: track IDs come from `WhiskerMusic` callers and from `now_playing()` (`mpris:trackid`, `src/music/player.py:121`). Those MPRIS IDs are the reason the old regex allowed `/`. No caller stores a path, so the regex change does not affect the only real producer. The MPRIS-to-track mapping is still a gap for A3/A5 (see open items).

**Fix**: `src/music/downloader.py` `SAFE_TRACK_ID_RE` drops `/`. Docstring updated.

**After**:
```
uv run pytest tests/test_music.py -q -k validate_track_id
1 passed, 35 deselected
```

Note: `now_playing()` returns MPRIS IDs such as `/org/mpris/...`. Those IDs now raise `ValueError` if passed to `WhiskerMusic`. Nothing passes them today (A3). The loop that would feed them is open.

## A14: yt-dlp killed at 15 s

**Before**:
```
yt-dlp timeout passed: 15.0
```
New test `test_default_runner_gives_yt_dlp_longer_timeout` failed.

**Fix**: `default_runner` in `src/music/downloader.py` uses `YT_DLP_TIMEOUT_S = 600.0` for `yt-dlp` and keeps `DEFAULT_TIMEOUT_S = 15.0` for `ssh`/`rsync`/`adb`. Callers that pass an explicit timeout keep it.

**After**:
```
uv run pytest tests/test_music.py -q
37 passed in 2.78s
```
A real FLAC download was not timed. The 600 s figure is a bound, not a measured value.

## A19: Java `readFile` short read

**Before** (`StorageBridgePlugin.java:127-128`):
```
byte[] data = new byte[(int) file.length()];
fis.read(data);
```
A single `read` may return fewer bytes than requested, and the array keeps trailing zeros.

**Fix**: `mobile/android/app/src/main/java/top/lyra_on/whisker/mobile/plugins/StorageBridgePlugin.java`. Loop on `read(data, offset, remaining)` until the array is full or EOF. Reject with `Short read on file` if the count differs. Reject with `File too large to read into memory` above `Integer.MAX_VALUE - 8`.

**After**: The Java source was not compiled. This machine has `javac 25` but no Android SDK `android.jar`, and a search for it did not finish. The edit is a plain loop with no new imports. Gradle compile is still unverified (red team A35 remains UNVERIFIED).

## Open items

1. **A11, A12, A9 (critical, M-02)**. `_apply_mutations` in `src/sync/routes.py` has no `music_like`/`music_dislike` branch. Reproduced rejection: `unknown mutationType 'music_dislike'`. Also `mobile/src/lib/components/FlacPlayer.svelte:83,99` sends `entry.name` as `entityId` with no `track_id`. The fix needs `src/sync/routes.py` (not owned, and modified by another worker) plus a payload change in `FlacPlayer.svelte` (owned). Blocker: a second worker must own `src/sync/routes.py`.
2. **A16, A32 (M-06)**. Mobile probes `${serverEndpoint}/health` (`mobile/src/lib/sync/offline-wal.ts:252`), which resolves to `/api/v1/sync/health`. No such route exists. Adding the route is in `src/sync/routes.py`, not owned. Blocker, same as item 1. The red team's claim that the probe always fails is confirmed by `grep` (no match in `src/sync` or `src/core`).
3. **A3, A5 (M-01)**. No loop calls `PlayerCtl.now_playing()` and then `WhiskerMusic.on_listen`. `src/cli.py` and `GET /api/v1/music/player` only read. Adding a supervised poller touches `src/core/app.py` lifespan, not owned. Blocker.
4. **A6 (M-03)**. `listen_pactl_events` is defined (`src/music/easyeffects.py:107`) and has no caller outside its own module. Starting it from the app lifespan is the same blocker as item 3. Not changed.
5. **A17 (M-05)**. `tests/test_mobile*.py` was not created. The meaningful tests (WAL drain, health, mutation contract) depend on items 1 and 2, so a test now would check code that is still broken. Left open with items 1 and 2.
6. **A18, A26 (M-04)**. FLAC still loads as full Base64 through the JS bridge. Replacing it needs a native URI or `Capacitor.convertFileSrc` path plus a `StorageBridgePlugin` change. Not started in this pass. Memory savings (the "85 %" claim) are unmeasured.
7. **A24, A28 (spec)**. The Domain 4 text in `docs/version/unreleased/dev/specifications/MASTER-SPEC.md` claims an in-app PDF viewer and SAF bridge that do not exist. Choosing "implement" or "narrow the spec" is Lyra's call, and the spec is not owned by this worker.
8. **M-01 to M-06 status**. Remain open. The Green R1 "WAL drains successfully" and "85 % memory" statements should be retracted in the Green R1 report or by the docs owner.

## Gates

Run after all edits. Output summaries:

| Gate | Command | Exit | Output |
|---|---|---|---|
| Domain tests | `uv run pytest tests/test_music.py -q` | 0 | `37 passed in 2.53s` |
| Full suite | `uv run pytest -q` | 0 | `586 passed, 1 skipped, 5 warnings in 40.93s` |
| Lint | `uv run ruff check .` | 0 | `All checks passed!` |
| Docs | `just docs` | 0 | `Documentation built in 1.09 seconds`, anti-slop scan CLEAN |
| Secrets | `gitleaks dir . --no-banner -l error` | 0 | no leaks |

`just docs` rewrote `site/CHANGELOG/index.html` and `site/search/search_index.json`. Both were restored with `git checkout --` and not staged.

Scratch output (`scripts/ai/tmp/gt03-*.txt`) is ignored by `.gitignore` (`**/tmp`).
