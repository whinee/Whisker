<h1 id=""><a href="#">Module whiskerledger.indexer</a></h1>

[← Go back to `whiskerledger`](./index.md)

<h2 id="classes"><a href="#classes">Classes</a></h2>

<h3 id="classes-markdownindexer"><a href="#classes-markdownindexer"><pre>MarkdownIndexer</pre></a></h3>

```python
(settings: Settings, embeddings: EmbeddingProvider, vectors: VectorStore, lexical: LexicalStore)
```

<h4 id="classes-markdownindexer-methods"><a href="#classes-markdownindexer-methods">Methods</a></h4>

<h5 id="classes-markdownindexer-methods-index_corpus"><a href="#classes-markdownindexer-methods-index_corpus"><pre>index_corpus</pre></a></h5>

```python
(self, corpus: str, progress: Callable[[dict[str, Any]], None] | None = None) → dict[str, typing.Any]
```

<h5 id="classes-markdownindexer-methods-index_single_memory_file"><a href="#classes-markdownindexer-methods-index_single_memory_file"><pre>index_single_memory_file</pre></a></h5>

```python
(self, path: Path) → None
```

---

[← Go back to `whiskerledger`](./index.md)