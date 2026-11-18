<script lang="ts">
  import { renderMarkdownAndLatex } from '$lib/hibi/renderer';

  interface Props {
    title: string;
    source: string;
    onclose?: () => void;
  }

  let { title, source, onclose }: Props = $props();

  // Slides are separated by a line containing only `---`.
  let slides = $derived(
    source
      .split(/^\s*---\s*$/m)
      .map((s) => s.trim())
      .filter((s) => s.length > 0)
  );

  let index = $state(0);
  let zoom = $state(1);
  let fullscreen = $state(false);
  let pageInput = $state('1');

  let current = $derived(Math.min(index, Math.max(slides.length - 1, 0)));
  let html = $derived(slides[current] ? renderMarkdownAndLatex(slides[current]) : '');

  function go(to: number) {
    if (slides.length === 0) return;
    index = Math.max(0, Math.min(slides.length - 1, to));
    pageInput = String(index + 1);
  }

  function jump() {
    const n = Number.parseInt(pageInput, 10);
    if (Number.isNaN(n)) {
      pageInput = String(current + 1);
      return;
    }
    go(n - 1);
  }

  function zoomBy(delta: number) {
    zoom = Math.max(0.6, Math.min(2.4, Math.round((zoom + delta) * 10) / 10));
  }

  function onKey(e: KeyboardEvent) {
    if (e.key === 'ArrowRight' || e.key === 'PageDown') go(current + 1);
    else if (e.key === 'ArrowLeft' || e.key === 'PageUp') go(current - 1);
    else if (e.key === 'Escape') {
      if (fullscreen) fullscreen = false;
      else onclose?.();
    }
  }
</script>

<svelte:window onkeydown={onKey} />

<div class="doc-viewer" class:fullscreen>
  <header class="doc-header">
    <h2 class="doc-title">{title}</h2>
    <div class="doc-tools">
      <button class="tool-btn" onclick={() => zoomBy(-0.2)} aria-label="Zoom out">&minus;</button>
      <span class="zoom-label" aria-live="polite">{Math.round(zoom * 100)}%</span>
      <button class="tool-btn" onclick={() => zoomBy(0.2)} aria-label="Zoom in">+</button>
      <button class="tool-btn" onclick={() => (fullscreen = !fullscreen)}>
        {fullscreen ? 'Exit presentation' : 'Present'}
      </button>
      {#if onclose && !fullscreen}
        <button class="tool-btn" onclick={onclose} aria-label="Close viewer">Close</button>
      {/if}
    </div>
  </header>

  {#if slides.length === 0}
    <p class="doc-empty">This document has no slide content.</p>
  {:else}
    <div class="slide-stage">
      <article class="slide" style={`font-size: ${zoom * 1.05}rem`}>
        {@html html}
      </article>
    </div>

    <nav class="doc-nav" aria-label="Slide navigation">
      <button class="tool-btn" onclick={() => go(current - 1)} disabled={current === 0}>Prev</button>
      <label class="page-jump">
        <span class="sr-only">Go to slide</span>
        <input
          type="number"
          min="1"
          max={slides.length}
          bind:value={pageInput}
          onchange={jump}
        />
        <span>/ {slides.length}</span>
      </label>
      <button class="tool-btn" onclick={() => go(current + 1)} disabled={current >= slides.length - 1}>Next</button>
    </nav>
  {/if}
</div>

<style>
  .doc-viewer {
    display: flex;
    flex-direction: column;
    gap: 10px;
    background-color: var(--md-sys-color-surface);
    color: var(--md-sys-color-on-surface);
    min-height: 60vh;
  }

  .doc-viewer.fullscreen {
    position: fixed;
    inset: 0;
    z-index: 1000;
    padding: 16px;
    min-height: 100vh;
  }

  .doc-header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }

  .doc-title {
    font-size: 1rem;
    font-weight: 700;
    color: var(--accent-lavender);
    overflow-wrap: anywhere;
  }

  .doc-tools,
  .doc-nav {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }

  .tool-btn {
    min-height: 44px;
    min-width: 44px;
    padding: 0 12px;
    background-color: var(--md-sys-color-surface-container);
    color: var(--md-sys-color-on-surface);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-sm);
    font-weight: 600;
    cursor: pointer;
  }

  .tool-btn:disabled {
    opacity: 0.45;
    cursor: default;
  }

  .tool-btn:focus-visible,
  .page-jump input:focus-visible {
    outline: 2px solid var(--accent-lavender);
    outline-offset: 2px;
  }

  .zoom-label {
    font-size: 0.8rem;
    min-width: 3ch;
    text-align: center;
  }

  .slide-stage {
    flex: 1;
    overflow: auto;
    background-color: var(--md-sys-color-surface-container-lowest);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-md);
    padding: 16px;
  }

  .slide {
    line-height: 1.55;
    overflow-wrap: anywhere;
  }

  .slide :global(h1) {
    color: var(--accent-lavender);
    font-size: 1.6em;
  }

  .slide :global(h2) {
    color: var(--accent-pink);
    font-size: 1.3em;
  }

  .slide :global(code) {
    font-family: var(--font-mono);
    color: var(--accent-yellow);
  }

  .page-jump {
    display: flex;
    align-items: center;
    gap: 4px;
    font-size: 0.85rem;
  }

  .page-jump input {
    width: 4.5em;
    min-height: 44px;
    padding: 0 6px;
    background-color: var(--md-sys-color-surface-dim);
    color: var(--md-sys-color-on-surface);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-sm);
  }

  .doc-empty {
    color: var(--md-sys-color-outline);
    font-style: italic;
  }

  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
  }
</style>
