# Specification: 6-Month Human-Gated Client Review Card Before Cryptographic Purge

- **Status:** Ratified / Binding
- **Applies To:** Per-client encrypted Restic repositories (`P01.49.12`, `CLIENT-A.49.12`)
- **Governing Law:** Philippine Data Privacy Act of 2012 (RA 10173), Section 16 (Right to Erasure and Blocking)

---

## 1. Purpose

Client engagement data is backed up in isolated, per-client encrypted Restic repositories on Pulsed Media (`Eternal Väinämöinen`). When a client engagement reaches **6 months (180 days)** post-delivery, data must **never** be deleted silently by a background cron job. Instead, the system surfaces a human-gated triage card in **WhiskerWork** so Lyra can verify contract extensions, anonymize reusable templates/metrics, and explicitly confirm cryptographic shredding.

---

## 2. Operational Rules

1. **Daily Expiration Scan:** A daily check inspects every per-client Restic repository whose newest snapshot or engagement completion timestamp is at least **180 days** old.
2. **WhiskerWork Triage Card Creation:** For each match, the backend (`POST /api/v1/work/tasks`, persisted in PostgreSQL via SQLModel + Alembic) creates one high-priority card in WhiskerWork with title `Review client repo <repo-name> (6-month mark)`.
3. **Card Metadata (Zero Client PII):** Displays only repository slug, first/last snapshot dates, snapshot count, and an editable contract-status note field. Never inject student names, IDs, or photos into the card body.
4. **Four Explicit Operator Actions (Logged with Timestamp):**
   - `extend`: Contract renewed; snooze next review for 180 days.
   - `anonymize`: Extract and sanitize reusable ID layout templates, dummy CSV schemas, and aggregate batch metrics (e.g., card count and render duration) before returning to the card for purge confirmation.
   - `purge`: Cryptographically shred the repository after a **second confirmation prompt** on the same card -- destroying the client's dedicated 32-byte encryption key in Vaultwarden (`08005_vaultwarden`) and deleting the remote Restic repository directory (`rm -rf`) on Eternal Väinämöinen.
   - `hold`: Defer decision; re-surface weekly in WhiskerWork.
5. **Immutable Audit Entry:** Append a sanitized audit row (`repo-name`, `action`, `timestamp`, `operator`) to the PostgreSQL audit log and `00-09 System/00 Management/05 AI/13 memory-logs/`.
