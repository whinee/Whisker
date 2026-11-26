# Red Team R2 Adversarial Audit: Domain 7 (Documentation, Personal Context, Web)

**Auditor**: Red Team R2 Domain 7 auditor
**Date**: 2026-11-18 (repo clock)
**Branch**: main in all four repos. No worktrees, no branches, no pushes, no staging.
**Standard**: Cartesian Zero-Trust. Each claim in `red-team-r1-docs-personal-context.md` and `green-team-r1-docs-personal-context.md` was treated as false until reproduced here.
**Scope**:
- `41.42 Whisker`: `docs/`, `mkdocs.yml`, `justfile`, built `site/`, `scripts/ai/audit_skills.py`
- `41.41 Personal Context` and `/home/lyra/.config/lyra/`
- `41.38 lyra_dev_tools`
- `41.28 lyra-on.top`: `scripts/publish_gate.py`, `justfile`

**Side effects of this audit (read first)**: `just specs compile` and `just docs` were run in Whisker. Both write to the working tree. `just docs` overwrote two tracked files, `site/CHANGELOG/index.html` and `site/search/search_index.json`, which now show as modified in `git status`. Nothing was staged or committed. To undo that side effect, run `git checkout -- site/CHANGELOG/index.html site/search/search_index.json` from the Whisker root. This restores the pre-audit site copies, which carry the same leaks reported in F1.

## 1. Summary

| ID | Severity | Verdict | Finding |
|---|---|---|---|
| F1 | HIGH | LEAK | Built site and search index expose proprietary system IDs `K11`, `R41`, `A01` |
| F2 | HIGH | BROKEN | `site/` is tracked by git, which contradicts Green R1 DC-08 |
| F3 | MEDIUM | BROKEN | Three broken internal links still emit warnings in `just docs` (Green R1 DC-06 refuted) |
| F4 | LOW | UNWIRED | `extra.css` has no source under `docs/`; the build copies it in after the fact |
| F5 | MEDIUM | UNVERIFIED | `docs/.obsidian/` plugin JS sits in `docs_dir`, and `exclude_docs` may not exclude it |
| F6 | HIGH | INSECURE | `publish_gate.py` fails open when gitleaks is missing |
| F7 | HIGH | INSECURE | `publish_gate.py` does not detect `sk-` style secrets; the probe passed the gate |
| F8 | MEDIUM | UNWIRED | `publish_gate.py` scans only `published: true` posts; built output and drafts are not scanned |
| F9 | MEDIUM | BROKEN | `publish_gate.py` inherits the redactor false positive on 13-digit epoch values (derived from Core R2 A4) |
| F10 | MEDIUM | BROKEN | `audit_skills.py` git-push and xdotool rules have a bypass via a trailing `agent-push` token |
| F11 | MEDIUM | MISMATCH | `SkillEvaluator` and `SkillSpector` do not exist in `41.38 lyra_dev_tools`; they live in Whisker, duplicated in Personal Context |
| F12 | MEDIUM | HELD WITH CAVEAT | Startup context reads `AGENTS.md` and `CONTEXT.md` in addition to `CORE-ALWAYS.md`, which breaks the Tier 0 budget |
| F13 | LOW | HELD WITH CAVEAT | `CORE-ALWAYS.md` is 1131 tokens by the chars/4 heuristic; no real tokenizer measurement |
| F14 | LOW | BROKEN | `MASTER-SPEC` and both archive files show a doc-internal ID overlap in their headers |
| F15 | LOW | POLICY | Hardcoded personal emails and a home-directory path live in `publish_gate.py` |
| F16 | HELD | HELD | Live `~/.config/lyra/` matches the Personal Context source (Green R1 DC-01 is now true) |
| F17 | HELD | HELD | Integrity of the two archive files; no leaks in either (see section 3) |
| F18 | HELD | HELD | `audit_skills` test suite passes (22 of 22) |

