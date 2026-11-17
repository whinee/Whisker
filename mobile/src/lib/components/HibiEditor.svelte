<script lang="ts">
  import { renderMarkdownAndLatex, extractHeadings, type HeadingItem } from '$lib/hibi/renderer';
  import { offlineWAL } from '$lib/sync/offline-wal';
  import { StorageBridge } from '$lib/plugins/storage-bridge';

  interface Props {
    initialContent?: string;
    filePath?: string;
    onSaved?: (path: string, content: string) => void;
  }

  let { initialContent = '', filePath = '/storage/emulated/0/systems/P01d/untitled.md', onSaved }: Props = $props();

  let content = $state('');
  let currentFilePath = $state('');
  let mode = $state<'edit' | 'preview' | 'split'>('split');
  let showOutline = $state(false);
  let saveFeedback = $state('');
  let isSaving = $state(false);

  let previewHtml = $derived(renderMarkdownAndLatex(content));
  let headings = $derived(extractHeadings(content));

  $effect(() => {
    if (!content && initialContent) {
      content = initialContent;
    }
  });

  $effect(() => {
    if (!currentFilePath && filePath) {
      currentFilePath = filePath;
    }
  });

  const mathSnippets = [
    { label: '$x$', insert: '$x$', cursorOffset: 1 },
    { label: '$$', insert: '$$\n\n$$', cursorOffset: 3 },
    { label: 'frac', insert: '\\frac{a}{b}', cursorOffset: 6 },
    { label: 'sum', insert: '\\sum_{i=1}^{n}', cursorOffset: 13 },
    { label: 'int', insert: '\\int_{a}^{b} f(x) dx', cursorOffset: 18 },
    { label: '\\Delta', insert: '\\Delta ', cursorOffset: 7 },
    { label: '\\alpha', insert: '\\alpha ', cursorOffset: 7 },
    { label: '\\lambda', insert: '\\lambda ', cursorOffset: 8 }
  ];

  function insertSnippet(snippet: string) {
    const textarea = document.getElementById('hibi-textarea') as HTMLTextAreaElement | null;
    if (!textarea) {
      content += snippet;
      return;
    }
    const start = textarea.selectionStart;
    const end = textarea.selectionEnd;
    const before = content.substring(0, start);
    const after = content.substring(end);
    content = before + snippet + after;
    setTimeout(() => {
      textarea.focus();
      textarea.setSelectionRange(start + snippet.length, start + snippet.length);
    }, 10);
  }

  async function handleSave() {
    isSaving = true;
    saveFeedback = 'Saving...';
    try {
      // 1. Write file to local storage bridge
      await StorageBridge.writeFile({
        path: currentFilePath,
        content: content,
        encoding: 'utf8'
      });

      // 2. Queue mutation into offline SQLite WAL for NetBird sync to 030
      await offlineWAL.enqueue('note_upsert', currentFilePath, {
        path: currentFilePath,
        content: content,
        timestamp: Date.now()
      });

      saveFeedback = 'Saved & Queued in WAL';
      if (onSaved) onSaved(currentFilePath, content);
      setTimeout(() => { saveFeedback = ''; }, 2500);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      saveFeedback = `Save error: ${msg}`;
    } finally {
      isSaving = false;
    }
  }
</script>

