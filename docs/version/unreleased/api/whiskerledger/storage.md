<h1 id=""><a href="#">Module whiskerledger.storage</a></h1>

[← Go back to `whiskerledger`](./index.md)

<h2 id="classes"><a href="#classes">Classes</a></h2>

<h3 id="classes-lexicalstore"><a href="#classes-lexicalstore"><pre>LexicalStore</pre></a></h3>

```python
(path: Path)
```

Small local SQLite FTS5 index, used alongside Qdrant dense retrieval.

<h4 id="classes-lexicalstore-methods"><a href="#classes-lexicalstore-methods">Methods</a></h4>

<h5 id="classes-lexicalstore-methods-file_states"><a href="#classes-lexicalstore-methods-file_states"><pre>file_states</pre></a></h5>

```python
(self, corpus: str) → dict[str, str]
```

<h5 id="classes-lexicalstore-methods-get_file_hash"><a href="#classes-lexicalstore-methods-get_file_hash"><pre>get_file_hash</pre></a></h5>

```python
(self, corpus: str, source_path: str) → str | None
```

<h5 id="classes-lexicalstore-methods-remove_source"><a href="#classes-lexicalstore-methods-remove_source"><pre>remove_source</pre></a></h5>

```python
(self, corpus: str, source_path: str) → None
```

<h5 id="classes-lexicalstore-methods-replace_source"><a href="#classes-lexicalstore-methods-replace_source"><pre>replace_source</pre></a></h5>

```python
(self, *, corpus: str, source_path: str, sha256: str, indexed_at: str, chunks: list[dict[str, Any]]) → None
```

<h5 id="classes-lexicalstore-methods-search"><a href="#classes-lexicalstore-methods-search"><pre>search</pre></a></h5>

```python
(self, query: str, corpora: list[str], limit: int) → list[dict[str, typing.Any]]
```

<h5 id="classes-lexicalstore-methods-stats"><a href="#classes-lexicalstore-methods-stats"><pre>stats</pre></a></h5>

```python
(self) → dict[str, typing.Any]
```

---

[← Go back to `whiskerledger`](./index.md)