# Module whiskerledger.storage

[← Go back to `whiskerledger`](./README.md)

## Classes

### LexicalStore

```python
class LexicalStore(path: Path)
```

Small local SQLite FTS5 index, used alongside Qdrant dense retrieval.

#### Methods

##### file_states

```python
def file_states(self, corpus: str) -> dict[str, str]
```

##### get_file_hash

```python
def get_file_hash(self, corpus: str, source_path: str) -> str | None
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

---

[← Go back to `whiskerledger`](./README.md)