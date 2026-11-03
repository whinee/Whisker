# Whisker Tasks & Parked Backlog

- **Date Updated:** 2026-10-30
- **Governing Brief:** `docs/dev/ai/condom/layer-1/001/006.md` (Lane E)

---

## Active Phase Tasks

| Phase | Lane | Task Description | Status | Mode |
| :-: | :-: | :--- | :--- | :--- |
| **0** | **A** | A1 Spec reconciliation & Copier template design | **Done (Plan ready)** | Read-only |
| **0** | **B** | B0 Audit and cleanup plan for Personal Context (`41.41`) | **Done (Plan ready)** | Read-only |
| **0** | **C** | C0/C1 WhDaml design & JDex tooling reuse assessment | **Done (Plan ready)** | Read-only |
| **0** | **D** | D0 Sysadmin notes audit against live machine (`10.0.0.204`) | **Done (Report ready)** | Read-only |
| **0** | **D** | D1 Desktop reliability (Obsidian/bwrap/CIFS) diagnostic | **Done (Report ready)** | Read-only |
| **0** | **E** | E Parked backlog cataloguing | **Done** | Catalog only |
| **1** | **A** | Copier template repo creation & dogfooding Whisker skeleton (M1) | Pending Phase 0 Approval | Branch write |
| **1** | **B** | B1-B5 Personal context cleanup on branch & convention recording | Pending Phase 0 Approval | Branch write |
| **1** | **C** | C2-C3 WhDaml parser & WhiskerDex generator implementation | Pending Phase 0 Approval | Branch write |
| **1** | **D** | Tier M desktop reliability fix application & phone mic service | Pending Phase 0 Approval | Tier M / Approval |
| **2** | **C** | C4 JDex becomes canonical, personal context becomes view | Gated on Phase 1 | Branch write |
| **3** | **—** | Step 4 Gate (Full AI Life Manager Agent) | Gated on Phase 2 | Gate review |

---

## Parked Backlog (Lane E — Unfettered Ideas)

*Catalog only: do not build, prototype, connect, or test without promotion approval.*

### Item 0: Exit Survey for Clients
- **Summary:** Exit survey system for clients from personal freelancing and Klik-A-Snap family business.
- **Depends on:** None.
- **Risk flags:** Client data handling, DPO regulatory compliance under Philippine Data Privacy Act (DPA).
- **Promotion criteria:** Standard questionnaire defined; data retention policy established.
- **Size (Guess):** S

### Item 1: Schedule Manager
- **Summary:** Personal schedule and calendar management driven by AI agent.
- **Depends on:** Step 4 (Whisker Agent operational).
- **Risk flags:** Hallucinated reminders or missed academic/business deadlines.
- **Promotion criteria:** CalDAV / Google Calendar integration verified in read-only sandbox.
- **Size (Guess):** M

### Item 2: Personal Templates Repository
- **Summary:** Centralized templates repository for contracts, CVs, homework, and reports.
- **Depends on:** Lane A (Copier template engine), Lane C (JDex indexing).
- **Risk flags:** Leaking personal / client PII if hosted publicly; Obsidian JavaScript engine dependency.
- **Promotion criteria:** Standalone format independent of brittle Obsidian plugins; PII stripping automation.
- **Size (Guess):** M

### Item 3: Fast Publishing from Obsidian to Gists or Website
- **Summary:** One-click publishing pipeline from local Obsidian vault to GitHub Gists or personal website (`lyra-on.top`).
- **Depends on:** None.
- **Risk flags:** Accidental public disclosure of private vault notes (Tier X: design only).
- **Promotion criteria:** Strict frontmatter publishing gate (`published: true`) and sanitization filter.
- **Size (Guess):** S

### Item 4: Personal Branding Kit
- **Summary:** Unified personal branding kit (pink palette, i3, Kitty terminal, Obsidian theme, business cards, site).
- **Depends on:** None.
- **Risk flags:** Visual contrast accessibility regressions.
- **Promotion criteria:** Strict adherence to WCAG AAA/AA color contrast standards across dark and light modes.
- **Size (Guess):** L

### Item 5: Voice Recordings to Concrete Notes
- **Summary:** Automated pipeline transcribing raw voice recordings into structured notes filed into Johnny Decimal.
- **Depends on:** Lane C (JDex indexing).
- **Risk flags:** High disk usage for raw audio; transcription hallucination.
- **Promotion criteria:** Local Whisper transcription container tested on homelab server.
- **Size (Guess):** M

### Item 6: Speedrunning Life
- **Summary:** Web UI tracking school/work deadlines, suggesting answers, and drafting job/grant applications.
- **Depends on:** Step 4 (Whisker core engine).
- **Risk flags:** Over-reliance on AI outputs for formal university / client submissions.
- **Promotion criteria:** CvSU graduation requirement checklists codified; human-in-the-loop review enforced.
- **Size (Guess):** L

### Item 7: Host & Ansible Feature Parity
- **Summary:** Achieve 1:1 configuration parity between main PC (`P01.21.204 Cezanne Shiroi Neko`) and its Ansible automation repo (`P01.21.200 Yoga Akai Neko`).
- **Depends on:** Step 2 / Lane D0 audit.
- **Risk flags:** Unintended config overwrites on active workstation.
- **Promotion criteria:** Ansible dry-run (`--check --diff`) produces zero destructive unexpected changes.
- **Size (Guess):** M

---

## Parked Investigations & Release Gates (2026-11-03)

### To Fix, Parked Investigation: EasyEffects vs pavucontrol on YAN
- **Summary:** On YAN (P01.21.200, Lyra's laptop), investigate using EasyEffects instead of pavucontrol.
- **Rules:** Do not install it, remove pavucontrol, or change audio routing. Establish what "instead" must cover (pavucontrol handles routing and per-app volume; EasyEffects is mainly an effects chain, so it may complement rather than replace).
- **Links:** Unfettered Idea #7 (YAN/CSN parity) and phone-mic service (PipeWire nodes).

### WhiskerLedger Release Gates (Lyra's, not automated in this run)
- `uv.lock` (online refresh)
- Ruff lint & format pass
- `docker compose config` validation and local image build
- Live hermetic smoke test with Qdrant + TEI containers
- Export privacy scan review
- **License decision:** package license currently MIT (selected by prior agent without explicit instruction; pending Lyra confirmation)

### Orchestration Evaluation (Pending)
- Orca CLI was excluded from this run by Lyra's explicit instruction.
- The Orca-vs-native comparison (earlier Decision 10) is deferred until Orca is re-enabled.
