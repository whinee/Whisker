# Pebble Recall Clinical Specification

Status: draft, unreleased. Source: the Pebble Recall project (41.33), read-only. Scope: features the app already has, plus planned clinical requirements for the WhiskerWork review card and the psychiatrist packet.

## Purpose

Pebble Recall is a low-friction daily logging tool for people under psychiatric care. It records mood, medication intake, and medication side effects at the time they happen, so a patient can bring an accurate summary to an appointment instead of recalling months from memory.

The app supplements clinical care. It does not replace a clinician, and it does not give diagnoses or medication advice.

## Users and roles

- **Patient.** Logs their own data, views their own history, exports their own summary.
- **Professional.** Role exists in the user model (`patient` or `professional`). Clinician dashboards and patient-clinician linked accounts are not built yet.

Each account has an email, a contact number (Philippine region default), an optional username, an optional professional license ID, and a password. Passwords are hashed with a key derivation function. Auth uses encrypted cookies with signed JWTs.

## Feature inventory

### F1. Mood logging (valence and arousal)

- Users place a point on a valence (unpleasant to pleasant) and arousal (low to high) pad. Backend stores `valence` and `arousal` as floats.
- The API maps the point to the nearest named emotion from a fixed table of about 40 emotion words with reference coordinates. Words within a distance threshold are returned as `found`. Otherwise the result is `fallback`. A bad input returns `error` with a neutral point (50, 50).
- The mood word list is a suggestion aid. The stored value is the coordinate pair.
- Endpoints: `GET /moods`, `GET /moods/latest`, `POST /moods`.
- Each mood entry's timestamp is decoded from the UUIDv7 `id`, so the time is when the entry was created.

### F2. Energy and sleep logging

- The energy bar in the HUD (`pebble_toss_hud`) is a vertical slider labelled "Energy Bar". It does not store a separate energy field. Treat it as an input control whose value is not yet persisted as its own record.
- Sleep is not stored as a field. A search of the backend and frontend found no sleep field or endpoint.
- **Gap:** energy and sleep are not persisted as first-class data. Round 4 requires them. See R4 below.

### F3. Medication definitions

- Users define medications with a name, a frequency (`every`, `unit`, `times_per`), and a recommended dosage (`amount`, `unit`).
- Dosage units include mg, g, mcg, ml, l, tbsp, tsp, tablet, capsule, caplet, softgel, patch, suppository, meq, iu, drop, spray, and puff.
- Frequency units include hourly, daily, weekly, monthly, before/with/after meal, on an empty stomach, morning, afternoon, evening, bedtime, as needed, and during an episode.
- Endpoints: `GET /medications`, `POST /medications`.

### F4. Medication adherence (yes/no check-in)

- The "Have you taken your medication?" popup (`medication_yesno`) asks a single yes/no question per prompt. It is the low-friction adherence check.
- Recorded intake is a `medication_logs` row with a medication name or UUID, a free-text side-effects note, and a timestamp decoded from UUIDv7. Users may back-date with `custom_date`.
- Endpoints: `POST /medications/logs`, `GET /medications/logs`, `GET /medications/logs/latest`, `GET /medications/logs/{date}`.
- Filtering by date returns an empty list when the latest log is on the same calendar day. This is the current "already logged today" check.

### F5. Side-effects journal

- The side-effects journal is a popup with a medication selector (pre-filled list of common psychiatric medications), a date field, and a free-text note with placeholder "Write something...".
- Matrix logs let one entry cover several medications at once: `POST /side-effects/new` takes `medications[]`, `side_effects`, and `custom_date`. `POST /side-effects/retrieve` filters matrix entries by medication.
- The journal is the feature behind the README's "something changed on this date" record.

### F6. Recall prompts

- The app asks in the moment through popups. Current prompts are the medication yes/no question and the valence screen ("How are you feeling today?").
- The "live message" popup shows a short message. No scheduling rules exist in the code I read.
- Patient-specific daily questions, customized by a clinician, are listed in the README as not built.

### F7. Calendar and history view

- The calendar shows days with a color gradient keyed to a value, with month and year navigation.
- The log list shows entries by hour and by day.
- The pond view shows the user's rock/pebble composite.

### F8. Exports

