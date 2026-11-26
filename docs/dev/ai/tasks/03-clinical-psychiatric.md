# Workstream: Clinical & Psychiatric Life Suite

Target Domain File: `docs/dev/ai/tasks/03-clinical-psychiatric.md`
Total Tasks: 15

---

- [x] **CLIN-001** (`src/clinical/routes.py`): Enforce Authentik OIDC tenant isolation: verify user_id matches session context
  - *Verification:* `uv run pytest tests/test_clinical_api.py`
- [x] **CLIN-002** (`src/clinical/routes.py`): Implement psychiatric appointment creation endpoint with reminder scheduling
  - *Verification:* `uv run pytest tests/test_clinical_api.py`
- [x] **CLIN-003** (`src/clinical/routes.py`): Implement psychiatric appointment PATCH endpoint for rescheduling
  - *Verification:* `uv run pytest tests/test_clinical_api.py`
- [x] **CLIN-004** (`src/clinical/routes.py`): Implement psychiatric appointment DELETE endpoint with soft-tombstone audit
  - *Verification:* `uv run pytest tests/test_clinical_api.py`
- [x] **CLIN-005** (`src/clinical/models.py`): Add MedicationSchedule model with dosage, frequency, and prescribing doctor
  - *Verification:* `uv run pytest tests/test_clinical_api.py`
- [x] **CLIN-006** (`src/clinical/database.py`): Implement dosage adherence logger supporting custom-date back-dating
  - *Verification:* `uv run pytest tests/test_clinical_api.py`
- [x] **CLIN-007** (`src/clinical/database.py`): Add anti-guilt validation: missed doses logged non-judgmentally without streak penalties
  - *Verification:* `uv run pytest tests/test_clinical_api.py`
- [x] **CLIN-008** (`src/clinical/database.py`): Implement cross-tenant collision detection preventing User B modifying User A records
  - *Verification:* `uv run pytest tests/test_clinical_api.py`
- [x] **CLIN-009** (`src/clinical/latex_packet.py`): Author XeLaTeX template for 30-day psychiatric symptom and dosage summaries
  - *Verification:* `uv run pytest tests/test_clinical_api.py`
- [x] **CLIN-010** (`src/clinical/latex_packet.py`): Implement latexmk -xelatex build runner with PDF output verification
  - *Verification:* `uv run pytest tests/test_clinical_api.py`
- [x] **CLIN-011** (`src/clinical/models.py`): Add MoodCircumplexEntry model (Russell 1980 valence and arousal coordinates)
  - *Verification:* `uv run pytest tests/test_clinical_api.py`
- [x] **CLIN-012** (`src/clinical/service.py`): Implement correlation engine between sleep hours and next-day mood variance
  - *Verification:* `uv run pytest tests/test_clinical_api.py`
- [x] **CLIN-013** (`src/clinical/database.py`): Encrypt stored psychiatric notes using local symmetric key before persistence
  - *Verification:* `uv run pytest tests/test_clinical_api.py`
- [x] **CLIN-014** (`src/clinical/routes.py`): Add /api/v1/clinical/export generating encrypted ZIP archive of history
  - *Verification:* `uv run pytest tests/test_clinical_api.py`
- [x] **CLIN-015** (`src/clinical/routes.py`): Implement upcoming appointment alert webhook dispatching to NetBird LAN
  - *Verification:* `uv run pytest tests/test_clinical_api.py`
