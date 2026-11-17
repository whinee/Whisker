# Specification Drafts & Schema Confidentiality Policy

This directory holds active specification drafts prior to ratification into `docs/version/unreleased/dev/specifications/`.

## Strict Confidentiality Invariant

- **Forbidden in Tracked Docs:** Internal directory schemas and client structures for `A01`, `K11` (`Klik-A-Snap`), `R41` (`Raizen Systems`), and `P01.1x` (`10-19 Life Admin`) are **strictly forbidden** inside tracked documentation or `site/` builds.
- **Where Private Schemas Live:** Store private system schemas exclusively in gitignored local overlays (`systems/<SYS>/.private.schema.yaml`) encrypted via `chezmoi` `age`, and commit only sanitized `*.example.yaml` templates.
