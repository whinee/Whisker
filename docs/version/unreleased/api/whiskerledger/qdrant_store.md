<h1 id=""><a href="#">Module whiskerledger.qdrant_store</a></h1>

[← Go back to `whiskerledger`](./index.md)

<h2 id="classes"><a href="#classes">Classes</a></h2>

<h3 id="classes-vectorstore"><a href="#classes-vectorstore"><pre>VectorStore</pre></a></h3>

```python
(settings: Settings)
```

<h4 id="classes-vectorstore-methods"><a href="#classes-vectorstore-methods">Methods</a></h4>

<h5 id="classes-vectorstore-methods-count"><a href="#classes-vectorstore-methods-count"><pre>count</pre></a></h5>

```python
(self, collection: str) → int
```

<h5 id="classes-vectorstore-methods-delete_source"><a href="#classes-vectorstore-methods-delete_source"><pre>delete_source</pre></a></h5>

```python
(self, collection: str, corpus: str, source_path: str) → None
```

<h5 id="classes-vectorstore-methods-ensure_collection"><a href="#classes-vectorstore-methods-ensure_collection"><pre>ensure_collection</pre></a></h5>

```python
(self, name: str) → None
```

<h5 id="classes-vectorstore-methods-ready"><a href="#classes-vectorstore-methods-ready"><pre>ready</pre></a></h5>

```python
(self) → bool
```

<h5 id="classes-vectorstore-methods-search"><a href="#classes-vectorstore-methods-search"><pre>search</pre></a></h5>

```python
(self, collection: str, vector: list[float], limit: int) → list[dict[str, typing.Any]]
```

<h5 id="classes-vectorstore-methods-upsert"><a href="#classes-vectorstore-methods-upsert"><pre>upsert</pre></a></h5>

```python
(self, collection: str, points: list[models.PointStruct]) → None
```

---

[← Go back to `whiskerledger`](./index.md)