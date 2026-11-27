# Whisker Core Specification

Whisker Core provides the foundational HTTP service, authentication pipeline, background worker orchestration, and persistent storage routing for the modular personal cyberdeck.

## 1. Architectural Architecture and Service Lifespan

Whisker Core runs as a FastAPI application configured with explicit lifespan management. At startup, the service establishes asynchronous connection pools, initializes SQLite Write-Ahead Logging (WAL) pragmas (including busy timeout thresholds set to 5000 milliseconds), and verifies table migrations. On shutdown, connection pools and background tasks are cleanly disposed to prevent lock contention and database corruption.

## 2. Model Routing and LLM-Assisted Inference

Conversational assistance operates via model-guided inference with deterministic fallback boundaries:
- **Primary Model Provider:** Client requests route through frontier Anthropic Claude APIs using designated agent tokens.
- **Failover Mechanism:** The failover interceptor catches HTTP 429 rate limits, 5xx server exceptions, and token quota exhaustion, automatically rerouting in-flight streams to Google Gemini APIs without losing session state.
- **Crisis Safe Word Interception:** Inbound chat requests pass through RFC #001 safety filters. If a crisis keyword (Red, Orange, Yellow, Black, Blue) is detected, the engine halts multi-agent task execution immediately and outputs grounded comfort routines.

## 3. Authentication and Security Tokens

Security boundaries enforce strict least-privilege token validation:
- **API Token Verification:** Requests to protected endpoints require high-entropy bearer tokens matching the SHA-256 hash configured in `~/.config/whisker/api-key`.
- **System Boundaries:** Path resolution functions strictly constrain filesystem operations to configured data directories, rejecting directory traversal attempts and preventing arbitrary host reads.

## 4. Background Task Orchestration

Asynchronous tasks are managed through a bounded queue runner:
- Tasks are scheduled with unique UUIDv4 identifiers and monitored through status state machines (`pending`, `running`, `completed`, `failed`).
- Task workers execute background purges, audit validations, and metric aggregation without blocking HTTP request threads.
