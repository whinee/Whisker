# Security, Privacy & Fleet Governance

This specification outlines the security architecture, data privacy safeguards, threat modeling, and fleet management protocols implemented across Whisker.

---

## 1. System Isolation & Multi-Tenant Firewalls

Whisker enforces strict boundary separation across distinct tenant systems (`P01`, `CLIENT-A`, `CLIENT-B`):

```
┌────────────────────────────────────────────────────────┐
│ Whisker Ingress Security Gateway                       │
└───────────────────────────┬────────────────────────────┘
                            │ Evaluates Header: X-System-ID
                            ▼
┌────────────────────────────────────────────────────────┐
│ System Boundary Firewall (src/core/firewall.py)        │
│ Check: X-System-ID in ALLOWED_SYSTEM_IDS               │
└─────────────┬────────────────────────────┬─────────────┘
              │ Allowed                    │ Denied
              ▼                            ▼
┌───────────────────────────┐┌───────────────────────────┐
│ Route to Isolated Tenant  ││ HTTP 403 Forbidden        │
│ Scoped DB & Memory Vault  ││ Log Security Violation    │
└───────────────────────────┘└───────────────────────────┘
```

### Isolation Invariants:
1. **Tenant Code Verification:** All API calls must declare the caller system code. If `X-System-ID` does not match `WHISKER_SYSTEM` or an authorized entry in `ALLOWED_SYSTEM_IDS`, the request is rejected immediately with HTTP 403.
2. **Database Separation:** Tenant data is partitioned either by dedicated SQLite files or strict schema-level tenant keys with foreign key isolation.
3. **Cross-Tenant Vector Isolation:** Qdrant collections enforce payload metadata filters on all similarity queries (`filter: {must: [{key: "system_id", match: {value: target_system}}]}`).

---

## 2. Bidirectional Alphanumeric PII Redaction Pipeline

Whisker protects personal privacy when dispatching prompts to external frontier LLM providers (Anthropic, Google, OpenRouter):

```
┌────────────────────────────────────────────────────────┐
│ Local Agent / Chat Prompt                              │
│ "Schedule Dr. Santos at 0917-123-4567 for user Lyra"   │
└───────────────────────────┬────────────────────────────┘
                            │ Outbound Redaction Filter
                            ▼
┌────────────────────────────────────────────────────────┐
│ Redactor (src/privacy.py)                              │
│ - Replaces names, phones, emails, tokens with hashes   │
│ - Stores token mapping in transient memory map         │
└───────────────────────────┬────────────────────────────┘
                            │ Sanitized Prompt
                            ▼
┌────────────────────────────────────────────────────────┐
│ External Frontier LLM (Anthropic / Google)             │
│ "Schedule [NAME_1] at [PHONE_1] for user [NAME_2]"     │
└───────────────────────────┬────────────────────────────┘
                            │ Inbound Stream Response
                            ▼
┌────────────────────────────────────────────────────────┐
│ Rehydrator (src/privacy.py)                            │
│ Injects original values back into local UI display     │
└────────────────────────────────────────────────────────┘
```

### Redaction Rules:
- **Phone Numbers:** Matched and replaced with `[PHONE_N]`.
- **Email Addresses:** Matched and replaced with `[EMAIL_N]`.
- **Personal Names:** Filtered against known entity dictionaries and replaced with `[NAME_N]`.
- **IP Addresses:** Local private subnets (`10.0.0.0/8`, `192.168.0.0/16`, `100.64.0.0/10`) replaced with `[IP_N]`.
- **High-Entropy Tokens:** Strings matching secret keys, passwords, or hex tokens replaced with `[SECRET_N]`.

---

## 3. Network Defense & 60-Second Deadman Rollback

Remote firewall reconfigurations on homelab or cloud nodes carry the risk of accidental operator lockout. Whisker fleet tools enforce a deadman rollback safeguard:

```bash
# Example invocation of deadman firewall script
whisker fleet firewall apply --ruleset /etc/nftables.conf --deadman 60
```

### Safeguard Mechanism:
1. The script saves the current running firewall ruleset to a backup location (`/var/run/firewall.backup`).
2. The new ruleset is applied and a background countdown daemon starts (default: 60 seconds).
3. The operator must execute a confirmation ping within 60 seconds (`whisker fleet firewall confirm`).
4. If the confirmation ping is not received before the timer expires, the daemon automatically reloads the backup ruleset, restoring connectivity.

---

## 4. Multi-Tier Agent Execution Governance

Autonomous agents executing shell commands or code modifications operate under strict security rings:

- **Ring 0 (Deterministic Linters & Tests):** Headless, non-interactive execution (`uv run pytest`, `ruff check`). Permitted without manual prompts.
- **Ring 1 (Filesystem Modifications):** Bounded file edits within the project repository. Permitted, but Git staging must use explicit file paths (never `git add -A` or `git add -a`).
- **Ring 2 (Service Restarts & Container Control):** Docker Compose restarts, local service lifecycle. Requires explicit task grant.
- **Ring 3 (Network & Remote Infrastructure):** External API deployments, Ansible playbooks, offsite backups. Requires human operator confirmation.
- **Ring 4 (Destructive Actions & Secret Mutation):** Permanent deletions, disk repartitioning, master key rotation. Strictly requires interactive dual-confirmation.

---

## 5. Workstation Parity & Fleet Automation (Ansible)

Workstations and server nodes across the fleet are kept in synchronized state using Ansible playbooks located in `deploy/ansible/`:

- **Preflight Snapshots:** `deploy/ansible/playbooks/preflight_backup.yaml` generates a Restic and Btrfs snapshot before configuration changes.
- **Workstation Parity:** `deploy/ansible/playbooks/workstation_parity.yaml` ensures package versions, PipeWire configs, systemd services, and developer toolchains (`uv`, `just`, `docker-ce`) are identical across nodes.
- **Inventory Groups:** Partitioned cleanly in `deploy/ansible/inventory/` across `workstations`, `family`, and server hosts.
