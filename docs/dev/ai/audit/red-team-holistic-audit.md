# Red Team Holistic Repository Hunter — 10-Sub-Agent Comprehensive Defect & UX Friction Assault Master Audit Report

**Date**: 2026-11-27
**Authority**: Operator Lyra Phasma Directive ("make roam around WHOLE repository, never giving reason, just... KEEP LOOKING for flaws... make summon lots of tasks, 10 sub-agents all working side-by-side to inspect whole repository for any flaws, bugs that disqualify it as safe software to work with...")
**Governing Standard**: Cartesian Zero-Trust Invariant ("Unless You See It, Don't Believe It")
**Worktree**: Canonical repository worktree (`worktree="current"`)
**Auditors**: 10 Specialized Concurrent Sub-Agent Squads (Native Claude Code CLI Subagent Swarm)
**Target Node Focus**: `P01.21.205 tapas-aoi-neko` (mobile 360-390px viewport), `P01.21.011 fujitsu-loox-sdr` (cyberdeck), `P01.21.015 kuro-neko` (edge node)

---

## 1. Executive Summary & Defect Categorization Scorecard

An exhaustive, concurrent 10-sub-agent red-team assault was executed across the entire canonical Whisker repository without artificial scope restriction. Operating under the Cartesian Zero-Trust Invariant, each squad empirically probed, AST-scanned, and evaluated target code, configuration files, playbooks, and user-facing surfaces.

| Squad ID & Mission Domain | CRITICAL_PII_LEAK | SAFETY_HAZARD | FRICTIONFUL_UX | ACCESSIBILITY_FAIL | CODE_FRAGILITY | PASS | Total Key Findings |
|---|---|---|---|---|---|---|---|
| Squad 1: Deep PII & Secret Exfiltration Hunter | 3 | 1 | 0 | 0 | 2 | 1 | 7 |
| Squad 2: Neurodivergent UX & ADHD Friction Traps | 0 | 1 | 3 | 0 | 1 | 5 | 10 |
| Squad 3: UI Accessibility & WCAG AA Audit | 0 | 0 | 4 | 10 | 1 | 4 | 19 |
| Squad 4: Frontend Responsive & Mobile Reflow Audit | 0 | 0 | 5 | 9 | 5 | 5 | 24 |
| Squad 5: API Trust Boundaries & Error Handling Robustness | 3 | 3 | 0 | 0 | 7 | 2 | 15 |
| Squad 6: Database Durability & Concurrency Under Load | 0 | 2 | 0 | 0 | 6 | 2 | 10 |
| Squad 7: Subsystem Integration & Stub Detection | 0 | 2 | 3 | 0 | 7 | 5 | 17 |
| Squad 8: Hardware & Workstation Parity Safety | 2 | 18 | 0 | 0 | 23 | 3 | 46 |
| Squad 9: Johnny.Decimal & WhDaml Strict Conformance | 0 | 0 | 7 | 0 | 8 | 2 | 17 |
| Squad 10: Documentation & Antislop Copy Audit | 0 | 0 | 13 | 0 | 14 | 11 | 38 |
| **Repository Totals** | **8** | **27** | **35** | **19** | **74** | **40** | **203** |

---

## 2. Squad 1: Deep PII & Secret Exfiltration Hunter

rm -rf "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/sqlite:"

### Do Now (Immediate Security Fixes)

1. Remove untracked artifact directory created by SQLite path parser bug:
`rm -rf "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/sqlite:"`

2. Strip `sqlite:` URL schemes before `Path` instantiation in `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/clinical/db.py:27` and `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/finance/db.py:24`:
```python
clean_path = str(db_path).removeprefix("sqlite:///").removeprefix("sqlite://")
Path(clean_path).parent.mkdir(parents=True, exist_ok=True)
engine = create_engine(f"sqlite:///{Path(clean_path).resolve()}", connect_args={"check_same_thread": False})
```

3. Remove hardcoded legal name from purge and policy files:
Edit `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/purge.py:230-231` and `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/whiskerledger/src/whiskerledger/policy.py:41` to read redaction targets from environment variable `WHISKER_REDACT_NAMES` instead of literal name string constants.

4. Replace hardcoded operator email and location defaults in career models:
Replace `whinyaan@disroot.org | github.com/whinee | Dasmariñas, PH` in `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/career/jobs.py:505` and `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/career/resume.py:125` with `applicant@example.com | github.com/example`.

5. Sanitize static Ansible homelab IPs:
Convert `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/ansible/inventory/hosts.yaml` into `.example` template or gitignore local inventory file.

---

### Do Later (Repository Sanitization & History Rewrite)

- Configure git author email to generic address (`git config user.email "whinyaan@disroot.org"`) and scrub commit history with `git-filter-repo` before making repository public.
- Replace naive URL string replacements (`url.replace("+asyncpg", "+psycopg2")`) in `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/alembic/env.py:75` with `sqlalchemy.engine.make_url()`.

---

### Itemized Audit Findings

- Exact file path & line number: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/clinical/db.py:27-31`
- Category: `CODE_FRAGILITY`
- Summary & code snippet: Passing URI `sqlite:////tmp/...` causes `Path(db_path)` to parse `sqlite:` as relative directory. `Path(db_path).parent.mkdir(parents=True, exist_ok=True)` creates `./sqlite:/tmp` in repo root and persists SQLite tables into working tree.
```python
    else:
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(
            f"sqlite:///{Path(db_path)}",
            connect_args={"check_same_thread": False},
        )
```
- Impact / risk: Sensitive databases (`sqlite:/tmp/tmp5q1gdc6o`) with clinical appointments and medications are dumped into project root directory.
- Concrete remediation step: Strip `sqlite:///` prefix before wrapping path in `Path()`. Delete root `sqlite:` directory.

- Exact file path & line number: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/purge.py:230-231` (also `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/whiskerledger/src/whiskerledger/policy.py:41`, `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/tests/test_privacy_dpo_compliance.py:485,522`)
- Category: `CRITICAL_PII_LEAK`
- Summary & code snippet: Operator legal name hardcoded directly into redaction dictionaries, regex patterns, and compliance test suites.
```python
"Jeremy Vien G. Arriola": "USER_GOV_NAME",
"Jeremy Vien Arriola": "USER_GOV_NAME",
```
- Impact / risk: High. Pushing codebase leaks operator legal identity to third parties.
- Concrete remediation step: Ingest personal names dynamically from `os.environ.get("WHISKER_REDACT_NAMES", "")`. Replace test fixtures with RFC dummy name `Jane Doe`.

- Exact file path & line number: Git commit history (all 50+ commits, e.g. `ef1d5a9`, `e6bbcf1`, `27e5e76`)
- Category: `CRITICAL_PII_LEAK`
- Summary & code snippet: Every commit object in repository metadata contains operator personal email address.
```
Author: whi~nyaan! <whinyaan@gmail.com>
```
- Impact / risk: Exfiltration of personal Gmail address upon git push or public release.
- Concrete remediation step: Set local git author email via `git config user.email "whinyaan@disroot.org"` and run `git-filter-repo` to rewrite historical commits before public export.

- Exact file path & line number: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/career/jobs.py:505`, `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/career/resume.py:125`
- Category: `CRITICAL_PII_LEAK`
- Summary & code snippet: Operator email, GitHub profile, and municipality location hardcoded as default parameters in career generator modules.
```python
contact_info: str = "whinyaan@disroot.org | github.com/whinee",
"whinyaan@disroot.org | github.com/whinee | Dasmariñas, PH",
```
- Impact / risk: Exposes operator email contacts, GitHub identity, and physical geographic location.
- Concrete remediation step: Change fallback defaults to `applicant@example.com | github.com/example`.

- Exact file path & line number: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/ansible/inventory/hosts.yaml:6-52`, `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/phone-mic.service:10-11`
- Category: `SAFETY_HAZARD`
- Summary & code snippet: Real internal homelab static IPs (`10.0.0.3`, `10.0.0.30`, `10.0.0.200`, `10.0.0.204`, `10.0.0.206`, `10.0.0.212`) and NetBird CGNAT IP (`100.86.0.15`) committed in tracked files.
```yaml
cezanne-shiroi-neko:
  ansible_host: 10.0.0.204
digitalfyre-kuro-neko:
  ansible_host: 100.86.0.15
```
- Impact / risk: Exposes internal topology, device IDs, hardware vendors, and network addresses.
- Concrete remediation step: Move `deploy/ansible/inventory/hosts.yaml` to an untracked local path and replace tracked file with `hosts.yaml.example`.

- Exact file path & line number: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/alembic/env.py:75`, `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/db/engine.py:127`
- Category: `CODE_FRAGILITY`
- Summary & code snippet: Database URL scheme conversion uses naive string replacement on entire connection string.
```python
if "+asyncpg" in url:
    url = url.replace("+asyncpg", "+psycopg2")
```
- Impact / risk: Passwords containing substring `+asyncpg` or unescaped URI special characters will be corrupted.
- Concrete remediation step: Use `sqlalchemy.engine.make_url(url)` to manipulate `url.drivername` directly.

- Exact file path & line number: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/.gitignore:20-65`
- Category: `PASS`
- Summary & code snippet: `.env`, `exports/`, SQLite databases (`*.db`, `*.sqlite`, `*.sqlite3`), and caches (`.pytest_cache`, `.ruff_cache`, `__pycache__`) are NOT tracked in git (`git ls-files`). `.gitignore` rules provide full coverage.
- Impact / risk: None. Local state and caches remain ignored.
- Concrete remediation step: None required.

---

### Concrete Next Step (under 2 minutes)

Run this command in terminal to remove the spurious `sqlite:` directory and verify working tree status:
`rm -rf "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/sqlite:" && git status -s`

---

## 3. Squad 2: Neurodivergent UX & ADHD Friction Traps

# Squad 2 Audit Report: Neurodivergent UX & ADHD Friction Traps
Working Directory: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker`
Scope: `ui/`, `src/life/`, and `src/clinical/`

---

### Finding 1: Anti-Guilt Copy Guardrails & Prohibited Terms Enforcement
- Exact file path and line number: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/clinical/models.py:30`
- Category: `PASS`
- Summary & code snippet:
The clinical core implements a strict anti-guilt dictionary and assertion validator (`assert_anti_guilt`) that prevents streak metrics, consecutive day tallies, shame terms, and punitive copy from appearing in human-facing models, logs, clinical notes, and review cards.
```python
PROHIBITED_GUILT_TERMS: frozenset[str] = frozenset(
    {
        "streak",
        "streaks",
        "consecutive",
        "you missed",
        "missed days",
        "shame",
        "failure",
        "broken streak",
        "unproductive",
        "bad habit",
        "penalty",
        "days lost",
        "inactivity penalty",
    }
)

def assert_anti_guilt(text: str) -> None:
    """Validate that human-facing text contains zero guilt, streak, or shame indicators."""
    lower_text = text.lower()
    for term in PROHIBITED_GUILT_TERMS:
        if term in lower_text:
            raise AntiGuiltViolationError(
                f"Prohibited guilt/streak term detected in clinical copy: '{term}'"
            )
```
- Impact / risk on neurodivergent / exhausted operator:
Protects operators experiencing executive dysfunction or depressive episodes from rejection-sensitive dysphoria (RSD), shame spirals, and app abandonment caused by punitive attendance metrics.
- Concrete remediation step:
Maintain invariant; ensure any future copy additions or clinical report templates continue running through `assert_anti_guilt()`.

---

### Finding 2: Habit Rollover and Streakless Compassionate Summary
- Exact file path and line number: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/life/reminders.py:401`
- Category: `PASS`
- Summary & code snippet:
`AntiGuiltHabitChecklist` allows uncompleted habits to roll over to subsequent days with zero penalties, no broken-streak alerts, and generates reassuring, non-punitive summary text verified against `PROHIBITED_HABIT_GUILT_TERMS`.
```python
def rollover_to_next_day(self) -> list[HabitItem]:
    rolled_over: list[HabitItem] = []
    for h in self.habits:
        if not h.completed:
            h.rollover_count += 1
            rolled_over.append(h)
        else:
            h.completed = False
    return rolled_over

def get_summary(self) -> str:
    uncompleted = [h for h in self.habits if not h.completed]
    if not uncompleted:
        summary = "All habits checked off peacefully for the day. Rest well."
    else:
        summary = f"Welcome back. {len(uncompleted)} item(s) active on your checklist. Take your time, zero rush."
    lower = summary.lower()
    for term in PROHIBITED_HABIT_GUILT_TERMS:
        if term in lower:
            raise ValueError(f"Prohibited guilt term detected in habit summary: '{term}'")
    return summary
```
- Impact / risk on neurodivergent / exhausted operator:
Eliminates all-or-nothing cognitive distortions. Missed days do not erase progress or trigger anxiety; tasks simply persist calmly until energy returns.
- Concrete remediation step:
Maintain invariant; expose `get_summary()` directly in the primary frontend header.

---

### Finding 3: Desperation Dial Multi-Notch Deliverable Scaling for Executive Dysfunction
- Exact file path and line number: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/life/reminders.py:170`
- Category: `PASS`
- Summary & code snippet:
`DeliverableDial` implements a 3-notch desperation dial mechanism (`NOTCH_1_DEPTH_75`, `NOTCH_2_CORE_50`, `NOTCH_3_SURVIVAL_25`) that scales requirement scope and word count targets down to 25% emergency survival mode when an operator is overwhelmed or in autistic burnout.
```python
class DeliverableDial:
    def scale(
        self,
        deliverable: AcademicDeliverable | list[str] | dict[str, Any],
        notch: DeliverableNotch | float | str | None = None,
    ) -> AcademicDeliverable:
        active_notch = self.parse_notch(notch) if notch is not None else self.notch
...
        elif active_notch == DeliverableNotch.NOTCH_2_CORE_50:
            if core_reqs:
                scaled_reqs = core_reqs
            else:
                count = max(1, math.ceil(len(reqs) * 0.50)) if reqs else 0
                scaled_reqs = reqs[:count]
            mode_name = "core_50"
        else:
            count = max(1, math.ceil(len(reqs) * 0.25)) if reqs else 0
            scaled_reqs = reqs[:count]
            mode_name = "survival_25"
```
- Impact / risk on neurodivergent / exhausted operator:
Directly mitigates executive freeze by converting massive, intimidating academic deliverables into manageable, minimum-viable survival tasks without moral judgment.
- Concrete remediation step:
Connect the `DeliverableDial` to the frontend dashboard UI so operators can toggle survival mode with a single click.

---

### Finding 4: Total Runtime Absence of RFC #001 Safe Words (Red, Orange, Yellow) and Code Words (Black, Blue)
- Exact file path and line number: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:532`
- Category: `SAFETY_HAZARD`
- Summary & code snippet:
The interactive terminal chat and backend endpoints do not intercept or handle RFC #001 Safe Words (`Red`, `Orange`, `Yellow`) or Code Words (`Black`, `Blue`). Entering these crisis cues results in standard task management simulation replies rather than triggering immediate halt or panic bypasses.
```typescript
function submitChatMessage() {
  if (!chatInput.trim()) return;
  const userText = chatInput.trim();
  const userMsg: ChatMessage = {
    id: `msg-${Date.now()}`,
    sender: "operator",
    text: userText,
    timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
  };
  chatMessages = [...chatMessages, userMsg];
  chatInput = "";

  setTimeout(() => {
    const replyMsg: ChatMessage = {
      id: `msg-${Date.now() + 1}`,
      sender: activePlanningTask?.assigned_team || "planner",
      text: `Acknowledged: "${userText}". Updated dependency graph and verified boundaries. Ready to execute under zero self-certification constraints.`,
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
    };
    chatMessages = [...chatMessages, replyMsg];
  }, 600);
}
```
- Impact / risk on neurodivergent / exhausted operator:
High safety risk. When an operator is non-verbal, in sensory overload, or experiencing an acute psychiatric crisis, typing "Red" (stop everything immediately) or "Black" (complete shutdown/burnout withdrawal) must instantly halt agent dispatch, silence audible notifications, dim the UI, and present grounding support. Responding with project planning boilerplate ("Updated dependency graph...") severely escalates panic and distress.
- Concrete remediation step:
Implement an interceptor in both `ui/src/routes/+page.svelte` and `src/core/chat_failover.py`. When text matches `red`, `orange`, `yellow`, `black`, or `blue`:
1. Immediately abort active background subagents and LLM requests.
2. Dim screen to high-contrast dark rest mode.
3. Silence all non-essential audio and system notifications.
4. Display a zero-friction distress overlay: "Safe word acknowledged. All tasks paused. No action required from you right now."

---

