# Finance & Impulse Cooling Vault

The Finance subsystem within Whisker provides automated transaction ingestion, impulse purchase cooling-off enforcement, subscription renewal alerts, and financial data minimization adhering to RA 10173 standards.

---

## 1. Architectural Overview

The finance pipeline parses transaction receipts, manages an impulse cooling queue, and surfaces proactive subscription alerts:

```
┌────────────────────────────────────────────────────────┐
│ Inbound Financial Receipts (MariBank, Maya, GCash)    │
│ Scraped via IMAP / Local Mailbox Poller                │
└───────────────────────────┬────────────────────────────┘
                            │ Raw Receipt MIME / PDF
                            ▼
┌────────────────────────────────────────────────────────┐
│ Parser & Privacy Sanitizer (src/finance/parser.py)     │
│                                                        │
│  - RA 10173 Data Masking (Strip PII, mask card digits) │
│  - Categorization & Merchant Tokenization              │
│  - Subscription Recurrence Detection                   │
└─────────────┬────────────────────────────┬─────────────┘
              │ Verified Transaction       │ Impulse Purchase Request
              ▼                            ▼
┌───────────────────────────┐┌───────────────────────────┐
│ Ledger Database           ││ Impulse Cooling-Off Vault │
│ (whisker_finance.db)      ││ 5-day / 9-day lock timer  │
└───────────────────────────┘└─────────────┬─────────────┘
                                           │ Timer Expires
                                           ▼
                             ┌───────────────────────────┐
                             │ WhiskerWork Decision Card │
                             │ Confirm or Drop Purchase  │
                             └───────────────────────────┘
```

---

## 2. Automated Receipt Ingestion & Parsing

The transaction scraper checks for incoming digital bank notices without manual data entry:

- **Supported Institutions:** MariBank, Maya, GCash, UnionBank.
- **Data Extracted:** Transaction timestamp, merchant name, currency, gross amount, transaction reference, and category.
- **Deduplication:** Hashing transaction reference ID and timestamp ensures duplicate receipts or retried emails do not produce duplicate entries.

---

## 3. The ₱0 Proportional Impulse Cooling Vault

To prevent impulsive emotional purchases and protect discretionary savings, Whisker implements an automated cooling-off vault:

### Cooling-Off Durations:
- **Researched Purchases (5 Days):** Purchases planned in advance, with documented utility or replacement necessity, are locked for a mandatory **5-day** evaluation interval.
- **Spontaneous Purchases (9 Days):** Novel items, spontaneous retail discoveries, or targeted promotions are locked for a mandatory **9-day** evaluation interval.

### Vault Workflow:
1. When considering a non-essential purchase, the user submits a purchase proposal card to Whisker.
2. The card enters the **Impulse Vault** with a live countdown timer.
3. The allocated funds are categorized as "Committed / Locked" in the discretionary budget.
4. When the countdown reaches zero, the card surfaces in the WhiskerWork Triage Tray:
   - **Confirm:** If genuine utility remains after the cooling period, the user confirms the purchase.
   - **Dismiss:** If interest has faded, the card is dismissed, the funds return to unallocated savings, and the averted expense is logged as a financial win.

---

## 4. Subscription Renewal Radar

Unmonitored recurring subscriptions drain savings through silent auto-renewals. The Subscription Radar detects recurring billing patterns and provides proactive warnings:

### Multi-Stage Alert Timers:
- **T-72 Hours:** First informational alert in WhiskerWork, detailing renewal cost and billing date.
- **T-24 Hours:** Secondary notification with direct vendor cancellation URL and account username.
- **T-2 Hours:** High-priority notification if the subscription card has not been confirmed or dismissed.

---

## 5. RA 10173 Data Minimization & Privacy Invariants

In compliance with Republic Act No. 10173 (Philippine Data Privacy Act):

1. **Card Number Masking:** Full 16-digit PANs are strictly forbidden in databases and log files. The parser retains only the last 4 digits (e.g., `****-****-****-1234`).
2. **Metadata Stripping:** All uploaded receipt images or PDFs have EXIF metadata, GPS coordinates, device serials, and author fields stripped before storage.
3. **Local Encryption:** The SQLite database `whisker_finance.db` is stored under `DATA_DIR` with filesystem permissions restricted to unprivileged UID 1000:1000 (`chmod 600`).
