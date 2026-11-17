# Spec: 6-Month Human-Gated Review Card Before Cryptographic Purge

Status: proposed. Applies to per-client restic repositories (`P01.9x`, `K11.9x`).

## Purpose

Client data is kept in encrypted restic repositories. When a client engagement reaches six months, the repository must not be purged automatically. A person decides whether to extend, anonymize, or purge. This follows the data minimization and erasure duties in RA 10173 (Data Privacy Act), Section 16.

## Rules

1. A daily check lists every per-client repo whose newest snapshot tag or creation record is at least 180 days old.
2. For each match, the system creates one WhiskerWork card. Nothing is deleted by the system.
3. Card title: `Review client repo <repo-name> (6-month mark)`.
4. Card fields: repo name, first and last snapshot dates, snapshot count, contract status (free text, filled by the operator).
5. Card actions, each recorded with a timestamp:
   - `extend`: the contract is extended. Next review in 180 days.
   - `anonymize`: run template or metrics anonymization first, then return to this card.
   - `purge`: crypto-shred the repo. Requires a second confirmation step on the same card.
   - `hold`: no action, card stays open and is re-listed weekly.
6. Purge runs only after the `purge` action and the second confirmation. It removes the restic repo data and its key material on the VPS side. The purge log entry keeps only the repo name, date, and operator.
7. The card and its log live in WhiskerWork, not in git. No client data goes into the card body.

## Non-goals

- No automatic background purge.
- No purge based on a timer alone.

## Open items

- The WhiskerWork card API endpoint is not defined in this repo yet. Wire it to `/api/v1/work/tasks` (existing FastAPI route) once the review-card type is agreed.
- Confirm the retention periods with the contract owner before enabling purge.
