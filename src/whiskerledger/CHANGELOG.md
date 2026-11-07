# Changelog

All notable changes to WhiskerLedger will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Release automation script (`scripts/publish_ghcr.sh`) to build, tag (`latest`, `<version>`, `<git-sha>`), and publish Docker images to GitHub Container Registry with push guards.

## [0.1.0] - 2026-11-03

### Added
- Standalone Docker Compose architecture running API, TEI (text-embeddings-inference), and Qdrant in a single isolated stack.
- Multi-network topology isolating TEI and Qdrant on a private internal backend network while bridging the API to the external Open WebUI network.
- Explicit non-root UID/GID execution for the API and unprivileged container image for Qdrant.
- Long-syntax Docker Compose bind mounts with `create_host_path: false` for strict path isolation.
- Read-only knowledge repository mount and dedicated read-write memory mount.
- Hybrid search combining dense embeddings (Qdrant) and lexical full-text search (SQLite FTS5) via Reciprocal Rank Fusion (RRF).
- Background asynchronous indexing pipeline with path filtering and incremental SHA256 change detection.
- Configurable exclusion policies supporting path prefixes, regex terms, and directory exclusions (`config/index-policy.yaml`).
- Memory proposal API (`POST /v1/memory/proposals`) creating inbox markdown files for human-in-the-loop review.
- Open WebUI integration filter (`open-webui/whiskerledger_filter.py`) with strict prompt injection sanitization and message history cleanup.
- Clean export script (`scripts/export_standalone.sh`) for packaging the service into a standalone public repository without monorepo metadata.
- Comprehensive API reference documentation (`docs/api.md`).
- Generic `.env.example` template with complete deployment instructions.