Critical findings: none confirmed. F1 becomes CRITICAL if `site/` is deployed. Cloudflare Pages deployment is specified in `docs/version/unreleased/dev/specifications/deployment/cloudflare-pages.md`, but whether that deploy ran was not checked.

Green R1 claims refuted here: DC-06 (links), DC-07 (in part: the file is copied, not sourced), DC-08 (`site/` is tracked and leaks), and the implied "zero doc leaks" statement. Green R1 DC-01, DC-02, and the `just check-core` result hold.

## 2. Findings

### F1. HIGH. Built site exposes proprietary system identifiers

- **Mechanism**: `mkdocs.yml` excludes only `dev/ai/` (`mkdocs.yml:5-6`). `docs/version/unreleased/dev/specifications/` is not excluded, so the specs are rendered. `MASTER-SPEC.md` and the domain specs cite `K11`, `R41`, and `A01` as system IDs.
- **Source hits (docs outside `dev/ai/`)**: 14 in `MASTER-SPEC.md`, 6 in `jhds-jdexer-foldher.md`, 6 in `archive/architecture.md`, 5 in `archive/product-requirements.md`, 3 in `sync-and-storage.md`, 3 in `drafts/README.md`, 2 in `security-verma-and-web.md`, 2 in `life-management-suite.md`, 1 in `backup-review-card.md`. Examples: `docs/version/unreleased/dev/specifications/MASTER-SPEC.md:924`, `:1239`, `:1316`, `:1474`.
- **Self-contradiction**: `MASTER-SPEC.md:1260` says "Proprietary system schemas (`K11`, `R41`, `A01`, `P01.1x`) are **never** stored inside `docs/` or tracked repositories." The same file violates that rule in 14 places.
- **Built output**:
  - `K11`: 10 files, 42 hits. `R41`: 9 files, 32 hits. `A01`: 4 files, 10 hits.
  - `site/search/search_index.json:1` contains all of these (the file is a single line).
  - Example HTML: `site/version/unreleased/dev/specifications/MASTER-SPEC/index.html:3182`, `:3202`, `:3254`, `:3403`, `:3456`.
  - `site/dev/ai/` is absent (Green R1 DC-08 is true for that narrow point).
- **Repro**:
  ```
  grep -rnoE "K11|R41|A01" site/ | wc -l    # 84 hits across 14 files
  ```
- **P01.1x**: No literal `P01.1x` ID appears in `site/`. The only literal is the rule text at `MASTER-SPEC.md:1260`.
- **Severity**: HIGH. The rendered search index is a second copy of the leak even if the HTML is removed.

### F2. HIGH. `site/` is tracked in git

- **Mechanism**: `.gitignore:248` has `/site`. `.gitignore:351` has `!site/`, which re-includes the directory. The later rule wins.
- **Evidence**: `git ls-files site | wc -l` returns 103. `git status` shows `M site/CHANGELOG/index.html` and `M site/search/search_index.json` after the build.
- **Impact**: Every built copy of F1 is in version history. Green R1 DC-08 ("removed build artifact tracking overrides") is refuted.
- **Fix to verify, not applied**: Delete `.gitignore:351` and run `git rm -r --cached site` (after Lyra approves the history implications).

### F3. MEDIUM. Broken internal links

- **Mechanism**: `just docs` reports three warnings. `mkdocs.yml:85` sets `unrecognized_links: warn`, so the build still exits 0.
- **Evidence (from `just docs` output)**:
  - `docs/dev/README.md:7` links to `specifications/README.md`. The target `docs/dev/specifications/README.md` does not exist. The real file is at `docs/version/unreleased/dev/specifications/README.md`.
  - `docs/version/unreleased/dev/specifications/archive/architecture.md:5` and `:221` link to `../../../../../dev/ai/specification-interviews/001/followups/001.md`. That target does not exist. The `dev/ai/` tree is excluded from the site by `mkdocs.yml:5-6`, so even a correct path would render as a broken link on the site.
