# Whisker Career Automation Specification

The Career subsystem provides automated ATS resume compilation, structured employer posting scraping, portfolio artifact generation, and verified skill credentialing.

## 1. ATS Resume Generation via XeLaTeX

Resume documents are generated deterministically from versioned YAML data profiles:
- **Typesetting Engine:** Compiles resume variants using `latexmk -xelatex` with strict microtype parameters, producing ATS-parseable PDF output without non-standard glyph corruption.
- **Skill Fact-Checking:** Every skill claimed in an exported profile must map to an empirical repository reference or completed project index in the local database. Freeform skills lacking evidence are rejected at compile time.
- **Data Privacy Protection:** Personal contact information is filtered according to privacy policies, substituting generic RFC example addresses when generating public previews.

## 2. Structured Job Postings Scraper

The ingestion worker queries external job listings using declarative schema extractors:
- **Supported Platforms:** Supports structured extractors for Greenhouse, Lever, and standard job board APIs.
- **Deduplication:** Listings are hashed by company identifier and normalized role title, preventing duplicate records from entering review queues.
- **Match Scoring:** Evaluates posting requirements against local competency profiles using weighted keyword vector comparison.

## 3. Browser Application Workflow

The application runner assists with form completion while maintaining human oversight:
- **SSRF and Navigation Guards:** The browser driver restricts navigation strictly to validated employer domains, blocking local network ranges (including `10.0.0.0/24` and `100.86.0.0/16`).
- **Human Approval Gate:** Form submission requires an explicit operator confirmation token before firing final HTTP POST requests.
