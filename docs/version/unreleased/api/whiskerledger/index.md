<h1 id=""><a href="#">Module whiskerledger</a></h1>

WhiskerLedger Markdown-first memory service.

<h2 id="sub-modules"><a href="#sub-modules">Sub-modules</a></h2>

- [whiskerledger.chunking](./chunking.md)
- [whiskerledger.indexer](./indexer.md)
- [whiskerledger.main](./main.md)
- [whiskerledger.policy](./policy.md)
- [whiskerledger.providers](./providers.md)
- [whiskerledger.qdrant_store](./qdrant_store.md)
- [whiskerledger.settings](./settings.md)
- [whiskerledger.storage](./storage.md)

<h2 id="functions"><a href="#functions">Functions</a></h2>

<h3 id="functions-create_app"><a href="#functions-create_app"><pre>create_app</pre></a></h3>

```python
(app_settings: Settings | None = None) → fastapi.applications.FastAPI
```

<h2 id="classes"><a href="#classes">Classes</a></h2>

<h3 id="classes-settings"><a href="#classes-settings"><pre>Settings</pre></a></h3>

```python
(jdex_root: Path, memory_root: Path, data_dir: Path, tei_base_url: str, qdrant_url: str, embedding_model: str, embedding_dimensions: int, memory_api_key: str, index_policy_file: Path, chunk_max_chars: int, chunk_overlap_chars: int, max_file_bytes: int, default_search_limit: int)
```

Settings(jdex_root: 'Path', memory_root: 'Path', data_dir: 'Path', tei_base_url: 'str', qdrant_url: 'str', embedding_model: 'str', embedding_dimensions: 'int', memory_api_key: 'str', index_policy_file: 'Path', chunk_max_chars: 'int', chunk_overlap_chars: 'int', max_file_bytes: 'int', default_search_limit: 'int')

<h4 id="classes-settings-static-methods"><a href="#classes-settings-static-methods">Static methods</a></h4>

<h5 id="classes-settings-static-methods-from_env"><a href="#classes-settings-static-methods-from_env"><pre>from_env</pre></a></h5>

```python
() → whiskerledger.settings.Settings
```

<h4 id="classes-settings-instance-variables"><a href="#classes-settings-instance-variables">Instance variables</a></h4>

<h5 id="classes-settings-instance-variables-chunk_max_chars"><a href="#classes-settings-instance-variables-chunk_max_chars"><pre>chunk_max_chars</pre></a></h5>

```python
int
```

The type of the None singleton.

<h5 id="classes-settings-instance-variables-chunk_overlap_chars"><a href="#classes-settings-instance-variables-chunk_overlap_chars"><pre>chunk_overlap_chars</pre></a></h5>

```python
int
```

The type of the None singleton.

<h5 id="classes-settings-instance-variables-data_dir"><a href="#classes-settings-instance-variables-data_dir"><pre>data_dir</pre></a></h5>

```python
pathlib._local.Path
```

The type of the None singleton.

<h5 id="classes-settings-instance-variables-default_search_limit"><a href="#classes-settings-instance-variables-default_search_limit"><pre>default_search_limit</pre></a></h5>

```python
int
```

The type of the None singleton.

<h5 id="classes-settings-instance-variables-embedding_dimensions"><a href="#classes-settings-instance-variables-embedding_dimensions"><pre>embedding_dimensions</pre></a></h5>

```python
int
```

The type of the None singleton.

<h5 id="classes-settings-instance-variables-embedding_model"><a href="#classes-settings-instance-variables-embedding_model"><pre>embedding_model</pre></a></h5>

```python
str
```

The type of the None singleton.

<h5 id="classes-settings-instance-variables-index_policy_file"><a href="#classes-settings-instance-variables-index_policy_file"><pre>index_policy_file</pre></a></h5>

```python
pathlib._local.Path
```

The type of the None singleton.

<h5 id="classes-settings-instance-variables-jdex_root"><a href="#classes-settings-instance-variables-jdex_root"><pre>jdex_root</pre></a></h5>

```python
pathlib._local.Path
```

The type of the None singleton.

<h5 id="classes-settings-instance-variables-max_file_bytes"><a href="#classes-settings-instance-variables-max_file_bytes"><pre>max_file_bytes</pre></a></h5>

```python
int
```

The type of the None singleton.

<h5 id="classes-settings-instance-variables-memory_api_key"><a href="#classes-settings-instance-variables-memory_api_key"><pre>memory_api_key</pre></a></h5>

```python
str
```

The type of the None singleton.

<h5 id="classes-settings-instance-variables-memory_root"><a href="#classes-settings-instance-variables-memory_root"><pre>memory_root</pre></a></h5>

```python
pathlib._local.Path
```

The type of the None singleton.

<h5 id="classes-settings-instance-variables-qdrant_url"><a href="#classes-settings-instance-variables-qdrant_url"><pre>qdrant_url</pre></a></h5>

```python
str
```

The type of the None singleton.

<h5 id="classes-settings-instance-variables-tei_base_url"><a href="#classes-settings-instance-variables-tei_base_url"><pre>tei_base_url</pre></a></h5>

```python
str
```

The type of the None singleton.