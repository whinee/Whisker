# Module whiskerledger

WhiskerLedger Markdown-first memory service.

## Sub-modules

- [whiskerledger.chunking](./chunking.md)
- [whiskerledger.indexer](./indexer.md)
- [whiskerledger.main](./main.md)
- [whiskerledger.nightly_embed](./nightly_embed.md)
- [whiskerledger.policy](./policy.md)
- [whiskerledger.providers](./providers.md)
- [whiskerledger.qdrant_store](./qdrant_store.md)
- [whiskerledger.settings](./settings.md)
- [whiskerledger.storage](./storage.md)

## Functions

### create_app

```python
def create_app(app_settings: Settings | None = None) -> fastapi.applications.FastAPI
```

## Classes

### Settings

```python
class Settings(jdex_root: Path, memory_root: Path, data_dir: Path, tei_base_url: str, qdrant_url: str, embedding_model: str, embedding_dimensions: int, memory_api_key: str, index_policy_file: Path, chunk_max_chars: int, chunk_overlap_chars: int, max_file_bytes: int, default_search_limit: int)
```

Settings(jdex_root: 'Path', memory_root: 'Path', data_dir: 'Path', tei_base_url: 'str', qdrant_url: 'str', embedding_model: 'str', embedding_dimensions: 'int', memory_api_key: 'str', index_policy_file: 'Path', chunk_max_chars: 'int', chunk_overlap_chars: 'int', max_file_bytes: 'int', default_search_limit: 'int')

#### Static methods

##### from_env

```python
def from_env() -> whiskerledger.settings.Settings
```

#### Instance variables

##### chunk_max_chars

```python
chunk_max_chars: int
```

##### chunk_overlap_chars

```python
chunk_overlap_chars: int
```

##### data_dir

```python
data_dir: pathlib._local.Path
```

##### default_search_limit

```python
default_search_limit: int
```

##### embedding_dimensions

```python
embedding_dimensions: int
```

##### embedding_model

```python
embedding_model: str
```

##### index_policy_file

```python
index_policy_file: pathlib._local.Path
```

##### jdex_root

```python
jdex_root: pathlib._local.Path
```

##### max_file_bytes

```python
max_file_bytes: int
```

##### memory_api_key

```python
memory_api_key: str
```

##### memory_root

```python
memory_root: pathlib._local.Path
```

##### qdrant_url

```python
qdrant_url: str
```

##### tei_base_url

```python
tei_base_url: str
```