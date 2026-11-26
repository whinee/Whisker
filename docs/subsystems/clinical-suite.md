# Pebble Clinical Suite

Pebble Clinical Suite is the mental health tracking, psychiatric visit preparation, and medication management subsystem of Whisker. It provides structured mood logging, medication adherence recording, and pre-consultation summary generation adhering strictly to an anti-guilt user experience.

---

## 1. Clean-Room Architecture & Anti-Guilt UX Philosophy

Pebble Clinical is a clean-room architectural port of Pebble Recall into Whisker's FastAPI backend and SvelteKit frontend. It is designed specifically for neurodivergent individuals and ADHD brains.

### Anti-Guilt UX Invariants
Standard habit trackers employ gamification, streak counters, and urgent notifications that induce guilt, shame, and eventual abandonment. Pebble Clinical prohibits these patterns:

1. **Zero Streak Pressure:** There are no consecutive day counters, badges, or streak trackers. Gaps in logging are treated as completely neutral unrecorded intervals.
2. **Zero Absence Shaming:** The system never asks "Where have you been?" or "You missed yesterday." Notification copy is purely informational.
3. **Passive Check-In Prompts:** Prompts are non-blocking and self-dismissing. If ignored, they quietly expire without incrementing failure counters.
4. **Forgiving Data Entry:** Past entries can be backfilled, adjusted, or left blank at any time without validation warnings.

---

## 2. Multi-Dimensional Mood & Valence Tracking

Mood logging captures granular physiological and affective state without reducing complex emotional states to a single arbitrary number:

- **Valence:** Affective state ranging from -5.0 (extremely negative) to +5.0 (extremely positive).
- **Arousal / Energy:** Energy level from 1 (lethargic / exhausted) to 5 (hyperactive / restless).
- **Anxiety Level:** Subjective anxiety from 0 (none) to 4 (panic / severe distress).
- **Focus & Executive Function:** Cognitive clarity from 1 (severe brain fog) to 5 (hyperfocus).
- **Sleep Metrics:** Total hours slept, sleep interruption count, and subjective restfulness.
- **Contextual Tags:** Optional categorical tags (e.g., `work_crunch`, `sensory_overload`, `physical_illness`, `exercise`).

---

## 3. Medication & Dosage Adherence Tracking

The medication tracker monitors prescription intake schedules and inventory levels:

- **Dosage Logging:** Records timestamp, compound name, scheduled dose vs taken dose, and optional comments.
- **Stock Depletion Forecasting:** Calculates remaining days of medication based on logged intake.
- **Low Stock Warnings:** Emits a non-moralizing restock notification when remaining inventory falls below a 7-day threshold.
- **PRN Tracking:** Separate categorization for scheduled maintenance medications versus as-needed (PRN) interventions.

---

## 4. Multi-Tenant Authentik Isolation

Clinical data contains highly sensitive personal health information. The clinical subsystem enforces strict multi-tenant isolation:

```
[ Ingress HTTP Request ]
          │
          │ Evaluated at API Gateway / Reverse Proxy
          ▼
┌──────────────────────────────────────────────┐
│ Header: X-Authentik-Sub: <user_uuid>         │
└──────────────────────┬───────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────┐
│ Whisker FastAPI Dependency: get_current_user │
│                                              │
│ - Validates X-Authentik-Sub against OIDC     │
│ - Binds user_id to SQL session context       │
│ - Enforces WHERE user_id = :user_id on all   │
│   mood, medication, and summary queries      │
└──────────────────────────────────────────────┘
```

Every database table in `whisker_clinical.db` includes a mandatory `user_id` foreign key. Cross-user data leakage is prevented at both the application query builder level and SQLite schema constraints.

---

## 5. Pre-Visit Editable Summary Card

3 to 5 days before a scheduled psychiatric consultation, WhiskerWork automatically creates a summary task card in the Kanban dashboard:

1. **Automated Data Aggregation:** Aggregates average mood valence, anxiety spikes, medication adherence percentages, and sleep variance across the preceding 30, 60, or 90 days.
2. **Human Editability:** The summary is presented as an editable markdown draft. The user can annotate specific weeks, remove irrelevant noise, and add questions for their doctor.
3. **Approval Action:** Once the user reviews and confirms the card, they click **Generate Clinical Packet**.

---

## 6. Printable XeLaTeX Clinical Packet Generation

The backend compiles the confirmed summary into a clean, professional, two-page PDF packet using XeLaTeX (`latexmk -xelatex`):

- **Template Path:** `templates/clinical/visit-summary.tex`
- **Output Document:** `build/clinical/clinical-packet-<date>.pdf`
- **Layout Structure:**
  - **Header:** Patient demographic data, date range, attending psychiatrist name.
  - **Medication Current Regimen:** Active dosages and 30-day adherence percentages.
  - **Visual Trend Plots:** Compact vector charts illustrating mood valence and sleep hours over time.
  - **Key Observations & Symptom Shifts:** Bulleted highlights of significant changes since the last visit.
  - **Patient Discussion Topics:** User-curated talking points for the consultation.
