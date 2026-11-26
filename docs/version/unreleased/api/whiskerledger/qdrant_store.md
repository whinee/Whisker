# Module whiskerledger.qdrant_store

[← Go back to `whiskerledger`](./README.md)

## Classes

### VectorStore

```python
class VectorStore(settings: Settings)
```

#### Methods

##### count

```python
def count(self, collection: str) -> int
```

##### create_snapshot

```python
def create_snapshot(self, collection: str) -> str
```

Create a point-in-time snapshot of the collection (LEDGER-006).

##### delete_source

```python
def delete_source(self, collection: str, corpus: str, source_path: str) -> None
```

##### ensure_collection

```python
def ensure_collection(self, name: str) -> None
```

##### ready

```python
def ready(self) -> bool
```

##### search

```python
def search(self, collection: str, vector: list[float], limit: int) -> list[dict[str, typing.Any]]
```

##### upsert

```python
def upsert(self, collection: str, points: list[models.PointStruct]) -> None
```

---

[← Go back to `whiskerledger`](./README.md)