- **Verdict**: Green R1 DC-06 ("corrected relative link paths") is refuted. Warnings are still emitted and the links are still broken.
- **Severity**: MEDIUM.

### F4. LOW. `extra.css` is copied after the build, not sourced

- **Mechanism**: `mkdocs.yml:22-23` references `stylesheets/extra.css`. `docs/stylesheets/` does not exist. The real file is `dev/templates/mkdocs/stylesheets/extra.css`. `justfile:54-55` creates `site/stylesheets/` and copies the file in after `mkdocs build`.
- **Impact**: `mkdocs serve` and any build outside `just docs` serve unstyled pages or 404 the stylesheet. Green R1 DC-07 is only partly right: the file is present in the template, but it is not wired into the docs source.
- **Severity**: LOW.

### F5. MEDIUM. `docs/.obsidian/` may be published

- **Mechanism**: `docs/.obsidian/` contains plugin JavaScript (`docs/.obsidian/plugins/automatic-table-of-contents/main.js`, `docs/.obsidian/plugins/obsidian-qrcode-plugin/main.js`). MkDocs' default `exclude_docs` pattern drops dot-files, but `mkdocs.yml:5-6` overrides that default with `dev/ai/` only.
- **Status**: UNVERIFIED. `site/.obsidian` was not listed during this audit. Run `ls -la site/.obsidian` to confirm.
- **Impact if present**: Third-party JS and workspace state are served from the public site. Red R1 reported `.obsidian/` as pollution, and Green R1 did not address it.
- **Severity**: MEDIUM, pending confirmation.

### F6. HIGH. `publish_gate.py` fails open when gitleaks is missing

- **Location**: `41.28 lyra-on.top/scripts/publish_gate.py:85-88`
  ```python
  except FileNotFoundError:
      # If gitleaks is missing from PATH, warn and allow fallback
      print("⚠️ gitleaks binary not found in PATH; skipping gitleaks scan.")
      return True, ""
  ```
- **Impact**: A missing binary (new machine, CI runner, cron without `~/.local/bin` on PATH) turns the gate into a pass for every post. The gate is a privacy control, so this must fail closed.
- **Current state**: gitleaks is at `/home/lyra/.local/bin/gitleaks` and this shell found it, so the path is not hit today.
- **Severity**: HIGH (latent).

### F7. HIGH. `publish_gate.py` does not block a secret-shaped token

- **Mechanism**: The redactor check (`publish_gate.py:118`) only flags tokens whose names start with `VAR_PHONE_NUM`, `VAR_LAN_IP`, `VAR_USER_EMAIL`, or `VAR_TOKEN`. The Whisker `BidirectionalRedactor` covers only IPv4, email, and phone (`src/privacy.py:20-30`, per Core R2 A7). Gitleaks is the only other gate.
- **Reproduction** (synthetic key, run in `/tmp`, removed afterward):
  ```
  printf -- '---\npublished: true\n---\ntoken sk-abc123456789012345678901234\n' > /tmp/rt2-docs/sk.md
  cd "41.28 lyra-on.top" && python3 -I -c "import sys; sys.path.insert(0,'scripts'); import publish_gate as g, pathlib; print(g.evaluate_post(pathlib.Path('/tmp/rt2-docs/sk.md')))"
  # (True, [])
  ```
- **Positive control**: The same gate blocks a phone and a LAN IP (`VAR_PHONE_NUM_001 -> 09171234567`, `VAR_LAN_IP_001 -> 192.168.1.10`), so the redactor path works for those types.
- **Caveat**: The probe key is not a real provider format. Gitleaks flags real keys by provider-specific rules, so the true exposure depends on which real secret formats the default gitleaks rules catch. Only the redactor side is a confirmed gap.
- **Severity**: HIGH. The gate's own docstring (`publish_gate.py:1`) says it enforces "BidirectionalRedactor PII check and gitleaks zero-leak compliance". The redactor check has no secret category.

