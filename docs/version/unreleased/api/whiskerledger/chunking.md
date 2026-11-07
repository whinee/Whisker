<h1 id=""><a href="#">Module whiskerledger.chunking</a></h1>

[← Go back to `whiskerledger`](./index.md)

<h2 id="functions"><a href="#functions">Functions</a></h2>

<h3 id="functions-chunk_markdown"><a href="#functions-chunk_markdown"><pre>chunk_markdown</pre></a></h3>

```python
(markdown: str, *, relative_path: str, max_chars: int = 1100, overlap_chars: int = 160) → list[whiskerledger.chunking.MarkdownChunk]
```

<h3 id="functions-split_frontmatter"><a href="#functions-split_frontmatter"><pre>split_frontmatter</pre></a></h3>

```python
(markdown: str) → tuple[dict[str, typing.Any], str]
```

<h2 id="classes"><a href="#classes">Classes</a></h2>

<h3 id="classes-markdownchunk"><a href="#classes-markdownchunk"><pre>MarkdownChunk</pre></a></h3>

```python
(text: str, title: str, heading: str, tags: list[str], chunk_index: int)
```

MarkdownChunk(text: 'str', title: 'str', heading: 'str', tags: 'list[str]', chunk_index: 'int')

<h4 id="classes-markdownchunk-instance-variables"><a href="#classes-markdownchunk-instance-variables">Instance variables</a></h4>

<h5 id="classes-markdownchunk-instance-variables-chunk_index"><a href="#classes-markdownchunk-instance-variables-chunk_index"><pre>chunk_index</pre></a></h5>

```python
int
```

The type of the None singleton.

<h5 id="classes-markdownchunk-instance-variables-heading"><a href="#classes-markdownchunk-instance-variables-heading"><pre>heading</pre></a></h5>

```python
str
```

The type of the None singleton.

<h5 id="classes-markdownchunk-instance-variables-tags"><a href="#classes-markdownchunk-instance-variables-tags"><pre>tags</pre></a></h5>

```python
list[str]
```

The type of the None singleton.

<h5 id="classes-markdownchunk-instance-variables-text"><a href="#classes-markdownchunk-instance-variables-text"><pre>text</pre></a></h5>

```python
str
```

The type of the None singleton.

<h5 id="classes-markdownchunk-instance-variables-title"><a href="#classes-markdownchunk-instance-variables-title"><pre>title</pre></a></h5>

```python
str
```

The type of the None singleton.

---

[← Go back to `whiskerledger`](./index.md)