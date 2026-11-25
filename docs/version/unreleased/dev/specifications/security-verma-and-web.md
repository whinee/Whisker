# Domain Specification 6: Security (`PenTester` & `Verma`), Context Tiering, Anti-Slop & `lyra-on.top`

- **Status:** Ratified / Binding
- **Governing Interviews:** Specification Interviews 002, 003, & 004 + Round 5 Overrules (`013.md`–`016.md`)

---

## 1. Multi-Entity Privacy Boundaries & Local PII Redaction (`REQ-PRIV-01`–`03`)

- **Tri-System Isolation:** Strict physical and logical isolation between `P01` (personal), `CLIENT-A` (client photography/IDs), and `CLIENT-B` (corporate SME software). Cross-entity access triggers an insistent boundary warning requiring a session-scoped override (`override_until_session_close`).
- **Pre-Flight Alphanumeric PII Redactor (`src/privacy.py`):** Outbound payloads to external LLM APIs pass through `BidirectionalRedactor` using pure alphanumeric tokens (`VAR_USER_GOV_NAME_001`, `VAR_USER_EMAIL_001`, `VAR_LAN_IP_001`). Bracketed tokens (`[REDACTED]`) are strictly banned to preserve XeLaTeX and JSON syntax.
- **RA 10173 Section 16 Cryptographic Erasure:** Managed via the 6-month human-gated WhiskerWork review card (`backup-review-card.md`), destroying the client's dedicated Restic key in Vaultwarden and purging remote storage blocks upon operator confirmation.

---

## 2. `P01.9029.11 PenTester` Remediation & 60-Second Deadman Firewall

- **Vulnerability Ingestion:** Parses `P01.9029.11 PenTester` stdout and Markdown reports across `015` (`DigitalFyre Kuro Neko`), `003`, and `030`.
- **Authentik SSO & NetBird Allowlists:**
  - Fronts all administrative web UIs (including Komodo) behind **Authentik SSO (`08012_authentik`)**.
  - Restricts non-HTTP services (`22` SSH, `8120` Komodo Periphery, SMB/NFS, `2222` Gitea SSH) strictly to NetBird (`100.86.0.0/16`) and LAN (`10.0.0.0/24`), keeping only public web ingress (`80`, `443`) and NetBird relay (`33073`) open on `015`.
  - **60-Second Firewall Deadman Rollback:** Every `nftables` change saves `/root/fw-good.nft` and arms `systemd-run --on-active=60 --unit=fw-rollback /usr/sbin/nft -f /root/fw-good.nft`, canceling the rollback timer only after verified NetBird/LAN health checks pass.

---

## 3. `41.45 Verma` Secrets Manager & Agent Ecosystem Hygiene

- **`41.45 Verma`:** Sovereign Phasmolysis **Vaultwarden-wrapper Secrets Manager** (`200` / GitHub `main`), following `41.38 lyra_dev_tools` conventions and exposing optional add-on entry points (`verma.extensions`) for `whiskerledger` and `jdaml`.
- **Skill Auditing Gate (`NVIDIA/SkillEvaluator` & `SkillSpector`):** All local and third-party (`aitmpl.com`) skills are scanned in CI/pre-commit; any skill scoring `< 80/100` or flagging prompt-injection risks is quarantined in `docs/dev/ai/suggestions/`.
- **Anti-Slop Prose & Code Hygiene (`erkamyaman/unslopovich`):** Integrate anti-AI-slop prose/documentation linting (`unslopovich` concepts) into `just lint` / `just docs` alongside Firefox telemetry hardening (`user.js`), AST static analysis, and traffic/file obfuscation patterns.
- **Tiered `41.41 Personal Context`:** Split `CONTEXT.md` and `AGENTS.md` into **Tier 0 (`CORE-ALWAYS.md`, < 1,200 tokens)** plus on-demand domain overlays (`INFRA`, `ACADEMIC`, `PRIVACY-DPO`, `FRONTEND`) to prevent agent context overload.
- **Internal Research Proxy:** Deploy `everywall/ladder` (`127.0.0.1:8130` on `whisker-net`) for paywall/script-free documentation retrieval.

---

## 4. Creative/Blog JD Re-Organization & SvelteKit `41.28 lyra-on.top`

- **Johnny.Decimal Alignment:**
  - **Poetry:** Resides in `P01.1x` (Life Admin personal archive).
  - **Creative Arts, Writing & Design:** Resides in `P01.70-79` (covering creative writing, visual art/design drafts, audio compositions, and historical fiction projects).
  - **Blog & Portfolio Outputs:** Resides in `P01.90-99` (`P01.9011` / `99.99`).
- **`41.28 lyra-on.top` Stack:** Built with **SvelteKit (`@sveltejs/adapter-static`) + `mdsvex` + KaTeX**, styled with Lyra's Cute Level 10 blurple/pastel M3 tokens (`#191a28`, `#ae89ff`, `#fd7da6`, `#75beff`, `#f8e789`) and WCAG AAA contrast.
- **Zero-Leak Publishing Gate:** Posts tagged `published: true` pass through `BidirectionalRedactor` (`src/privacy.py`) + `gitleaks` before deploying to Cloudflare Pages (`whisker.lyra-on.top`) or `015`.
