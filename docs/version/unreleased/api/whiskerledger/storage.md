# Module whiskerledger.storage

[← Go back to `whiskerledger`](./README.md)

## Functions

### purge_tombstone

```python
def purge_tombstone(*, vectors: VectorDeleter, lexical: LexicalStore, collection: str, corpus: str, source_path: str, reason: str = 'status: tombstone', actor: str = 'whiskerledger', content: str | None = None, metadata: dict[str, Any] | None = None, consented_research: bool = False, audit_log_path: Path | None = None, research_archive_dir: Path | None = None) -> list[str]
```

Erase a tombstoned source from Qdrant and FTS5, then record it in the audit log under RA 10173 Section 16.

Vectors go first. If Qdrant fails, the exception propagates before any SQLite change
or audit row, so the next index run can retry the whole purge.
If marked for consented research retention, an anonymization filter strips direct identifiers before archival.

## Classes

### LexicalStore

```python
class LexicalStore(path: Path)
```

Small local SQLite FTS5 index, used alongside Qdrant dense retrieval.

The ``a_*`` methods are the async implementation. The sync methods without the prefix
wrap them for callers that are not async. The engine uses ``NullPool``, so each
operation opens its own aiosqlite connection and works from any event loop.

#### Methods

##### a_audit_rows

```python
async def a_audit_rows(self) -> list[dict[str, typing.Any]]
```

##### a_close

```python
async def a_close(self) -> None
```

Dispose of the underlying SQLAlchemy async engine and release resources.

##### a_file_states

```python
async def a_file_states(self, corpus: str) -> dict[str, str]
```

##### a_get_file_hash

```python
async def a_get_file_hash(self, corpus: str, source_path: str) -> str | None
```

##### a_initialise

```python
async def a_initialise(self) -> None
```

##### a_purge_source

```python
async def a_purge_source(self, *, corpus: str, source_path: str, reason: str, actor: str) -> list[str]
```

Delete FTS rows, chunk rows and file state for one source, then append an audit row.

Runs in one transaction, so the audit row exists only when the purge committed.
Returns the point ids that were removed.

##### a_remove_source

```python
async def a_remove_source(self, corpus: str, source_path: str) -> None
```

##### a_replace_source

```python
async def a_replace_source(self, *, corpus: str, source_path: str, sha256: str, indexed_at: str, chunks: list[dict[str, Any]]) -> None
```

##### a_search

```python
async def a_search(self, query: str, corpora: list[str], limit: int) -> list[dict[str, typing.Any]]
```

##### a_stats

```python
async def a_stats(self) -> dict[str, typing.Any]
```

##### audit_rows

```python
def audit_rows(self) -> list[dict[str, typing.Any]]
```

##### close

```python
def close(self) -> None
```

Synchronously dispose of the engine.

##### file_states

```python
def file_states(self, corpus: str) -> dict[str, str]
```

##### get_file_hash

```python
def get_file_hash(self, corpus: str, source_path: str) -> str | None
```

##### purge_source

```python
def purge_source(self, *, corpus: str, source_path: str, reason: str, actor: str) -> list[str]
```

##### remove_source

```python
def remove_source(self, corpus: str, source_path: str) -> None
```

##### replace_source

```python
def replace_source(self, *, corpus: str, source_path: str, sha256: str, indexed_at: str, chunks: list[dict[str, Any]]) -> None
```

##### search

```python
def search(self, query: str, corpora: list[str], limit: int) -> list[dict[str, typing.Any]]
```

##### stats

```python
def stats(self) -> dict[str, typing.Any]
```

### VectorDeleter

```python
class VectorDeleter(*args, **kwargs)
```

Only the vector deletion needed for tombstones; tests pass a fake.

#### Ancestors (in MRO)

- typing.Protocol
- typing.Generic

#### Methods

##### delete_source

```python
def delete_source(self, collection: str, corpus: str, source_path: str) -> None
```

---

[← Go back to `whiskerledger`](./README.md)