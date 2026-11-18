# Module whiskerledger.storage

[← Go back to `whiskerledger`](./README.md)

## Functions

### purge_tombstone

```python
def purge_tombstone(*, vectors: VectorDeleter, lexical: LexicalStore, collection: str, corpus: str, source_path: str, reason: str = 'status: tombstone', actor: str = 'whiskerledger') -> list[str]
```

Erase a tombstoned source from Qdrant and FTS5, then record it in the audit log.

Vectors go first. If Qdrant fails, the exception propagates before any SQLite change
or audit row, so the next index run can retry the whole purge.

## Classes

### LexicalStore

```python
class LexicalStore(path: Path)
```

Small local SQLite FTS5 index, used alongside Qdrant dense retrieval.

#### Methods

##### audit_rows

```python
def audit_rows(self) -> list[dict[str, typing.Any]]
```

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

Delete FTS rows, chunk rows and file state for one source, then append an audit row.

Runs in one transaction, so the audit row exists only when the purge committed.
Returns the point ids that were removed.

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