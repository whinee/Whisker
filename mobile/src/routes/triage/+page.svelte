<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { offlineWAL, type SyncState, type MutationRecord } from '$lib/sync/offline-wal';
  import { reconciliation, type SyncConflict, type ConflictChoice } from '$lib/sync/reconciliation';

  interface TriageItem {
    id: string;
    title: string;
    category: 'low-cognitive' | 'high-cognitive';
    description: string;
    systemRef: string;
    timeEst: string;
    status: 'pending' | 'resolved';
  }

  let syncState = $state<SyncState>({
    isOnline: false,
    isSyncing: false,
    pendingCount: 0,
    lastSyncTimestamp: null,
    lastError: null,
    serverEndpoint: 'http://100.86.1.30:8000/api/v1/sync'
  });

  let mutations = $state<MutationRecord[]>([]);
  let customEndpoint = $state('http://100.86.1.30:8000/api/v1/sync');
  let unsubscribe: (() => void) | null = null;
  let conflicts = $state<SyncConflict[]>([]);
  let reconcileStatus = $state('');
  let unsubscribeConflicts: (() => void) | null = null;

  let triageItems = $state<TriageItem[]>([
    {
      id: 'tri-001',
      title: 'Classify downloaded FLAC audio tags',
      category: 'low-cognitive',
      description: 'Confirm SponsorBlock stripped non-music segment from Kikagaku Moyo FLAC.',
      systemRef: 'P01.21.205/Music',
      timeEst: '2 min',
      status: 'pending'
    },
    {
      id: 'tri-002',
      title: 'Review coursework PDF citation format',
      category: 'high-cognitive',
      description: 'Confirm XeLaTeX Biber reference key for thesis defense draft.',
      systemRef: 'P01.31.10 Thesis',
      timeEst: '4 min',
      status: 'pending'
    },
    {
      id: 'tri-003',
      title: 'Archive stale memory proposal',
      category: 'low-cognitive',
      description: 'Quarantine proposal #001 expired past 72h window in 00.05 AI.',
      systemRef: '00.05 AI/12',
      timeEst: '1 min',
      status: 'pending'
    }
  ]);

  onMount(async () => {
    unsubscribe = offlineWAL.subscribe((s) => {
      syncState = s;
      customEndpoint = s.serverEndpoint;
    });
    unsubscribeConflicts = reconciliation.subscribe((c) => {
      conflicts = c;
    });
    await loadMutations();
  });

  onDestroy(() => {
    if (unsubscribe) unsubscribe();
    if (unsubscribeConflicts) unsubscribeConflicts();
  });

  async function handleReconcile() {
    reconcileStatus = 'Reconciling...';
    try {
      const r = await reconciliation.reconcile(customEndpoint);
      reconcileStatus = `Sent ${r.drainedCount} mutations (${r.drainErrors} errors). Pulled ${r.pulledCount} remote changes. ${r.conflicts.length} open conflicts.`;
    } catch (err: unknown) {
      reconcileStatus = `Reconcile failed: ${err instanceof Error ? err.message : String(err)}`;
    }
    await loadMutations();
  }

  async function handleResolve(id: string, choice: ConflictChoice) {
    try {
      await reconciliation.resolveConflict(id, choice);
      await loadMutations();
    } catch (err: unknown) {
      reconcileStatus = `Resolve failed: ${err instanceof Error ? err.message : String(err)}`;
    }
  }

  async function loadMutations() {
    mutations = await offlineWAL.getAllMutations();
  }

  async function handleTriageAction(item: TriageItem, action: 'done' | 'park' | 'reject') {
    item.status = 'resolved';
    await offlineWAL.enqueue('triage_action', item.id, {
      itemId: item.id,
      title: item.title,
      action,
      resolvedAt: Date.now()
    });
    await loadMutations();
  }

  async function handleDrain() {
    await offlineWAL.drainQueue();
    await loadMutations();
  }

  async function handleClearSynced() {
    await offlineWAL.clearSynced();
    await loadMutations();
  }

  function handleSaveEndpoint() {
    offlineWAL.setEndpoint(customEndpoint);
  }
</script>

