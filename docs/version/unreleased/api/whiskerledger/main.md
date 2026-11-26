# Module whiskerledger.main

[← Go back to `whiskerledger`](./README.md)

## Functions

### create_app

```python
def create_app(app_settings: Settings | None = None) -> fastapi.applications.FastAPI
```

### create_memory_proposal

```python
def create_memory_proposal(request: ProposalRequest, services: Services = Depends(dependency=<function get_services>, use_cache=True, scope=None)) -> dict[str, typing.Any]
```

### get_services

```python
def get_services(request: Request) -> whiskerledger.main.Services
```

### healthz

```python
def healthz() -> dict[str, str]
```

### index_status

```python
def index_status(job_id: str) -> dict[str, typing.Any]
```

### purge_tombstone_endpoint

```python
def purge_tombstone_endpoint(request: TombstonePurgeRequest, services: Services = Depends(dependency=<function get_services>, use_cache=True, scope=None)) -> dict[str, typing.Any]
```

### read_document

```python
def read_document(payload: dict[str, str], services: Services = Depends(dependency=<function get_services>, use_cache=True, scope=None)) -> dict[str, typing.Any]
```

### readyz

```python
def readyz(services: Services = Depends(dependency=<function get_services>, use_cache=True, scope=None)) -> dict[str, typing.Any]
```

### require_api_key

```python
def require_api_key(services: Services = Depends(dependency=<function get_services>, use_cache=True, scope=None), authorization: str | None = Header(None)) -> None
```

### search

```python
def search(request: SearchRequest, services: Services = Depends(dependency=<function get_services>, use_cache=True, scope=None)) -> dict[str, typing.Any]
```

### start_index

```python
def start_index(request: IndexRequest, background_tasks: BackgroundTasks, services: Services = Depends(dependency=<function get_services>, use_cache=True, scope=None)) -> dict[str, typing.Any]
```

### stats

```python
def stats(services: Services = Depends(dependency=<function get_services>, use_cache=True, scope=None)) -> dict[str, typing.Any]
```

## Classes

### IndexRequest

```python
class IndexRequest(**data: Any)
```

#### Ancestors (in MRO)

- pydantic.main.BaseModel

#### Class variables

##### corpora

```python
corpora: list[typing.Literal['memory', 'jdex']]
```

##### model_config

### ProposalRequest

```python
class ProposalRequest(**data: Any)
```

#### Ancestors (in MRO)

- pydantic.main.BaseModel

#### Class variables

##### content

```python
content: str
```

##### model_config

##### source

```python
source: str | None
```

##### tags

```python
tags: list[str]
```

##### title

```python
title: str
```

### SearchRequest

```python
class SearchRequest(**data: Any)
```

#### Ancestors (in MRO)

- pydantic.main.BaseModel

#### Class variables

##### corpora

```python
corpora: list[typing.Literal['memory', 'jdex']]
```

##### limit

```python
limit: int
```

##### model_config

##### purpose

```python
purpose: str
```

##### query

```python
query: str
```

### Services

```python
class Services(settings: Settings)
```

### TombstonePurgeRequest

```python
class TombstonePurgeRequest(**data: Any)
```

#### Ancestors (in MRO)

- pydantic.main.BaseModel

#### Class variables

##### actor

```python
actor: str
```

##### consented_research

```python
consented_research: bool
```

##### content

```python
content: str | None
```

##### corpus

```python
corpus: Literal['memory', 'jdex']
```

##### metadata

```python
metadata: dict[str, typing.Any]
```

##### model_config

##### reason

```python
reason: str
```

##### source_path

```python
source_path: str
```

---

[← Go back to `whiskerledger`](./README.md)