# Module whiskerledger.chunking

[← Go back to `whiskerledger`](./README.md)

## Functions

### chunk_markdown

```python
def chunk_markdown(markdown: str, *, relative_path: str, max_chars: int = 1100, overlap_chars: int = 160) -> list[whiskerledger.chunking.MarkdownChunk]
```

### split_frontmatter

```python
def split_frontmatter(markdown: str) -> tuple[dict[str, typing.Any], str]
```

## Classes

### MarkdownChunk

```python
class MarkdownChunk(text: str, title: str, heading: str, tags: list[str], chunk_index: int)
```

MarkdownChunk(text: 'str', title: 'str', heading: 'str', tags: 'list[str]', chunk_index: 'int')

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

---

[← Go back to `whiskerledger`](./README.md)