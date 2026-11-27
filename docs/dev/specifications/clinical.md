# Pebble Clinical Suite Specification

Pebble Clinical is the psychiatric telemetry, longitudinal symptom logging, and clinical visit preparation subsystem within Whisker.

## 1. Anti-Guilt UX Design Invariant

Mental health tooling must respect cognitive energy limits and prevent executive fatigue:
- **Zero Streak Tracking:** The interface never maintains consecutive day streaks, gamification badges, or engagement scores.
- **Zero Absence Shaming:** Missing days or weeks of telemetry logs triggers zero warning indicators, passive-aggressive notices, or guilt-inducing prompts.
- **On-Demand Interaction:** All check-ins and logs are strictly user-initiated. Telemetry collection runs without intrusive background push notifications.

## 2. Validated Clinical Telemetry and Symptom Tracking

The clinical subsystem tracks standardized psychiatric metrics:
- **Hamilton Rating Scale for Depression (HAM-D):** Implements structured questionnaire flows scoring mood, insomnia, anxiety, and somatic symptoms.
- **Medication Adherence Logging:** Tracks prescribed dosages, timing, and side-effect correlations while preventing retroactive record manipulation.
- **Sleep and Energy Correlates:** Captures subjective sleep quality and waking energy without requiring wearable device surveillance.

## 3. Pre-Consultation Summary Compilation

To prepare for clinical appointments, the system compiles structured reports:
- **Reporting Window:** Aggregates telemetry collected across the preceding 30 to 90 days.
- **Editable Source:** Produces XeLaTeX source files (`.tex`) allowing the patient to annotate, redact, or contextualize trends prior to compilation.
- **Compilation Engine:** Renders clean, high-density clinician packets via `latexmk -xelatex` using standard medical report templates.

## 4. Multi-Tenant Scoping and Privacy Enforcement

Psychiatric data requires the highest level of isolation under RA 10173:
- **Tenant Isolation:** Every clinical route enforces tenant binding via the `X-Authentik-Sub` identity header, preventing cross-profile leakage.
- **Cryptographic Storage:** Telemetry records are stored in dedicated SQLite tables with strict file permissions (chmod 600).
