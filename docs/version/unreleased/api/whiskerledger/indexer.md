# Module whiskerledger.indexer

[← Go back to `whiskerledger`](./README.md)

## Classes

### MarkdownIndexer

```python
class MarkdownIndexer(settings: Settings, embeddings: EmbeddingProvider, vectors: VectorStore, lexical: LexicalStore)
```

#### Methods

##### index_corpus

```python
def index_corpus(self, corpus: str, progress: Callable[[dict[str, Any]], None] | None = None) -> dict[str, typing.Any]
```

##### index_single_memory_file

```python
def index_single_memory_file(self, path: Path) -> None
```

---

[← Go back to `whiskerledger`](./README.md)