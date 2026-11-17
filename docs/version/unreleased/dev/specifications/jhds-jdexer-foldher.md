# Domain Specification 2: Hyper.Decimal (`JHdS`), `JDexer` (`jdaml`/`JDJudge`), & `FoldHer`

- **Status:** Ratified / Binding
- **Governing Interviews:** Specification Interviews 002, 003, & 004 (`1a`–`1c`, `Q4.1`–`Q4.3`, `Q3.10`–`Q3.14`, `Q4.35`, `Q4.38`–`Q4.39`)

---

## 1. Canonical Nomenclature & Pronunciations

- **`JHdS` ("Hyper.Decimal"):** Johnny Hyper.Decimal System — an opt-in superset of standard 2-digit Johnny.Decimal supporting unbounded ($\infty$) nesting depth with **zero** depth warnings.
- **`JDaml` (pronounced `"J-Dam"`):** Standalone YAML AST parser, schema merger, and tree validator package inside `41.29 JDexer`.
- **`WhDaml` (pronounced `"What Damn Hell"`):** Whisker-side Agent Skill (`skills/jdaml/SKILL.md`) wrapping `jdaml` CLI invocations. Zero parser logic lives in Whisker core.
- **`JDJudge`:** The deterministic linter inside `41.29 JDexer`.
- **`WhDafuq` (pronounced `"What Da Fuq"`):** The Whisker constellation's linter interface and policy runner wrapping `JDJudge`.

---

## 2. `JHdS` Grammar & Johnny.Decimal Rules

1. **Unbounded Nesting:** `SYS.AC.ID[.SUB1.SUB2...]` with arbitrary depth ($\infty$) and arbitrary numeric segment widths, inheriting the Reserved Zeroes (`00–09`) and Management (`10`) grid at every level.
2. **Explicit Cross-System Prefix Rule:**
   - Inside a known single-system context (`P01`), bare relative IDs (e.g., `21.030`) resolve to the enclosing system (`P01`).
   - Whenever cross-referencing between different systems (`P01` <-> `K11` <-> `R41` <-> `A01`), the explicit `SYS.` prefix is **mandatory** and never omitted.
3. **`+` Prefix ("Extend the End" — JD `14.21`):** Folders prefixed with `+` (e.g., `+ITEC50 Web Systems and Technologies`) follow Johnny.Decimal's official *Extend the End* specification (`johnnydecimal.com/10-19-concepts/14-advanced/14.21-extend-the-end/`), hosting a full `00–99` sub-grid inside an unnumbered domain/course container.
4. **`00.05 AI` Subfolder Numbering Law:** Per the Johnny.Decimal Handbook, items inside `00.05 AI` start at **`11`** (reserving `00–09` for standard zeros and `10` for management):
   - `11 voice-inbox` (raw & transcribed audio memos)
   - `12 memory-proposals` (quarantined WhiskerLedger proposals)
   - `13 memory-logs` (approved append-only AI memories)
   - `14 file-of-shame` (excluded errata archive)
   - `15 handoffs` (PCH & session archives)
5. **Opt-In JDex Note Pairing (`--require-jdex-notes`):** Storage-only folders without a corresponding `P01d` Markdown note are permitted by default; `JDJudge` / `WhDafuq` exposes `--require-jdex-notes` to flag unindexed storage folders when auditing.

---

## 3. Schema Privacy Overlays & Browser Guardrails

1. **Three-File Schema Split:**
   - `systems/P01/schema.yaml`: Publicly shareable non-sensitive structure.
   - `systems/P01/.private.schema.yaml`: Gitignored overlay concealing `P01.1x` (`10-19 Life Admin`, derived from Johnny Noble's paid Life Admin system), encrypted via `chezmoi` `age` when synced.
   - `systems/P01/schema.example.yaml`: Sanitized starter template for public users.
   - `JDaml` automatically deep-merges `schema.yaml` + `.private.schema.yaml` locally; `gitleaks` and pre-commit hooks block any commit containing `P01.1x`, `A01`, `K11`, or `R41` structure strings.
2. **Browser Access Policy:** Agents may use Lyra's logged-in Firefox profile and read `forum.johnnydecimal.com` plus public concept pages (`johnnydecimal.com/10-19-concepts/...`), but are strictly forbidden from accessing paid Johnny.Decimal University / workbook pages.

---

## 4. `41.39 FoldHer` Client-Side Folder Templating Service

- **Architecture:** 100% static SvelteKit web application hosted on Cloudflare Pages (`foldher.lyra-on.top`) with zero backend server CPU cost.
- **Canonical Format:** `foldher.yaml` (with optional bidirectional import/export for `JDaml` / `JHdS` schemas).
- **Client-Side `.zip` Engine:** Compiles folder templates into downloadable `.zip` archives **100% client-side inside the user's browser** (`fflate` / `JSZip` WebWorker), automatically placing `.gitkeep` inside empty leaf directories so OS/Git extractors preserve the tree.
