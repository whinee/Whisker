# Domain Specification 2: Hyper.Decimal (`JHdS`), `JDexer` (`jdaml`/`JDJudge`), `FoldHer`, & Pure-Markdown Docs Pipeline

- **Status:** Ratified / Binding
- **Governing Interviews:** Specification Interviews 002, 003, & 004 + Round 5 Overrules (`014.md`–`016.md`)

---

## 1. Canonical Nomenclature & Pronunciations

- **`JHdS` ("Hyper.Decimal"):** Johnny Hyper.Decimal System -- an opt-in superset of standard 2-digit Johnny.Decimal supporting unbounded ($\infty$) nesting depth with **zero** depth warnings.
- **`JDaml` (pronounced `"J-Dam"`):** Standalone YAML AST parser, schema merger, and tree validator package inside `41.29 JDexer`.
- **`WhDaml` (pronounced `"What Damn Hell"`):** Whisker-side Agent Skill (`skills/jdaml/SKILL.md`) wrapping `jdaml` CLI invocations. Zero parser logic lives in Whisker core.
- **`JDJudge`:** The deterministic linter inside `41.29 JDexer`.
- **`WhDafuq` (pronounced `"What Da Fuq"`):** The Whisker constellation's linter interface and policy runner wrapping `JDJudge`.

---

## 2. `JHdS` Grammar, Reserved Zeros & Creative Area Alignment

1. **Unbounded Nesting:** `SYS.AC.ID[.SUB1.SUB2...]` with arbitrary depth ($\infty$) and arbitrary numeric segment widths, inheriting Reserved Zeroes (`00–09`) and Management (`10`) at every level.
2. **Explicit Cross-System Prefix Rule:** Bare relative IDs (`21.030`) resolve to the enclosing system (`P01`); cross-system links (`P01` <-> `CLIENT-A` <-> `CLIENT-B` <-> `CLIENT-C`) **must** include the explicit `SYS.` prefix.
3. **`+` Prefix ("Extend the End", JD `14.21`):** Folders prefixed with `+` (e.g., `+ITEC50 Web Systems and Technologies`) follow Johnny.Decimal's official *Extend the End* specification (`johnnydecimal.com/10-19-concepts/14-advanced/14.21-extend-the-end/`), hosting a full `00–99` sub-grid inside an unnumbered domain/course container.
4. **`00.05 AI` Subfolder Numbering Law:** Per the Johnny.Decimal Handbook, items inside `00.05 AI` start at **`11`** (reserving `00–09` for standard zeros and `10` for management):
   - `11 voice-inbox`
   - `12 memory-proposals`
   - `13 memory-logs`
   - `14 file-of-shame`
   - `15 handoffs`
5. **Creative Arts & Writing Area (`P01.70-79`):**
   - `P01.70-79` is designated as the general **Creative Arts, Writing & Design** area (covering creative writing drafts, visual art/design explorations, audio/music compositions, and archived/historical fiction projects), without over-indexing on any single legacy story world.
   - Personal poetry resides in `P01.1x` (Life Admin), while published portfolio outputs reside in `P01.90-99`.
6. **Opt-In JDex Note Pairing (`--require-jdex-notes`):** Storage-only folders without a corresponding `P01d` Markdown note are permitted by default; `JDJudge` / `WhDafuq` exposes `--require-jdex-notes` to flag unindexed storage folders during audits.

---

## 3. Schema Privacy Overlays & Pure-Markdown `docs/` Invariant

1. **Three-File Schema Split:**
   - `systems/P01/schema.yaml`: Publicly shareable non-sensitive structure.
   - `systems/P01/.private.schema.yaml`: Gitignored overlay concealing `P01.1x` (`10-19 Life Admin`), encrypted via `chezmoi` `age` when synced.
   - `systems/P01/schema.example.yaml`: Sanitized starter template for public users.
   - Proprietary system schemas (other entities' system IDs and P01 sub-system IDs) are **never** stored inside `docs/` or tracked repositories.
2. **Pure-Markdown `docs/` Invariant (No CSS/JS Assets in `docs/`):**
   - `docs/` contains strictly human-authored Markdown documentation and generated pdoc3 API Markdown (`docs/version/unreleased/api/`).
   - Custom MkDocs theme stylesheets live in **`dev/templates/mkdocs/stylesheets/extra.css`** (never `docs/stylesheets/extra.css`), and `just docs` copies `dev/templates/mkdocs/stylesheets/extra.css` into `site/stylesheets/extra.css` right after `mkdocs build -d site/`.
3. **Browser Access Policy:** Agents may use Lyra's logged-in Firefox profile and read `forum.johnnydecimal.com` plus public concept pages (`johnnydecimal.com/10-19-concepts/...`), but are strictly forbidden from accessing paid Johnny.Decimal University / workbook pages.

---

## 4. `41.39 FoldHer` Client-Side Folder Templating Service

- **Architecture:** 100% static SvelteKit 5 web application hosted on Cloudflare Pages (`foldher.lyra-on.top`) with zero backend server CPU cost, paired with non-interactive `lyra project init` CLI support.
- **Canonical Format:** `foldher.yaml` / `foldher.schema.json` (with optional bidirectional import/export for `JDaml` / `JHdS` schemas).
- **Client-Side `.zip` Engine:** Compiles folder templates into downloadable `.zip` archives **100% client-side inside the user's browser** (`fflate` / `JSZip` WebWorker), automatically placing `.gitkeep` inside empty leaf directories so OS/Git extractors preserve the tree.
