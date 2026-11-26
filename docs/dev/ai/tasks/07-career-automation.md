# Workstream: Career & Opportunity Automation

Target Domain File: `docs/dev/ai/tasks/07-career-automation.md`
Total Tasks: 15

---

- [x] **CAR-001** (`src/career/jobs.py`): Implement Indeed & JobStreet notification email parser extracting title and salary
  - *Verification:* `uv run pytest tests/test_career_applier.py`
- [x] **CAR-002** (`src/career/jobs.py`): Enforce immutable personal qualifications ledger: reject hallucinated skills
  - *Verification:* `uv run pytest tests/test_career_applier.py`
- [x] **CAR-003** (`src/career/jobs.py`): Generate tailored cover letter draft matching candidate qualifications to Job Description
  - *Verification:* `uv run pytest tests/test_career_applier.py`
- [x] **CAR-004** (`src/career/jobs.py`): Implement headful Playwright browser popup navigating to final application page
  - *Verification:* `uv run pytest tests/test_career_applier.py`
- [x] **CAR-005** (`src/career/jobs.py`): Pause application workflow at final review/captcha screen for 1-click human approval
  - *Verification:* `uv run pytest tests/test_career_applier.py`
- [x] **CAR-006** (`src/career/jobs.py`): Record submitted job applications in SQLite database with application timestamp
  - *Verification:* `uv run pytest tests/test_career_applier.py`
- [x] **CAR-007** (`src/career/resume.py`): Implement LaTeX CV compiler generating tailored 1-page resume via XeLaTeX
  - *Verification:* `uv run pytest tests/test_career_applier.py`
- [x] **CAR-008** (`src/career/portfolio.py`): Implement portfolio bundle packager collecting verified public repositories
  - *Verification:* `uv run pytest tests/test_career_applier.py`
- [x] **CAR-009** (`src/career/interview_prep.py`): Generate technical interview Q&A flashcards for detected job technology stack
  - *Verification:* `uv run pytest tests/test_career_applier.py`
- [x] **CAR-010** (`src/career/jobs.py`): Implement rejection email sentiment damper: extract constructive improvement notes
  - *Verification:* `uv run pytest tests/test_career_applier.py`
- [x] **CAR-011** (`src/career/jobs.py`): Add salary benchmark analyzer comparing offered range against Philippine tech rates
  - *Verification:* `uv run pytest tests/test_career_applier.py`
- [x] **CAR-012** (`src/career/resume.py`): Add ATS keyword density scanner verifying resume includes core job requirements
  - *Verification:* `uv run pytest tests/test_career_applier.py`
- [x] **CAR-013** (`src/career/portfolio.py`): Generate clean GitHub README markdown snippet with verified live demo links
  - *Verification:* `uv run pytest tests/test_career_applier.py`
- [x] **CAR-014** (`src/career/jobs.py`): Implement job application follow-up reminder scheduled 7 days post-submission
  - *Verification:* `uv run pytest tests/test_career_applier.py`
- [x] **CAR-015** (`src/career/jobs.py`): Add export endpoint generating CSV of all active and historical job applications
  - *Verification:* `uv run pytest tests/test_career_applier.py`