### F8. MEDIUM. Publish gate scope is narrower than the publish surface

- **Mechanism**: `evaluate_post` returns True for any file without `published: true` (`publish_gate.py:134-135`). Only a post's own file is scanned. The gate does not scan built output (`dist/`, `site/` at the repo root of `41.28 lyra-on.top`).
- **Wiring**: `justfile:14-15` runs `python3 scripts/publish_gate.py` only. Whether the deploy recipe depends on `publish-gate` was not checked. Treat as UNVERIFIED.
- **Severity**: MEDIUM.

### F9. MEDIUM. Redactor false positive will block legitimate posts (derived)

- **Basis**: Core R2 A4 reproduced that `PHONE_PATTERN` (`src/privacy.py:28`) rewrites the 13-digit epoch `1709123456789` into `17VAR_PHONE_NUM_002`. `scan_post_redactor` (`publish_gate.py:112-119`) uses the same redactor and reports any `VAR_PHONE_NUM` token as a leak.
- **Impact**: Any published post containing a 13-digit epoch (for example, a timestamp from a log) is blocked. The fix is the one in Core R2 A4.
- **Status**: Derived from A4, not run against the gate. Severity MEDIUM.

### F10. MEDIUM. `audit_skills.py` bypass on git push and GUI tool rules

- **Location**: `scripts/ai/audit_skills.py:80` and `:81` (Whisker).
  ```python
  (r"(?i)\bgit\s+push\b(?!.*agent-push)", "Raw git push command ...")
  (r"(?i)\b(xdotool|wmctrl|ydotool)\b(?!.*input-takeover)", "Raw X11/wayland ...")
  ```
- **Bypass**: The negative lookahead `(?!.*agent-push)` exempts any line that contains the text `agent-push` anywhere after `git push`. A skill line such as `git push origin main  # agent-push` is not flagged. The same applies to `xdotool ... # input-takeover`.
- **Severity**: MEDIUM. The rule exists to enforce a hard rule, so a comment can silence it.

### F11. MEDIUM. Claimed tooling is in the wrong repo and duplicated

- **Claim under test**: "Check `SkillEvaluator` and `SkillSpector` implementation in `41.38 lyra_dev_tools`."
- **Result**: Neither class exists in `41.38 lyra_dev_tools` (grep over the repo, excluding `.git` and `.venv`, found no match).
- **Where they live**:
  - Whisker: `scripts/ai/audit_skills.py` defines `SkillSpector` (`:128`), `SkillEvaluator` (`:274`), `QuarantineManager` (`:443`), `SkillAuditor` (`:534`). The default threshold is 80 (`:537`, `:605`). Tests: `tests/test_audit_skills.py`, 22 passed.
  - Personal Context: `scripts/ai/audit_skills.py` is a second copy. Diff was not run, so drift is UNVERIFIED.
- **Rule coverage (SkillSpector, Whisker)**: At least 32 regex rules were counted from grep output: 7 injection phrases (`:32-38`), 9 delimiter injections (`:42-50`), 2 hidden-character classes (`:54-55`), 4 sensitive-path references (`:59-62`), 3 exfiltration hosts or commands (`:66-68`), 2 obfuscated decode-to-shell rules (`:72-73`), and 5 dangerous commands (`:77-81`). Lines not inspected were not counted. Phrase rules are literal regexes and miss paraphrase, so coverage against a determined author is weak.
- **Severity**: MEDIUM. The classes exist but live under the wrong project name, and the copies can drift.

### F12. MEDIUM. Startup context breaks the Tier 0 budget

