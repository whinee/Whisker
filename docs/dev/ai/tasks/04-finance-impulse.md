# Workstream: Finance & Impulse Vault

Target Domain File: `docs/dev/ai/tasks/04-finance-impulse.md`
Total Tasks: 15

---

- [x] **FIN-001** (`src/finance/receipt_scraper.py`): Implement MariBank CSV header detection and validation
  - *Verification:* `uv run pytest tests/test_finance.py`
- [x] **FIN-002** (`src/finance/receipt_scraper.py`): Parse transaction dates, amounts, merchant names, and reference IDs
  - *Verification:* `uv run pytest tests/test_finance.py`
- [x] **FIN-003** (`src/finance/cooling_off.py`): Implement 9-day impulse cooling vault for major discretionary purchases
  - *Verification:* `uv run pytest tests/test_finance.py`
- [x] **FIN-004** (`src/finance/cooling_off.py`): Implement 5-day impulse cooling vault for medium purchases
  - *Verification:* `uv run pytest tests/test_finance.py`
- [x] **FIN-005** (`src/finance/cooling_off.py`): Enforce P0 balance locking: locked funds cannot be released until timer expires
  - *Verification:* `uv run pytest tests/test_finance.py`
- [x] **FIN-006** (`src/finance/subscriptions.py`): Implement subscription renewal tracker scanning recurring transaction intervals
  - *Verification:* `uv run pytest tests/test_finance.py`
- [x] **FIN-007** (`src/finance/subscriptions.py`): Generate 48-hour proactive cancellation alert card on WhiskerWork board
  - *Verification:* `uv run pytest tests/test_finance.py`
- [x] **FIN-008** (`src/finance/cooling_off.py`): Author URL interceptor capturing ecommerce checkout links into cooling vault
  - *Verification:* `uv run pytest tests/test_finance.py`
- [x] **FIN-009** (`src/finance/models.py`): Define ExpenseCategory, TransactionRecord, and CoolingVaultItem schemas
  - *Verification:* `uv run pytest tests/test_finance.py`
- [x] **FIN-010** (`src/finance/models.py`): Add RA 10173 financial data minimization: mask all but last 4 card digits
  - *Verification:* `uv run pytest tests/test_finance.py`
- [x] **FIN-011** (`src/finance/receipt_scraper.py`): Implement receipt image EXIF metadata scrubber before local storage
  - *Verification:* `uv run pytest tests/test_finance.py`
- [x] **FIN-012** (`src/finance/routes.py`): Implement /api/v1/finance/transactions CRUD endpoints
  - *Verification:* `uv run pytest tests/test_finance.py`
- [x] **FIN-013** (`src/finance/routes.py`): Add spending variance calculator comparing current week to 4-week average
  - *Verification:* `uv run pytest tests/test_finance.py`
- [x] **FIN-014** (`src/finance/cooling_off.py`): Add post-cooling reflection prompt asking if purchase is still desired
  - *Verification:* `uv run pytest tests/test_finance.py`
- [x] **FIN-015** (`src/finance/routes.py`): Implement encrypted financial backup export endpoint
  - *Verification:* `uv run pytest tests/test_finance.py`