<div class="triage-page">
  <div class="page-header">
    <h1 class="page-title">Offline WAL & Triage</h1>
    <p class="page-desc">Queues mutations locally to replay over NetBird (100.86.0.0/16) to 030.</p>
  </div>

  <section class="section">
    <h2 class="section-title">5-Minute Triage Bulletin</h2>
    <div class="triage-list">
      {#each triageItems.filter(i => i.status === 'pending') as item}
        <div class="triage-card" class:high-cog={item.category === 'high-cognitive'}>
          <div class="card-top">
            <span class="category-chip {item.category}">{item.category}</span>
            <span class="time-est">{item.timeEst}</span>
          </div>

          <div class="card-main">
            <h3 class="card-title">{item.title}</h3>
            <p class="card-desc">{item.description}</p>
            <span class="system-ref">{item.systemRef}</span>
          </div>

          <div class="card-actions">
            <button class="action-btn done" onclick={() => handleTriageAction(item, 'done')}>Mark Done</button>
            <button class="action-btn park" onclick={() => handleTriageAction(item, 'park')}>Park</button>
            <button class="action-btn reject" onclick={() => handleTriageAction(item, 'reject')}>Dismiss</button>
          </div>
        </div>
      {/each}
      {#if triageItems.filter(i => i.status === 'pending').length === 0}
        <div class="empty-triage">All 5-minute triage cards completed. Clean slate!</div>
      {/if}
    </div>
  </section>

  <section class="section">
    <h2 class="section-title">Reconciliation with 030</h2>
    <button class="btn-drain" disabled={syncState.isSyncing} onclick={handleReconcile}>
      Reconcile now
    </button>
    {#if reconcileStatus}
      <p class="page-desc" role="status">{reconcileStatus}</p>
    {/if}

    {#each conflicts as c (c.id)}
      <div class="triage-card">
        <div class="card-top">
          <span class="category-chip high-cognitive">conflict</span>
          <span class="time-est">{c.path}</span>
        </div>
        <p class="card-desc">Local edit and 030 change both touch this file.</p>
        <div class="card-actions">
          <button class="action-btn done" onclick={() => handleResolve(c.id, 'keep_205')}>Keep 205</button>
          <button class="action-btn park" onclick={() => handleResolve(c.id, 'keep_030')}>Keep 030</button>
          <button class="action-btn reject" onclick={() => handleResolve(c.id, 'merge_ai')}>Merge with AI</button>
        </div>
      </div>
    {/each}
  </section>

  <section class="section">
    <div class="section-header-row">
      <h2 class="section-title">Write-Ahead Log ({mutations.length})</h2>
      <div class="wal-actions-row">
        <button class="btn-clear" onclick={handleClearSynced}>Trim Synced</button>
        <button class="btn-drain" disabled={syncState.isSyncing} onclick={handleDrain}>
          {syncState.isSyncing ? 'Replaying...' : 'Replay to 030'}
        </button>
      </div>
    </div>

    <div class="endpoint-bar">
      <label for="endpoint-input" class="endpoint-label">NetBird Replay Endpoint:</label>
      <div class="endpoint-input-row">
        <input
          id="endpoint-input"
          type="text"
          bind:value={customEndpoint}
          placeholder="http://100.86.1.30:8000/api/v1/sync"
        />
        <button class="btn-save-ep" onclick={handleSaveEndpoint}>Save</button>
      </div>
    </div>

    <div class="mutation-feed">
      {#each mutations as mut}
        <div class="mutation-row" class:synced={mut.synced}>
          <div class="mut-status-icon">
            {#if mut.synced}
              <span class="icon-synced" title="Synced to 030">&#10003;</span>
            {:else}
              <span class="icon-pending" title="Queued in local WAL">&#9679;</span>
            {/if}
          </div>

          <div class="mut-content">
            <div class="mut-top">
              <span class="mut-type">{mut.mutationType}</span>
              <span class="mut-id">{mut.entityId}</span>
              <span class="mut-time">{new Date(mut.timestamp).toLocaleTimeString()}</span>
            </div>
            <pre class="mut-payload"><code>{JSON.stringify(mut.payload)}</code></pre>
            {#if mut.lastError}
              <span class="mut-error">{mut.lastError}</span>
            {/if}
          </div>
        </div>
      {/each}
      {#if mutations.length === 0}
        <div class="empty-mutations">WAL is clean. No local mutations recorded.</div>
      {/if}
    </div>
  </section>
</div>

<style>
  .triage-page {
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 20px;
    max-width: 640px;
    margin: 0 auto;
  }

  .page-header {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .page-title {
    font-size: 1.35rem;
    font-weight: 700;
    color: var(--md-sys-color-on-surface);
  }

  .page-desc {
    font-size: 0.82rem;
    color: var(--md-sys-color-on-surface-variant);
  }

  .section {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .section-header-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
  }

  .section-title {
    font-size: 0.95rem;
    font-weight: 700;
    color: var(--accent-lavender);
    text-transform: uppercase;
    letter-spacing: 0.5px;
  }

  .triage-list {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .triage-card {
    background-color: var(--md-sys-color-surface-container);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-md);
    padding: 14px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .triage-card.high-cog {
    border-color: rgba(253, 125, 166, 0.4);
  }

  .card-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }

  .category-chip {
    font-size: 0.68rem;
    font-weight: 700;
    text-transform: uppercase;
    padding: 2px 8px;
    border-radius: var(--radius-full);
  }

  .category-chip.low-cognitive {
    background-color: rgba(117, 190, 255, 0.15);
    color: var(--accent-blue);
  }

  .category-chip.high-cognitive {
    background-color: rgba(253, 125, 166, 0.15);
    color: var(--accent-pink);
  }

  .time-est {
    font-family: var(--font-mono);
    font-size: 0.72rem;
    color: var(--accent-yellow);
  }

  .card-title {
    font-size: 0.92rem;
    font-weight: 700;
    color: var(--md-sys-color-on-surface);
  }

  .card-desc {
    font-size: 0.8rem;
    color: var(--md-sys-color-on-surface-variant);
    margin: 4px 0;
  }

  .system-ref {
    font-family: var(--font-mono);
    font-size: 0.68rem;
    color: var(--md-sys-color-outline);
  }

  .card-actions {
    display: flex;
    gap: 8px;
    margin-top: 4px;
  }

  .action-btn {
    flex: 1;
    padding: 8px;
    border-radius: var(--radius-sm);
    font-size: 0.75rem;
    font-weight: 700;
    border: none;
    cursor: pointer;
    min-height: 44px;
  }

  .action-btn.done {
    background-color: var(--accent-lavender);
    color: #2a0068;
  }

  .action-btn.park {
    background-color: var(--md-sys-color-surface-container-high);
    color: var(--md-sys-color-on-surface);
    border: 1px solid var(--md-sys-color-outline-variant);
  }

  .action-btn.reject {
    background-color: rgba(255, 180, 171, 0.15);
    color: var(--md-sys-color-error);
  }

  .empty-triage, .empty-mutations {
    padding: 20px;
    text-align: center;
    background-color: var(--md-sys-color-surface-container-low);
    border-radius: var(--radius-md);
    color: var(--md-sys-color-on-surface-variant);
    font-size: 0.82rem;
  }

  .wal-actions-row {
    display: flex;
    gap: 6px;
  }

  .btn-drain {
    background-color: var(--accent-pink);
    color: #5c002f;
    border: none;
    padding: 6px 12px;
    border-radius: var(--radius-sm);
    font-size: 0.75rem;
    font-weight: 700;
    cursor: pointer;
    min-height: 40px;
  }

  .btn-clear {
    background-color: var(--md-sys-color-surface-container);
    border: 1px solid var(--md-sys-color-outline-variant);
    color: var(--md-sys-color-on-surface);
    padding: 6px 10px;
    border-radius: var(--radius-sm);
    font-size: 0.75rem;
    cursor: pointer;
    min-height: 40px;
  }

  .endpoint-bar {
    background-color: var(--md-sys-color-surface-container-low);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-md);
    padding: 10px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .endpoint-label {
    font-size: 0.72rem;
    color: var(--accent-blue);
    font-weight: 600;
  }

  .endpoint-input-row {
    display: flex;
    gap: 8px;
  }

  .endpoint-input-row input {
    flex: 1;
    background-color: var(--md-sys-color-surface-dim);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-sm);
    color: var(--md-sys-color-on-surface);
    font-family: var(--font-mono);
    font-size: 0.75rem;
    padding: 6px 10px;
    min-height: 40px;
  }

  .btn-save-ep {
    background-color: var(--accent-blue);
    color: #003256;
    border: none;
    padding: 0 14px;
    border-radius: var(--radius-sm);
    font-size: 0.75rem;
    font-weight: 700;
    cursor: pointer;
    min-height: 40px;
  }

  .mutation-feed {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .mutation-row {
    display: flex;
    gap: 10px;
    padding: 10px;
    background-color: var(--md-sys-color-surface-container);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-md);
  }

  .mutation-row.synced {
    opacity: 0.7;
    border-color: rgba(117, 190, 255, 0.3);
  }

  .mut-status-icon {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 24px;
  }

  .icon-synced {
    color: var(--accent-blue);
    font-weight: 800;
  }

  .icon-pending {
    color: var(--accent-pink);
    font-size: 1.2rem;
  }

  .mut-content {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 4px;
    overflow: hidden;
  }

  .mut-top {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 0.72rem;
  }

  .mut-type {
    background-color: rgba(174, 137, 255, 0.15);
    color: var(--accent-lavender);
    padding: 1px 6px;
    border-radius: var(--radius-sm);
    font-weight: 700;
  }

  .mut-id {
    font-family: var(--font-mono);
    color: var(--md-sys-color-on-surface);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .mut-time {
    margin-left: auto;
    color: var(--md-sys-color-outline);
    font-size: 0.68rem;
  }

  .mut-payload {
    background-color: var(--md-sys-color-surface-dim);
    padding: 6px;
    border-radius: var(--radius-sm);
    font-family: var(--font-mono);
    font-size: 0.68rem;
    color: var(--md-sys-color-on-surface-variant);
    max-height: 80px;
    overflow-y: auto;
    white-space: pre-wrap;
    word-break: break-all;
  }

  .mut-error {
    font-size: 0.68rem;
    color: var(--md-sys-color-error);
  }
</style>
