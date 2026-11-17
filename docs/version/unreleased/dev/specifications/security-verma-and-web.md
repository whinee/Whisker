# Domain Specification 6: Security (`PenTester` & `Verma`), Context Tiering, & `lyra-on.top`

- **Status:** Ratified / Binding
- **Governing Interviews:** Specification Interviews 002, 003, & 004 (`Q2.4`, `Q3.32`–`Q3.35`, `Q4.01`–`Q4.05`, `Q4.36`–`Q4.44`), Product Requirements (`REQ-PRIV-01`–`REQ-PRIV-04`), System Architecture (`architecture.md` §5), and Deployment Specification (`deployment/cloudflare-pages.md`)

---

## 1. Multi-Entity Privacy Boundaries & Local PII Redaction (`REQ-PRIV-01`, `REQ-PRIV-02`, `REQ-PRIV-03`)

### 1.1 Strict Entity Partitioning (`REQ-PRIV-01`)
- **Tri-System Isolation:** Strict physical and logical boundary enforcement between:
  - Personal Life & Automation (`P01`)
  - Client Photography Infrastructure (`K11 Klik-A-Snap` / `SnapID`)
  - Corporate Enterprise Systems (`R41 Raizen Systems`)
- **Isolation Rules:** Separate Git author identities, distinct directory trees, independent Restic encryption keys, and isolated database namespaces. Cross-entity references require explicit `SYS.` prefixing.

### 1.2 Pre-Flight Alphanumeric PII Redactor (`REQ-PRIV-02`)
- **Local Interception:** All prompts, context payloads, and tool arguments destined for external LLM APIs pass through `BidirectionalRedactor` (`src/privacy.py`).
- **Alphanumeric Token Dictionary:** Redacts names, phone numbers, client IDs, and IP addresses into deterministic alphanumeric tokens (`VAR_NAME_001`, `VAR_PHONE_001`, `VAR_IP_001`).
- **Syntax Safety Invariant:** Bracketed tokens (e.g. `[REDACTED_NAME]`) are strictly forbidden to prevent syntax errors in `XeLaTeX` templates and JSON parser failures. Responses are seamlessly detokenized in the local terminal/UI surface.

### 1.3 Cryptographic Purge & Tombstone Erasure (`REQ-PRIV-03`)
- **RA 10173 Section 16 Compliance:** Client contracts and production photo sets enforce an automatic 6-month retention queue.
- **Cryptographic Shredding:** Upon human approval in WhiskerWork, the system destroys the client's dedicated Restic repository encryption key and purges local storage, rendering all archived blocks permanently unrecoverable across local disks and Pulsed Media cold storage.

---

## 2. Infrastructure Hardening & Egress Control (`REQ-PRIV-04`, `PenTester`, Authentik)

### 2.1 Network Egress & Docker Isolation (`REQ-PRIV-04`)
- **Internal Bridges:** Central vector databases (`Qdrant`), embedding servers (`TEI`), and backend relational stores (`PostgreSQL`) reside on isolated Docker networks with `internal: true`, blocking public inbound and outbound routing.
- **Forward Proxy Egress:** External agent internet requests route through an allowlisted forward proxy (`whisker-net` on `030`), logging all third-party domain interactions.

### 2.2 `P01.9029.11 PenTester` Remediation & Authentik SSO
- **Vulnerability Ingestion:** Ingest and track automated scan reports from `P01.9029.11 PenTester` across `015` (`DigitalFyre Kuro Neko`), `003`, and `030`.
- **Authentik Protection:** Administrative web surfaces (including Komodo) are locked behind **Authentik SSO (`08012_authentik`)** or restricted exclusively to NetBird mesh IP ranges (`100.86.0.0/16`).
- **60-Second Firewall Deadman Rollback:** Any automated `ufw` or `nftables` rule changes must schedule an automatic 60-second rollback task that aborts only after verified SSH and NetBird health checks confirm ongoing reachability.

---

## 3. `41.45 Verma` Secrets Manager & Agent Ecosystem Hygiene

- **`41.45 Verma`:** Sovereign Phasmolysis **Vaultwarden-wrapper Secrets Manager** (`200` / GitHub `main`), following `41.38 lyra_dev_tools` conventions and exposing optional add-on entry points (`verma.extensions`) for `whiskerledger` and `jdaml`.
- **Skill Auditing Gate (`NVIDIA/SkillEvaluator` & `SkillSpector`):** All local and third-party (`aitmpl.com`) skills are scanned in CI/pre-commit; any skill scoring `< 80/100` or flagging prompt-injection risks is quarantined in `docs/dev/ai/suggestions/`.
- **Tiered `41.41 Personal Context`:** Split `CONTEXT.md` and `AGENTS.md` into **Tier 0 (`CORE-ALWAYS.md`, < 1,200 tokens)** plus on-demand domain overlays (`INFRA`, `ACADEMIC`, `PRIVACY-DPO`, `FRONTEND`) to eliminate agent context overload.
- **Internal Research Proxy & Tooling Concepts:** Deploy `everywall/ladder` on `030` (`whisker-net`) for clean paywall/script-free documentation fetching, and apply anti-slop prose linting, Firefox telemetry hardening (`user.js`), AST static analysis, and traffic/file obfuscation patterns across Whisker.

---

## 4. Static Web Hosting & Cloudflare Pages Edge Deployment

### 4.1 Deployment Pipeline Architecture
- **Build Target:** Static documentation, guides, and API reference compiled to `site/` via `just docs`.
- **Edge CDN Hosting:** Hosted on Cloudflare Pages (`whisker.lyra-on.top`) using official Cloudflare Wrangler CLI (`wrangler`), providing high-availability access with automated SSL/TLS even when local homelab servers are unreachable.
- **Direct Upload Execution:**
  ```bash
  # Production direct deployment via Wrangler
  npx wrangler pages deploy site --project-name=whisker --branch=main
  ```

### 4.2 Automated CI/CD Pipeline
- Automated GitHub Actions workflow (`.github/workflows/deploy-pages.yml`) builds MkDocs and pdoc3 markdown assets on push to `main` and deploys the artifact directory to Cloudflare Pages using `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` secrets.

---

## 5. Creative/Blog JD Re-Organization & SvelteKit `41.28 lyra-on.top`

- **Johnny.Decimal Re-Alignment:**
  - **Poetry:** Relocated to `P01.1x` (Life Admin personal archive).
  - **Creative Writing & Worldbuilding (`Ikobitestan`):** Re-organized into `P01.70-79` (Creative Arts) following structured audit of existing creative directories.
  - **Blog (`P01.9011` / `99.99`):** Published public portfolio outputs indexed cleanly.
- **`41.28 lyra-on.top` Stack:** Authored with **SvelteKit (`@sveltejs/adapter-static`) + `mdsvex` + KaTeX**, styled with Lyra's Cute Level 10 blurple/pastel M3 tokens (`#191a28`, `#ae89ff`, `#fd7da6`, `#75beff`, `#f8e789`) and WCAG AAA contrast.
- **Zero-Leak Publishing Gate:** Posts tagged `published: true` pass through `BidirectionalRedactor` (`src/privacy.py`) + `gitleaks` before deploying to Cloudflare Pages or edge host `015`.