<div class="hibi-container">
  <div class="toolbar">
    <div class="file-info">
      <span class="file-icon">
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
          <polyline points="14 2 14 8 20 8"/>
        </svg>
      </span>
      <input
        type="text"
        class="file-path-input"
        bind:value={currentFilePath}
        placeholder="/storage/emulated/0/systems/P01d/..."
      />
    </div>

    <div class="controls">
      <div class="segmented-mode" role="tablist">
        <button
          class="mode-btn"
          class:active={mode === 'edit'}
          onclick={() => (mode = 'edit')}
          role="tab"
          aria-selected={mode === 'edit'}
        >Edit</button>
        <button
          class="mode-btn hide-on-narrow"
          class:active={mode === 'split'}
          onclick={() => (mode = 'split')}
          role="tab"
          aria-selected={mode === 'split'}
        >Split</button>
        <button
          class="mode-btn"
          class:active={mode === 'preview'}
          onclick={() => (mode = 'preview')}
          role="tab"
          aria-selected={mode === 'preview'}
        >Preview</button>
      </div>

      <button
        class="icon-btn outline-toggle"
        class:active={showOutline}
        onclick={() => (showOutline = !showOutline)}
        title="Document Outline"
        aria-label="Toggle Outline"
      >
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
          <line x1="8" y1="6" x2="21" y2="6"/>
          <line x1="8" y1="12" x2="21" y2="12"/>
          <line x1="8" y1="18" x2="21" y2="18"/>
          <line x1="3" y1="6" x2="3.01" y2="6"/>
          <line x1="3" y1="12" x2="3.01" y2="12"/>
          <line x1="3" y1="18" x2="3.01" y2="18"/>
        </svg>
      </button>

      <button
        class="save-btn"
        disabled={isSaving}
        onclick={handleSave}
      >
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/>
          <polyline points="17 21 17 13 7 13 7 21"/>
          <polyline points="7 3 7 8 15 8"/>
        </svg>
        <span>Save</span>
      </button>
    </div>
  </div>

  {#if saveFeedback}
    <div class="feedback-banner">{saveFeedback}</div>
  {/if}

  {#if mode !== 'preview'}
    <div class="math-bar">
      <span class="math-bar-label">LaTeX:</span>
      {#each mathSnippets as snip}
        <button class="math-chip" onclick={() => insertSnippet(snip.insert)}>{snip.label}</button>
      {/each}
    </div>
  {/if}

  <div class="main-workspace" class:split={mode === 'split'}>
    {#if showOutline && headings.length > 0}
      <aside class="outline-drawer">
        <div class="outline-title">Headings</div>
        <ul>
          {#each headings as h}
            <li style={`padding-left: ${(h.level - 1) * 8}px`}>
              <button class="outline-item">{h.text}</button>
            </li>
          {/each}
        </ul>
      </aside>
    {/if}

    {#if mode === 'edit' || mode === 'split'}
      <div class="editor-pane">
        <textarea
          id="hibi-textarea"
          bind:value={content}
          placeholder="Write plain-text Markdown and LaTeX equations ($...$ or $$...$$)..."
          spellcheck="false"
        ></textarea>
      </div>
    {/if}

    {#if mode === 'preview' || mode === 'split'}
      <div class="preview-pane">
        <div class="rendered-markdown">
          {#if previewHtml}
            {@html previewHtml}
          {:else}
            <p class="empty-hint">Markdown and LaTeX preview will appear here in real time.</p>
          {/if}
        </div>
      </div>
    {/if}
  </div>
</div>

<style>
  .hibi-container {
    display: flex;
    flex-direction: column;
    height: 100%;
    background-color: var(--md-sys-color-surface);
    overflow: hidden;
  }

  .toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 8px 12px;
    background-color: var(--md-sys-color-surface-container-low);
    border-bottom: 1px solid var(--md-sys-color-outline-variant);
    flex-wrap: wrap;
  }

  .file-info {
    display: flex;
    align-items: center;
    gap: 6px;
    flex: 1;
    min-width: 180px;
  }

  .file-icon {
    color: var(--accent-lavender);
    display: flex;
  }

  .file-path-input {
    width: 100%;
    height: 34px;
    padding: 0 8px;
    font-family: var(--font-mono);
    font-size: 0.75rem;
    background-color: var(--md-sys-color-surface-dim);
    color: var(--md-sys-color-on-surface);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-sm);
  }

  .controls {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .segmented-mode {
    display: flex;
    background-color: var(--md-sys-color-surface-dim);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-sm);
    padding: 2px;
  }

  .mode-btn {
    height: 30px;
    padding: 0 10px;
    border: none;
    background: transparent;
    color: var(--md-sys-color-on-surface-variant);
    font-size: 0.75rem;
    font-weight: 600;
    border-radius: calc(var(--radius-sm) - 2px);
    cursor: pointer;
  }

  .mode-btn.active {
    background-color: var(--accent-lavender);
    color: #2a0068;
  }

  .icon-btn {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 34px;
    height: 34px;
    background-color: var(--md-sys-color-surface-container);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-sm);
    color: var(--md-sys-color-on-surface);
    cursor: pointer;
  }

  .icon-btn.active {
    border-color: var(--accent-pink);
    color: var(--accent-pink);
  }

  .save-btn {
    display: flex;
    align-items: center;
    gap: 6px;
    height: 34px;
    padding: 0 12px;
    background-color: var(--accent-pink);
    color: #5c002f;
    border: none;
    border-radius: var(--radius-sm);
    font-size: 0.78rem;
    font-weight: 700;
    cursor: pointer;
  }

  .feedback-banner {
    padding: 6px 12px;
    background-color: rgba(174, 137, 255, 0.15);
    color: var(--accent-lavender);
    font-size: 0.75rem;
    font-weight: 600;
    border-bottom: 1px solid rgba(174, 137, 255, 0.3);
  }

  .math-bar {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 6px 12px;
    background-color: var(--md-sys-color-surface-container-lowest);
    border-bottom: 1px solid var(--md-sys-color-outline-variant);
    overflow-x: auto;
    white-space: nowrap;
  }

  .math-bar-label {
    font-size: 0.72rem;
    font-weight: 700;
    color: var(--accent-blue);
  }

  .math-chip {
    padding: 4px 8px;
    background-color: var(--md-sys-color-surface-container);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-sm);
    color: var(--md-sys-color-on-surface);
    font-family: var(--font-mono);
    font-size: 0.72rem;
    cursor: pointer;
  }

  .math-chip:hover {
    border-color: var(--accent-blue);
    color: var(--accent-blue);
  }

  .main-workspace {
    display: flex;
    flex: 1;
    height: 100%;
    overflow: hidden;
    position: relative;
  }

  .main-workspace.split .editor-pane,
  .main-workspace.split .preview-pane {
    width: 50%;
  }

  .outline-drawer {
    width: 180px;
    background-color: var(--md-sys-color-surface-container-low);
    border-right: 1px solid var(--md-sys-color-outline-variant);
    padding: 10px;
    overflow-y: auto;
  }

  .outline-title {
    font-size: 0.75rem;
    font-weight: 700;
    color: var(--accent-lavender);
    margin-bottom: 8px;
  }

  .outline-drawer ul {
    list-style: none;
  }

  .outline-item {
    width: 100%;
    text-align: left;
    background: none;
    border: none;
    color: var(--md-sys-color-on-surface-variant);
    font-size: 0.72rem;
    padding: 4px 0;
    cursor: pointer;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .outline-item:hover {
    color: var(--accent-lavender);
  }

  .editor-pane {
    flex: 1;
    height: 100%;
    display: flex;
  }

  .editor-pane textarea {
    width: 100%;
    height: 100%;
    padding: 14px;
    background-color: var(--md-sys-color-surface-dim);
    color: var(--md-sys-color-on-surface);
    border: none;
    font-family: var(--font-mono);
    font-size: 0.88rem;
    line-height: 1.5;
    resize: none;
    outline: none;
  }

  .preview-pane {
    flex: 1;
    height: 100%;
    overflow-y: auto;
    padding: 16px;
    background-color: var(--md-sys-color-surface);
    border-left: 1px solid var(--md-sys-color-outline-variant);
  }

  .empty-hint {
    color: var(--md-sys-color-outline);
    font-style: italic;
    font-size: 0.85rem;
  }

  .rendered-markdown {
    line-height: 1.6;
    font-size: 0.92rem;
  }

  .rendered-markdown :global(h1) {
    color: var(--accent-lavender);
    font-size: 1.45rem;
    margin: 0.8rem 0 0.5rem 0;
    border-bottom: 1px solid var(--md-sys-color-outline-variant);
    padding-bottom: 4px;
  }

  .rendered-markdown :global(h2) {
    color: var(--accent-pink);
    font-size: 1.25rem;
    margin: 0.8rem 0 0.4rem 0;
  }

  .rendered-markdown :global(h3) {
    color: var(--accent-blue);
    font-size: 1.1rem;
    margin: 0.6rem 0 0.3rem 0;
  }

  .rendered-markdown :global(p) {
    margin: 0.5rem 0;
  }

  .rendered-markdown :global(ul), .rendered-markdown :global(ol) {
    padding-left: 1.4rem;
    margin: 0.5rem 0;
  }

  .rendered-markdown :global(code) {
    font-family: var(--font-mono);
    background-color: var(--md-sys-color-surface-container-high);
    padding: 2px 6px;
    border-radius: var(--radius-sm);
    color: var(--accent-yellow);
    font-size: 0.85rem;
  }

  .rendered-markdown :global(pre) {
    background-color: var(--md-sys-color-surface-container-lowest);
    padding: 12px;
    border-radius: var(--radius-md);
    overflow-x: auto;
    border: 1px solid var(--md-sys-color-outline-variant);
    margin: 0.6rem 0;
  }

  .rendered-markdown :global(pre code) {
    background-color: transparent;
    padding: 0;
    color: var(--md-sys-color-on-surface);
  }

  .rendered-markdown :global(.katex-display) {
    margin: 1rem 0;
    overflow-x: auto;
    overflow-y: hidden;
    padding: 6px 0;
  }

  @media (max-width: 640px) {
    .hide-on-narrow {
      display: none;
    }
  }
</style>