- **Mechanism**: The global `CLAUDE.md` instructs every session to read `CONTEXT.md` and then `AGENTS.md`. Only `CORE-ALWAYS.md` is budgeted (under 1,200 tokens).
- **Sizes**: `/home/lyra/.config/lyra/AGENTS.md` is 14,562 bytes. `CONTEXT.md` is 8,457 bytes. Together that is about 5,755 tokens by chars/4, which is about five times the `CORE-ALWAYS.md` budget.
- **Tiers**: Tier 0 is `CORE-ALWAYS.md` (4,524 bytes). Tier 1 is `overlays/` (ACADEMIC, FRONTEND, INFRA, PRIVACY-DPO, README; sizes not measured). Tier 2 is `skills/`, `INVENTORY.md` (28,693 bytes), `OPERATIONS.md`, `SKILLS.md`, and `CHANGELOG.md`. `INVENTORY.md` is in Tier 2 but is 6x the size of `AGENTS.md`.
- **Impact**: The progressive disclosure design in Q5.05 does not match what sessions load. Measured numbers are the chars/4 heuristic, not tokenizer output.
- **Severity**: MEDIUM.

### F13. LOW. Token budget is a heuristic

- **Measurement**: `CORE-ALWAYS.md` is 590 words, 4,524 bytes, and 1,131 by `-(-n // 4)`. Ceiling 1,200. The heuristic matches the justfile (`41.41 Personal Context/justfile:55`).
- **Caveat**: `tiktoken` is not installed, so the real tokenizer count is not measured. The heuristic can underestimate for non-English or symbol-dense text.
- **Status**: HELD with caveat. The requirement "strictly < 1,200 tokens" is met only by the heuristic.

### F14. LOW. Overlapping ranges in archive header

- **Location**: `docs/dev/ai/specification-interviews/005-complete-archive.md:24` and `docs/dev/ai/condom/layer-0/020-mega-dump-2026-11-18.md:24`: "(`001.md`–`004.md`, `002.md`–`019.md`)". Files `002` through `004` appear in both ranges. The sources line (`:6`) describes `001` through `004` in one folder and `002` through `019` in another, which is consistent but confusing.
- **Severity**: LOW.

### F15. LOW. Personal details hardcoded in publish code

- **Location**: `41.28 lyra-on.top/scripts/publish_gate.py:21` has the absolute path `/home/lyra/systems/P01 Lyra Personal/...` as a fallback. `:29-30` allowlists `[REDACTED_USER_EMAIL]` and `[REDACTED_ALIAS_EMAIL]`. `:116-117` skips any email ending `@whinyaan.xyz` or `@lyra-on.top`.
- **Impact**: The username and directory layout are in the code. If this repo is public, the path leaks. The allowlisted addresses pass the gate by design.
- **Severity**: LOW. Policy question for Lyra: whether `lyra-on.top` is public.

### F16. HELD. Live context matches source

- **Evidence**: `diff -q` of `CORE-ALWAYS.md`, `CONTEXT.md`, and `AGENTS.md` between `41.41 Personal Context` and `/home/lyra/.config/lyra/` produced no output (identical). `git status` in Personal Context is clean. Latest commit `75c5b31` is "tighten token headroom to 1131/1200 and sync Invariant 0".
- **Verdict**: Green R1 DC-01 is true now. Red R1 DC-01 is fixed.

### F17. HELD. Archive files are intact and leak-free

- **Paths**: The task named `docs/dev/specifications/020-mega-dump-2026-11-18.md` and `docs/dev/ai/005-complete-archive.md`. Neither path exists. The real files are:
  - `docs/dev/ai/condom/layer-0/020-mega-dump-2026-11-18.md` (161 lines, 14,068 bytes)
  - `docs/dev/ai/specification-interviews/005-complete-archive.md` (161 lines, 14,098 bytes)
- **Consistency**: `diff` shows two differences only: the H1 title (line 1) and the sources line (line 6). Section headings (lines 10 to 148) are identical in both. Both are tracked by git.
- **Leaks**: `K11`, `R41`, `A01`, and `P01.1[0-9]` count 0 in both files.
- **Placement**: Both sit under `dev/ai/`, which `mkdocs.yml:5-6` excludes. They do not reach the site.
- **Verdict**: HELD.

