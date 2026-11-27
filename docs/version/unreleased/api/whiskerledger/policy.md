# Module whiskerledger.policy

[← Go back to `whiskerledger`](./README.md)

## Functions

### anonymize_for_research

```python
def anonymize_for_research(content: str, metadata: dict[str, Any] | None = None) -> tuple[str, dict[str, typing.Any]]
```

Strips all direct personal identifiers and retains de-identified interaction metrics for research under RA 10173.

### get_direct_identifier_patterns

```python
def get_direct_identifier_patterns() -> tuple[tuple[re.Pattern[str], str], ...]
```

Compile and return direct identifier regex patterns for RA 10173 research anonymization.

### record_audit_log_entry

```python
def record_audit_log_entry(entry: dict[str, Any], audit_log_path: Path | None = None) -> dict[str, typing.Any]
```

### resolve_audit_log_path

```python
def resolve_audit_log_path(override_path: Path | None = None) -> pathlib._local.Path
```

## Classes

### IndexPolicy

```python
class IndexPolicy(path: Path)
```

#### Methods

##### excluded

```python
def excluded(self, corpus: str, relative_path: str, metadata: dict[str, Any]) -> bool
```

##### excluded_path

```python
def excluded_path(self, corpus: str, relative_path: str) -> bool
```

### PurposeScopeACL

```python
class PurposeScopeACL
```

Enforces purpose specification Access Control Lists (ACLs) for retrieval under RA 10173.

#### Static methods

##### check_query_intent

```python
def check_query_intent(purpose: str, query: str, audit_log_path: Path | None = None, actor: str = 'whiskerledger_policy') -> None
```

##### check_scope_access

```python
def check_scope_access(purpose: str, source_path: str, tags: list[str] | None = None, title: str = '', audit_log_path: Path | None = None, actor: str = 'whiskerledger_policy') -> None
```

##### is_banking_scope

```python
def is_banking_scope(source_path: str, tags: list[str] | None = None, title: str = '') -> bool
```

##### is_clinical_scope

```python
def is_clinical_scope(source_path: str, tags: list[str] | None = None, title: str = '') -> bool
```

##### is_query_intent_forbidden

```python
def is_query_intent_forbidden(purpose: str, query: str) -> bool
```

##### is_scope_forbidden

```python
def is_scope_forbidden(purpose: str, source_path: str, tags: list[str] | None = None, title: str = '') -> bool
```

### RetrievalPurpose

```python
class RetrievalPurpose(*args, **kwds)
```

#### Ancestors (in MRO)

- enum.StrEnum
- builtins.str
- enum.ReprEnum
- enum.Enum

#### Class variables

##### CLINICAL_CARE

##### PERSONAL_PLANNING

##### ROUTINE_QUERY

##### SOFTWARE_DEVELOPMENT

### ScopeAccessDeniedError

```python
class ScopeAccessDeniedError(*args, **kwargs)
```

Raised when retrieval violates purpose-scoped Access Control Lists under RA 10173.

#### Ancestors (in MRO)

- builtins.PermissionError
- builtins.OSError
- builtins.Exception
- builtins.BaseException

---

[← Go back to `whiskerledger`](./README.md)