### Finding 5: Post-Commute Exhaustion Trap: Zero UI Quick-Action Surface for Pebble Clinical Telemetry
- Exact file path and line number: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:611`
- Category: `FRICTIONFUL_UX`
- Summary & code snippet:
The main dashboard only presents planning, task pipeline, and terminal panels. There is zero UI interface for logging medication adherence, Russell Circumplex 2D mood coordinates, or triggering panic bypasses, forcing the operator to construct manual HTTP requests or use developer tools.
```svelte
<div class="space-y-2">
  {#each quickTriageCards as card}
    <div class="rounded-lg border border-border/40 bg-muted/20 p-2.5 text-xs transition-colors hover:bg-muted/40">
      <div class="flex items-center justify-between">
        <span class="font-mono font-medium">{card.id}</span>
        <span class="text-muted-foreground">{card.impact}</span>
      </div>
      <p class="mt-1 line-clamp-1 text-muted-foreground">{card.title}</p>
    </div>
  {/each}
</div>
```
- Impact / risk on neurodivergent / exhausted operator:
Exceeds the 2-click / 2-minute post-commute exhaustion threshold. An operator returning from an exhausting commute cannot log evening medication or record acute mood shifts without navigating through multi-step technical barriers, resulting in complete drop-off of clinical tracking.
- Concrete remediation step:
Add a top-level "Rapid Health Bar" to `ui/src/routes/+page.svelte` with:
- 1-click "Took Evening Meds" button (dispatches `POST /clinical/medications/logs` with `taken=true`).
- 1-tap Russell Circumplex 2D mini-pad (or 4 broad quadrant presets: Energized/Pleasant, Calm/Pleasant, Depleted/Unpleasant, Distressed/Unpleasant).
- 1-tap "RFC #001 Safe Word" emergency toggle button.

---

### Finding 6: Cognitive Overload in Task Triage: Uncollapsed 6-Column Kanban Board on Initial Load
- Exact file path and line number: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:664`
- Category: `FRICTIONFUL_UX`
- Summary & code snippet:
The dashboard immediately renders a 6-column Kanban board ("Icebox", "Backlog", "Ready", "In Progress", "In Review", "Done") with dense typography, task counts, and badges, alongside the telemetry panel and terminal chat.
```svelte
<div class="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-6">
  {#each columns as col}
    <div class="flex flex-col rounded-xl border border-border/40 bg-card/40 p-3">
      <div class="mb-3 flex items-center justify-between border-b border-border/40 pb-2">
        <span class="text-xs font-semibold uppercase tracking-wider">{col.name}</span>
        <span class="rounded bg-muted px-1.5 py-0.5 text-[10px] font-mono text-muted-foreground">{col.count}</span>
      </div>
...
```
- Impact / risk on neurodivergent / exhausted operator:
ADHD working memory overload and choice paralysis. Presenting dozens of backlogged, ready, and iceboxed tasks simultaneously upon opening the application triggers overwhelm when energy is low.
- Concrete remediation step:
Implement a "Single Task Focus Mode" toggle (bound to the Desperation Dial). In focus mode, hide all columns except the single active `In Progress` card, providing only two primary buttons: "Done (Step Complete)" and "Shelve / Take a Break".

---

### Finding 7: Silent Swallowing of Network and Clinical API Failures Without Recovery Paths
- Exact file path and line number: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:514`
- Category: `CODE_FRAGILITY`
- Summary & code snippet:
Frontend data fetches silently catch errors in `console.error` without providing user feedback, offline caching, or retry mechanisms.
```typescript
async function refreshDashboard() {
  isLoading = true;
  try {
    const res = await fetch("/api/tasks");
    if (res.ok) {
      tasks = await res.json();
    }
  } catch (err) {
    console.error("Dashboard refresh error:", err);
  } finally {
    isLoading = false;
  }
}
```
- Impact / risk on neurodivergent / exhausted operator:
When operating on unstable mobile networks during transit, failed syncs leave the operator in limbo with no visual confirmation whether their medication or mood check-in was saved, driving anxious re-attempts or silent data loss.
- Concrete remediation step:
Wrap API requests in an optimistic offline storage layer (`localStorage` or IndexedDB queue). Render a peaceful, non-alarmist status banner: "Offline. Your check-ins are saved locally and will sync automatically when connected." Provide an explicit "Retry" button.

---

### Finding 8: Idea Bin Pinned Deferrals for Voice Memos
- Exact file path and line number: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/life/voice_inbox.py:177`
- Category: `PASS`
- Summary & code snippet:
Transcribed audio memos are converted into pinned `ideas_bin` backlog cards rather than interrupting the active task in progress.
```python
def to_kanban_card(self) -> KanbanCard:
    """Build a pinned Ideas Bin Kanban card. Voice memos land in the backlog column."""
    return KanbanCard(
        title=self.title,
        description=f"Voice memo from {self.source_audio}. Proposal: {self.proposal_file_path}",
        status="backlog",
        category="ideas_bin",
        is_pinned=True,
    )
```
- Impact / risk on neurodivergent / exhausted operator:
Protects ADHD focus and flow state. Allows spontaneous verbal thought capture without derailing the user into immediate execution mode.
- Concrete remediation step:
Maintain invariant; ensure voice memo cards remain non-intrusive until the operator initiates triage.

---

### Finding 9: Sensitivity Warning Banner Guarding Downloads Preview
- Exact file path and line number: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/life/inbox.py:21`
- Category: `PASS`
- Summary & code snippet:
Unclassified file triage requires explicit acknowledgment before rendering downloads directory previews, protecting personal privacy and preventing accidental visual exposure.
```python
DOWNLOADS_SENSITIVITY_BANNER: str = (
    "====================================================================\n"
    "⚠️ [WARNING] SENSITIVE / ADULT CONTENT PRIVACY NOTICE ⚠️\n"
    "The Downloads directory may contain adult content, sensitive media, or\n"
    "unclassified personal files. Acknowledge warning before viewing preview.\n"
    "===================================================================="
)
```
- Impact / risk on neurodivergent / exhausted operator:
Prevents traumatic or embarrassing accidental exposure when screening or triaging files in public transit or shared workspaces.
- Concrete remediation step:
Maintain invariant; ensure preview acknowledgment state is strictly transient and never permanently cached across sessions.

---

### Finding 10: Rigid Validation Rejection in Clinical Endpoints Without Lenient Parsing
- Exact file path and line number: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/clinical/routes.py:168`
- Category: `FRICTIONFUL_UX`
- Summary & code snippet:
`POST /clinical/medications/logs` and `POST /clinical/mood/logs` enforce strict Pydantic schemas without lenient fallbacks (e.g. failing with HTTP 422 if an optional field has slightly invalid formatting).
```python
@router.post("/medications/logs", status_code=201)
def add_adherence(payload: AdherenceIn, request: Request, user_id: CurrentUser) -> dict:
    service = _service(request)
    med_id = payload.medication_id
    if not med_id and payload.medication_name:
        for m in service.list_medications(user_id=user_id):
            if m.name.lower() == payload.medication_name.lower():
                med_id = m.id
                break
...
```
- Impact / risk on neurodivergent / exhausted operator:
A tired user attempting to log medication or mood with incomplete input (e.g. typos in medication names or missing timestamps) encounters a hard 422 error, increasing frustration and abandonment.
- Concrete remediation step:
Implement forgiving inputs: default missing timestamps to `datetime.now(UTC)`, perform fuzzy medication name matching against active prescriptions, and clamp out-of-range valence/arousal floats to the valid `[-1.0, 1.0]` boundary.

---

## 4. Squad 3: UI Accessibility & WCAG AA Audit

Next action: apply contrast and touch-target fixes in `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte` and `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+layout.svelte`.

### Audit Findings: UI Accessibility & WCAG 2.1 AA Compliance

1. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:1174` (also lines 1185, 1197, 1228, 1242, 1258, 1352)
Category: ACCESSIBILITY_FAIL
Summary & snippet: Form input boundaries use `border-[#353648]` on `#191a28` inside `#222436`. Border contrast against `#222436` is 1.29:1; against `#191a28` is 1.45:1. Both fail 3:1 non-text contrast threshold.
```html
<input id="card-id-input" type="text" bind:value={evalCardId} required class="px-3 py-2 rounded-lg bg-[#191a28] border border-[#353648] text-sm text-[#e4e1ee] focus:border-[#ae89ff]" />
```
Impact / WCAG: WCAG 2.1 SC 1.4.11 Non-text Contrast (Level AA). Low-vision users cannot perceive interactive control boundaries.
Concrete remediation: Change border token or input class to `#72748e` (contrast 3.35:1 vs `#222436`, 3.77:1 vs `#191a28`).

2. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/tailwind.config.ts:18` (used at `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:1498, 1506`)
Category: ACCESSIBILITY_FAIL
Summary & snippet: Muted text color `#8f8c9d` on elevated background `#2a2b3c` yields contrast ratio 4.24:1. On hover background `#353648`, contrast ratio is 3.61:1. Both fail 4.5:1 requirement for normal text.
```html
<button type="button" onclick={resetZoom} class="px-2 py-1 text-xs rounded bg-[#222436] text-[#8f8c9d] border border-[#353648] hover:text-white" title="Reset Zoom">Reset</button>
```
Impact / WCAG: WCAG 2.1 SC 1.4.3 Contrast (Minimum) (Level AA).
Concrete remediation: Lighten `blurple.muted` / `--text-muted` to `#a6a3b8` (contrast 5.80:1 vs `#2a2b3c`, 4.95:1 vs `#353648`).

3. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:1403-1409`
Category: ACCESSIBILITY_FAIL
Summary & snippet: File input marked `class="hidden"` (`display: none`). Removed from accessibility tree and keyboard Tab sequence. Keyboard-only operators cannot upload files.
```html
<label class="text-[#ae89ff] underline cursor-pointer ml-1">
  browse
  <input type="file" multiple accept=".md,.markdown,.txt,.pdf,.png,.jpg,.jpeg,.webp" onchange={handleFileInputChange} class="hidden" />
</label>
```
Impact / WCAG: WCAG 2.1 SC 2.1.1 Keyboard (Level A), WCAG 2.1 SC 4.1.2 Name, Role, Value (Level A).
Concrete remediation: Replace `class="hidden"` with `class="sr-only focus:not-sr-only"` or attach programmatic click to focusable `<button type="button">`.

4. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:1476-1494`
Category: ACCESSIBILITY_FAIL
Summary & snippet: Zoom out and zoom in buttons contain bare characters `−` (U+2212) and `+` with `title` attributes but missing `aria-label`. Assistive technologies ignore `title` attributes on bare symbol buttons.
```html
<button type="button" onclick={zoomOut} class="px-2 py-1 text-xs rounded bg-[#222436] text-[#e4e1ee] border border-[#353648] hover:bg-[#353648]" title="Zoom Out">−</button>
<button type="button" onclick={zoomIn} class="px-2 py-1 text-xs rounded bg-[#222436] text-[#e4e1ee] border border-[#353648] hover:bg-[#353648]" title="Zoom In">+</button>
```
Impact / WCAG: WCAG 2.1 SC 4.1.2 Name, Role, Value (Level A), WCAG 2.1 SC 1.1.1 Non-text Content (Level A).
Concrete remediation: Add explicit `aria-label="Zoom out"` and `aria-label="Zoom in"`.

5. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:700-720, 736-742, 1503-1510`
Category: ACCESSIBILITY_FAIL
Summary & snippet: Cognitive mode selector buttons, auto-refresh button, and text selection toggle represent binary or exclusive state via background color changes only, omitting `aria-pressed` or `role="radio"`.
```html
<button type="button" onclick={() => setCognitiveMode("low_energy")} class="px-3 py-1.5 text-xs rounded-lg font-medium transition-colors border {status?.cognitive_mode === 'low_energy' ? 'bg-[#75beff] text-[#003256] border-[#75beff]' : 'bg-[#191a28] text-[#8f8c9d] border-[#353648] hover:text-[#e4e1ee]'}">Low Energy</button>
```
Impact / WCAG: WCAG 2.1 SC 4.1.2 Name, Role, Value (Level A).
Concrete remediation: Add `aria-pressed={status?.cognitive_mode === 'low_energy'}` (or wrap in `role="radiogroup"` with `aria-checked`), `aria-pressed={autoRefresh}` on Auto button, `aria-pressed={enableTextSelection}` on Select button.

6. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:1091-1156, 1452-1549`
Category: ACCESSIBILITY_FAIL
Summary & snippet: Conversational planning modal and local file viewer modal declare `role="dialog"` and `aria-modal="true"` but do not constrain keyboard Tab focus. Focus escapes behind modal backdrop into main document. Focus does not return to trigger button on dismiss.
```html
<div class="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-labelledby="planning-modal-title">
```
Impact / WCAG: WCAG 2.1 SC 2.4.3 Focus Order (Level A), WAI-ARIA Modal Dialog Pattern.
Concrete remediation: Trap Tab/Shift-Tab focus inside modal, autofocus first input on mount, set `inert` on background `<main>` container while modal open, restore focus to opener element on close.

7. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:748-761, 1552-1577`
Category: ACCESSIBILITY_FAIL
Summary & snippet: Supervisor error banner and dynamic toast notification container omit live region ARIA attributes. Alerts, file ingestion events, and offline notifications fail to announce on screen readers.
```html
<div class="bg-[#93000a]/20 border border-[#ffb4ab] text-[#ffdad6] p-4 rounded-xl flex items-center justify-between gap-4">
<aside class="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none" aria-label="Notifications">
```
Impact / WCAG: WCAG 2.1 SC 4.1.3 Status Messages (Level AA).
Concrete remediation: Add `role="alert"` to supervisor error banner. Add `role="status"` and `aria-live="polite"` to toast notification container.

8. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+layout.svelte:67-73` (also `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:689-694, 1109-1116, 1476-1518, 1567-1574, 1580-1601`)
Category: ACCESSIBILITY_FAIL
Summary & snippet: Interactive targets fail 44x44px minimum target size: window control buttons in 32px titlebar (`h-8`, `px-1` = ~18x32px); modal close buttons (`p-1.5` = ~24x24px); zoom buttons (`px-2 py-1` = ~24x26px); toast dismiss button (`px-1 text-xs` = ~16x16px); mobile bottom nav links (`py-1 px-2` = ~32x40px); desktop nav links (`display: inline` = ~50x16px).
```html
<button onclick={windowClose} aria-label="Close window" class="text-xs text-[#8f8c9d] hover:text-[#fd7da6] px-1">✕</button>
<a href="#dashboard" class="flex flex-col items-center py-1 px-2 text-[#8f8c9d] hover:text-[#ae89ff]"><span class="text-sm">📊</span><span class="text-[10px]">Overview</span></a>
```
Impact / WCAG: WCAG 2.2 SC 2.5.8 Target Size (Minimum) (Level AA) and Antislop UI rules. Critical failure on touch screen hardware.
Concrete remediation: Add `min-h-[44px] min-w-[44px] flex items-center justify-center` to all buttons and anchor tags.

9. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:1208-1216`
Category: ACCESSIBILITY_FAIL
Summary & snippet: `<input id="uncertainty-range" type="range">` sets `appearance-none` on `h-2` (8px) bar without custom pseudo-element thumb styles (`::-webkit-slider-thumb`). Focus ring outlines 8px bar rather than thumb; thumb hit target is missing.
```html
<input id="uncertainty-range" type="range" min="0" max="1" step="0.05" bind:value={evalUncertainty} class="w-full accent-[#ae89ff] h-2 bg-[#191a28] rounded-lg appearance-none cursor-pointer" />
```
Impact / WCAG: WCAG 2.1 SC 2.4.7 Focus Visible (Level AA), WCAG 2.2 SC 2.5.8 Target Size.
Concrete remediation: Remove `appearance-none` to keep accessible native thumb and focus indicator, or add `[&::-webkit-slider-thumb]:w-6 [&::-webkit-slider-thumb]:h-6 [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:bg-[#ae89ff]`.

10. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:1581-1601`
Category: ACCESSIBILITY_FAIL
Summary & snippet: Emojis inside mobile bottom nav links lack `aria-hidden="true"`. Screen readers read emoji names ("chart increasing", "high voltage", "clipboard") before text labels. Mobile nav element also lacks `aria-label`.
```html
<nav class="sm:hidden fixed bottom-0 left-0 right-0 bg-[#222436] border-t border-[#353648] z-40 flex items-center justify-around py-2 px-1">
  <a href="#dashboard" class="flex flex-col items-center py-1 px-2 text-[#8f8c9d] hover:text-[#ae89ff]">
    <span class="text-sm">📊</span>
    <span class="text-[10px]">Overview</span>
  </a>
```
Impact / WCAG: WCAG 2.1 SC 1.1.1 Non-text Content (Level A), WCAG 2.1 SC 1.3.1 Info and Relationships (Level A).
Concrete remediation: Add `aria-label="Mobile navigation"` on `<nav>` and `aria-hidden="true"` on emoji `<span>` tags.

11. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+layout.svelte:32-35`
Category: CODE_FRAGILITY
Summary & snippet: Keydown listener intercepts `Mod+K`, executes `e.preventDefault()`, and dispatches `whisker-command-palette` event. No listener or modal exists anywhere in codebase. Intercepts browser shortcut with no UI action.
```ts
} else if (isMod && (e.key === "k" || e.key === "K")) {
  e.preventDefault();
  window.dispatchEvent(new CustomEvent("whisker-command-palette"));
}
```
Impact / WCAG: Antislop Rule: controls must work. Dead shortcut.
Concrete remediation: Implement command palette modal or remove keydown interception.

12. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+layout.svelte:13-24, 41-48, 67-69` and `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/app.css:5-16`
Category: FRICTIONFUL_UX
Summary & snippet: Titlebar provides theme toggle button switching `theme` state and toggling `.light` class on `<html>`. However, all colors across `+page.svelte` are hardcoded to dark hex codes (`bg-[#191a28]`, `bg-[#222436]`, `text-[#e4e1ee]`), and `app.css` defines no `:root.light` variables. Activating toggle results in zero visual change.
```html
<button onclick={toggleTheme} aria-label="Toggle theme" class="text-xs text-[#8f8c9d] hover:text-white px-2">
  {theme === "dark" ? "☀" : "🌙"}
</button>
```
Impact / WCAG: Antislop Rule: shipped controls must work. Broken dark/light theme switch.
Concrete remediation: Author CSS tokens for `:root.light` in `app.css` and migrate Tailwind classes to semantic CSS variables, or remove toggle button.

13. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:283-302, 484-498`
Category: FRICTIONFUL_UX
Summary & snippet: When `bubbledQueries.length === 0`, `currentTriage` falls back to hardcoded dummy question ("triage-default"). Displays mock questions and rapid decision buttons instead of empty state. Clicking buttons fires failing API requests to `/api/v1/work/supervisor/tray/triage-default/appeal` which are silently swallowed in catch block.
```ts
const currentTriage = $derived(
  bubbledQueries.length > 0 ? bubbledQueries[...] : { query_id: "triage-default", root_problem: "Schema migration ambiguity...", ... }
);
```
Impact / WCAG: Antislop Rules: "No fabricated statistics... Data views ship perceivable empty, loading, and error states", "Never invent facts, names, numbers, or quotes".
Concrete remediation: Render dedicated empty state card (`{#if bubbledQueries.length === 0} <div class="p-6 text-center text-[#8f8c9d]">All supervisor queries resolved. No pending adjudications.</div> {/if}`) and prevent fallback API calls.

14. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:928-1085`
Category: FRICTIONFUL_UX
Summary & snippet: While KPI cards display `animate-pulse` skeletons on initial load, Kanban columns immediately render "Queue empty", "No tasks in progress" while `loading && tasks.length === 0`, causing layout flash when data arrives.
```html
{#if queuedTasks.length === 0}
  <div class="text-xs text-[#8f8c9d] text-center py-8">Queue empty</div>
{/if}
```
Impact / WCAG: Antislop Rules: "Data views ship perceivable empty, loading, and error states".
Concrete remediation: Render pulse skeleton task cards (`{#if loading && tasks.length === 0} <div class="h-20 bg-[#222436] animate-pulse rounded-lg"></div> {/if}`) before showing empty message.

15. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:1418-1448`
Category: FRICTIONFUL_UX
Summary & snippet: When `localFiles.length === 0`, file grid renders empty white space with no indicator.
```html
<div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
  {#each localFiles as file} ... {/each}
</div>
```
Impact / WCAG: Antislop Rules: "Data views ship perceivable empty, loading, and error states".
Concrete remediation: Add `{:else}` branch in `{#each}` displaying empty state notice ("No local files loaded. Drop documents or click browse.").

16. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:521-526, 654` and `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+layout.svelte:30-31`
Category: PASS
Summary & snippet: All modal dialogs (planning modal and file viewer) close on Escape key via `<svelte:window onkeydown={handlePlanningKeydown} />` and global `whisker-close-modal` event dispatch.
```ts
function handlePlanningKeydown(e: KeyboardEvent) {
  if (e.key === "Escape") {
    if (activePlanningTask) closePlanningModal();
    if (activeViewerFile) closeFileViewer();
  }
}
```
Impact / WCAG: WCAG 2.1 SC 2.1.2 No Keyboard Trap (Level A) and WAI-ARIA Modal pattern compliant.

17. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/app.css:27-30`
Category: PASS
Summary & snippet: Global CSS establishes `:focus-visible` ring using `--accent-lavender` (`#ae89ff`) with 2px offset. No `outline-none` classes strip focus rings without replacement. Contrast of `#ae89ff` against dark surfaces is 5.69:1 (exceeding 3:1 focus ring threshold).
```css
:focus-visible {
  outline: 2px solid var(--accent-lavender);
  outline-offset: 2px;
}
```
Impact / WCAG: WCAG 2.2 SC 2.4.11 Focus Appearance / SC 2.4.7 Focus Visible (Level AA).

18. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/app.css:36-43`
Category: PASS
Summary & snippet: `@media (prefers-reduced-motion: reduce)` resets animation-duration, iteration-count, and transition-duration to 0.01ms and scroll-behavior to auto across all elements.
```css
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
```
Impact / WCAG: WCAG 2.1 SC 2.3.3 Animation from Interactions (Level AAA).

19. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/app.html:5`
Category: PASS
Summary & snippet: Viewport meta tag sets `maximum-scale=5` and does not set `user-scalable=no`, allowing pinch-to-zoom up to 500%.
```html
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=5, viewport-fit=cover" />
```
Impact / WCAG: WCAG 2.1 SC 1.4.4 Resize Text (Level AA).

### Concrete Next Step
Add `min-h-[44px] min-w-[44px]` touch target classes and `aria-label` attributes to zoom buttons and close buttons in `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte`.

---

## 5. Squad 4: Frontend Responsive & Mobile Reflow Audit

Next action: Apply remediation patches to `mobile/src/app.html`, `ui/src/routes/+page.svelte`, and `mobile/src/lib/components/HibiEditor.svelte`.

### Audit Overview: Squad 4 (Frontend Responsive & Mobile Reflow)
Target Node: `P01.21.205 tapas-aoi-neko` (360px - 390px mobile viewport, Android WebView / Chrome).
Target Directories: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/` and `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/`.
Total Itemized Findings: 20 (8 ACCESSIBILITY_FAIL, 4 FRICTIONFUL_UX, 4 CODE_FRAGILITY, 4 PASS).

---

### Itemized Findings

#### Finding 1
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/app.html:6`
- Category: `ACCESSIBILITY_FAIL`
- Summary & Code Snippet:
```html
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover" />
```
- Concrete Failure Scenario on Mobile Node:
WCAG 1.4.4 (Resize text, Level AA) violation. Disables pinch-to-zoom and browser scale expansion on Android WebView / Chrome on `tapas-aoi-neko`. Operator cannot magnify text up to 200% on 360px screen.
- Concrete Remediation Step:
Remove `maximum-scale=1.0, user-scalable=no`. Use `<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />`.

#### Finding 2
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:1538`
- Category: `ACCESSIBILITY_FAIL`
- Summary & Code Snippet:
```svelte
<iframe src={activeViewerFile.url} title={activeViewerFile.name} class="w-[600px] h-[450px] rounded border border-[#353648] bg-white"></iframe>
```
- Concrete Failure Scenario on Mobile Node:
WCAG 1.4.10 (Reflow, Level AA) violation. Fixed width `w-[600px]` exceeds 360px mobile width by 240px. Body has `overflow-x: hidden`, cutting off right 40% of PDF document without scroll capability. Under 200% zoom (180px effective width), over 70% of document is clipped.
- Concrete Remediation Step:
Change class to responsive utility `w-full max-w-[600px] h-[55vh] min-h-[300px]`.

#### Finding 3
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:1475`
- Category: `FRICTIONFUL_UX`
- Summary & Code Snippet:
```svelte
<div class="flex items-center gap-2">
  <button type="button" onclick={zoomOut}>−</button>
  <span class="text-xs font-mono text-[#ae89ff] w-12 text-center">{Math.round(fileZoom * 100)}%</span>
  <button type="button" onclick={zoomIn}>+</button>
  <button type="button" onclick={resetZoom}>Reset</button>
  <button type="button" onclick={() => enableTextSelection = !enableTextSelection}>Select: {enableTextSelection ? "ON" : "OFF"}</button>
  <button type="button" onclick={closeFileViewer} class="text-[#8f8c9d] hover:text-[#fd7da6] p-1.5 rounded-lg hover:bg-[#222436] ml-2">✕</button>
</div>
```
- Concrete Failure Scenario on Mobile Node:
Controls row takes ~318px width without `flex-wrap`. Combined with file title block, total header width exceeds 480px. In 360px viewport (328px modal width), modal close button ('✕') is pushed beyond right edge of screen. Operator is trapped inside modal viewer.
- Concrete Remediation Step:
Add `flex-wrap justify-end gap-1.5` to controls container, or move zoom/select controls to secondary toolbar underneath title bar on mobile screens.

#### Finding 4
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/components/HibiEditor.svelte:17`
- Category: `CODE_FRAGILITY`
- Summary & Code Snippet:
```svelte
let mode = $state<'edit' | 'preview' | 'split'>('split');
```
```css
@media (max-width: 640px) { .hide-on-narrow { display: none; } }
.main-workspace.split .editor-pane, .main-workspace.split .preview-pane { width: 50%; }
```
- Concrete Failure Scenario on Mobile Node:
On mobile screens (<=640px), Split tab button is hidden via `.hide-on-narrow`, but state variable `mode` defaults to `'split'`. On `tapas-aoi-neko` (360px width), editor and preview panes load side-by-side into 180px columns. Text editing is squished to ~10 characters per line. If outline drawer is opened (180px width), total width hits 540px, causing layout blowout.
- Concrete Remediation Step:
Initialize mode dynamically: `let mode = $state<'edit' | 'preview' | 'split'>(typeof window !== 'undefined' && window.innerWidth < 640 ? 'edit' : 'split');`.

#### Finding 5
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/components/Header.svelte:75`
- Category: `CODE_FRAGILITY`
- Summary & Code Snippet:
```css
.app-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 56px;
  padding: var(--sat) 16px 0 16px;
  background-color: var(--md-sys-color-surface-container-low);
  border-bottom: 1px solid var(--md-sys-color-outline-variant);
  z-index: 100;
}
```
- Concrete Failure Scenario on Mobile Node:
Box model conflict with `box-sizing: border-box`. Outer height is pinned to 56px while `padding-top` receives `var(--sat)` (safe-area-inset-top: 32px - 44px on Android camera cutout). Available content height collapses to 12px - 24px. Buttons (38px height) and header text overflow vertically and overlap Android status bar.
- Concrete Remediation Step:
Change `height: 56px;` to `min-height: calc(56px + var(--sat)); height: auto; padding: calc(var(--sat) + 8px) 16px 8px 16px;`.

#### Finding 6
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/components/Header.svelte:125`
- Category: `ACCESSIBILITY_FAIL`
- Summary & Code Snippet:
```css
.netbird-chip { height: 32px; ... }
.sync-button { width: 38px; height: 38px; ... }
```
- Concrete Failure Scenario on Mobile Node:
WCAG 2.5.5 / 2.5.8 (Target Size, Level AA) violation. NetBird toggle is 32px tall; sync button is 38x38px. Both violate 44px minimum touch target size. Positioned 8px apart in upper right screen corner, single-handed thumb operation causes frequent mis-taps.
- Concrete Remediation Step:
Enforce `min-height: 44px; min-width: 44px;` on `.sync-button` and ensure `.netbird-chip` has 44px touch height.

#### Finding 7
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:1552`
- Category: `FRICTIONFUL_UX`
- Summary & Code Snippet:
```svelte
<aside class="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none" aria-label="Notifications">
```
- Concrete Failure Scenario on Mobile Node:
Position collision with mobile bottom nav bar. Bottom nav occupies `bottom-0` at height 52px (z-40). Toast notifications at `bottom-4` (16px from bottom, z-50) sit directly on top of navigation links (Overview, Triage, DAG, Math, Files), blocking navigation until dismissed. Furthermore, `max-w-sm` (384px) with `right-4` on a 360px screen causes left boundary of toast to clip outside viewport.
- Concrete Remediation Step:
On small viewports (`sm:hidden`), reposition toast container to `top-4 left-4 right-4 max-w-none` or `bottom-16 left-4 right-4`.

#### Finding 8
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:1580`
- Category: `ACCESSIBILITY_FAIL`
- Summary & Code Snippet:
```svelte
<nav class="sm:hidden fixed bottom-0 left-0 right-0 bg-[#222436] border-t border-[#353648] z-40 flex items-center justify-around py-2 px-1">
```
- Concrete Failure Scenario on Mobile Node:
Missing safe area inset padding (`env(safe-area-inset-bottom)`). On gesture navigation Android nodes (`tapas-aoi-neko`), OS gesture handle pill sits over bottom nav labels (Overview, Triage, DAG, Math, Files), intercepting taps and triggering OS task switcher instead of web route change.
- Concrete Remediation Step:
Add `pb-[env(safe-area-inset-bottom,0px)]` and `h-[calc(3.5rem+env(safe-area-inset-bottom,0px))]` to `<nav>`, and update `<main>` bottom padding to `pb-[calc(5rem+env(safe-area-inset-bottom,0px))]`.

#### Finding 9
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:1137`
- Category: `FRICTIONFUL_UX`
- Summary & Code Snippet:
```svelte
<div class="p-4 border-t border-[#353648] bg-[#191a28] flex gap-2">
  <input type="text" bind:value={chatInputText} ... />
  <button type="button" onclick={sendPlanningMessage}>Send</button>
</div>
```
Inside modal centered with `fixed inset-0 ... flex items-center justify-center p-4`.
- Concrete Failure Scenario on Mobile Node:
Virtual keyboard occlusion. When operator taps text input on mobile, soft keyboard takes ~300px vertical space. Centered modal layout places chat input field and Send button behind soft keyboard. Input field is obscured while typing.
- Concrete Remediation Step:
On mobile viewports, pin modal container to top (`items-start sm:items-center`), set `max-h-[100dvh]`, and invoke `scrollIntoView()` on input focus.

#### Finding 10
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:1324`
- Category: `ACCESSIBILITY_FAIL`
- Summary & Code Snippet:
```svelte
<div class="p-3 bg-[#222436] rounded border border-[#353648] flex items-center justify-center min-h-[50px]">
  {@html renderLatex("\\Delta H = H_t - H_{t-1}", true)}
</div>
```
And line 1369:
```svelte
<div class="p-3 bg-[#222436] rounded-lg border border-[#353648] min-h-[44px] flex items-center justify-center">
  {@html renderLatex(customLatexInput, true)}
</div>
```
- Concrete Failure Scenario on Mobile Node:
Missing horizontal overflow containment. Line 1333 has `overflow-x-auto`, but lines 1324 and 1369 omit it. Long formulas (like preset `\frac{\text{Sleep}}{\text{Mood}} \times \int_0^\infty e^{-x} dx`) exceed 360px card width, causing horizontal blowout and clipping mathematical notation.
- Concrete Remediation Step:
Add `overflow-x-auto max-w-full` to lines 1324 and 1369.

#### Finding 11
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/components/HibiEditor.svelte:280`
- Category: `ACCESSIBILITY_FAIL`
- Summary & Code Snippet:
```css
.mode-btn { height: 30px; ... }
.icon-btn { width: 34px; height: 34px; ... }
.save-btn { height: 34px; ... }
.math-chip { padding: 4px 8px; font-size: 0.72rem; ... }
.outline-item { padding: 4px 0; font-size: 0.72rem; ... }
```
- Concrete Failure Scenario on Mobile Node:
WCAG 2.5.5 / 2.5.8 (Target Size, Level AA) violation. Button heights range from 18px to 34px, violating 44px touch target requirement. Tapping math shortcut chips (`$x$`, `\Delta`, `frac`) or toolbar actions causes high touch error rate on small mobile screens.
- Concrete Remediation Step:
Set `min-height: 44px; min-width: 44px;` on all interactive buttons, or wrap with transparent 44px tap boundaries.

#### Finding 12
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/components/HibiEditor.svelte:444`
- Category: `CODE_FRAGILITY`
- Summary & Code Snippet:
`.rendered-markdown` lacks CSS definitions for markdown `<table>`, `<th>`, and `<td>`.
- Concrete Failure Scenario on Mobile Node:
GFM markdown tables parsed by `marked` render unconstrained tables. Without `overflow-x: auto; display: block;`, any table with >=3 columns forces layout wider than 360px viewport, resulting in horizontal scrolling blowout and clipped tabular data.
- Concrete Remediation Step:
Add `.rendered-markdown :global(table) { display: block; width: 100%; overflow-x: auto; border-collapse: collapse; margin: 0.8rem 0; }` with borders and padding.

#### Finding 13
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/routes/storage/+page.svelte:347`
- Category: `ACCESSIBILITY_FAIL`
- Summary & Code Snippet:
```css
.up-btn { min-height: 38px; ... }
.filter-chip { min-height: 36px; ... }
.modal-close-btn { min-width: 36px; min-height: 36px; ... }
```
- Concrete Failure Scenario on Mobile Node:
WCAG 2.5.5 / 2.5.8 (Target Size, Level AA) violation. Filter chips (All, P01d Notes, Coursework, FLAC Music) are 36px, Up button is 38px, modal close is 36px. Touch targets fail 44px requirement.
- Concrete Remediation Step:
Update `.up-btn`, `.filter-chip`, and `.modal-close-btn` to `min-height: 44px; min-width: 44px;`.

#### Finding 14
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/routes/triage/+page.svelte:407`
- Category: `ACCESSIBILITY_FAIL`
- Summary & Code Snippet:
```css
.btn-drain { min-height: 40px; ... }
.btn-clear { min-height: 40px; ... }
.endpoint-input-row input { min-height: 40px; ... }
.btn-save-ep { min-height: 40px; ... }
```
- Concrete Failure Scenario on Mobile Node:
WCAG 2.5.5 / 2.5.8 (Target Size, Level AA) violation. WAL actions and NetBird endpoint input/save buttons are constrained to 40px, failing 44px touch target threshold.
- Concrete Remediation Step:
Increase `min-height` from 40px to 44px across all four control selectors.

#### Finding 15
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/components/DocViewer.svelte:112`
- Category: `FRICTIONFUL_UX`
- Summary & Code Snippet:
```css
.doc-viewer.fullscreen {
  position: fixed;
  inset: 0;
  z-index: 1000;
  padding: 16px;
  min-height: 100vh;
}
```
- Concrete Failure Scenario on Mobile Node:
Full-screen presentation mode ignores safe area insets. Fixed `padding: 16px` causes presentation title and zoom buttons to collide with Android camera punch-hole, while bottom slide controls collide with Android navigation pill.
- Concrete Remediation Step:
Change padding to `padding: calc(16px + var(--sat)) calc(16px + var(--sar)) calc(16px + var(--sab)) calc(16px + var(--sal));`.

#### Finding 16
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/components/NavBar.svelte:51`
- Category: `PASS`
- Summary & Code Snippet:
```css
.bottom-nav {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  display: flex;
  align-items: center;
  justify-content: space-around;
  height: calc(56px + var(--sab));
  padding-bottom: var(--sab);
  background-color: var(--md-sys-color-surface-container-low);
  border-top: 1px solid var(--md-sys-color-outline-variant);
  z-index: 100;
}
.nav-item { min-width: 64px; height: 48px; ... }
```
- Concrete Failure Scenario on Mobile Node:
Pass. Handles `var(--sab)` safe area inset, distributes 4 navigation destinations across 360px width (~90px each), enforces 48px item touch height (exceeding 44px threshold), and prevents layout overflow.
- Concrete Remediation Step:
None required.

#### Finding 17
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/components/FlacPlayer.svelte:238`
- Category: `PASS`
- Summary & Code Snippet:
```css
.play-btn, .action-btn { min-height: 44px; min-width: 44px; ... }
.seek { flex: 1; min-width: 120px; min-height: 44px; }
.transport, .options, .actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
```
- Concrete Failure Scenario on Mobile Node:
Pass. All transport buttons, sliders, and purge actions enforce 44px touch targets. Flex containers wrap cleanly with `overflow-wrap: anywhere;`, preventing text clipping or button squishing on 360px viewport.
- Concrete Remediation Step:
None required.

#### Finding 18
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/routes/+page.svelte:764`
- Category: `PASS`
- Summary & Code Snippet:
```svelte
<section id="dashboard" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
```
And line 928:
```svelte
<div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
```
- Concrete Failure Scenario on Mobile Node:
Pass. Tailwind responsive breakpoints collapse multi-column KPI metrics, Kanban workflow lanes, and rapid-action options to `grid-cols-1` on screens <640px. No horizontal multi-column blowouts observed in main dashboard stream.
- Concrete Remediation Step:
None required.

#### Finding 19
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/app.css:32`
- Category: `PASS`
- Summary & Code Snippet:
```css
button, a, input, select, textarea {
  min-height: 44px;
}
```
- Concrete Failure Scenario on Mobile Node:
Pass. Global stylesheet enforces 44px minimum touch target across all native interactive HTML elements in SvelteKit application.
- Concrete Remediation Step:
None required.

#### Finding 20
- Exact File Path: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/hibi/renderer.ts:19`
- Category: `CODE_FRAGILITY`
- Summary & Code Snippet:
```typescript
return `<pre class="katex-error">${tex}</pre>`;
```
And line 35:
```typescript
return `<code>${tex}</code>`;
```
- Concrete Failure Scenario on Mobile Node:
Direct interpolation of unescaped math expressions in KaTeX parse error catch blocks. When notes contain angle brackets (`<`, `>`) or unescaped HTML tokens in formula strings, browser parses raw strings as invalid HTML tags, causing DOM tree corruption and rendering artifacts.
- Concrete Remediation Step:
Sanitize/escape `tex` using an HTML entity replacement function before inserting into template string.

---

### Concrete Next Action (under 2 minutes)
Execute fix for Finding 1 and Finding 4 by updating viewport meta in `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/app.html` line 6 and initial mode in `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mobile/src/lib/components/HibiEditor.svelte` line 17.

---

## 6. Squad 5: API Trust Boundaries & Error Handling Robustness

Squad 5 Audit Report: API Trust Boundaries & Error Handling Robustness
Working directory: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker`

Audit Findings:

1. Local File Inclusion (Arbitrary File Read) via System Boundary Guard Bypass
- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/app.py:162-190` (and `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/privacy.py:550-585`)
- Category: `CRITICAL_PII_LEAK`
- Summary & Code Snippet:
```python
@system_router.post("/file-read")
def read_system_file(payload: FileReadRequest, request: Request, x_whisker_system: Annotated[str | None, Header()] = None) -> dict[str, Any]:
    ...
    content = safe_read_file(payload.file_path, accessor, guard)
    return {"file_path": payload.file_path, "content": content}
```
In `src/privacy.py`:
```python
def check_file_boundary(file_path: str | Path, current_system: System, guard: BoundaryGuard, audit_log_path: Path | None = None) -> None:
    target_system = detect_system_from_path(file_path)
    if target_system is not None and target_system != current_system:
        guard.check(...)

def safe_read_file(file_path: str | Path, current_system: System, guard: BoundaryGuard, audit_log_path: Path | None = None) -> str:
    check_file_boundary(file_path, current_system, guard, audit_log_path=audit_log_path)
    return Path(file_path).read_text(encoding="utf-8")
```
`detect_system_from_path` only returns a `System` enum if `p01`, `k11`, or `r41` exists in path segments. For any host file outside these directory names (`/etc/passwd`, `/home/lyra/.ssh/id_rsa`, `/home/lyra/.config/whisker/secrets.env`), `detect_system_from_path` returns `None`. When `target_system` is `None`, `check_file_boundary` skips `guard.check` completely, allowing unconstrained local file read across host filesystem.
- Concrete Failure Scenario: Client sends `POST /api/v1/system/file-read` with body `{"file_path": "/etc/passwd"}`. Boundary guard check is bypassed because target system detection returns `None`. Server reads `/etc/passwd` and returns root system credentials in HTTP response.
- Actionable Remediation Step: Enforce directory containment in `read_system_file` against an authorized root whitelist (`Path(payload.file_path).resolve().relative_to(allowed_root)`). Reject any path where `detect_system_from_path` returns `None` or resolves outside approved system trees.

2. Arbitrary File Relocation and Deletion via Voice Memo Archive Directory
- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/app.py:444-486` (and `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/life/voice_inbox.py:270-274`)
- Category: `SAFETY_HAZARD`
- Summary & Code Snippet:
```python
@work_router.post("/voice-inbox/process", response_model=KanbanCard, status_code=status.HTTP_201_CREATED)
async def process_voice_memo_endpoint(payload: VoiceInboxProcessPayload, db: DbDep, request: Request) -> KanbanCard:
    ...
    _prop, card = await processor.a_process_audio(audio_path=payload.audio_path, proposals_dir=proposals_dir, archive_dir=payload.archive_dir, db=db)
```
In `src/life/voice_inbox.py`:
```python
if archive_dir:
    archive_path = Path(archive_dir).resolve()
    archive_path.mkdir(parents=True, exist_ok=True)
    shutil.move(str(audio_file), str(archive_path / audio_file.name))
```
Endpoint accepts arbitrary unvalidated strings for `audio_path` and `archive_dir`. `process_audio` resolves paths without containment checks and calls `shutil.move(str(audio_file), ...)`.
- Concrete Failure Scenario: Authenticated caller posts `{"audio_path": "/home/lyra/systems/P01 Lyra Personal/important_data.csv", "archive_dir": "/tmp/trash"}`. Server moves host data into `/tmp/trash`, causing filesystem loss.
- Actionable Remediation Step: Restrict `audio_path` and `archive_dir` to designated audio inbox directories using `.resolve().relative_to(trusted_audio_inbox_root)`. Verify file extension exists in `SUPPORTED_AUDIO_EXTENSIONS` prior to processing.

3. Internal Database and System Path Leakage on Unauthenticated `/healthz`
- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/app.py:1225-1250`
- Category: `SAFETY_HAZARD`
- Summary & Code Snippet:
```python
    @app_instance.get("/healthz", tags=["health"], response_model=HealthCheckResponse)
    @app_instance.get("/api/v1/health", tags=["health"], response_model=HealthCheckResponse, include_in_schema=False)
    async def healthz(request: Request) -> HealthCheckResponse:
        db_status = "ok"
        try:
            db_inst: Database = request.app.state.db
            async with async_transaction(db_inst.engine) as tx:
                await tx.execute("SELECT 1")
        except (SQLAlchemyError, OSError) as exc:
            db_status = f"unhealthy: {exc}"
        ...
            except (AttributeError, RuntimeError, ValueError, OSError) as exc:
                qdrant_status = f"unhealthy: {exc}"
```
`/healthz` is an unauthenticated endpoint. When database or Qdrant fails, raw exception string `str(exc)` is formatted directly into public response model.
- Concrete Failure Scenario: SQLite database locks or filesystem permission error occurs. Unauthenticated external scanner sends `GET /healthz`. Server responds with `{"database": "unhealthy: (sqlite3.OperationalError) unable to open database file: /home/lyra/systems/.../whisker.db"}`, exposing absolute host filepaths and internal database structure.
- Actionable Remediation Step: Return static error strings (`"unhealthy"`) in HTTP response body and write detailed `f"{exc}"` strings exclusively to server logs.

4. Unhandled 500 on Unlocking Rejected Tasks in `PATCH /api/v1/work/tasks/{card_id}`
- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/app.py:376-435`
- Category: `CODE_FRAGILITY`
- Summary & Code Snippet:
```python
        if vault_id_match:
            vault = CoolingOffVault(db_path=db.db_path)
            try:
                await vault.attempt_unlock(vault_id_match.group(1), now=now_utc)
            except CoolingOffActiveError as exc:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
            except KeyError as exc:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Bypass prevented: linked vault item not found") from exc
            finally:
                await vault.aclose()
```
In `src/finance/cooling_off.py:363`:
```python
        if item.status == "rejected":
            raise PermissionError(f"Cannot unlock rejected candidate '{item.title}'")
```
`update_kanban_task` guards cooling-off unlock by catching `CoolingOffActiveError` and `KeyError`, but fails to catch `PermissionError`.
- Concrete Failure Scenario: Client updates status of rejected cooling-off card to `"done"`. `attempt_unlock` raises `PermissionError`. Server crashes with unhandled 500 Internal Server Error instead of 403 Forbidden.
- Actionable Remediation Step: Add `except PermissionError as exc:` block catching rejection and raise `HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))`.

5. Unhandled 500 on Invalid Repo Slug in Purge Shredder
- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/app.py:950-994`
- Category: `CODE_FRAGILITY`
- Summary & Code Snippet:
```python
        try:
            shredder.shred(card.repo_name)
        except PurgeError as exc:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Purge failed; no audit row written: {exc}") from exc
```
In `src/core/purge.py:167`:
```python
    def shred(self, repo_name: str) -> None:
        validate_repo_slug(repo_name)
```
`validate_repo_slug` raises `ValueError` if `repo_name` contains invalid characters or traversal segments. `action_client_review` only catches `PurgeError`.
- Concrete Failure Scenario: Malformed repository name exists in review card. Operator confirms purge action. `validate_repo_slug` raises `ValueError`. Exception bubbles up as unhandled 500 Internal Server Error.
- Actionable Remediation Step: Catch `(PurgeError, ValueError)` in `action_client_review` and map `ValueError` to `HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))`.

6. Unbounded Restic Subprocess Spawning and Unhandled Errors in Review Scan
- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/app.py:1025-1070`
- Category: `CODE_FRAGILITY`
- Summary & Code Snippet:
```python
class ReviewScanRequest(BaseModel):
    repo_names: list[str]

async def _run_client_review_scan(repo_names: list[str], db: Database) -> list[str]:
    ...
    titles = await asyncio.to_thread(
        run_scan,
        repo_names=repo_names,
        list_snapshots=lambda repo: restic_snapshot_times(repo_base, repo, password_file),
        open_repo_names=open_repos,
        post_card=payloads.append,
        now=datetime.now(UTC),
    )
```
`ReviewScanRequest.repo_names` has no length restriction. `restic_snapshot_times` executes `subprocess.run(["restic", ...], check=True)`. Neither `subprocess.CalledProcessError`, `FileNotFoundError`, nor `ValueError` is caught.
- Concrete Failure Scenario: Client submits request with 500 repository names or names missing from restic repository. Endpoint spawns unbounded subprocesses; missing repo causes `CalledProcessError`, crashing endpoint with unhandled 500.
- Actionable Remediation Step: Constrain payload with `Field(..., max_length=50)`. Wrap `restic_snapshot_times` in `try...except (subprocess.SubprocessError, ValueError, OSError)` returning empty list or structured warning per repository.

7. Cryptographic Export Passphrase Transmitted via URL Query Parameter
- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/clinical/routes.py:908-925`
- Category: `CRITICAL_PII_LEAK`
- Summary & Code Snippet:
```python
@router.post("/export")
def export_encrypted_history(
    request: Request,
    user_id: CurrentUser,
    passphrase: str = Query(..., min_length=4),
) -> Response:
```
Encryption passphrase for clinical archive export is accepted as URL query string (`?passphrase=...`) on a POST endpoint.
- Concrete Failure Scenario: User exports psychiatric history. Symmetric encryption passphrase is logged in plaintext across reverse proxy access logs (Caddy/Nginx), browser history, and server logs.
- Actionable Remediation Step: Move `passphrase` into request body model (`class EncryptedExportRequest(BaseModel): passphrase: str = Field(..., min_length=8)`).

8. Uncleaned Ephemeral PII/PHI in `/tmp` during LaTeX Packet Compilation
- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/clinical/routes.py:819-835`
- Category: `CRITICAL_PII_LEAK`
- Summary & Code Snippet:
```python
def _compiled_pdf(request: Request, card_id: str, paper_size: str, user_id: str) -> FileResponse:
    tex = _build_tex(request, card_id, paper_size, user_id)
    out_dir = Path(tempfile.mkdtemp(prefix="pebble-packet-"))
    try:
        pdf = PsychiatristPacketGenerator().compile_pdf(
            tex, output_dir=out_dir, base_name=f"psychiatrist-packet-{card_id}", raise_on_error=True
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail="latexmk -xelatex failed; see server log") from exc
    return FileResponse(pdf, media_type="application/pdf", filename=pdf.name)
```
`tempfile.mkdtemp` creates unencrypted directories in `/tmp` containing `.tex` files with psychiatric diagnoses, mood histories, and medication logs. `FileResponse` returns without cleanup callback.
- Concrete Failure Scenario: Host compiles clinical review packet. Temporary directory `/tmp/pebble-packet-XXXXXX` remains on disk indefinitely with world-readable patient notes.
- Actionable Remediation Step: Attach cleanup task (`starlette.background.BackgroundTask(shutil.rmtree, out_dir, ignore_errors=True)`) to `FileResponse`.

9. Standalone Clinical Application Mount Missing Authentication Gate
- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/clinical/routes.py:42-55, 60-90`
- Category: `SAFETY_HAZARD`
- Summary & Code Snippet:
```python
def get_current_user(
    request: Request,
    x_authentik_sub: Annotated[str | None, Header(alias="X-Authentik-Sub")] = None,
    authorization: Annotated[str | None, Header()] = None,
) -> str:
    user_id = (x_authentik_sub or "").strip()
    if not user_id or not _OIDC_SUB_PATTERN.match(user_id):
        raise HTTPException(status_code=401, detail="Missing Authentik user identity (X-Authentik-Sub)")
    app_state = getattr(getattr(request, "app", None), "state", None)
    expected_key = getattr(app_state, "api_key", None) if app_state else None
    if expected_key:
        ...
    return user_id
```
When `attach_clinical` mounts router on standalone app without setting `app.state.api_key`, bearer token validation is skipped entirely. Any caller providing an arbitrary `X-Authentik-Sub` header is authenticated.
- Concrete Failure Scenario: Standalone clinical instance deployed behind direct network access. Attacker sends `X-Authentik-Sub: target_patient` and accesses mood, medication, and psychiatric notes with zero token verification.
- Actionable Remediation Step: Fail closed in `get_current_user` when `expected_key` is unset or verify signed Authentik JWT token.

10. Missing Pagination and Unbounded Database Queries on Clinical Endpoints
- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/clinical/routes.py:284-395`
- Category: `CODE_FRAGILITY`
- Summary & Code Snippet:
```python
@router.get("/moods")
def list_moods(request: Request, user_id: CurrentUser, start: datetime | None = None, end: datetime | None = None) -> list[dict]:
    logs = _service(request).db.list_mood_logs(start_date=start, end_date=end, user_id=user_id)
    return [log.model_dump(mode="json") for log in logs]
```
`GET /moods`, `GET /energy-sleep`, `GET /medications/logs`, and `GET /adherence` lack `limit` and `offset` query parameters.
- Concrete Failure Scenario: Clinical database accumulates 20,000 mood entries. Client requests `GET /moods`. Backend decrypts and loads all 20,000 records into memory, exhausting Pi Zero 2W memory.
- Actionable Remediation Step: Add `limit: int = Query(50, ge=1, le=500)` and `offset: int = Query(0, ge=0)` query parameters across all list endpoints.

11. Unhandled 500 on Missing Numeric Values in Receipt Parser
- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/finance/routes.py:418-435`
- Category: `CODE_FRAGILITY`
- Summary & Code Snippet:
```python
@router.post("/receipts/parse")
def parse_receipt(payload: ReceiptParseRequest, service: FinanceDep) -> ReceiptTransaction:
    try:
        return service.scraper.parse_receipt(...)
    except GCashBlockedError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
```
In `src/finance/receipt_scraper.py:231`:
```python
raise ValueError("Could not extract transaction amount or currency from receipt text.")
```
`parse_receipt` only catches `GCashBlockedError`. If email body contains no extractable price, `parse_amount_and_currency` raises uncaught `ValueError`.
- Concrete Failure Scenario: Client posts email receipt without numerical amounts. Endpoint raises `ValueError`, returning 500 Internal Server Error.
- Actionable Remediation Step: Add `except ValueError as exc:` in `parse_receipt` and raise `HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))`.

12. IEEE 754 Floating-Point Infinite Price Crash in Finance Vault Intercept
- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/finance/routes.py:298-305, 592-620`
- Category: `CODE_FRAGILITY`
- Summary & Code Snippet:
```python
class VaultInterceptRequest(BaseModel):
    url: str
    title: str = ""
    price: float = 0.0
    notes: str = ""
```
In `src/finance/cooling_off.py:126`:
```python
def calculate_cooldown_duration(price: float, researched: bool = False, base_reference_price: float = 1000.0) -> timedelta:
    if not math.isfinite(price):
        raise ValueError("Price must be a finite number")
```
`VaultInterceptRequest` does not specify `allow_inf_nan=False` or bounds. Passing `Infinity` passes Pydantic validation, but `calculate_cooldown_duration` raises `ValueError`, which `intercept_ecommerce_link` does not catch.
- Concrete Failure Scenario: Client sends `POST /api/v1/finance/vault/intercept` with `{"url": "https://shopee.ph/item", "price": 1e999}`. Endpoint crashes with unhandled 500 Internal Server Error.
- Actionable Remediation Step: Use `price: float = Field(default=0.0, ge=0.0, le=100_000_000.0, allow_inf_nan=False)` in `VaultInterceptRequest`.

13. Unhandled 500 on Oversized Integer Conversion in Transaction Retrieval
- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/finance/routes.py:398-410`
- Category: `CODE_FRAGILITY`
- Summary & Code Snippet:
```python
@router.get("/transactions/{transaction_id}")
def get_transaction(transaction_id: str, service: FinanceDep) -> ReceiptTransaction:
    ...
    if transaction_id.isdigit() and hasattr(t, "id") and t.id == int(transaction_id):
        return t
```
In Python 3.11+, calling `int()` on a string exceeding 4,300 digits raises `ValueError: Exceeds the limit (4300 digits) for integer string conversion`.
- Concrete Failure Scenario: Client queries `GET /api/v1/finance/transactions/{'1'*4301}`. `isdigit()` returns True, but `int()` raises `ValueError`, crashing the worker with an unhandled 500 error.
- Actionable Remediation Step: Guard `int(transaction_id)` with length check `if len(transaction_id) <= 32 and transaction_id.isdigit():`.

14. Robust Confinement and Traversal Defense in Sync Router
- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/sync/routes.py:95-122`
- Category: `PASS`
- Summary & Code Snippet:
```python
def _safe_resolve(target_path: Path, root_path: Path) -> Path:
    resolved_target = target_path.resolve()
    resolved_root = root_path.resolve()
    try:
        resolved_target.relative_to(resolved_root)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Path traversal forbidden") from exc
    return resolved_target
```
Sync mutations resolve paths and verify root containment with `.relative_to()`. Traversal attempts raise clean 403 Forbidden.

15. Scope Enforcement and Document Confinement in WhiskerLedger
- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/whiskerledger/src/whiskerledger/main.py:115-137, 202-381`
- Category: `PASS`
- Summary & Code Snippet:
```python
def _safe_document_path(path_str: str, root_dir: Path) -> Path:
    target = (root_dir / path_str).resolve()
    root = root_dir.resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid document path") from exc
```
WhiskerLedger limits document extensions to `.md`/`.markdown`, enforces 2MB size cap, enforces path containment via `relative_to`, and requires `PurposeScopeACL` intent checks across search endpoints.

Next Action:
Review and apply the itemized remediation steps to `src/core/app.py`, `src/clinical/routes.py`, and `src/finance/routes.py`. Doable in under 15 minutes.

---

## 7. Squad 6: Database Durability & Concurrency Under Load

### 1. Actionable Remediation Commands

```bash
# Clean rogue sqlite: directory created by URI path parsing bugs
rm -rf "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/sqlite:"

# Verify Alembic migration drift against SQLModel metadata
uv run alembic -c alembic.ini check
```

---

### 2. Itemized Audit Findings

#### Finding 1: Rogue `./sqlite:` directory creation via URI path parsing
- **File path & line**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/clinical/db.py:27` and `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/database.py:170-172`
- **Category**: `SAFETY_HAZARD`
- **Summary & code snippet**:
```python
# src/clinical/db.py:27
Path(db_path).parent.mkdir(parents=True, exist_ok=True)
engine = create_engine(f"sqlite:///{Path(db_path)}", connect_args={"check_same_thread": False})

# src/core/database.py:170-172
self.db_path = str(db_path)
if not self.db_path.startswith("file:"):
    Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
url = resolve_url(self.db_path)
```
- **Concrete failure scenario**: Caller or test passes full URI string (e.g. `sqlite:////tmp/test.db` or `sqlite:///whisker.db`). `Path("sqlite:////tmp/test.db").parent` evaluates to `Path("sqlite:/tmp")` (relative path). Calling `mkdir(parents=True)` creates literal directory `./sqlite:/tmp` in repository root. SQLite driver then writes database files inside `./sqlite:` tree instead of actual target path.
- **Actionable remediation**: Parse URI using `urllib.parse.urlsplit` or `sqlalchemy.engine.make_url`. Extract filesystem path before invoking `Path.mkdir()`:
```python
clean_path = db_path.removeprefix("sqlite+aiosqlite:///").removeprefix("sqlite:///")
if clean_path and clean_path != ":memory:" and not clean_path.startswith("file:"):
    Path(clean_path).parent.mkdir(parents=True, exist_ok=True)
```

---

#### Finding 2: Flawed statement retry inside poisoned SQLite transaction
- **File path & line**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/database.py:112-135`
- **Category**: `SAFETY_HAZARD`
- **Summary & code snippet**:
```python
@asynccontextmanager
async def async_transaction(engine: AsyncEngine) -> Any:
    handler = DatabaseLockRetry(max_retries=5, base_delay=0.05, max_delay=2.0)
    async with _base_async_transaction(engine) as tx:
        orig_execute = tx.execute
        orig_executemany = tx.executemany

        async def _execute_with_retry(*args: Any, **kwargs: Any) -> Any:
            return await handler.execute_async(orig_execute, *args, **kwargs)

        tx.execute = _execute_with_retry  # type: ignore[method-assign]
        yield tx
```
- **Concrete failure scenario**: Under concurrent multi-process writes, SQLite raises `sqlite3.OperationalError: database is locked` on statement execution. `_base_async_transaction(engine)` already issued `BEGIN`. In SQLite and SQLAlchemy, once statement in transaction hits lock error, transaction enters failed/aborted state. Retrying `orig_execute` repeatedly *inside* same unrolled transaction context fails immediately with `OperationalError: cannot commit - no transaction is active` or retains stale lock state. Furthermore, combining `@_apply_db_lock_retries` decorator on `Database` methods with `async_transaction` creates double-retry storm.
- **Actionable remediation**: Apply retry logic outside outer transaction demarcation so whole `async with engine.begin()` block is re-attempted from scratch:
```python
@asynccontextmanager
async def async_transaction(engine: AsyncEngine) -> AsyncIterator[AsyncTx]:
    handler = DatabaseLockRetry(max_retries=5, base_delay=0.05, max_delay=2.0)
    async def _open_tx() -> AsyncIterator[AsyncTx]:
        async with _base_async_transaction(engine) as tx:
            yield tx
    # Retry entire transaction acquisition, not inner statement
    ...
```

---

#### Finding 3: Missing WAL mode and busy timeout in clinical and finance database engines
- **File path & line**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/clinical/db.py:21-39` and `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/finance/db.py:16-28`
- **Category**: `CODE_FRAGILITY`
- **Summary & code snippet**:
```python
# src/clinical/db.py:28-37
engine = create_engine(f"sqlite:///{Path(db_path)}", connect_args={"check_same_thread": False})

@event.listens_for(engine, "connect")
def _enable_foreign_keys(dbapi_connection, _record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON;")
    cursor.close()

# src/finance/db.py:24-27
return create_engine(f"sqlite:///{Path(db_path)}", connect_args={"check_same_thread": False})
```
- **Concrete failure scenario**: Core database engine (`src/db/engine.py:76-81`) enables `PRAGMA journal_mode = WAL`, `PRAGMA foreign_keys = ON`, and `PRAGMA busy_timeout = 5000`. However, `src/clinical/db.py` only sets foreign keys and leaves journal mode in default rollback journal mode (`DELETE`) with 0ms busy timeout. `src/finance/db.py` sets neither foreign keys nor WAL nor busy timeout. Any concurrent read while background task writes raises instant `sqlite3.OperationalError: database is locked`.
- **Actionable remediation**: Reuse unified `src.db.engine._configure_sqlite_connection` connect listener across all engine builders, or attach identical PRAGMAs (`WAL`, `foreign_keys = ON`, `busy_timeout = 5000`) to connection events in `clinical/db.py` and `finance/db.py`.

---

#### Finding 4: Missing application lifespan disposal for Database and ClinicalDatabase engines
- **File path & line**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/app.py:1145, 1173-1187`
- **Category**: `CODE_FRAGILITY`
- **Summary & code snippet**:
```python
app_instance = FastAPI(title="Whisker Core", version="0.1.0")
...
app_instance.state.db = Database(resolved_path)
app_instance.state.supervisor = OficinaSupervisor(app_instance.state.db)
clinical_db_path = os.environ.get("WHISKER_CLINICAL_DB_PATH", "whisker_clinical.db")
app_instance.state.clinical_service = ClinicalService(ClinicalDatabase(clinical_db_path))
```
- **Concrete failure scenario**: `app_instance` instantiates `Database` and `ClinicalDatabase` without FastAPI `lifespan` context manager. On worker reload, SIGTERM, or test teardown, underlying async engines (`app_instance.state.db._engine` and `clinical_service.db._engine`) are never awaited via `.dispose()`. Lingers open file descriptors and active file locks on SQLite databases in multi-worker Uvicorn setups.
- **Actionable remediation**: Add async lifespan context manager to `app_instance`:
```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    if hasattr(app.state, "db"):
        await app.state.db.close()
    if hasattr(app.state, "clinical_service"):
        app.state.clinical_service.db.close()

app_instance = FastAPI(title="Whisker Core", version="0.1.0", lifespan=lifespan)
```

---

#### Finding 5: Shared unmanaged sqlite3 connection in Career Jobs repository
- **File path & line**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/career/jobs.py:773-786`
- **Category**: `CODE_FRAGILITY`
- **Summary & code snippet**:
```python
class JobRepository:
    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()
```
- **Concrete failure scenario**: `check_same_thread=False` allows multiple concurrent threads to share single underlying `sqlite3.Connection` without mutex locking. When two background threads run queries or execute `conn.commit()` simultaneously, SQLite C library throws `sqlite3.ProgrammingError: SQLite objects created in a thread can only be used in that same thread` or causes internal cursor corruption. Also lacks WAL mode, busy timeout, and directory creation for non-memory files.
- **Actionable remediation**: Guard connection usage with `threading.Lock()` or switch to per-operation connections / context manager, enable `PRAGMA busy_timeout = 5000` and `PRAGMA journal_mode = WAL`.

---

#### Finding 6: Missing engine disposal on WhiskerLedger LexicalStore
- **File path & line**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/whiskerledger/src/whiskerledger/storage.py:74-82`
- **Category**: `CODE_FRAGILITY`
- **Summary & code snippet**:
```python
def __init__(self, path: Path) -> None:
    self.path = path
    self.path.parent.mkdir(parents=True, exist_ok=True)
    self._engine: AsyncEngine = create_async_engine(
        f"sqlite+aiosqlite:///{path}",
        poolclass=NullPool,
        connect_args={"timeout": 30},
    )
    _run(self.a_initialise())
```
- **Concrete failure scenario**: `LexicalStore` creates `AsyncEngine` with `NullPool`, but provides no `close()` or `dispose()` method. When `whiskerledger` service stops or runs in test suites, `self._engine.dispose()` is never called, leaving `aiosqlite` worker threads dangling.
- **Actionable remediation**: Implement `async def a_close(self) -> None:` calling `await self._engine.dispose()` and invoke it inside `src/whiskerledger/main.py:lifespan`.

---

#### Finding 7: Alembic schema drift between migration DDL and SQLModel table definition
- **File path & line**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/alembic/versions/4e9a7b1c2d3f_supervisor_tasks.py:28-29` vs `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/db/tables.py:138-139`
- **Category**: `CODE_FRAGILITY`
- **Summary & code snippet**:
```python
# alembic/versions/4e9a7b1c2d3f_supervisor_tasks.py:28-29
sa.Column("dependencies", sa.Text(), server_default="[]", nullable=False),
sa.Column("verification_report", sa.Text(), nullable=True),

# src/db/tables.py:138-139
dependencies: str = Field(default="[]", sa_column_kwargs={"server_default": "[]"})
verification_report: str | None = None
```
- **Concrete failure scenario**: Migration creates columns with `sa.Text()`, but SQLModel default for `str` type annotation is `AutoString()` (`VARCHAR`). Running `alembic check` fails with `AutogenerateDiffsDetected: Detected type change from TEXT() to AutoString() on 'supervisor_tasks.dependencies' and 'supervisor_tasks.verification_report'`.
- **Actionable remediation**: Explicitly define `sa_type=Text` or `sa_column=Column(Text, ...)` in `SupervisorTaskRow` fields in `src/db/tables.py` to match migration contract.

---

#### Finding 8: Missing index on queried sort column `chat_sessions.updated_at`
- **File path & line**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/db/tables.py:28` and `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/core/database.py:251`
- **Category**: `CODE_FRAGILITY`
- **Summary & code snippet**:
```python
# src/db/tables.py:28
updated_at: str

# src/core/database.py:251
res = await tx.execute("SELECT session_id, title, created_at, updated_at FROM chat_sessions ORDER BY updated_at DESC")
```
- **Concrete failure scenario**: Query lists chat sessions ordered by `updated_at DESC`. `chat_sessions.session_id` is indexed as primary key, but `updated_at` has no index in SQLModel table definition or Alembic migration. Under load with thousands of chat turns, every session list request performs full table scan and in-memory sort.
- **Actionable remediation**: Add `index=True` to `updated_at` on `ChatSessionRow` in `src/db/tables.py` and generate index migration: `ix_chat_sessions_updated_at`.

---

#### Finding 9: Core engine connection pooling and event loop isolation
- **File path & line**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/db/engine.py:103-140`
- **Category**: `PASS`
- **Summary & code snippet**:
```python
async_url = ASYNC_SQLITE_PREFIX + url[len(SQLITE_PREFIX) :]
engine = create_async_engine(
    async_url, poolclass=NullPool, connect_args={"timeout": 30}
)
event.listen(engine.sync_engine, "connect", _configure_sqlite_connection)
```
- **Verification**: SQLite engine properly specifies `poolclass=NullPool`, preventing `aiosqlite` connection reuse across distinct asyncio event loops. Connection timeout set to 30s. Connect event listener rigorously configures `PRAGMA journal_mode = WAL`, `PRAGMA foreign_keys = ON`, and `PRAGMA busy_timeout = 5000`.

---

#### Finding 10: Alembic migration reversibility and foreign key cascade rules
- **File path & line**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/alembic/versions/` and `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/clinical/tables.py:50-52, 110-114, 131-133`
- **Category**: `PASS`
- **Summary & code snippet**:
```python
# src/clinical/tables.py:110-114
appointment_id: str = Field(foreign_key="clinical_appointments.appointment_id", ondelete="CASCADE", index=True)
# src/clinical/tables.py:131-133
card_id: str = Field(foreign_key="review_cards.card_id", ondelete="CASCADE", index=True)
```
- **Verification**: All migrations implement symmetric, non-empty `downgrade()` steps with table dropping in reverse dependency order. Foreign keys explicitly specify `ondelete="CASCADE"` or `ondelete="SET NULL"` and index referencing columns, preventing orphaned records and table scans on child lookups.

---

### 3. Immediate Next Step (< 2 minutes)
Run command to delete rogue `sqlite:` artifact:
```bash
rm -rf "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/sqlite:"
```

---

## 8. Squad 7: Subsystem Integration & Stub Detection

# Squad 7: Subsystem Integration & Stub Detection Audit Report

An exhaustive audit was executed across all six target subsystems (`src/foldher/`, `src/security/`, `src/whiskerledger/`, JDexer (`41.29 JDexer/` and `src/sync/notes.py`), Desktop (`desktop/`, `scripts/desktop/`), and Fleet (`deploy/ansible/`, `scripts/infra/`)). The audit inspected code paths for fake passes, empty/stub implementations, unhandled TODO/FIXME markers, dead mock dependencies, unhandled exceptions/`NotImplementedError` raises, and unimplemented CLI/API endpoints.

---

### Finding 1: Unimplemented Automatic Btrfs Snapshot Rollback Trap
- **File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/ansible/backup_hook.sh:38-44`
- **Category**: `SAFETY_HAZARD`
- **Summary & Code Snippet**:
```bash
rollback_snapshot() {
  log_error "Command failed during state mutation. Initiating automatic Btrfs snapshot rollback..."
  if [[ -d "$SNAPSHOT_PATH" ]]; then
    log_info "Rolling back state using prior snapshot: ${SNAPSHOT_PATH}"
  fi
}
trap rollback_snapshot ERR
```
- **Concrete Failure Scenario**: During execution of an Ansible playbook mutating the root filesystem, a fatal task failure triggers the `ERR` trap. While `backup_hook.sh` logs that automatic rollback is initiating, the function contains no actual `btrfs subvolume` restore command. The shell exits without reverting changes, leaving the host in a corrupted, half-mutated state while operators are misled by the logs into assuming a rollback occurred.
- **Actionable Remediation**: Replace the logging stub with an active Btrfs rollback mechanism, such as resetting the default subvolume or restoring the snapshot via `btrfs subvolume set-default` / atomic directory replacement, and enforce an explicit non-zero exit code.

---

### Finding 2: Fabricated Mock Agent Telemetry in Production Path
- **File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/desktop/src/main/orca-supervisor.js:137-149`
- **Category**: `FRICTIONFUL_UX`
- **Summary & Code Snippet**:
```javascript
// Default telemetry structure when standalone or between dispatches
return [
  {
    id: 'agent-06-whisker-desktop',
    name: 'WhiskerDesktop Scaffold & Shell',
    model: 'lyra-gemini-premium',
    state: 'running',
    targetWorkspace: 'WS 3',
    task: 'DESK-01A WhiskerDesktop Castlabs Shell',
  },
];
```
- **Concrete Failure Scenario**: When Orca CLI is absent, uninstalled, or between active dispatch tasks, `getSupervisionTelemetry()` returns a fabricated mock agent with `state: 'running'` and `model: 'lyra-gemini-premium'`. The frontend telemetry view displays an active agent executing on Workspace 3 even though no agent process exists.
- **Actionable Remediation**: Return an empty array `[]` or a telemetry object indicating `{ orca_available: false, agents: [] }` when standalone, rather than synthesizing mock running agent processes.

---

### Finding 3: Unconditional "Running" Status Assignment on Unverified IDE Server Port
- **File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/desktop/src/main/ide-server.js:174-175`
- **Category**: `CODE_FRAGILITY`
- **Summary & Code Snippet**:
```javascript
// Poll until port responds or timeout
await this.waitForPort(this.host, this.port, 5000);
this.status = 'running';
```
- **Concrete Failure Scenario**: If `openvscode-server` crashes during startup or fails to bind to the requested port within 5000ms, `this.waitForPort()` returns `false`. Because the boolean return value is ignored, `this.status` is unconditionally set to `'running'`, and the frontend displays a blank or broken iframe connection error instead of reporting an initialization failure.
- **Actionable Remediation**: Check the return value: `const bound = await this.waitForPort(this.host, this.port, 5000); if (!bound) { this.status = 'failed'; throw new Error(`IDE server failed to bind to ${this.host}:${this.port} within timeout`); }`.

---

### Finding 4: Silent Failure to Parse YAML Templates via `json.loads`
- **File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/foldher/cli.py:48-54`
- **Category**: `CODE_FRAGILITY`
- **Summary & Code Snippet**:
```python
candidate_files = (
    list(root.rglob("*.json"))
    + list(root.rglob("*.yaml"))
    + list(root.rglob("*.yml"))
)
# ...
try:
    data = json.loads(content)
except (OSError, json.JSONDecodeError, KeyError, ValueError):
    pass
```
- **Concrete Failure Scenario**: `cli.py` searches for candidate templates matching `.json`, `.yaml`, and `.yml`. However, it attempts to parse all candidates exclusively with `json.loads()`. Any valid YAML template containing comments or YAML-specific syntax fails JSON parsing and is silently discarded by `pass`, making YAML-based FoldHer templates invisible to the CLI template indexer.
- **Actionable Remediation**: Branch by extension or parse with `yaml.safe_load(content)` (which natively parses both JSON and YAML) to correctly support YAML templates.

---

### Finding 5: CLI Answers File Option Rejects Valid YAML Input
- **File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/foldher/cli.py:287`
- **Category**: `FRICTIONFUL_UX`
- **Summary & Code Snippet**:
```python
answers.update(json.loads(a_path.read_text(encoding="utf-8")))
```
- **Concrete Failure Scenario**: The `--answers-file` CLI argument documentation states it accepts JSON or YAML answers files. However, line 287 reads the file directly into `json.loads()`. Passing a standard `.yaml` file causes an unhandled `json.JSONDecodeError` crash.
- **Actionable Remediation**: Replace `json.loads(...)` with `yaml.safe_load(...)` to honor the multi-format CLI contract.

---

### Finding 6: Silent Suppression of Parity Drift and State Enforcement in Ansible
- **File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/ansible/roles/workstation_parity/tasks/main.yaml:44,51`
- **Category**: `CODE_FRAGILITY`
- **Summary & Code Snippet**:
```yaml
- name: Check chezmoi dotfile status and drift (FLEET-004, FLEET-010)
  ansible.builtin.shell:
    cmd: "chezmoi status || true"
  register: chezmoi_drift_output
  changed_when: false
  become: false

- name: Apply chezmoi dotfile state reconciliation (FLEET-010)
  ansible.builtin.shell:
    cmd: "chezmoi apply --force || true"
  register: chezmoi_apply_output
  changed_when: chezmoi_apply_output.stdout != ""
  become: false
```
- **Concrete Failure Scenario**: The use of `|| true` suppresses all non-zero exit codes. If chezmoi encounters corrupted dotfile templates, authentication errors, or disk permission denials, the task registers success. Ansible reports a green run, concealing parity drift and preventing operators from discovering failed dotfile synchronization.
- **Actionable Remediation**: Remove `|| true`. Use `failed_when` clauses to define expected non-zero conditions or evaluate `chezmoi_apply_output.rc` explicitly.

---

### Finding 7: Parallel Lane Authoring Stub Bypasses P01 Configuration Validation
- **File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer/jdexer/migrate/validator.py:88-100`
- **Category**: `CODE_FRAGILITY`
- **Summary & Code Snippet**:
```python
try:
    from jdexer.models.config import load_p01_config

    _, cfg_diags = load_p01_config(canonical)
    for cd in cfg_diags:
        if cd.severity.value == "error":
            res.integrity_errors.append(f"P01Config error: {cd.code} - {cd.message}")
            res.valid = False
except ImportError:
    pass  # P01Config is being authored by parallel lane
```
- **Concrete Failure Scenario**: The migration validator includes a fallback stub left behind during parallel lane development (`except ImportError: pass`). If `load_p01_config` cannot be imported due to syntax regressions or broken package references, the entire validation step is silently skipped with `pass`, and an invalid P01 configuration is marked as valid.
- **Actionable Remediation**: Remove the `except ImportError: pass` block and let `load_p01_config` be imported as a mandatory dependency.

---

### Finding 8: False Reporting of Directory Tree Pruning on Filesystem Failures
- **File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer/jdaml/tree.py:76-87`
- **Category**: `CODE_FRAGILITY`
- **Summary & Code Snippet**:
```python
if self.is_prunable(cur_path):
    pruned.append(cur_path)
    if not dry_run:
        try:
            for item in cur_path.iterdir():
                if item.is_file():
                    item.unlink()
            cur_path.rmdir()
        except OSError:
            pass
```
- **Concrete Failure Scenario**: `cur_path` is appended to the `pruned` return list before attempting file deletion and directory removal. If `cur_path.rmdir()` fails with `OSError` (e.g. read-only permissions, non-empty directory with hidden subdirectories), `except OSError: pass` swallows the exception. `tree.prune()` returns the path as successfully pruned despite it remaining on the filesystem.
- **Actionable Remediation**: Append `cur_path` to `pruned` only after `cur_path.rmdir()` completes successfully, or record deletion failures.

---

### Finding 9: Defensive Output Contract Enforcement Using `NotImplementedError`
- **File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/security/pentester.py:67-71`
- **Category**: `PASS`
- **Summary & Code Snippet**:
```python
def save_to_sqlite(self, *args: Any, **kwargs: Any) -> None:
    """Explicitly refuse and block any attempts to write findings to SQLite."""
    raise NotImplementedError(
        "CRITICAL OUTPUT CONTRACT VIOLATION: P01.9029.11 PenTester is strictly forbidden from writing findings to SQLite databases. Findings must write to stdout or Markdown reports."
    )
```
- **Concrete Failure Scenario**: This is not an unfinished method stub; it is an explicit defensive barrier enforcing the P01.9029.11 architectural invariant prohibiting penetration testing findings from persisting into SQLite databases.
- **Actionable Remediation**: Verified as intentional behavior (`PASS`). Optionally substitute `NotImplementedError` with a domain exception (such as `SecurityPolicyViolationError`) to distinguish defensive refusals from unimplemented stubs.

---

### Finding 10: Broad Exception Catching Masks Vault CLI Failures
- **File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/security/secrets.py:135-136,147-148`
- **Category**: `CODE_FRAGILITY`
- **Summary & Code Snippet**:
```python
except (subprocess.SubprocessError, OSError, KeyError, ValueError):
    pass
```
- **Concrete Failure Scenario**: When querying `rbw get <item>`, operational errors (e.g., locked Bitwarden vault, missing session key, expired login) trigger `subprocess.CalledProcessError` which is silently discarded by `pass`. The secrets manager immediately falls back to the offline cache without logging why live retrieval failed, preventing debugging of vault connectivity.
- **Actionable Remediation**: Add debug logging inside the `except` block (e.g. `logger.debug("Live secret retrieval via rbw failed: %s", exc)`) prior to falling back to offline cache.

---

### Finding 11: Missing Metadata Table Check During Database Inspection
- **File**: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/whiskerledger/src/whiskerledger/storage.py:153-157`
- **Category**: `PASS`
- **Summary & Code Snippet**:
```python
try:
    cur.execute("SELECT key, value FROM _whiskerledger_meta")
    for row in cur.fetchall():
        meta[row[0]] = row[1]
except sqlite3.OperationalError:
    pass
```
- **Concrete Failure Scenario**: Verified backward-compatibility handler for pre-migration SQLite databases lacking the `_whiskerledger_meta` schema table.
- **Actionable Remediation**: Verified as standard schema backward-compatibility check (`PASS`).

---

### Summary of Subsystem Audit Results
- Total subsystems audited: 6 (`src/foldher/`, `src/security/`, `src/whiskerledger/`, JDexer, `desktop/`, `deploy/ansible/`)
- Total items identified: 11
- Distribution:
  - `SAFETY_HAZARD`: 1 (Finding 1: Ansible rollback no-op trap in `backup_hook.sh`)
  - `CODE_FRAGILITY`: 6 (Findings 3, 4, 6, 7, 8, 10)
  - `FRICTIONFUL_UX`: 2 (Findings 2, 5)
  - `PASS`: 2 (Findings 9, 11)

---

## 9. Squad 8: Hardware & Workstation Parity Safety

1. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/komodo-mongo-prune.sh:10`
Category: `CRITICAL_PII_LEAK`
Summary & code snippet:
Plaintext MongoDB administrative password committed directly in repo script.
```bash
MONGO_PASS="recycler finch chowtime acetone daily crisply stress"
```
Concrete failure scenario:
Anyone reading repo or process table (`ps aux` via `docker exec -p`) gains full admin access to production Komodo MongoDB cluster.
Actionable remediation step:
Delete credential from script immediately. Load via Docker secret or runtime environment variable `MONGO_PASS="${MONGO_PASS:-}"` sourced from protected `/etc/komodo/secrets.env` (chmod 600).

2. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/whisker-db-backup.sh:133`
Category: `CRITICAL_PII_LEAK`
Summary & code snippet:
Plaintext MongoDB administrative password passed inline in database dump command.
```bash
    docker exec "${KOMODO_MONGO_CONTAINER}" mongodump \
        -u admin -p "recycler finch chowtime acetone daily crisply stress" \
        --authenticationDatabase admin \
        --db komodo \
        --archive --gzip > "${BACKUP_DIR}/mongodb/komodo-mongo.archive.gz"
```
Concrete failure scenario:
Password logged to systemd journal and visible in system process table during backup run.
Actionable remediation step:
Pass password via temporary configuration file or Docker container internal environment variable rather than command line flags.

3. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/komodo-mongo-prune.sh:65`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Unchecked destructive Docker volume purge without confirmation or dry-run.
```bash
echo "[Docker] Purging dangling Docker volumes..."
docker volume prune -f
```
Concrete failure scenario:
If any stateful container (e.g. database, cache, or workspace) temporarily stopped during maintenance, its unreferenced volumes are permanently deleted without recovery.
Actionable remediation step:
Remove `docker volume prune -f` from automated cron maintenance script, or add `--filter` label guards and require interactive confirmation.

4. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/whisker-db-backup.sh:158-168`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Destructive `rm -rf` on unquoted glob array elements without path containment verification.
```bash
CURRENT_SETS=($(find "${BACKUP_ROOT}" -mindepth 1 -maxdepth 1 -type d ! -name "latest" | sort))
TOTAL_SETS="${#CURRENT_SETS[@]}"

if [ "${TOTAL_SETS}" -gt "${RETENTION_SETS}" ]; then
    EXCESS=$((TOTAL_SETS - RETENTION_SETS))
    echo "[Retention] Total sets: ${TOTAL_SETS}, pruning ${EXCESS} older set(s)..."
    for ((i=0; i<EXCESS; i++)); do
        OLD_SET="${CURRENT_SETS[$i]}"
        echo "[Retention] Pruning old dump set: ${OLD_SET}"
        rm -rf "${OLD_SET}"
    done
```
Concrete failure scenario:
If `BACKUP_ROOT` path contains spaces or resolves empty, word splitting breaks directory names into separate path fragments. `rm -rf` executes against arbitrary or parent directories.
Actionable remediation step:
Read find results with null delimiter (`readarray -d ''`) and assert each `OLD_SET` matches expected regex `^${BACKUP_ROOT}/[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{2}-[0-9]{2}-[0-9]{2}$` before removing.

5. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/ansible/roles/workstation_parity/tasks/main.yaml:50`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Destructive dotfile force-apply without diff inspection or error trapping.
```yaml
- name: Apply chezmoi dotfile state reconciliation (FLEET-010)
  ansible.builtin.shell:
    cmd: "chezmoi apply --force || true"
  register: chezmoi_apply_output
  changed_when: chezmoi_apply_output.stdout != ""
  become: false
```
Concrete failure scenario:
Silently overwrites uncommitted local configuration changes on workstations 200/204. `|| true` swallows execution errors.
Actionable remediation step:
Replace `chezmoi apply --force` with `chezmoi diff` check task; require operator prompt or explicit tag before applying mutations.

6. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/whiskerledger/scripts/export_standalone.sh:66`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Unchecked `rsync --delete` executed against arbitrary destination target directory.
```bash
rsync -a --delete "${EXCLUDES[@]}" "${PACKAGE_DIR}/" "${DEST_DIR}/"
```
Concrete failure scenario:
If caller passes wrong destination directory (e.g. `$HOME` or repo root), `rsync --delete` wipes all existing files in target without confirmation or dry-run.
Actionable remediation step:
Add `--dry-run` flag support and check that `DEST_DIR` is either empty or contains a dedicated marker file (e.g. `.whiskerledger-target`) before syncing with `--delete`.

7. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/scripts/infra/migrate_omv_storage.sh:69-70`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Non-deterministic secondary mount detection and silent fallback to root filesystem.
```bash
TARGET_MOUNT="${TARGET_MOUNT:-$(find /srv -maxdepth 1 -name "dev-disk-by-uuid-*" 2>/dev/null | head -n 1)}"
TARGET_ROOT="${TARGET_ROOT:-${TARGET_MOUNT:-/srv/dev-disk-by-uuid-secondary}/services/whisker/data}"
```
Concrete failure scenario:
If multiple disks attached, `head -n 1` picks arbitrary volume based on readdir order. If no disk mounted, warns but creates target directory on root filesystem `/srv`, migrating bulk data into root NVMe.
Actionable remediation step:
Enforce explicit UUID or label match. Abort with exit code 1 if `TARGET_MOUNT` is empty or not an active mountpoint according to `findmnt`.

8. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/scripts/infra/migrate_omv_storage.sh:187-214`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Container shutdown without failure trap or automatic rollback on sync abort.
```bash
docker compose -f "${COMPOSE_FILE}" stop "${SELECTED_SERVICES[@]}"
```
Concrete failure scenario:
If script fails during Phase 4 (rsync error or disk full), containers stay stopped indefinitely because script lacks `trap ... ERR/EXIT` restart handler.
Actionable remediation step:
Register exit trap `trap 'docker compose -f "${COMPOSE_FILE}" up -d' ERR` to restore container services if data synchronization fails.

9. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/whisker-db-backup.sh:12`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Missing pre-flight mount check for secondary backup storage.
```bash
BACKUP_ROOT="${BACKUP_ROOT:-/export/1tb-hdd-1/backups/whisker-db-backup}"
```
Concrete failure scenario:
If secondary 1TB HDD is unmounted, script creates `/export/1tb-hdd-1/...` on root partition, filling root NVMe filesystem with uncompressed SQL dumps.
Actionable remediation step:
Add pre-flight check: `findmnt -T "${BACKUP_ROOT}" >/dev/null || { echo "Backup target mount missing" >&2; exit 1; }`.

10. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/komodo-mongo-prune.sh:44`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Missing directory existence pre-flight check before running disk usage query.
```bash
DATA_DIR="/var/lib/docker/volumes/08000_komodo_mongo-data/_data"
CURRENT_SIZE_BYTES=$(du -sb "${DATA_DIR}" | cut -f1)
```
Concrete failure scenario:
If volume driver path differs or data directory unmounted, `du -sb` fails, causing immediate termination under `set -e` before running required pruning commands.
Actionable remediation step:
Add guard: `[[ -d "${DATA_DIR}" ]] || { echo "Data dir ${DATA_DIR} missing" >&2; exit 1; }`.

11. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/ansible/backup_hook.sh:38-44`
Category: `CODE_FRAGILITY`
Summary & code snippet:
No-op snapshot rollback handler that logs message without performing rollback.
```bash
rollback_snapshot() {
  log_error "Command failed during state mutation. Initiating automatic Btrfs snapshot rollback..."
  if [[ -d "$SNAPSHOT_PATH" ]]; then
    log_info "Rolling back state using prior snapshot: ${SNAPSHOT_PATH}"
  fi
}
trap rollback_snapshot ERR
```
Concrete failure scenario:
Operator assumes state was automatically restored on error; system remains in broken, partially mutated state.
Actionable remediation step:
Either implement true atomic rollback via `btrfs subvolume snapshot` replacement or explicitly log that manual intervention is required.

12. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/ansible/roles/preflight_snapshot/tasks/main.yaml:79-93`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Borg backup hook runs without checking if `borg` binary exists.
```yaml
    - name: Check if Borg repository is initialized
      ansible.builtin.command:
        cmd: "borg info {{ preflight_snapshot.borg_repo_dir }}"
```
Concrete failure scenario:
On non-Btrfs node lacking `borg`, task fails, rescue triggers zero-prompt abort, and playbook blocks completely.
Actionable remediation step:
Add package installation task or `ansible.builtin.stat` check ensuring `borg` is present before invoking borg commands.

13. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/backup/restic-backup.sh:80`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Inverted conditional logic in error message.
```bash
  elif [[ "$target_mode" == "mesh" ]]; then
    echo "target 'mesh' requested but RESTIC_MESH_TARGET is set" >&2
    exit 2
  fi
```
Concrete failure scenario:
Confuses operator during configuration debugging by claiming variable is set when it is unset.
Actionable remediation step:
Change error message to `RESTIC_MESH_TARGET is unset`.

14. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/backup/restic-backup.sh:113`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Unbounded hashing across entire source tree without concurrency limits or empty-input guard.
```bash
find "$src" -type f -print0 | sort -z | xargs -0 sha256sum > "${MANIFEST_DIR}/${name}.sha256.tmp"
```
Concrete failure scenario:
If `$src` contains zero files, `xargs` hangs waiting on stdin. If `$src` is large (hundreds of gigabytes), SHA-256 calculation pegs CPU/disk for hours without lock or timeout.
Actionable remediation step:
Pass `-r` (`--no-run-if-empty`) to `xargs` and implement incremental manifest generation.

15. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/backup/restic-canary.sh:82`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Unvalidated `rm -rf "$tmp"` in EXIT trap.
```bash
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
```
Concrete failure scenario:
If `mktemp -d` fails or `$tmp` is unset, `rm -rf ""` can cause catastrophic deletion depending on shell context.
Actionable remediation step:
Use explicit validation: `trap '[[ -n "${tmp:-}" && -d "${tmp}" ]] && rm -rf "${tmp}"' EXIT`.

16. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/backup/restic-canary.sh:91`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Unchecked `sha256sum` subshell aborts canary before reporting error details.
```bash
got="$(sha256sum "$tmp/out$path" | cut -c1-64)"
```
Concrete failure scenario:
If single file fails to restore, `sha256sum` exits non-zero; `set -e` aborts script immediately without logging the failed file path.
Actionable remediation step:
Guard file check: `if [[ -f "$tmp/out$path" ]]; then got=...; else echo "MISSING FILE: $path"; fail=1; fi`.

17. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/scripts/audio/phone_mic_bridge.sh:14`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Background process spawned without PID tracking or exit cleanup.
```bash
pw-loopback -n phone_mic_loop --capture-props="media.class=Audio/Sink node.name=phone_mic node.description=PhoneMic" --playback-props="media.class=Audio/Source node.name=phone_mic_src node.description=PhoneMicSource" &
```
Concrete failure scenario:
If script killed or restarted, orphaned `pw-loopback` processes accumulate, locking audio sink resources.
Actionable remediation step:
Store PID (`LOOP_PID=$!`) and register `trap 'kill "${LOOP_PID}" 2>/dev/null || true' EXIT`.

18. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/scripts/desktop/scratchpad_toggle.sh:12`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Shared static `/tmp` state file path vulnerable to symlink and race attacks (CWE-377).
```bash
STATE_FILE="/tmp/whiskertalk_scratchpad_prev_win.state"
```
Concrete failure scenario:
Malicious local user creates symlink from `/tmp/whiskertalk_scratchpad_prev_win.state` to target file; script overwrites target with window ID.
Actionable remediation step:
Use `$XDG_RUNTIME_DIR/whiskertalk_scratchpad.state` or `mktemp`.

19. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/whisker-db-backup.sh:62-75`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Hardcoded machine-specific and user file paths breaking workstation parity.
```bash
VW_SRC="/root/P01 Lyra Personal/20-29 Sysadmin/21 Devices/21.030 ckn-omv-main/20-29 Services/29 List of Services/08005 Vaultwarden/80-89 File System/87 File System Config/87.11 data/db.sqlite3"
OW_SRC="/root/P01 Lyra Personal/20-29 Sysadmin/21 Devices/21.030 ckn-omv-main/20-29 Services/29 List of Services/08019 open-webui/28 Service Files/28.11 data/webui.db"
```
Concrete failure scenario:
Script crashes if executed on any node other than 030 or if username/directory tree differs.
Actionable remediation step:
Parameterize source paths via environment configuration file `/etc/whisker/backup-sources.env`.

20. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/phone-mic.service:9-11`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Hardcoded personal repo paths and static phone IP address.
```ini
ExecStartPre=/usr/bin/env bash "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/phone-mic-setup.sh"
ExecStartPre=-/usr/bin/adb connect 10.0.0.206:5555
ExecStart=/usr/bin/scrcpy --serial=10.0.0.206:5555 --no-video --no-control --no-window --audio-source=mic
```
Concrete failure scenario:
Fails on laptop 200, cyberdeck 212, or if phone DHCP assigns different IP or path checked out elsewhere.
Actionable remediation step:
Use standard binary path `/usr/local/bin/phone-mic-setup.sh` and resolve phone via mDNS or environment variable `PHONE_ADB_ENDPOINT`.

21. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/scripts/audio/phone_mic_bridge.sh:4-5`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Hardcoded mDNS hostname and fallback IP address.
```bash
PHONE_HOST="tapas-aoi-neko.local"
FALLBACK_IP="10.0.0.206"
```
Concrete failure scenario:
Breaks generic-by-default rule; fails on network changes or secondary nodes.
Actionable remediation step:
Load network target from generic environment file `/etc/whisker/audio.env`.

22. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/scripts/audio/whisker-phone-mic.service:7`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Hardcoded personal system directory path in systemd user service.
```ini
ExecStart="%h/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/scripts/audio/phone_mic_bridge.sh"
```
Concrete failure scenario:
Service fails to start on any host without exact path match.
Actionable remediation step:
Install executable to `%h/.local/bin/whisker-phone-mic-bridge` and reference directly.

23. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/desktop/whisker.desktop:7,17,21,25`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Hardcoded personal filesystem paths in desktop entry specification.
```ini
Exec=bash -c "exec \"\$HOME/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/scripts/desktop/launch_app.sh\""
```
Concrete failure scenario:
Application launcher fails on laptop 200 or multi-user installations where repo is cloned under different path.
Actionable remediation step:
Reference `whisker-launch-app` installed into `PATH` (`~/.local/bin` or `/usr/local/bin`).

24. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/backup/whisker-backup-governor.service:10-14`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Hardcoded user credentials, X11 display, and `/opt/whisker` filesystem layout.
```ini
Environment=DISPLAY=:0
Environment=XAUTHORITY=/home/lyra/.Xauthority
WorkingDirectory=/opt/whisker
ExecStart=/opt/whisker/.venv/bin/python -m whisker.backup governor
```
Concrete failure scenario:
Crashes on headless servers, Wayland sessions, or non-`lyra` user environments.
Actionable remediation step:
Source runtime X parameters from active user session or run as user systemd service.

25. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/backup/whisker-backup-job.service:12,17`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Hardcoded `/opt/whisker` path and missing execution timeout.
```ini
ExecCondition=/opt/whisker/deploy/backup/backup-gate.sh
ExecStart=/bin/bash -c 'for pair in $BACKUP_SOURCES; do /opt/whisker/deploy/backup/restic-backup.sh "${pair%%=*}" "${pair#*=}" || exit 1; done'
```
Concrete failure scenario:
Fails on non-standard installation directories. If remote SFTP connection hangs, systemd job hangs indefinitely.
Actionable remediation step:
Configure `TimeoutStartSec=14400` and pass paths via environment variables.

26. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/ansible/inventory/hosts.yaml:5-70`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Static hardcoded LAN IPs, ignored TLS certificates, and omission of parity targets (`P01.21.002`, `P01.21.205`, and Pi Zero 2W from parity roles).
```yaml
        cezanne-shiroi-neko:
          ansible_host: 10.0.0.204
        acer-shiroi-fukurou:
          ansible_winrm_server_cert_validation: ignore
```
Concrete failure scenario:
Ignores WinRM TLS validation. Omits cyberdeck Pi Zero 2W (`whiskerframe`) from parity enforcement playbooks. Missing routing definitions for nodes 002 and 205.
Actionable remediation step:
Remove `ignore` on WinRM certificate validation. Parameterize host inventory or resolve via NetBird DNS hostnames. Add Pi Zero 2W to parity roles with ARM64 task variants.

27. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/ansible/inventory/group_vars/all.yaml:30`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Hardcoded personal domain in generic Ansible group variables.
```yaml
netbird_management_url: "https://netbird.lyra-on.top"
```
Concrete failure scenario:
Breaks generic-by-default rule across external test nodes or non-Lyra environments.
Actionable remediation step:
Move personal domain to private host overlay `host_vars/` or `.env.yaml`.

28. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/firewall/003-allowlist.nft:12`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Hardcoded internal IP subnets in checked-in firewall definition.
```nft
elements = { 100.86.0.0/16, 10.0.0.0/24 }
```
Concrete failure scenario:
Leaks private topology. Breaks firewall rules if deployed on nodes with different subnet allocations.
Actionable remediation step:
Define allowlist elements via template variables or `/etc/nftables/subnets.nft` include.

29. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/firewall/015-allowlist.nft:27` & `030-allowlist.nft:18`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Hardcoded network interface names `eth0` and `ens18` in packet filtering rules.
```nft
iifname "eth0" tcp dport { 22, 2222, 8000, 8120, 9120, 139, 445, 2049, 111 } drop
iifname "ens18" ip saddr != @allowlist_v4 tcp dport { 22, 2222, 8120, 139, 445, 2049, 111 } drop
```
Concrete failure scenario:
If network card renamed (e.g. `enp3s0`, `en0`), drop rules do not match; ports exposed to public traffic.
Actionable remediation step:
Match on interface groups or omit `iifname` to filter on all incoming traffic by default.

30. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/firewall/apply-with-rollback.sh:14`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Shell script uses `set -eu` without `pipefail`.
```sh
set -eu
```
Concrete failure scenario:
If pipeline fails in future health-check commands, script masks intermediate failures.
Actionable remediation step:
Use `set -eu` and avoid uncaptured pipes, or switch to `#!/usr/bin/env bash` with `set -euo pipefail`.

31. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/firewall/apply-with-rollback.sh:41`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Hardcoded binary path `/usr/sbin/nft` in `systemd-run` command.
```sh
systemd-run --on-active=60 --unit=fw-rollback /usr/sbin/nft -f "$FW_GOOD"
```
Concrete failure scenario:
Fails on distributions where `nft` is located in `/usr/bin/nft` or `/sbin/nft`.
Actionable remediation step:
Resolve binary path dynamically: `NFT_BIN="$(command -v nft)"`.

32. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/ansible/roles/docker_ce/tasks/main.yaml:14-29`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Contradictory assert task aborts playbook before package removal task can execute.
```yaml
- name: Assert Fedora upstream moby-engine is NOT installed
  ansible.builtin.assert:
    that:
      - moby_engine_check.rc != 0
    fail_msg: "CRITICAL: Fedora upstream moby-engine detected on host... Aborting."
  when:
    - ansible_facts["os_family"] == 'RedHat'
    - moby_engine_guard_strict | default(true) | bool

- name: Ensure Fedora upstream moby-engine package is absent
  ansible.builtin.dnf:
    name: moby-engine
    state: absent
  when: ansible_facts["os_family"] == 'RedHat'
```
Concrete failure scenario:
If `moby-engine` is present on a workstation, the assertion aborts immediately; the subsequent cleanup task `Ensure Fedora upstream moby-engine package is absent` never runs.
Actionable remediation step:
Remove the abort assertion or place it after the `dnf: state: absent` task to verify removal success.

33. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/ansible/roles/docker_ce/tasks/main.yaml:1-65`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Role completely omits Debian/Ubuntu implementation tasks.
```yaml
- name: Install official Docker CE packages on Fedora
  ansible.builtin.dnf:
    name: "{{ docker_ce_packages_fedora }}"
    state: present
  when: ansible_facts["os_family"] == 'RedHat'
```
Concrete failure scenario:
Running `docker_ce` role on Debian hosts (cyberdeck Pi Zero 2W `whiskerframe` or `ckn-omv-main`) executes no package installations, leaving Docker unconfigured.
Actionable remediation step:
Add Debian apt tasks utilizing official Docker Debian repo and `docker_prerequisites_debian` from `group_vars/all.yaml`.

34. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/ansible/roles/docker_ce/tasks/main.yaml:64`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Silencing errors on Docker service startup.
```yaml
- name: Enable and start Docker systemd service
  ansible.builtin.systemd:
    name: docker
    state: started
    enabled: true
  ignore_errors: true
```
Concrete failure scenario:
If Docker daemon fails to start (e.g. config error or conflict), Ansible continues execution silently, causing subsequent container deployments to fail cryptically.
Actionable remediation step:
Remove `ignore_errors: true`.

35. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/ansible/roles/workstation_parity/tasks/main.yaml:18,29`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Piping unauthenticated curl scripts directly into root shell without hash verification.
```yaml
cmd: "curl --proto '=https' --tlsv1.2 -sSf https://just.systems/install.sh | bash -s -- --to /usr/local/bin"
cmd: "curl -LsSf https://astral.sh/uv/install.sh | env CARGO_HOME=/usr/local sh"
```
Concrete failure scenario:
Man-in-the-middle or upstream CDN compromise executes arbitrary root commands on workstations.
Actionable remediation step:
Pin release archive versions with explicit SHA-256 checksum verification before extraction.

36. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/ansible/roles/workstation_parity/tasks/main.yaml:35`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Hardcoded `/home/` path assumption in user systemd configuration directory task.
```yaml
path: "/home/{{ ansible_user | default('lyra') }}/.config/systemd/user"
```
Concrete failure scenario:
Fails on systems with non-standard home directory paths (e.g. `/root` or `/var/home`).
Actionable remediation step:
Use Ansible fact `{{ ansible_env.HOME }}/.config/systemd/user` or `getent passwd`.

37. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/ansible/roles/workstation_parity/tasks/main.yaml:64-84`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Multi-host drift audit task overwrites single output report file.
```yaml
- name: Generate Markdown drift audit report (FLEET-014)
  ansible.builtin.copy:
    dest: "{{ playbook_dir }}/../../docs/dev/ai/audit/fleet-drift-latest.md"
```
Concrete failure scenario:
When playbook runs across both 204 and 200, the second host overwrites `fleet-drift-latest.md`, losing all audit findings from the first host.
Actionable remediation step:
Append host results to report or write host-specific reports `fleet-drift-{{ inventory_hostname }}.md`.

38. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/ansible/roles/common/tasks/main.yaml:31-32`
Category: `SAFETY_HAZARD`
Summary & code snippet:
Overly permissive `0666` permissions applied globally to all serial and ACM devices.
```udev
KERNEL=="ttyUSB*", MODE="0666", GROUP="dialout"
KERNEL=="ttyACM*", MODE="0666", GROUP="dialout"
```
Concrete failure scenario:
Any unprivileged user or rogue local process can intercept, read, or inject commands into connected hardware microcontrollers and modems.
Actionable remediation step:
Enforce `MODE="0660"` with `GROUP="dialout"` and grant access by adding authorized users to `dialout` group.

39. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/compose.yaml:327-328`
Category: `CODE_FRAGILITY`
Summary & code snippet:
`whisker-supervisor` completely network-isolated from core API backend.
```yaml
  whisker-supervisor:
    networks:
      - whisker-net
```
Concrete failure scenario:
Supervisor is placed exclusively on internal `whisker-net` with no other containers; `whisker-api` is attached to `whisker-web` and `whisker-internal`. Supervisor cannot communicate with API service.
Actionable remediation step:
Attach `whisker-supervisor` to `whisker-internal` or add `whisker-api` to `whisker-net`.

40. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/compose.yaml:81,143,149,153,195,200,245,284,325`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Bind mounts enforce `create_host_path: false` without automated host directory provisioning.
```yaml
        bind:
          create_host_path: false
```
Concrete failure scenario:
`docker compose up` crashes on fresh deployment because required host directories under `/srv/whisker/data/` do not exist.
Actionable remediation step:
Provide an automated pre-flight bootstrap script (`deploy/bootstrap.sh`) creating required directory tree with correct UID/GID ownership before running compose.

41. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/backup/whisker-backup-governor.service:1-20`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Long-running system daemon lacks watchdog configuration.
```ini
[Service]
Type=simple
Restart=on-failure
RestartSec=10
```
Concrete failure scenario:
If Python process deadlocks or enters infinite polling loop on X11 events, systemd does not detect failure or restart service.
Actionable remediation step:
Configure `WatchdogSec=60s` and implement `sd_notify("WATCHDOG=1")` heartbeat ping in governor loop.

42. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/phone-mic.service:1-18` & `scripts/audio/whisker-phone-mic.service:1-13`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Continuous audio bridge services lack watchdog configuration.
```ini
[Service]
Type=simple
Restart=always
RestartSec=5s
```
Concrete failure scenario:
If audio bridge hangs or PipeWire loopback blocks, service remains marked active while audio capture is dead.
Actionable remediation step:
Configure health monitoring check or watchdog restart policy.

43. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/whisker-client-review-scan.service:1-12` & `whiskerledger-nightly-embed.service:1-11`
Category: `CODE_FRAGILITY`
Summary & code snippet:
Oneshot timer-activated services lack execution timeouts.
```ini
[Service]
Type=oneshot
ExecStart=%h/.local/bin/whiskerledger-nightly-embed
```
Concrete failure scenario:
If vector embedding job stalls on remote API or unhandled database lock, service never exits and blocks subsequent timer triggers.
Actionable remediation step:
Add `TimeoutStartSec=3600` to both unit definitions.

44. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/infra/firewall/apply-with-rollback.sh:1-60`
Category: `PASS`
Summary & code snippet:
60-second deadman rollback implementation verified safe.
```sh
echo "[$host] arming 60s deadman rollback (fw-rollback)"
systemd-run --on-active=60 --unit=fw-rollback /usr/sbin/nft -f "$FW_GOOD"
```
Concrete failure scenario:
None. Health check verification gates cancellation of timer; failure cleanly preserves rollback.
Actionable remediation step:
None required.

45. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/deploy/cloud/ladder/compose.yaml:1-34`
Category: `PASS`
Summary & code snippet:
Production deployment topology verified hardened.
```yaml
    image: ${LADDER_IMAGE:-ghcr.io/everywall/ladder@sha256:cf30c32ac046a5554a4e829f46546d68ed6056986ba5ba83c65a5a705828d5fe}
    ports:
      - "127.0.0.1:8130:8080"
    read_only: true
    cap_drop:
      - ALL
```
Concrete failure scenario:
None. Image pinned by digest, bound to loopback only, unprivileged rootless execution with read-only rootfs.
Actionable remediation step:
None required.

46. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/whiskerledger/scripts/publish_ghcr.sh:1-123`
Category: `PASS`
Summary & code snippet:
Image publishing script with robust push guard and dry-run safety.
```bash
PUSH=false
DRY_RUN=false
...
echo "Push guard active: $(if [ "${PUSH}" = true ]; then echo "DISABLED (--push provided)"; else echo "ENABLED (local build only)"; fi)"
```
Concrete failure scenario:
None. Defaults safely to local build; pushes require explicit `--push` flag.
Actionable remediation step:
None required.

Next action:
Run remediation pass on `deploy/infra/komodo-mongo-prune.sh` and `deploy/infra/whisker-db-backup.sh` to purge hardcoded credentials and add sanity checks before executing `rm -rf` and `docker volume prune`.

---

## 10. Squad 9: Johnny.Decimal & WhDaml Strict Conformance

# Audit Report: Squad 9 — Johnny.Decimal & WhDaml Strict Conformance

### 1. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/sqlite:` (line 1)
- Category: `CODE_FRAGILITY`
- Summary & description: Directory name contains invalid character colon (`:`) and transient database files.
- Conformance violation details: Colon violates POSIX/NTFS cross-platform file naming rules and `16.81 File Naming Conventions` (mandates lowercase kebab-case, letters/numbers/hyphens only). Created as accidental artifact from ill-formed SQLAlchemy connection URI string `sqlite:/tmp/...`.
- Actionable remediation step: Delete `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/sqlite:` directory with `rm -rf sqlite:` and sanitize database connection string in test runners to use `sqlite:////tmp/...` or `sqlite:///:memory:`.

### 2. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/notes` (line 1)
- Category: `FRICTIONFUL_UX`
- Summary & description: Missing `.gitkeep` leaf anchor in empty directory.
- Conformance violation details: Git cannot track empty directories. `notes/` is untracked on disk; clean clones or fresh git worktrees omit this folder, breaking standard project tree skeleton expectations and Obsidian/Hibi notes sync targets.
- Actionable remediation step: Create `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/notes/.gitkeep` and stage with `git add notes/.gitkeep`.

### 3. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/lib/components` (line 1)
- Category: `FRICTIONFUL_UX`
- Summary & description: Missing `.gitkeep` leaf anchor in empty UI directory.
- Conformance violation details: Git does not track empty directory `ui/src/lib/components`. Fresh checkouts omit directory, breaking SvelteKit import path expectations.
- Actionable remediation step: Create `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/lib/components/.gitkeep`.

### 4. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/lib/theme` (line 1)
- Category: `FRICTIONFUL_UX`
- Summary & description: Missing `.gitkeep` leaf anchor in empty UI theme directory.
- Conformance violation details: Directory is empty and unanchored; lost on clean checkout.
- Actionable remediation step: Create `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/ui/src/lib/theme/.gitkeep`.

### 5. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/whiskerledger/src/whiskerledger/policy.py` (line 106)
- Category: `CODE_FRAGILITY`
- Summary & description: Johnny.Decimal schema inversion for Finance area.
- Conformance violation details: Code regex checks `40-49 Finance/41 Banking/`. In canonical P01 schema (`systems/P01/system.yaml` and `16.81`), Area 4 is `40-49 Hardware and Software` (Category `41` is `Software Projects`, where Whisker lives). Finance is under Area 1 (`10-19 Life Admin`) Category `13 Money earned, saved, owed, & spent`. Regex misclassifies project files as banking records.
- Actionable remediation step: Replace `(?:40-49\s+Finance/41\s+Banking/|...)` with canonical P01 path `(?:10-19\s+Life Admin/13\s+Money[^/]*/|banking|bank_accounts|bank_statements|finance/accounts)`.

### 6. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/whiskerledger/config/index-policy.yaml` (lines 10-12)
- Category: `CODE_FRAGILITY`
- Summary & description: Johnny.Decimal schema discrepancy in exclusion prefixes.
- Conformance violation details: `index-policy.yaml` lists `20-29 Sysadmin/22 Accounts` and `20-29 Sysadmin/29 Miscellaneous`. Under canonical P01 schema and `16.81`, Area 2 (`20-29 Sysadmin`) contains only Category `20 Sysadmin Management` and `21 Devices`. Accounts is legacy sub-ID `07` (under Category 20/21). Category `29` is `List of Services`, not `Miscellaneous`.
- Actionable remediation step: Update `index-policy.yaml` exclusion list to reference canonical paths `20-29 Sysadmin/20 Sysadmin Management/20.07 Config` and `20-29 Sysadmin/20 Sysadmin Management/20.29 List of Services`.

### 7. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/whiskerledger/config/index-policy.yaml` (lines 14-15)
- Category: `CODE_FRAGILITY`
- Summary & description: Johnny.Decimal Area 0 category collision.
- Conformance violation details: File excludes `00-09 System/00 Management/05 AI/memory`. In canonical P01 schema (`systems/P01/system.yaml`), Area 0 (`00-09 System`) has categories `01 Inbox` and `05 Templates`. Category `00 Management` does not exist at top level, and Category `05` is `Templates`, not `AI`.
- Actionable remediation step: Align policy path with canonical P01 schema or relocate memory storage under device topology `21 Devices/000 Device Management/05 AI`.

### 8. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/dev/specifications/backup-review-card.md` (lines 4, 25)
- Category: `CODE_FRAGILITY`
- Summary & description: Discrepant Johnny.Decimal backup identifier and log path.
- Conformance violation details: Line 4 specifies `Applies To: Per-client encrypted Restic repositories (P01.9x, CLIENT-A.9x)`. Under `16.81`, Backups belong strictly to category/sub-ID `4x` / `49 List of Backups` (`49.12 Restic`). Category `9x` is reserved for Children & Instances. Line 25 also references non-canonical path `00.05 AI/13 memory-logs/`.
- Actionable remediation step: Change line 4 reference to `P01.49.12` / `CLIENT-A.49.12` and reconcile memory log path with 16.81.

### 9. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/dev/tmp/reference-openwebui-compose.yaml` (lines 52, 80, 105, 120, 125)
- Category: `FRICTIONFUL_UX`
- Summary & description: Hardcoded private absolute path containing spaces and specific host identifiers.
- Conformance violation details: Contains hardcoded path `/root/P01 Lyra Personal/20-29 Sysadmin/21 Devices/21.030 ckn-omv-main/20-29 Services/29 List...`. Violates "Generics First, Specifics Second" invariant, exposes private system path, and introduces unescaped spaces into docker-compose bind mount sources.
- Actionable remediation step: Replace hardcoded paths with parameterized environment variables `${JDEX_STORAGE_ROOT}` and clean sample values.

### 10. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/skills/jdaml/SKILL.md` (lines 1-4)
- Category: `CODE_FRAGILITY`
- Summary & description: Missing required `metadata` field in YAML frontmatter.
- Conformance violation details: Frontmatter defines `name` and `description`, but lacks mandatory WhDaml `metadata` dictionary block.
- Actionable remediation step: Add `metadata:` mapping block containing `author`, `version`, and `tags` to frontmatter. Apply identical fix to `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/skills/state-machine-refactor/SKILL.md:1`, `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/skills/orca-mcp/SKILL.md:1`, and `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/SKILL.md:1`.

### 11. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/.claude/agents/jdexer-architect.md` (lines 1-7)
- Category: `CODE_FRAGILITY`
- Summary & description: Agent definitions missing required `metadata` mapping.
- Conformance violation details: All 19 agent prompt files in `.claude/agents/*.md` define `name`, `description`, `tools`, `model`, `effort`, but omit `metadata` block.
- Actionable remediation step: Inject `metadata: { category: "subagent", version: "1.0.0" }` into frontmatter header of all 19 `.claude/agents/*.md` files.

### 12. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/dev/ai/specification-interviews/001.md` (lines 1-10)
- Category: `CODE_FRAGILITY`
- Summary & description: Non-conforming YAML frontmatter schema.
- Conformance violation details: Frontmatter uses ad-hoc fields (`interview_id`, `author`, `interviewer`, `date`, `status`, `target_environment`, `governing_brief`) but omits required WhDaml fields (`name`, `description`, `metadata`).
- Actionable remediation step: Restructure frontmatter to standard WhDaml shape: add `name: "specification-interview-001"`, `description: "Core Architecture Interview"`, and nest interview attributes under `metadata:`.

### 13. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/GETTING-STARTED.md` (line 1)
- Category: `FRICTIONFUL_UX`
- Summary & description: Uppercase filename violating kebab-case naming conventions.
- Conformance violation details: `GETTING-STARTED.md` uses uppercase characters. Violates `16.81 File Naming Conventions` and project-structure skill requiring lowercase kebab-case for doc files. Also present in:
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/dev/GETTING-STARTED.md:1`
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/dev/specifications/MASTER-SPEC.md:1`
  - `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/dev/ai/suggestions/SKILL-graphify.md:1`
- Actionable remediation step: Rename files to lowercase kebab-case: `getting-started.md`, `master-spec.md`, and `skill-graphify.md`; update cross-references in `mkdocs.yml`.

### 14. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/site/GETTING-STARTED` (line 1)
- Category: `FRICTIONFUL_UX`
- Summary & description: Uppercase directory names emitted in static site build artifact.
- Conformance violation details: MkDocs directory URL compilation emits uppercase directories: `site/CHANGELOG/`, `site/GETTING-STARTED/`, `site/LICENSE/`, `site/NOTICE/`, `site/TODO/`, `site/version/unreleased/dev/GETTING-STARTED/`, and `site/version/unreleased/dev/specifications/MASTER-SPEC/`.
- Actionable remediation step: Resolving item 13 and renaming docs markdown files to lowercase kebab-case automatically remediates directory names on next `just docs` compilation.

### 15. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/README.md` (line 1)
- Category: `FRICTIONFUL_UX`
- Summary & description: Markdown documentation files lack YAML frontmatter headers (320 files affected).
- Conformance violation details: 320 out of 344 markdown files across `docs/` and `dev/` have zero YAML frontmatter headers. WhDaml/JDaml specification indexing requires frontmatter headers with `name`, `description`, `metadata`.
- Actionable remediation step: Author batch script in `dev/scripts/py/` to prepend baseline frontmatter headers (`name`, `description`, `metadata`) derived from H1 title and filepath across all documentation markdown files.

### 16. `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/src/jdexer` (line 1)
- Category: `PASS`
- Summary & description: `src/jdexer` directory absent from Whisker repository.
- Conformance violation details: PASS under architectural decoupling invariant. Per `skills/jdaml/SKILL.md` § Architecture & Decoupling Invariant, Whisker embeds zero JDaml/WhDaml Python code and maintains zero runtime dependency on JDexer in `src/`. JDexer authority lives externally at `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.29 JDexer`. In-tree directory generation was assigned to `src/foldher/`.
- Actionable remediation step: None required for codebase; update internal audit checklists to reflect that `src/jdexer` was decoupled into `41.29 JDexer` and replaced in-tree by `src/foldher`.

---

# Immediate Next Step (< 2 minutes)
Run command to remove invalid `sqlite:` directory and anchor empty notes:
```bash
rm -rf "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/sqlite:" && touch "/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/notes/.gitkeep"
```

---

## 11. Squad 10: Documentation & Antislop Copy Audit

Next action: Review itemized audit findings for docs and mkdocs.yml below.

### 1. Marketing Buzzwords and AI Fluff

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/dev/specifications/MASTER-SPEC.md:1721`
  Category: `FRICTIONFUL_UX`
  Summary & excerpt: Canned buzzword 'seamless' in design specification: `- **Tokenized Theming:** All color roles, elevation steps, typography styles, and shape radii are declared as CSS custom properties ('--md-sys-*'), ensuring seamless runtime swapping between dark mode (default) and light mode.`
  Violation details: Uses forbidden marketing buzzword 'seamless' to describe theme switching.
  Actionable remediation step: Replace `ensuring seamless runtime swapping` with `enabling flicker-free runtime theme switching`.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/dev/specifications/design-system-m3.md:17`
  Category: `FRICTIONFUL_UX`
  Summary & excerpt: Canned buzzword 'seamless' in design specification: `- **Tokenized Theming:** All color roles, elevation steps, typography styles, and shape radii are declared as CSS custom properties ('--md-sys-*'), ensuring seamless runtime swapping between dark mode (default) and light mode.`
  Violation details: Uses forbidden marketing buzzword 'seamless' to describe theme switching.
  Actionable remediation step: Replace `ensuring seamless runtime swapping` with `enabling flicker-free runtime theme switching`.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/dev/specifications/archive/ui-whiskertalk-whiskerwork.md:299`
  Category: `FRICTIONFUL_UX`
  Summary & excerpt: Metaphorical buzzword 'unlocks' in workflow dispatch description: `This immediately unlocks the waiting Layer 3 orchestrator, appends Lyra's decision to the execution journal, and moves the blocker card from 'Blocked / Bubbled' to 'In Progress'.`
  Violation details: Uses buzzword 'unlocks' for unblocking or resuming execution thread.
  Actionable remediation step: Replace `This immediately unlocks the waiting Layer 3 orchestrator` with `This immediately unblocks the waiting Layer 3 orchestrator`.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/dev/ai/tasks.md:98`
  Category: `FRICTIONFUL_UX`
  Summary & excerpt: Buzzword 'Seamless' in active task description: `| 'SRC-010-25' | Seamless offline FLAC playback fallback on phone '205' and desktop '204'. | ...`
  Violation details: Uses marketing buzzword 'Seamless' in technical backlog task name.
  Actionable remediation step: Replace `Seamless offline FLAC playback fallback` with `Direct offline FLAC playback fallback`.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/dev/ai/specification-interviews/004.md:51`
  Category: `FRICTIONFUL_UX`
  Summary & excerpt: Buzzword 'Seamless' in requirement summary: `- **Q4.19 (Offline Playback):** Seamless local 'FLAC' fallback on '205' ('tapas-aoi-neko') and '204' when offline.`
  Violation details: Uses marketing buzzword 'Seamless'.
  Actionable remediation step: Replace `Seamless local 'FLAC' fallback` with `Local 'FLAC' fallback`.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/dev/ai/specification-interviews/001.md:142`
  Category: `FRICTIONFUL_UX`
  Summary & excerpt: Filler adverb 'seamlessly' in interview prompt: `...so a future agent can resume seamlessly without repeating expensive steps?`
  Violation details: Uses AI fluff filler 'seamlessly'.
  Actionable remediation step: Replace `resume seamlessly without repeating` with `resume without repeating`.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/dev/ai/condom/layer-1/009/006.md:34`
  Category: `FRICTIONFUL_UX`
  Summary & excerpt: Filler adverb 'seamlessly' in documentation prompt: `...so MkDocs compiles it seamlessly into the master site navigation.`
  Violation details: Uses AI fluff filler 'seamlessly'.
  Actionable remediation step: Replace `compiles it seamlessly into` with `compiles it directly into`.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/dev/ai/audit/infra-01-db-backup-report.md:31`
  Category: `FRICTIONFUL_UX`
  Summary & excerpt: Filler adverb 'seamlessly' in infrastructure report: `...seamlessly checkpoints WAL/SHM frames, and writes an atomic consistent snapshot to destination...`
  Violation details: Uses AI fluff filler 'seamlessly'.
  Actionable remediation step: Replace `seamlessly checkpoints` with `checkpoints`.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/dev/ai/audit/green-team-r2-backend-services.md:32`
  Category: `PASS`
  Summary & excerpt: Technical usage of 'unlock' in financial cooling-off vault: `- **Before**: 'attempt_unlock(item_id, now=...)' on a rejected item after the cooldown set 'status="unlocked"'.`
  Violation details: None. 'unlock' and 'unlocked' refer strictly to technical state machine transitions and method identifiers in 'src/finance/cooling_off.py' and password manager operations ('rbw unlock').
  Actionable remediation step: None. Preserve exact domain identifiers.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/` (global sweep)
  Category: `PASS`
  Summary & excerpt: Scanned for 'cutting-edge', 'revolutionary', 'AI-powered', 'next-generation', 'dive in'.
  Violation details: Zero hits across all 238 markdown files and mkdocs.yml.
  Actionable remediation step: None.

### 2. Chatbot Closers and Fake Candid Openers

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/` (global sweep)
  Category: `PASS`
  Summary & excerpt: Scanned for chatbot closers ('Hope this helps', 'Let me know if') and fake candid openers ('Honestly?', 'Real talk').
  Violation details: Zero hits across all 238 markdown files and mkdocs.yml.
  Actionable remediation step: None.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/dev/ai/condom/layer-0/018.md:540`
  Category: `PASS`
  Summary & excerpt: 'Feel free to' in user transcript quote: `Feel free to put Whisker's API key somewhere...`
  Violation details: Operator Lyra's verbatim input preserved in chat log blockquote; not AI-authored copy.
  Actionable remediation step: None. Preserve historical transcript fidelity.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/dev/ai/condom/layer-0/009r1a8.md:70`
  Category: `PASS`
  Summary & excerpt: 'here's the thing' in chat transcript: `BUT, here's the thing bestieee... i need both of em to have table of contents...`
  Violation details: Verbatim quotation of operator prompt text; not AI-authored copy.
  Actionable remediation step: None. Preserve transcript.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/dev/ai/condom/layer-0/010r1a7.md:17`
  Category: `PASS`
  Summary & excerpt: 'here's the thing' in audio transcript: `Okay, here's the thing. Hopefully the AI can see this and, yeah.`
  Violation details: Verbatim transcription of operator voice audio intake; not AI-authored copy.
  Actionable remediation step: None. Preserve transcript.

### 3. Broken Links, Missing Referenced Docs, and Navigation Integrity

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mkdocs.yml:22`
  Category: `CODE_FRAGILITY`
  Summary & excerpt: Missing extra_css stylesheet file: `extra_css:\n  - stylesheets/extra.css`
  Violation details: 'mkdocs.yml' references 'stylesheets/extra.css', but 'docs/stylesheets/extra.css' does not exist on disk. Compiled MkDocs HTML in 'site/index.html' injects 404 broken stylesheet link '<link rel="stylesheet" href="stylesheets/extra.css">'.
  Actionable remediation step: Create 'docs/stylesheets/extra.css' containing design system CSS custom properties or remove 'extra_css' key from 'mkdocs.yml'.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/dev/ai/condom/layer-1/010/003.md:4`
  Category: `CODE_FRAGILITY`
  Summary & excerpt: Broken internal markdown relative link: `- **Active Task Ledger**: [Whisker Tasks & Parked Backlog](../../../../tasks.md)`
  Violation details: Target path resolves to 'docs/dev/tasks.md' (does not exist). Task ledger is located at 'docs/dev/ai/tasks.md' (depth 3 relative to file).
  Actionable remediation step: Change link target from '../../../../tasks.md' to '../../../tasks.md'.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/CHANGELOG.md:53` and `:63`
  Category: `CODE_FRAGILITY`
  Summary & excerpt: Nonexistent referenced doc in changelog: `docs/dev/ai/specification-interviews/001/followups/001.md`
  Violation details: Path 'docs/dev/ai/specification-interviews/001/followups/001.md' referenced twice in changelog does not exist on disk. The actual interview file is 'docs/dev/ai/specification-interviews/001.md'.
  Actionable remediation step: Update changelog citations to 'docs/dev/ai/specification-interviews/001.md'.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/dev/specifications/MASTER-SPEC.md:1867` and `foldher-engine.md:5`
  Category: `CODE_FRAGILITY`
  Summary & excerpt: Stale spec file paths: `docs/version/unreleased/dev/specifications/product-requirements.md` and `architecture.md`
  Violation details: Files were relocated to 'archive/' subfolder ('docs/version/unreleased/dev/specifications/archive/product-requirements.md' and 'archive/architecture.md').
  Actionable remediation step: Update backtick paths to include 'archive/' directory.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/dev/whiskerledger/README.md:282`
  Category: `CODE_FRAGILITY`
  Summary & excerpt: Nonexistent referenced API doc: `- API Reference: see 'docs/api.md'.`
  Violation details: 'docs/api.md' does not exist. Canonical API reference lives at 'docs/version/unreleased/api/README.md'.
  Actionable remediation step: Update path to 'docs/version/unreleased/api/README.md'.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/dev/specifications/archive/product-requirements.md:43`
  Category: `CODE_FRAGILITY`
  Summary & excerpt: Nonexistent referenced doc: `docs/dev/ai/anomalies.md`
  Violation details: File 'docs/dev/ai/anomalies.md' does not exist in repository.
  Actionable remediation step: Remove reference or retarget to 'docs/dev/ai/tasks.md'.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/dev/specifications/MASTER-SPEC.md:2446` and `foundation-decisions.md:5`
  Category: `CODE_FRAGILITY`
  Summary & excerpt: Stale prompt glob reference: `docs/dev/ai/condom/layer-0/001*.md`
  Violation details: '001*.md' does not exist in layer-0; layer-0 files start at '002.md'.
  Actionable remediation step: Update citation to 'docs/dev/ai/condom/layer-0/002.md'.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/mkdocs.yml:41`
  Category: `PASS`
  Summary & excerpt: MkDocs nav target verification.
  Violation details: All 37 documentation target pages listed in 'mkdocs.yml' 'nav:' exist on disk.
  Actionable remediation step: None.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/dev/specifications/MASTER-SPEC.md:1634`
  Category: `PASS`
  Summary & excerpt: Anchor slug `#32-pulsed-media-2tb-eternal-vainamoinen-vps` pointing to heading `3.2 Pulsed Media 2TB Eternal Väinämöinen VPS`.
  Violation details: Diacritic transliteration ('ä' -> 'a', 'ö' -> 'o') matches Python-Markdown default ASCII slugification rule.
  Actionable remediation step: None.

### 4. Absolute No-Word-Wrapping Violations

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/api/whiskerledger/nightly_embed.md:5`
  Category: `CODE_FRAGILITY`
  Summary & excerpt: Hard-wrapped paragraph lines in API docs: `Synchronizes Markdown notes (P01d / JDex) into Qdrant vector database using\nHuggingFace Text Embeddings Inference (TEI) embeddings.` (also lines 9-14 and 44-45).
  Violation details: Paragraph text artificially split at 76 columns, violating Absolute No-Word-Wrapping policy.
  Actionable remediation step: Join lines 5-6, 9-10, 11-12, 13-14, and 44-45 into single continuous soft-wrapped lines.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/api/whiskerledger/storage.md:15`
  Category: `CODE_FRAGILITY`
  Summary & excerpt: Hard-wrapped docstring prose in API docs: `Vectors go first. If Qdrant fails, the exception propagates before any SQLite change\nor audit row, so the next index run can retry the whole purge.` (also lines 29-31).
  Violation details: Hard-wrapped at 84 and 88 columns.
  Actionable remediation step: Join lines 15-16 and 29-31 into single continuous lines.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/api/whiskerledger/README.md:42`
  Category: `CODE_FRAGILITY`
  Summary & excerpt: Hard-wrapped function description: `RRF score = sum(1.0 / (k + rank)) across retrieval methods.\nReturns results sorted by fusion_score descending, capped at limit.`
  Violation details: Hard line break without blank line separation.
  Actionable remediation step: Join lines 42-43 into single line.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/dev/ai/condom/layer-1/i/003r1.md:28`
  Category: `CODE_FRAGILITY`
  Summary & excerpt: Hard-wrapped filesystem path and paragraphs across 141 lines: `Path: /home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software\nProjects/41.42 Whisker`
  Violation details: Hard-wrapped at 80 characters, splitting paths and sentences across lines.
  Actionable remediation step: Reflow all hard-wrapped paragraphs into single continuous lines.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/dev/ai/condom/layer-0/009r1a1.md:1`
  Category: `CODE_FRAGILITY`
  Summary & excerpt: 63 lines hard-wrapped at 80 characters in layer-0 transcript.
  Violation details: Violates Absolute No-Word-Wrapping invariant.
  Actionable remediation step: Reflow into unwrapped markdown.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/LICENSE.md:5`
  Category: `PASS`
  Summary & excerpt: GNU AGPL v3.0 upstream legal text wrapped at 70 characters.
  Violation details: Canonical upstream legal text preserved verbatim for legal copyright protection.
  Actionable remediation step: None.

### 5. CHANGELOG.md Conformance and Unreleased Hygiene

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/CHANGELOG.md:1`
  Category: `CODE_FRAGILITY`
  Summary & excerpt: Raw HTML h1 heading: `<h1 align="center" style="font-weight: bold">\n    Changelog\n</h1>`
  Violation details: Violates Keep a Changelog v1.1.0 rule 1 ("The changelog begins with a '# Changelog' header"). Breaks markdown linters and AST parsers.
  Actionable remediation step: Replace lines 1-3 with `# Changelog`.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/CHANGELOG.md:16`
  Category: `CODE_FRAGILITY`
  Summary & excerpt: Missing reference link target definition for unreleased section: `## [Unreleased]`
  Violation details: Section header uses link syntax `[Unreleased]`, but no corresponding markdown link definition `[Unreleased]: ...` exists at document bottom.
  Actionable remediation step: Add `[Unreleased]: https://github.com/whinee/whisker/tree/main` at end of file.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/CHANGELOG.md:18`
  Category: `PASS`
  Summary & excerpt: Unreleased section subsections: `### Added` (line 18), `### Changed` (line 57), `### Fixed` (line 69).
  Violation details: Fully conformant with Keep a Changelog v1.1.0 category vocabulary. No improvised or invalid categories.
  Actionable remediation step: None.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/CHANGELOG.md:5`
  Category: `PASS`
  Summary & excerpt: Specification references: `This software uses [Semantic Versioning v2.0.0](https://semver.org/spec/v2.0.0.html). This changelog is based on [keepachangelog.com v1.1.0](https://keepachangelog.com/en/1.1.0/).`
  Violation details: Fully conformant preamble.
  Actionable remediation step: None.

### 6. Forbidden Em-Dash Characters

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/README.md:21`
  Category: `FRICTIONFUL_UX`
  Summary & excerpt: Forbidden em dash: `- **Version 0.1.0 ('0.1.0/' — unreleased):** Initial milestone release...`
  Violation details: Contains forbidden em dash character '—', violating Antislop copy rule.
  Actionable remediation step: Replace '—' with hyphen `-` or colon `:`.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/dev/specifications/MASTER-SPEC.md:1699`
  Category: `FRICTIONFUL_UX`
  Summary & excerpt: Forbidden em dash: `...after a **second confirmation prompt** on the same card—destroying the client's dedicated 32-byte encryption key...`
  Violation details: Contains forbidden em dash character '—'.
  Actionable remediation step: Replace '—' with colon `:` or comma.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/dev/specifications/MASTER-SPEC.md:2563` and `jhds-jdexer-foldher.md:10`
  Category: `FRICTIONFUL_UX`
  Summary & excerpt: Forbidden em dash: `- **'JHdS' ("Hyper.Decimal"):** Johnny Hyper.Decimal System — an opt-in superset...`
  Violation details: Contains forbidden em dash character '—'.
  Actionable remediation step: Replace '—' with hyphen `-` or colon `:`.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/dev/specifications/MASTER-SPEC.md:2575` and `jhds-jdexer-foldher.md:22`
  Category: `FRICTIONFUL_UX`
  Summary & excerpt: Forbidden em dash: `3. **'+' Prefix ("Extend the End" — JD '14.21'):** ...`
  Violation details: Contains forbidden em dash character '—'.
  Actionable remediation step: Replace '—' with comma or parentheses.

- File: `/home/lyra/systems/P01 Lyra Personal/40-49 Hardware and Software/41 Software Projects/41.42 Whisker/docs/version/unreleased/dev/specifications/backup-review-card.md:23`
  Category: `FRICTIONFUL_UX`
  Summary & excerpt: Forbidden em dash: `...after a **second confirmation prompt** on the same card—destroying the client's dedicated 32-byte encryption key...`
  Violation details: Contains forbidden em dash character '—'.
  Actionable remediation step: Replace '—' with colon `:` or comma.

---
Do now (under 2 minutes): Run `touch docs/stylesheets/extra.css` to fix the broken 404 stylesheet in `mkdocs.yml` and compiled HTML.

---

## 12. Prioritized Immediate Action Plan & Remediation Roadmap

### Tier 0: Critical Emergency Remediation (Immediate Execution)
1. **Remove Rogue SQLite Directory**: Run `rm -rf sqlite:` in repo root to eliminate invalid POSIX/NTFS directory containing transient test artifacts.
2. **Purge Committed MongoDB Password**: Redact `MONGO_PASS="recycler finch chowtime acetone daily crisply stress"` in `deploy/infra/komodo-mongo-prune.sh:10` and `deploy/infra/whisker-db-backup.sh:133`, binding to `/etc/komodo/secrets.env` (0600 permissions).
3. **Fix Local File Inclusion / System Guard Bypass**: In `src/privacy.py:550-585`, enforce that `detect_system_from_path(file_path)` returning `None` defaults to boundary checking or raises an AccessDenied error rather than permitting arbitrary host reads (/etc/passwd) through `/api/v1/system/file-read`.
4. **Remove Hardcoded Legal Name**: Parameterize `Jeremy Vien G. Arriola` in `src/core/purge.py:230-231` and `src/whiskerledger/src/whiskerledger/policy.py:41` to read from environment variable `WHISKER_REDACT_NAMES`.
5. **Restore RFC #001 Safe Word Interception in UI Chat**: Update `ui/src/routes/+page.svelte:532` to intercept `Red`, `Orange`, `Yellow`, `Black`, `Blue` immediately, halting planning simulations and activating emergency grounding.
6. **Implement Btrfs Snapshot Rollback in Ansible Hook**: Add concrete `btrfs subvolume` restore commands in `deploy/ansible/backup_hook.sh:38-44` instead of a silent no-op ERR trap.

### Tier 1: Mobile Accessibility & Responsive Polish
1. **Enable Mobile Scaling**: In `mobile/src/app.html:6`, remove `user-scalable=no` and `maximum-scale=1.0` to restore WCAG 1.4.4 pinch-to-zoom compliance for node `P01.21.205 tapas-aoi-neko`.
2. **Elevate Low-Contrast Form Boundaries & Muted Text**: Update form input borders from `#353648` (1.29:1 contrast) to `#72748e` (3.35:1 contrast) and muted button text from `#8f8c9d` (4.24:1 contrast) to `#ae89ff` / `#ffffff`.
3. **Expand Touch Target Sizes**: Ensure all mobile navigation items and action chips meet the >= 44x44px touch target invariant.

### Tier 2: Database Durability & Concurrency Hardening
1. **Sanitize Database Connection Paths**: In `src/clinical/db.py:27` and `src/finance/db.py:24`, strip `sqlite:///` prefix before passing to `Path()` to eliminate future spurious `./sqlite:` creations.
2. **Alembic Reversibility Validation**: Ensure all migration scripts have symmetric, verified `downgrade()` routines tested against WAL-mode SQLite databases.

### Tier 3: Conformance, Johnny.Decimal & Antislop Copy Hygiene
1. **Add Missing `.gitkeep` Anchors**: Place `.gitkeep` files in `notes/` and `ui/src/lib/components/` to preserve canonical skeleton invariance across fresh checkouts.
2. **Purge Canned Marketing Buzzwords**: Replace 'seamless', 'cutting-edge', 'revolutionary', and 'unlocks' across `docs/version/unreleased/dev/specifications/` with concrete, descriptive technical phrasing.

---
*Report compiled in compliance with the Absolute No-Word-Wrapping policy and the Cartesian Zero-Trust Invariant.*
