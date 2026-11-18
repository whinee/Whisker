# Green Team R2 Remediation: Domain 2 (Desktop)

**Worker**: GT-02
**Input**: `docs/dev/ai/audit/red-team-r2-desktop.md`
**Scope**: `desktop/` and `desktop/tests/`
**Branch**: main

## Summary

- Closed: R2-01, R2-02, R2-03, R2-04, R2-06, R2-07 (labelled as stub), R2-08
- Open: R2-05 (`.vsix` sideloader, needs a decision outside this domain), U1 to U8 (need a live Electron window or network)
- Desktop suite: 64 of 64 pass (was 59 of 59 before the fixes).

## Reproduction Method

The Red Team output was re-checked against source before any fix. Reproductions were run with `node` against the modules and by reading the cited lines. The "before" column below is the Red Team command output plus the source lines I read in this session. The Red Team rows A3, A7, A8, A13, A16, A18, A20 and A22 all reproduced from source.

## Findings

### R2-01 (high). Webview attach has no partition or src allowlist

- Before: `desktop/src/main/main.js:74-83` deleted preloads and forced sandbox but never read `params.src` or `webPreferences.partition`. No allowlist existed in the repo.
- Fix: new `desktop/src/main/webview-policy.js` exports `isAllowedWebview(webPreferences, params, services)`. It accepts a webview only when its partition matches a registered comms or music service and its `src` origin matches that service's URL. `main.js` calls it in `will-attach-webview` and calls `wvEvent.preventDefault()` on refusal.
- After: `node --test tests/*.js` includes "webview policy allows only registered partitions and their service origins (R2-01)", which passes. It covers a foreign src, an unknown partition, the default partition, and a malformed src.
- Open: Live attach against real Electron is not verified (U1).

### R2-02 (medium). Discord CSP rewrite weakens CSP

- Before: `comms-partition.js` replaced `default-src ` with `default-src 'unsafe-inline' ` when `style-src` was absent, which opened inline script.
- Fix: new exported `relaxStyleSrc(csp)`. It appends `'unsafe-inline'` only to `style-src` and `style-src-elem`. When `style-src` is missing, it creates a `style-src` from the `default-src` sources plus `'unsafe-inline'`. `default-src` and `script-src` are never changed.
- After: `relaxStyleSrc("default-src 'self'; script-src 'self'")` returns `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'`. The new test "Discord CSP relaxation touches style directives only (R2-02)" passes.
- Open: The live Discord response headers were not checked (U2).

### R2-03 (medium). Boundary override IPC is ungated

- Before: `api-bridge.js` forwarded `active` straight to `setBoundaryOverride`. Any renderer could call `window.whiskerDesktop.api.system.setBoundaryOverride(true)`.
- Fix: `registerApiIpc(ipcMain, client, confirmOverride)` takes a confirmation hook that defaults to deny. The override handler awaits the hook when `active` is true and throws "Boundary override not confirmed by the user" on refusal. Disabling needs no confirmation. `main.js` supplies the hook through `dialog.showMessageBox` with Cancel as the default.
- After: `desktop/tests/test_api_bridge.js` test "boundary override enable is refused without main-process confirmation" passes. It checks that no backend call happens on refusal and that disabling still goes through. The existing boundary test now passes an explicit confirm hook.
- Open: The native dialog was not exercised in a running app (U1).

### R2-04 (medium). Synchronous exec on the main thread

- Before: `orca-supervisor.js` had `execSync` at `which orca`, `git worktree list` and `orca status --json`.
- Fix: `checkOrcaCli` scans PATH with `fs.accessSync(X_OK)` and spawns nothing. `getWorktrees` and `getAgents` use `execFile('/bin/sh', ['-c', ...])` through a promisified helper with the same timeouts. `getStatus` is async.
- After: `grep -rn "execSync\|execFileSync" desktop/src/main` returns no hits. The OrcaSupervisor telemetry test awaits `getStatus()` and passes.

### R2-06 (low). WM_CLASS tooltip text does not match config

