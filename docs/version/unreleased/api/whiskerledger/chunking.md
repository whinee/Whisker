# Module whiskerledger.chunking

[← Go back to `whiskerledger`](./README.md)

## Functions

### chunk_markdown

```python
def chunk_markdown(markdown: str, *, relative_path: str, max_tokens: int = 400, max_chars: int | None = None, overlap_chars: int = 160) -> list[whiskerledger.chunking.MarkdownChunk]
```

### estimate_tokens

```python
def estimate_tokens(text: str) -> int
```

Estimate token count for markdown text (~4 chars per token).

### split_frontmatter

```python
def split_frontmatter(markdown: str) -> tuple[dict[str, typing.Any], str]
```

## Classes

### MarkdownChunk

```python
class MarkdownChunk(text: str, title: str, heading: str, tags: list[str], chunk_index: int, token_count: int = 0)
```

MarkdownChunk(text: 'str', title: 'str', heading: 'str', tags: 'list[str]', chunk_index: 'int', token_count: 'int' = 0)

#### Instance variables

##### chunk_index

```python
chunk_index: int
```

##### heading

```python
heading: str
```

##### tags

```python
tags: list[str]
```

##### text

```python
text: str
```

##### title

```python
title: str
```

##### token_count

```python
token_count: int
```

---

[← Go back to `whiskerledger`](./README.md)