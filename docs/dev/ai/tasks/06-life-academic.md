# Workstream: Life Operations & Academic Suite

Target Domain File: `docs/dev/ai/tasks/06-life-academic.md`
Total Tasks: 15

---

- [x] **LIFE-001** (`src/life/reminders.py`): Implement Desperation Dial: scale academic deliverables to 75% depth
  - *Verification:* `uv run pytest tests/test_life.py`
- [x] **LIFE-002** (`src/life/reminders.py`): Implement Desperation Dial: scale deliverables to 50% core-only requirements
  - *Verification:* `uv run pytest tests/test_life.py`
- [x] **LIFE-003** (`src/life/reminders.py`): Implement Desperation Dial: scale deliverables to 25% emergency survival mode
  - *Verification:* `uv run pytest tests/test_life.py`
- [x] **LIFE-004** (`src/life/homework.py`): Implement homework LaTeX packet compiler enforcing university rubric formatting
  - *Verification:* `uv run pytest tests/test_life.py`
- [x] **LIFE-005** (`src/life/homework.py`): Enforce PDF-only export for homework: never submit raw markdown drafts
  - *Verification:* `uv run pytest tests/test_life.py`
- [x] **LIFE-006** (`src/life/voice_inbox.py`): Implement faster-whisper speech-to-text pipeline transcribing voice notes
  - *Verification:* `uv run pytest tests/test_life.py`
- [x] **LIFE-007** (`src/life/voice_inbox.py`): Format transcribed voice notes into bulleted action drafts in P01.01 Inbox
  - *Verification:* `uv run pytest tests/test_life.py`
- [x] **LIFE-008** (`src/life/inbox.py`): Implement unclassified file monitor routing missing-ID files to P01.01 Inbox
  - *Verification:* `uv run pytest tests/test_life.py`
- [x] **LIFE-009** (`src/life/inbox.py`): Add adult-content & sensitivity warning banner before Downloads preview
  - *Verification:* `uv run pytest tests/test_life.py`
- [x] **LIFE-010** (`src/life/homework.py`): Implement lecture audio segmenter splitting long files at silence boundaries
  - *Verification:* `uv run pytest tests/test_life.py`
- [x] **LIFE-011** (`src/life/homework.py`): Parse university syllabus Markdown into structured course exam milestones
  - *Verification:* `uv run pytest tests/test_life.py`
- [x] **LIFE-012** (`src/life/reminders.py`): Generate 5-minute commute micro-learning flash review cards
  - *Verification:* `uv run pytest tests/test_life.py`
- [x] **LIFE-013** (`src/life/homework.py`): Implement BibTeX citation validator checking for missing DOI and author fields
  - *Verification:* `uv run pytest tests/test_life.py`
- [x] **LIFE-014** (`src/life/reminders.py`): Implement anti-guilt habit checklist: uncompleted items rollover without penalty
  - *Verification:* `uv run pytest tests/test_life.py`
- [x] **LIFE-015** (`src/life/inbox.py`): Add automated triage rule categorizing screenshot images into 00-09 System/
  - *Verification:* `uv run pytest tests/test_life.py`