- Before: `index.html:34-35` said `WM_CLASS=WhiskerWork` and `WM_CLASS=WhiskerChat`. Config uses `whisker-work` and `whisker-talk`.
- Fix: tooltips now say `WM_CLASS=whisker-work` and `WM_CLASS=whisker-talk`.
- After: test "tooltip WM_CLASS hints match the window config (R2-06)" reads the config from `WindowManager.getWindowConfigs()` and passes.
- Note: the Red Team suggested generating the text from config at runtime. A static fix plus a test was used instead, which is the smaller change.

### R2-07 (low). Memory modal chat uses canned replies

- Before: `work-view.js` returned fixed strings from `sparResponses`.
- Fix: added a code comment marking the array as a stub. No UI label was added.
- Open: The modal itself is not labelled as a stub in the UI. Wiring it to a backend route is a feature change and was left out of scope. Decision for Lyra: label the modal in the UI, or wire it to `/api/v1/` chat.

### R2-08 (low). Markdown placeholder collision

- Before: `renderMarkdownAndKatex('a\x00KATEX_INLINE_0\x00 b')` produced a forged math span (A3).
- Fix: `renderMarkdownAndKatex` strips NUL bytes from the input before placeholder extraction.
- After: output is `<p>aKATEX_INLINE_0 b</p>`. The test "renderMarkdownAndKatex strips NUL bytes so placeholders cannot be forged (R2-08)" passes.

### R2-05 (medium). `.vsix` sideloader is missing. OPEN

- No code change. The brief limits edits to `desktop/`. The Red Team asks for either an implementation or removal of the spec claim, and the spec is in `docs/`, outside this worker's ownership.
- Blocker: needs a decision from Lyra (implement the sideloader or drop the claim). Record the choice in `docs/dev/ai-decisions.md` in a later pass.

## Open Items (Red Team U1 to U8)

- U1 (live Electron, WM_CLASS under i3): Open. Electron is not installed (`desktop/node_modules` absent). Needs `npm install` and a display.
- U2 (Discord live CSP): Open. Needs network access to Discord.
- U3 (IDE connection token): Open. Not in the scope of this fix pass. The Red Team left it unverified.
- U4 (Triage Bulletin live source): Open. Not traced in this pass.
- U5 (chat stream live path): Open. Not traced in this pass.
- U6 (MASTER-SPEC and design-system-m3): Open. Spec documents are outside this domain's ownership.
- U7 (Gmail and ProtonMail rendering): Open. Needs a running window.
- U8 (`chat-view.js:207` `process.env` fallback): Open. Dead in a sandboxed renderer, confirmation needs a live run.

## Gates

| Gate | Command | Exit | Output |
|---|---|---|---|
| Desktop tests | `cd desktop && node --test tests/*.js` | 0 | `# tests 64`, `# pass 64`, `# fail 0` |
| Desktop pytest | `uv run pytest tests/test_desktop*.py -q` | 4 | "no tests ran". No `tests/test_desktop*.py` file exists. The desktop tests are Node tests under `desktop/tests/`. |
| Full pytest | `uv run pytest -q` | 0 | `577 passed, 1 skipped, 5 warnings` |
| Ruff | `uv run ruff check .` | 0 | `All checks passed!` |
| Docs | `just docs` | 0 | Built. Anti-slop scan: CLEAN. The build rewrote `site/CHANGELOG/index.html` and `site/search/search_index.json`, which are outside this domain. Both were restored with `git checkout --`. |
| Gitleaks | `gitleaks dir . --no-banner` | 0 | `no leaks found` |

## Files Changed

- `desktop/src/main/webview-policy.js` (new)
- `desktop/src/main/main.js`
- `desktop/src/main/comms-partition.js`
- `desktop/src/main/orca-supervisor.js`
- `desktop/src/main/api-bridge.js`
- `desktop/src/renderer/index.html`
- `desktop/src/renderer/scripts/chat-view.js`
- `desktop/src/renderer/scripts/work-view.js`
- `desktop/tests/test_api_bridge.js`
- `desktop/tests/test_desktop_config.js`
- `desktop/tests/test_desktop_ipc.js`
