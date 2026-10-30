# Personal Context Cleanup Plan (Lane B — Phase 0 Audit)

- **Date:** 2026-10-30
- **Auditor:** Layer 1 Orchestrator
- **Subject Root:** `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.41 Personal Context`
- **Mirror Target:** `/home/lyra/.config/lyra`
- **Status:** Plan Only — Pending Batch Approval

---

## 1. Inventory & Disk Comparison

Audit reveals that `41.41 Personal Context` is a Git repository on `main` (clean, except 1 modified `justfile` and 4 untracked export scripts).
Comparison with `~/.config/lyra`:
- `AGENTS.md`, `CONTEXT.md`, `INVENTORY.md`, `OPERATIONS.md`, `SKILLS.md`, `agy-context.json` are **byte-for-byte identical** between repo and `~/.config/lyra`.
- `CHANGELOG.md` in `~/.config/lyra` is truncated (7,314 bytes vs 12,640 bytes in repo; repo has up-to-date entries up to 2026-10-15).
- `AUDIT.md` in `~/.config/lyra` is an older snapshot (1,835 bytes vs 3,724 bytes in repo).
- Repo root contains draft and auxiliary files (`DECISIONS.draft.md`, `DEVICES.draft.md`, `KOMODO.facts.md`, `KOMODO.inferences.md`, `CONVENTIONS-MANUAL.md`, `INDEX-MANUAL.md`).

---

## 2. File Classification & Triage

| File | Status / Size | Proposed Action | Rationale |
| :--- | :--- | :--- | :--- |
| `CONTEXT.md` | Keep & Update (7.8 KB) | **Keep & Update** | Canonical identity and defaults. Needs L0 §Conventions incorporated (Date/Time, Dir/File naming, Eras, Rules of Thumb). |
| `AGENTS.md` | Keep & Update (10.4 KB) | **Keep & Update** | Interaction rules. Needs non-interactive shell/git rule, structure invariance, and evaluation metrics added. |
| `INVENTORY.md` | Keep (27.4 KB) | **Keep** | Canonical hosts/devices/IPs. Verify against D0 audit findings once finalized. |
| `OPERATIONS.md` | Keep & Update (1.6 KB) | **Keep & Update** | Operational habits. Add git branch and autocommit safety rules. |
| `SKILLS.md` | Keep & Update (1.7 KB) | **Keep & Update** | Context scope rules. |
| `CHANGELOG.md` | Keep (12.6 KB) | **Keep** | Canonical changelog adhering to Keep a Changelog. Sync full version to `~/.config/lyra`. |
| `AUDIT.md` | Keep (3.7 KB) | **Keep** | Active triage queue and reconciliations. |
| `agy-context.json` | Keep & Sync (7.1 KB) | **Keep** | Machine-readable context JSON for agents. |
| `CONVENTIONS-MANUAL.md` | Merge & Rewrite (18.2 KB) | **Merge into CONTEXT.md** | Absorb IP conventions, naming rules, and L0 additions into canonical docs, then archive or point as reference. |
| `INDEX-MANUAL.md` | Archive / Split (25.3 KB) | **Archive / Transition to JDex** | Manual index of JD categories; will be superseded by Lane C's canonical JDex. |
| `DECISIONS.draft.md` | Archive (29.8 KB) | **Archive to `docs/archive/`** | Historical draft of decisions from October 8 recon pass. |
| `DEVICES.draft.md` | Archive (68.8 KB) | **Archive to `docs/archive/`** | 70-file recon dump; sanitized and triaged in AUDIT.md/INVENTORY.md. |
| `KOMODO.facts.md` | Archive (17.0 KB) | **Archive to `docs/archive/`** | Raw facts from Komodo API discovery. |
| `KOMODO.inferences.md` | Archive (3.4 KB) | **Archive to `docs/archive/`** | Inferences from Komodo data. |
| `CHATGPT-IMPORT.md` + scripts | Keep (untracked) | **Commit to branch** | ChatGPT export/import pipeline scripts (`scripts/export_chatgpt.py`, etc.). |
| `e2e/` | Keep (Regression tests) | **Keep** | Existing test harness for personal context integrity. |

---

## 3. Discovered Anomalies & Quality Checks

1. **Broken Links:**
   - In L0 Rules of Thumb text: `[Be a never](https://...)` and `[video]()` link targets. In the new personal context conventions, valid URLs or plaintext references will replace empty markdown link anchors.
2. **Stale / Duplicate entries:**
   - `cb-omv-main` vs `ckn-omv-main`: `cb-omv-main` (10.0.0.20) was the old Chromebox OMV; `ckn-omv-main` (10.0.0.30) is the active OMV host mounted in fstab. Marked clearly in inventory.
3. **Secrets Screening:**
   - No plaintext passwords or private keys found in markdown text. Passwords and credentials referenced only by file paths (`~/.ssh/id_rsa`, etc.).

---

## 4. Proposed Execution Steps (Phase 1 — Write on Git Branch)

1. Create git branch: `git checkout -b chore/20261030-personal-context-cleanup` in `41.41 Personal Context`.
2. Commit current baseline including untracked scripts.
3. Incorporate L0 Conventions into `CONTEXT.md` and `AGENTS.md` verbatim where specified.
4. Move `.draft.md` and `.facts.md` files into `docs/archive/` preserving full git history.
5. Run existing `e2e` regression tests via `just test` or `pytest`.
6. Sync updated files cleanly to `~/.config/lyra/`.
