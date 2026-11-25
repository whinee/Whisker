# Red Team R2 Adversarial Audit: Domain 2 (Desktop UI, Electron Shell and IPC)

**Auditor**: Red Team R2 worker (task_d5f7f2fbac81, dispatch ctx_ba902d7452f2)
**Date**: 2026-11-18 (repo clock)
**Branch**: main. No worktrees or branches created. No push. Only this report was written.
**Standard**: Cartesian Zero-Trust. Every claim in `green-team-r1-desktop.md` was treated as false until reproduced by a command, test run, or source inspection.
**Repo root**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker`

## 1. Summary

- BROKEN: 8 (attack-table rows A3, A7, A8, A13, A16, A18, A20, A22)
- HELD: 14 (attack-table rows A1, A2, A4, A5, A6, A9, A10, A11, A12, A14, A17, A19, A21, A23)
- UNVERIFIED: 4 attack-table rows (A15, A24, A25, A26), expanded to 8 open items U1 to U8 in section 5

The `desktop/tests` suite passes (59/59). The renderer XSS and window hardening claims hold under the probes I ran. The main gaps are the webview attach handler, a CSP rewrite that weakens Discord, synchronous `execSync` calls still on the main process, and a `.vsix` sideloader that does not exist in code.

Electron is not installed (`desktop/node_modules` is absent), so no live Electron window was launched. Anything that needs a running window is UNVERIFIED.

## 2. Attack Table

Commands run from `desktop/` unless noted.

| # | Claim (source) | Exact Command | Observed Output | Verdict | file:line |
|---|---|---|---|---|---|
| A1 | Green R1 D-09: `npm test` runs all desktop tests, 59 pass | `node --test tests/*.js` | `# tests 59`, `# pass 59`, `# fail 0`, exit 0 (run twice) | HELD | desktop/package.json:7 |
| A2 | Green R1 D-02: markdown/KaTeX output is XSS-safe | `node -e` calling `renderMarkdownAndKatex` on `<img src=x onerror=alert(1)>`, `$$...$$`, `$...$`, inline code, `[x](javascript:...)` | Every payload emitted as escaped text (`&lt;img ...&gt;`). KaTeX `aria-label` also escaped. `javascript:` link not converted to an anchor. | HELD | desktop/src/renderer/scripts/chat-view.js:11-19, 60-125 |
| A3 | Markdown placeholder tokens cannot inject content | Same harness, input `\x00KATEX_INLINE_0\x00` | Returned `<span class="katex-inline katex-math" role="math" aria-label=""></span>`. User text can collide with internal placeholder tokens and blank output. Not script injection, but a correctness bug. | BROKEN (low) | desktop/src/renderer/scripts/chat-view.js:65-87, 120-125 |
| A4 | Green R1 D-01: API key not exposed to renderer or preload | `grep -rn "getToken\|WHISKER_API_KEY" src/preload src/renderer` | Preload has no key-returning method. Only hit is `chat-view.js:207`, a `process.env` fallback. With `sandbox: true` the renderer has no `process`, so the fallback is dead code. Key stays in main via `api-bridge.js:7,17,330`. | HELD | desktop/src/preload/preload.js (whole file); desktop/src/renderer/scripts/chat-view.js:207 |
| A5 | Main window: `contextIsolation`, `sandbox`, `nodeIntegration:false` | `sed -n 110,130p src/main/window-manager.js` | `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, `webviewTag: true` in `createMainWindow` and `spawnWindow`. | HELD | desktop/src/main/window-manager.js:118-124, 175-178 |
| A6 | Renderer CSP meta tag is strict | `grep -n "Content-Security" src/renderer/index.html` | `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; ...`. No `unsafe-eval`. `style-src` allows `unsafe-inline`, which is a minor weakening. | HELD (note) | desktop/src/renderer/index.html:5 |
| A7 | Green R1 D-03: webview attachment restricted to whitelisted partitions | `sed -n 74,90p src/main/main.js` and `grep -rn "allowedPartitions\|ALLOWED\|webRequest" src` | `will-attach-webview` deletes `preload` and forces sandbox flags. It never reads `params.src` or `webPreferences.partition`. No partition allowlist exists in the repo (grep returned nothing). Any renderer can attach a webview with an arbitrary partition or `src`. | BROKEN (high) | desktop/src/main/main.js:74-83 |
| A8 | Discord CSP injection leaves CSP intact | `sed -n 214,235p src/main/comms-partition.js` | For Discord only (`customCssEnabled: true`), `onHeadersReceived` rewrites CSP. When `style-src` is missing it rewrites `default-src` to `default-src 'unsafe-inline' ...`, which permits inline scripts on any response with no `script-src`. Live Discord CSP not checked (see U2). | BROKEN (medium) | desktop/src/main/comms-partition.js:215-235 |
| A9 | Comms and mail partitions isolated: `persist:whisker-<svc>` | `grep -n "partition:" src/main/comms-partition.js` and `grep -n "setAttribute('partition'" src/renderer/scripts/comms-view.js` | Five partitions: `persist:whisker-discord`, `-messenger`, `-telegram`, `-gmail`, `-protonmail`. Renderer sets `wv.setAttribute('partition', svc.partition)` at `comms-view.js:62`. | HELD | desktop/src/main/comms-partition.js:27,36,45,54,63; desktop/src/renderer/scripts/comms-view.js:62 |
| A10 | Comms webviews get blurple/pastel CSS | `grep -n "insertCSS" src/renderer/scripts/comms-view.js` | `wv.insertCSS(svc.css)` on `dom-ready` at `comms-view.js:73`. Discord CSS in `styles/discord-custom.css`, and blurple `#3b3fa8` present. | HELD | desktop/src/renderer/scripts/comms-view.js:70-75; desktop/src/main/comms-partition.js:185-189 |
| A11 | Green R1 D-05: blurple token `#3b3fa8` present | `grep -rn "3b3fa8" src` | Hits in `tokens.css:3,4`, `discord-custom.css:2`, `comms-partition.js:80,158`. | HELD | desktop/src/renderer/styles/tokens.css:3 |
| A12 | Permission requests denied except notifications | `sed -n 203,212p src/main/comms-partition.js` | `setPermissionRequestHandler` allows only `['notifications']`. Camera, mic, geolocation, and MIDI are denied. | HELD | desktop/src/main/comms-partition.js:205-210 |
| A13 | Green R1 D-07: no synchronous process exec on main thread | `grep -rn "execSync\|execFileSync" src/main` | `orca-supervisor.js` still calls `execSync` at lines 23 (`which orca`), 62 (`git worktree list`), and 110 (`orca status --json`). `ide-server.js` has none. | BROKEN (medium) | desktop/src/main/orca-supervisor.js:1,23,62,110 |
| A14 | Green R1 D-07: IDE server uses async spawn | `grep -n "spawn\|execSync" src/main/ide-server.js` | Async spawn path present and no `execSync` in this file. | HELD | desktop/src/main/ide-server.js:11-59, 119-153 |
| A15 | Green R1 D-07: IDE server uses ephemeral connection tokens | `grep -n -i "token" src/main/ide-server.js` | Not run. | UNVERIFIED | desktop/src/main/ide-server.js (see U3) |
| A16 | `.vsix` sideloader for WhiskerCode | `grep -rIl -i vsix --exclude-dir=node_modules --exclude-dir=.git .` | Hits only in `.gitignore` and docs (`docs/dev/ai/tasks.md`, `MASTER-SPEC.md`, `whiskerdesktop-mobile-apps.md`, and others). No `.vsix` code in `desktop/src`. The openvscode-server launcher exists (`ide-server.js:27-59`). | BROKEN (medium) | desktop/src/main/ide-server.js:27-59 (launcher only) |
| A17 | Multi-window WM_CLASS for work, talk, music | `sed -n 46,92p src/main/window-manager.js` | `whisker-work` (line 54), `whisker-talk` (63), `whisker-music` (72). `spawnWindow` sets `app.setName(config.wmClass)` at line 160. | HELD (config) | desktop/src/main/window-manager.js:46-92, 156-190 |
| A18 | WM_CLASS labels match the config | `sed -n 33,37p src/renderer/index.html` | Spawn button titles say `WM_CLASS=WhiskerWork` and `WM_CLASS=WhiskerChat`. Config uses `whisker-work` and `whisker-talk`. | BROKEN (low) | desktop/src/renderer/index.html:34-35 |
| A19 | Kanban has five columns, backed by live `/api/v1/*` IPC | `node --test tests/test_whisker_work.js` and `sed -n 150,185p src/renderer/scripts/work-view.js` | Test "render groups tasks into the five required Kanban columns" passes. `refreshAll` calls `api.work.listTasks`, `listBubbled`, `listProposals`, `listClientReviews`, `listProposalFiles`, and `api.backup.getThrottle`, which map to `api-bridge.js:400-430`. Empty-array fallbacks when the bridge is absent. | HELD | desktop/src/renderer/scripts/work-view.js:150-185; desktop/src/main/api-bridge.js:400-430 |
| A20 | Memory Proposal modal is backed by live data | `sed -n 1537,1545p src/renderer/scripts/work-view.js` | Modal chat replies come from a hard-coded `sparResponses` array, indexed by message count. No backend call. | BROKEN (low) | desktop/src/renderer/scripts/work-view.js:1537-1545 |
| A21 | Throttle toggle calls live IPC | `sed -n 219,240p src/renderer/scripts/work-view.js` and `grep -n throttle src/main/api-bridge.js` | `setThrottle` calls `api.backup.setThrottle(mode)`. Handler at `api-bridge.js:428` calls `client.setBackupThrottle`. Default `{mode:'on'}` shown on failure at `work-view.js:156,179`, which can hide a failed read. | HELD (note) | desktop/src/renderer/scripts/work-view.js:234-236; desktop/src/main/api-bridge.js:427-428 |
| A22 | Boundary override is gated in the main process | `grep -n "boundary" src/main/api-bridge.js` and `sed -n 120,126p src/renderer/scripts/work-view.js` | `whisker:api:system:boundary:override` at `api-bridge.js:460` passes `active` straight to the backend. The only gate is the renderer button flow at `work-view.js:122-124`. Any renderer script can call `window.whiskerDesktop.api.system.setBoundaryOverride(true)`. | BROKEN (medium) | desktop/src/main/api-bridge.js:460; desktop/src/preload/preload.js:37 |
| A23 | Green R1 D-03: `will-attach-webview` strips preloads and enforces sandbox | `sed -n 74,84p src/main/main.js` | `delete webPreferences.preload`, `sandbox = true`, `nodeIntegration = false`, `contextIsolation = true`. | HELD | desktop/src/main/main.js:74-83 |
| A24 | Live Electron window and WM_CLASS under i3 | `ls desktop/node_modules` | `No such file or directory`. Electron not installed. | UNVERIFIED | desktop/package.json:12 (see U1) |
| A25 | Spec "Triage Bulletin energy tiers" from live data | `node --test tests/test_whisker_work.js` (test 49) | Unit test passes using stub data only. The live source path was not traced. | UNVERIFIED | desktop/src/renderer/scripts/work-view.js (see U4) |
| A26 | MASTER-SPEC and design-system-m3 claims | `grep -n -i "desktop\|webview\|wm_class" docs/version/unreleased/dev/specifications/MASTER-SPEC.md` | Specs mention desktop and `.vsix` but were not audited line by line. | UNVERIFIED | docs/version/unreleased/dev/specifications/MASTER-SPEC.md (see U6) |

## 3. BROKEN Items, Severity Ranked

1. **R2-01 (high). Webview attach has no partition or src allowlist.** `main.js:74-83` strips the preload and forces sandboxing, but accepts any `partition` and `src`. A compromised renderer script can open a webview on an arbitrary origin under any partition, including `persist:whisker-music-*` or the default partition. Green R1 D-03 claimed "restricted webview attachment to whitelisted partitions". That claim is false.
2. **R2-02 (medium). Discord CSP rewrite weakens CSP.** `comms-partition.js:215-235` adds `'unsafe-inline'` to `default-src` when no `style-src` exists. That opens inline script execution on Discord responses. Fix: add `'unsafe-inline'` only to `style-src` and `style-src-elem`, and never to `default-src`.
3. **R2-03 (medium). Boundary override IPC is ungated.** `api-bridge.js:460` and `preload.js:37` let any renderer code set the boundary override. Fix: require a main-process confirmation dialog, or limit the IPC to a single authorized sender frame.
4. **R2-04 (medium). Synchronous exec on the Electron main thread.** `orca-supervisor.js:23,62,110` use `execSync`, which blocks the UI for up to the command timeout. This contradicts Green R1 D-07 ("zero UI thread latency spikes"). Fix: switch to `execFile` with a promise and a timeout.
5. **R2-05 (medium). `.vsix` sideloader is missing.** No code path installs `.vsix` files, although the spec and tasks docs describe one. Either implement it or remove the claim from the spec.
6. **R2-06 (low). WM_CLASS labels in the UI do not match the config.** `index.html:34-35` says `WhiskerWork` and `WhiskerChat`. Config uses `whisker-work` and `whisker-talk`. Fix: generate the tooltip text from `getWindowConfigs()`.
7. **R2-07 (low). Memory modal chat uses canned replies.** `work-view.js:1537-1545` returns fixed strings. Fix: call a backend route, or label the modal as a stub.
8. **R2-08 (low). Markdown placeholder collision.** User text that contains `\x00KATEX_INLINE_n\x00` is replaced with a math span on restore, blanking output (A3). Not an XSS. Fix: strip NUL bytes from input before extraction.

## 4. HELD Items

- A1: `npm test` runs 59 tests, all pass (exit 0).
- A2: Markdown and KaTeX escape every payload in six probes.
- A4: No API key reaches the renderer or preload.
- A5: Main and spawned windows set `contextIsolation`, `sandbox`, and `nodeIntegration:false`.
- A6: Renderer CSP meta tag is present and strict apart from `style-src 'unsafe-inline'`.
- A9: Five isolated `persist:whisker-*` partitions, set on the webview element.
- A10: Comms webviews inject CSS on `dom-ready`.
- A11: Blurple `#3b3fa8` tokens present.
- A12: Non-notification permissions are denied.
- A14: IDE server has no synchronous exec.
- A17: Work, talk, and music WM_CLASS config values match the spec.
- A19: Five Kanban columns render and are wired to live IPC routes.
- A21: Throttle toggle calls `whisker:api:backup:throttle:set`.
- A23: `will-attach-webview` enforces sandbox and strips preloads.

## 5. UNVERIFIED Items

- U1: Live Electron launch and X11 WM_CLASS under i3. Requires `npm install` (castlabs Electron) and a display. Not done.
- U2: Actual effect of the Discord CSP rewrite on Discord's live response headers. Requires network access to Discord.
- U3: Ephemeral connection token for `openvscode-server` (Green R1 D-07). Not grepped.
- U4: Live source for the energy-tiered Triage Bulletin. Only the unit test was run.
- U5: Chat stream live path (`chat-view.js` to `/api/v1/chat`). Not traced.
- U6: `MASTER-SPEC.md` and `design-system-m3.md` were not read in full. Only a grep was run.
- U7: Gmail and ProtonMail CSS rendering inside their webviews. Requires a running window.
- U8: `chat-view.js:207` `process.env` fallback. Dead in a sandboxed renderer, but confirmation needs a live run.

## 6. What Green Team R2 Must Fix

1. Add a partition and src allowlist in `will-attach-webview` (`main.js:74-83`). Reject any webview whose partition is not in the comms or music registry, or whose `src` is not in that service's URL list.
2. Rewrite the Discord CSP so `'unsafe-inline'` goes only into `style-src` and `style-src-elem`. Add a test that a `default-src` header is left unchanged (`comms-partition.js:215-235`).
3. Gate `setBoundaryOverride` in the main process (`api-bridge.js:460`).
4. Replace the three `execSync` calls in `orca-supervisor.js` with async `execFile` and a timeout.
5. Implement the `.vsix` sideloader or remove the claim from the spec. Record the decision in `docs/dev/ai-decisions.md`.
6. Fix the WM_CLASS tooltip text in `index.html:34-36`.
7. Label the memory modal as a stub, or wire it to a backend route (`work-view.js:1537-1545`).
8. Strip NUL bytes before placeholder extraction in `renderMarkdownAndKatex` (`chat-view.js:65-87`).
9. Re-run this audit with Electron installed to close U1 through U8.