- `POST /export/pdf` builds a PDF report through Typst (`main.typ`, `lib.typ`) with mood statistics and medication statistics.
- Mood statistics: entry count, mean, standard deviation, min, and max of valence and arousal. Trend is a linear regression on time, labelled increasing, decreasing, or stable (near-zero slope). Also Pearson correlations of valence and arousal against time, and valence against arousal.
- Medication statistics: entries per medication (top 10), share of entries, entries with side effects, and the most common side-effect notes (top 10).
- `POST /export/csv/{kind}` exports CSV files.
- Known issue: the PDF export currently has no per-section source citation. Round 4 adds this. See R3.

### F9. Accounts and auth

- Register and login forms with username, email, contact number, and password.
- Logout and cookie decryption endpoints.
- Profile update (`PATCH /users/{id}`) triggers logout on sensitive changes.
- Delete user (`DELETE /users/{id}`) removes the record.

### F10. Anti-guilt design rules

These are design rules, not a feature list. Each new feature must follow them.

- **No streaks.** No counter of consecutive days. A grep for "streak" across the frontend and backend found no streak feature.
- **No shaming copy.** Missed entries produce no warning, no red state, and no "you missed" message.
- **One-tap default.** Most actions are one tap or one choice. Long text is optional.
- **Back-dating allowed.** A user can log a past event with `custom_date` without penalty.
- **Neutral empty states.** An empty history is shown as empty, not as a failure.

## Round 4 requirements

These are requirements from the project owner. They are not built yet.

### R1. Editable, source-cited review card in WhiskerWork

- A review card shows a pre-visit summary of the patient's logs inside WhiskerWork.
- Every value on the card cites its source: the log type, the record date range, and the record count.
- The user can edit any value before it is used. Edits are recorded as changes, and the original source value is kept.
- Accessibility: WCAG AA contrast, keyboard operation, labelled form controls, and a text alternative for every chart.

### R2. Printable XeLaTeX psychiatrist packet

- A packet is generated 3 to 5 days before the scheduled visit. The window is configurable and defaults to 3 to 5 days.
- The packet is built with XeLaTeX through `latexmk -xelatex`. The project convention forbids pdfLaTeX.
- Contents: mood trend summary, medication adherence summary, side-effect entries, and the source citations from R1.
- The packet is printable on A4 and Letter, with a plain layout and no color-only meaning.
- The user reviews the packet before it is shared. Nothing is sent automatically.

### R3. Source-cited export (proposed, not in the Round 4 brief)

- Each section of the PDF and packet names its source table and date range. This reuses the citation model from R1.
- Status: proposed by this spec, not confirmed by the project owner.

## Data and privacy

- Health data is sensitive personal data. Treat it under the Philippine Data Privacy Act (RA 10173): minimize collection, get consent, and limit access to the owner.
- Only the owner can read their own records. Professional access is out of scope until linked accounts exist.
- The seed test credentials in the public repo are for testing only. Do not use real personal data in the demo.
- Logs and exports must not include passwords, cookie secrets, or JWT material.
- Export files are generated per request and must be deleted after download, or kept only with the owner's consent.

## Non-goals

- No diagnosis, medication advice, or dosage recommendation.
- No streaks, scores, or guilt-based reminders (see F10).
- No automatic sharing with a clinician. The user sends the packet.
- No real-time clinician dashboard in this spec. It is listed in the project README as a future feature.

## Open items

1. Energy and sleep are not persisted (F2, R3).
2. Recall prompt scheduling is not implemented (F6, R4).
3. The PDF export has no source citations (F8, R3).
6. The visit date that drives the 3 to 5 day packet window (R2) has no defined input. Decide whether the user enters it per visit or the app stores it in a profile.
7. R2 says the user reviews the packet before sharing. The brief asks for an editable packet. Decide which fields are editable in XeLaTeX output (for example, through a generated `.tex` the user edits and recompiles) and whether edits are logged like R1 edits.
8. Energy and sleep (F2) have no fields. Round 4 does not define them, so they are not in the packet contents until specified.
4. The XeLaTeX packet and review card do not exist (R1, R2).
5. The project's `seed_credentials.json` contains test accounts with passwords. It is public and must stay test-only.