### F18. HELD. Skill audit test suite

- **Command**: `PYTHONDONTWRITEBYTECODE=1 uv run pytest -q -p no:cacheprovider tests/test_audit_skills.py`
- **Result**: 22 passed in 0.07 s.
- **Scope**: Tests were not read. They prove the suite runs, not that every rule is covered.

## 3. Verified Holds and Refutations Against Green R1

| Green R1 claim | Result |
|---|---|
| DC-01 live context drift | HELD. Live matches source (F16). |
| DC-02 token headroom | HELD with caveat (F13). |
| DC-03 bump script deletes specs | NOT RE-TESTED. Commit `3ee6a58` cited. |
| DC-04 lint masking | NOT RE-TESTED. Commit `3ee6a58` cited. |
| DC-05 Authentik punch-outs | NOT RE-TESTED. Commit `3ea00f4` cited. |
| DC-06 broken links | REFUTED (F3). |
| DC-07 extra.css | PARTIAL. File exists in template only (F4). |
| DC-08 site tracking and doc leaks | REFUTED (F1, F2). |
| DC-09 watcher UUIDs | NOT RE-TESTED. `scripts/ai/watch-whisker-upload.sh` is untracked per commit `6786044`. |

## 4. Commands Run

- `just --list`, `just specs compile`, `just docs` (Whisker root; wrote to `site/`, `docs/version/unreleased/api/`, and `docs/version/unreleased/dev/whiskerledger/README.md`). The build exit code was not captured, but the output ended with "Anti-Slop Scan: CLEAN" and a built site.
- `grep -rnoE "K11|R41|A01|P01\.1[0-9]"` over `site/` and `docs/`
- `git ls-files site`, `git status --short`, `git log --oneline -3` in Whisker, Personal Context, `lyra_dev_tools`, and `lyra-on.top`
- `wc`, `diff -q`, `ls` over `~/.config/lyra/` and the Personal Context source
- `python3 -I -c` for the CORE-ALWAYS heuristic
- `uv run pytest -q -p no:cacheprovider tests/test_audit_skills.py` (22 passed)
- `python3 -I` import of `scripts/publish_gate.py` in `41.28 lyra-on.top`, against synthetic posts in `/tmp/rt2-docs/` (removed after use)
- `gitleaks dir` on a synthetic post (no leaks reported for the probe file)

Not run: real tokenizer count, `site/.obsidian` check, `diff` between the two `audit_skills.py` copies, live deploy, build of `41.28 lyra-on.top` (`dist/`, `site/`), `just bump` in `lyra_dev_tools`.

## 5. Fix Order for Green Team R2

1. F1 and F2: Exclude `version/unreleased/dev/specifications/` from `mkdocs.yml` or redact the four IDs. Remove the `!site/` override (`.gitignore:351`). Run `git rm -r --cached site` only after Lyra approves. Restore the tracked `site/` files as noted in the header.
2. F6 and F7: Make `publish_gate.py` fail closed on missing gitleaks. Add a secret category to the gate or require gitleaks to cover the formats in use.
3. F3: Fix the two link targets in `docs/dev/README.md:7` and `archive/architecture.md:5,221`. Set `unrecognized_links: warn` to `error` in `mkdocs.yml:85` once clean.
4. F10: Replace `(?!.*agent-push)` with an exact-match check on the command, not a substring.
5. F5, F8, F9, F11, F12: Confirm `.obsidian` in `site/`, wire `publish-gate` into the deploy path, fix the A4 redactor bug, deduplicate `audit_skills.py`, and reconcile startup reads with the Tier 0 budget.

One next step: run `ls -la /home/lyra/systems/P01\ Lyra\ Personal/40-49\ Hardware\ and\ Software/41\ Software\ Projects/41.42\ Whisker/site/.obsidian` to settle F5.
