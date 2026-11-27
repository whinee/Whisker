# Domain Specification 5: Life-Management Suite, Clinical `Pebble Recall`, Jobs, & Homework

- **Status:** Ratified / Binding
- **Governing Interviews:** Specification Interviews 002, 003, & 004 (`Q5.1`–`Q5.5`, `Q3.26`–`Q3.31`, `Q4.21`–`Q4.35`), Pebble Recall Clinical Specification (`pebble-recall-clinical.md`), Product Requirements, and System Architecture (`architecture.md`)

---

## 1. Financial Guardrails (`MariBank` & `₱0` Proportional Cooling-Off Vault)

- **Currency & Payment Channels:** `₱` PHP (default) and `$` USD (VPS/SaaS subscriptions). **MariBank** is the primary tracked payment channel; **GCash is SMS-blocked and banned**.
- **Email Receipt Scraper:** Isolated IMAP/OAuth2 reader on `030` parses incoming MariBank, Shopee/Shopee VIP, Lazada, Steam, and VPS receipts, extracting `(merchant, amount, currency, timestamp, category)` and deducting actual expenses from the MariBank balance tracker.
- **Subscription Trial Alarms:** Detects `"free trial"` / `"renews automatically"` emails and schedules high-priority calendar alarms + WhiskerWork cards at **`T-72h`**, **`T-24h`**, and **`T-2h`** with direct cancellation links.
- **`₱0` Proportional Impulse-Buy Cooling-Off Vault:**
  - Threshold set to **`₱0`** (indiscriminate cooling-off while job-seeking).
  - Base cooldown targets **9 days** for unresearched impulse buys and **5 days** for audited buys where alternatives were compared (e.g., CM5 vs. Orange Pi), scaled proportionally by price and rounded up to the nearest day (`>= 12h`) or next hour (`< 12h`).

---

## 2. Clinical `41.33 Pebble Recall` Port & Editable Psychiatrist Packet

- **Clean-Room Feature Port:** Port 100% of the features and concepts from `41.33 phasmolysis-pebble-recall` (`phasmolysis-team/phasmolysis-pebble-recall`) plus Round 3/4 clinical requirements into Whisker's core stack -- **100% anti-guilt UX** (zero streaks, zero absence shaming).
- **3–5 Day Pre-Visit Editable Summary:** Automatically compiles a structured clinical summary (mood states, sleep hours, medication adherence, notable triggers) **3 to 5 days before** every psychiatrist appointment, opening an editable review card in WhiskerWork with source citations so Lyra can remove any AI hallucinations before rendering the printable **`latexmk -xelatex` PDF**.

---

## 3. LinkedIn/Indeed Job Queue & PDF-Only Homework Assistant

- **Morning Job Queue (`LinkedIn` & `Indeed` Only):**
  - Parses incoming job alert emails (zero background LinkedIn DOM scraping to prevent account bans).
  - **3-Notch Desperation Dial:** Notch 1 Selective (`>= 75%`), Notch 2 Balanced (`>= 50%`), Notch 3 Survival (`>= 25%`), always enforcing the Principle Blocklist (no gambling/POGO, crypto scams, unpaid internships, or personal-machine spyware).
  - Compiles tailored CV + Cover Letter PDFs using Lyra's XeLaTeX Resume Template and opens the real `WhiskerDesktop` browser tab for 1-click human review/submission.
- **Homework Assistant (`Google Classroom`, `Messenger`, & `LaTeX`):**
  - **Dual-Mode Rule:** Major thesis/formal papers use structural `[WRITE: ...]` scaffolding; routine coursework generates working solutions.
  - **Personal Experience Seed Box:** Every coursework card includes a multi-line free-text / voice comment box where Lyra enters her lived experiences and angle *before* essay drafting so outputs reflect her authentic voice.
  - **PDF-Only Export:** Compiles deliverables strictly to **PDF via `latexmk -xelatex`** (zero `.docx`).

---

## 4. Client Cloud (`21.036 ckn-opencloud`), Custom Calendar Sync, & Groupmate Reminders

- **Client/Worker Sync (`21.036 ckn-opencloud`):** Use active `ckn-opencloud` (`21.036`) with native desktop sync clients for `CLIENT-A`, `CLIENT-B`, and `P01.9x` workers/clients (retiring broken `08002_copyparty` and rejecting Google Drive).
- **Personal Calendar Sync:** Reject Nextcloud as bloated; build Whisker's lightweight 2-way CalDAV / Google Calendar sync daemon.
- **Groupmate Reminders (`Discord` & `Messenger` Only):** 1-click Discord Webhook/Bot send; for Facebook Messenger, copy drafted message to clipboard and open the exact thread URL in `WhiskerDesktop` for 1-click human paste (preventing Meta anti-bot bans).
- **Voice Memo Pipeline (`00.05 AI/11 voice-inbox`):** Local `faster-whisper` transcribes vocalized ideas, cleans filler words and phonetic terms via Personal Context glossary (preserving raw transcript in `<details>`), routes to `00.05 AI/11 voice-inbox` or matched folder, and always pins an unread card in WhiskerWork's Ideas Bin.
