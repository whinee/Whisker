# Module whiskerledger.nightly_embed

Nightly P01d vector embedder job (whiskerledger-nightly-embed).

Synchronizes Markdown notes (P01d / JDex) into Qdrant vector database using
HuggingFace Text Embeddings Inference (TEI) embeddings.

Core architectural properties:
- Ephemeral & Rebuildable: Vector indices and lexical tables are strictly
  rebuildable projections of the local-first Markdown source of truth.
- Activity-Gated: Scans notes and executes vector embedding only when files
  have been added, modified, or deleted.
- Governor-Throttled: Integrates with whisker-backup-governor, respecting
  pause (aborts execution) and throttle (paces embedding requests).

[← Go back to `whiskerledger`](./README.md)

## Functions

### build_parser

```python
def build_parser() -> argparse.ArgumentParser
```

Construct CLI argument parser for whiskerledger-nightly-embed.

### clear_corpus_projections

```python
def clear_corpus_projections(indexer: MarkdownIndexer, corpus: str = 'jdex') -> None
```

Clear Qdrant collection and lexical records for corpus, ensuring a clean rebuild.

### detect_activity

```python
def detect_activity(indexer: MarkdownIndexer, corpus: str = 'jdex') -> tuple[bool, dict[str, typing.Any]]
```

Determine if any notes in the corpus changed since the last indexing run.

Compares current file digests against stored state in LexicalStore.
Returns (has_activity, details).

### evaluate_governor_action

```python
def evaluate_governor_action(mode: str, idle_ms: int | None = None, load_ratio: float | None = None) -> str
```

Evaluate whether the job should run at full speed, throttled, or paused.

Follows the domain specification:
- 'pause': job stops / refuses to start.
- 'off': run full speed without throttling.
- 'on': throttled if user active (idle < 60s) or CPU load > 40%.

### get_governor_mode

```python
def get_governor_mode(state_dir: Path | None = None) -> str
```

Read governor throttle mode from state file, defaulting to 'on'.

### main

```python
def main(argv: list[str] | None = None) -> int
```

CLI entrypoint for whiskerledger-nightly-embed.

### run_nightly_embed

```python
def run_nightly_embed(settings: Settings, embeddings: EmbeddingProvider, vectors: VectorStore, lexical: LexicalStore, corpus: str = 'jdex', *, rebuild: bool = False, force: bool = False, throttle_state_dir: Path | None = None, idle_ms: int | None = None, load_ratio: float | None = None, throttle_delay: float = 0.05, progress_callback: Callable[[dict[str, Any]], None] | None = None) -> dict[str, typing.Any]
```

Execute the nightly vector embedder job.

Args:
    settings: Application settings.
    embeddings: TEI EmbeddingProvider.
    vectors: Qdrant VectorStore.
    lexical: SQLite LexicalStore.
    corpus: Target corpus ('jdex' for P01d notes, or 'memory').
    rebuild: When True, wipes projections and re-embeds all files from scratch.
    force: Bypass governor pause and activity checks.
    throttle_state_dir: Custom directory for governor mode file.
    idle_ms: User idle time in ms (for throttling simulation/test).
    load_ratio: 1-minute load ratio (for throttling simulation/test).
    throttle_delay: Delay in seconds injected per indexed file when throttled.
    progress_callback: Optional progress listener.

Returns:
    Summary dict of execution status, stats, and governor telemetry.

---

[← Go back to `whiskerledger`](./README.md)