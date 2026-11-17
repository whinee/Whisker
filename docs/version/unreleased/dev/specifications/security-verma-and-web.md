# Domain Specification 6: Security (`PenTester` & `Verma`), Context Tiering, & `lyra-on.top`

- **Status:** Ratified / Binding
- **Governing Interviews:** Specification Interviews 002, 003, & 004 (`Q2.4`, `Q3.32`–`Q3.35`, `Q4.01`–`Q4.05`, `Q4.36`–`Q4.44`)

---

## 1. `P01.9029.11 PenTester` Remediation & Authentik SSO

- **Report Ingestion:** Parse `P01.9029.11 PenTester` stdout and Markdown vulnerability reports across `015` (`DigitalFyre Kuro Neko`), `003`, and `030`.
- **Hardening Controls:**
  - Lock all exposed administrative endpoints (including Komodo) behind **Authentik SSO (`08012_authentik`)** or NetBird-only (`100.86.0.0/16`) firewall rules.
  - **60-Second Firewall Deadman Rollback:** Any automated `ufw` / `nftables` change on `003`, `030`, or `015` must schedule an automatic 60-second rollback job that cancels only after verified SSH/NetBird health check succeeds.

---

## 2. `41.45 Verma` Secrets Manager & Agent Ecosystem Hygiene

- **`41.45 Verma`:** Sovereign Phasmolysis **Vaultwarden-wrapper Secrets Manager** (`200` / GitHub `main`), following `41.38 lyra_dev_tools` conventions and exposing optional add-on entry points (`verma.extensions`) for `whiskerledger` and `jdaml`.
- **Skill Auditing Gate (`NVIDIA/SkillEvaluator` & `SkillSpector`):** All local and third-party (`aitmpl.com`) skills are scanned in CI/pre-commit; any skill scoring `< 80/100` or flagging prompt-injection risks is quarantined in `docs/dev/ai/suggestions/`.
- **Tiered `41.41 Personal Context`:** Split `CONTEXT.md` and `AGENTS.md` into **Tier 0 (`CORE-ALWAYS.md`, < 1,200 tokens)** plus on-demand domain overlays (`INFRA`, `ACADEMIC`, `PRIVACY-DPO`, `FRONTEND`) to eliminate agent context overload.
- **Internal Research Proxy & Tooling Concepts:** Deploy `everywall/ladder` on `030` (`whisker-net`) for clean paywall/script-free documentation fetching, and apply anti-slop prose linting, Firefox telemetry hardening (`user.js`), AST static analysis, and traffic/file obfuscation patterns across Whisker.

---

## 3. Creative/Blog JD Re-Organization & SvelteKit `41.28 lyra-on.top`

- **Johnny.Decimal Re-Alignment:**
  - **Poetry:** Move into `P01.1x` (Life Admin personal archive).
  - **Creative Writing & Worldbuilding (`Ikobitestan`):** Re-organize into `P01.70-79` (Creative Arts) after auditing existing `50-59`/`60-69`/`70-79` directories.
  - **Blog (`P01.9011` / `99.99`):** Keep published portfolio outputs indexed cleanly.
- **`41.28 lyra-on.top` Stack:** Build with **SvelteKit (`@sveltejs/adapter-static`) + `mdsvex` + KaTeX**, styled with Lyra's Cute Level 10 blurple/pastel M3 tokens (`#191a28`, `#ae89ff`, `#fd7da6`, `#75beff`, `#f8e789`) and WCAG AAA contrast.
- **Zero-Leak Publishing Gate:** Posts tagged `published: true` pass through `BidirectionalRedactor` (`src/privacy.py`) + `gitleaks` before deploying to Cloudflare Pages / `015`.
