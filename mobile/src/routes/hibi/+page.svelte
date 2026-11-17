<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/stores';
  import HibiEditor from '$lib/components/HibiEditor.svelte';
  import { StorageBridge } from '$lib/plugins/storage-bridge';

  let initialPath = $state('/storage/emulated/0/systems/P01d/16.81 File Naming Conventions.md');
  let initialContent = $state('');
  let isReady = $state(false);

  onMount(async () => {
    const queryPath = $page.url.searchParams.get('path');
    if (queryPath) {
      initialPath = queryPath;
    }

    try {
      const res = await StorageBridge.readFile({ path: initialPath, encoding: 'utf8' });
      initialContent = res.content;
    } catch {
      initialContent = `# hibi.garden Notes\n\nPlain-text Markdown and $\\text{\\LaTeX}$ offline notes on \`P01.21.205 tapas-aoi-neko\`.\n\n## Reciprocal Rank Fusion ($k=60$)\n$$RRF\\_Score(d) = \\sum_{m \\in \\{FTS5, Qdrant\\}} \\frac{1}{k + rank_m(d)}$$\n\n## Offline Priorities\n- [x] Offline SQLite Write-Ahead Log\n- [x] Native Android SAF bridge (/storage/emulated/0/systems/)\n- [ ] Replay queue over NetBird (100.86.0.0/16) to 030\n`;
    } finally {
      isReady = true;
    }
  });
</script>

<div class="hibi-page">
  {#if isReady}
    <HibiEditor {initialContent} filePath={initialPath} />
  {:else}
    <div class="loading-wrap">Loading note from systems storage...</div>
  {/if}
</div>

<style>
  .hibi-page {
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
  }

  .loading-wrap {
    display: flex;
    align-items: center;
    justify-content: center;
    height: 100%;
    color: var(--md-sys-color-on-surface-variant);
    font-size: 0.85rem;
  }
</style>
