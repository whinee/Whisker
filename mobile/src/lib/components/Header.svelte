<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { offlineWAL, type SyncState } from '$lib/sync/offline-wal';

  let syncState = $state<SyncState>({
    isOnline: false,
    isSyncing: false,
    pendingCount: 0,
    lastSyncTimestamp: null,
    lastError: null,
    serverEndpoint: 'http://100.86.1.30:8000/api/v1/sync'
  });

  let unsubscribe: (() => void) | null = null;

  onMount(() => {
    unsubscribe = offlineWAL.subscribe((s) => {
      syncState = s;
    });
  });

  onDestroy(() => {
    if (unsubscribe) unsubscribe();
  });

  async function handleSyncClick() {
    await offlineWAL.drainQueue();
  }
</script>

<header class="app-header">
  <div class="brand">
    <div class="logo-dot"></div>
    <div class="title-group">
      <span class="app-name">WhiskerMobile</span>
      <span class="host-id">P01.21.205 (tapas)</span>
    </div>
  </div>

  <div class="actions">
    <button
      class="netbird-chip"
      class:online={syncState.isOnline}
      class:offline={!syncState.isOnline}
      title={`NetBird: ${syncState.isOnline ? 'Connected to 030 (100.86.0.0/16)' : 'Offline / Mesh Disconnected'}`}
      onclick={() => offlineWAL.checkNetBirdConnection()}
    >
      <span class="status-indicator"></span>
      <span class="netbird-label">{syncState.isOnline ? 'NetBird 030' : 'Offline'}</span>
    </button>

    <button
      class="sync-button"
      class:syncing={syncState.isSyncing}
      disabled={syncState.isSyncing}
      onclick={handleSyncClick}
      title="Replay offline WAL queue to 030"
      aria-label="Synchronize mutations to 030"
    >
      <svg class="sync-icon" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M21.5 2v6h-6M2.5 22v-6h6M2 11.5a10 10 0 0 1 18.8-4.3M22 12.5a10 10 0 0 1-18.8 4.2" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>
      {#if syncState.pendingCount > 0}
        <span class="badge">{syncState.pendingCount}</span>
      {/if}
    </button>
  </div>
</header>

<style>
  .app-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    height: 56px;
    padding: var(--sat) 16px 0 16px;
    background-color: var(--md-sys-color-surface-container-low);
    border-bottom: 1px solid var(--md-sys-color-outline-variant);
    z-index: 100;
  }

  .brand {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .logo-dot {
    width: 12px;
    height: 12px;
    border-radius: var(--radius-full);
    background-color: var(--accent-pink);
    box-shadow: 0 0 8px var(--accent-pink);
  }

  .title-group {
    display: flex;
    flex-direction: column;
  }

  .app-name {
    font-size: 1.05rem;
    font-weight: 700;
    color: var(--md-sys-color-on-surface);
    letter-spacing: -0.2px;
  }

  .host-id {
    font-family: var(--font-mono);
    font-size: 0.68rem;
    color: var(--accent-lavender);
    opacity: 0.9;
  }

  .actions {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .netbird-chip {
    display: flex;
    align-items: center;
    gap: 6px;
    height: 32px;
    padding: 0 10px;
    border-radius: var(--radius-full);
    border: 1px solid var(--md-sys-color-outline-variant);
    background-color: var(--md-sys-color-surface-container);
    color: var(--md-sys-color-on-surface-variant);
    font-size: 0.75rem;
    font-weight: 500;
    cursor: pointer;
  }

  .netbird-chip.online {
    border-color: rgba(117, 190, 255, 0.4);
    background-color: rgba(0, 73, 121, 0.25);
    color: var(--accent-blue);
  }

  .netbird-chip.offline {
    border-color: rgba(248, 231, 137, 0.4);
    background-color: rgba(85, 68, 0, 0.25);
    color: var(--accent-yellow);
  }

  .status-indicator {
    width: 6px;
    height: 6px;
    border-radius: var(--radius-full);
    background-color: currentColor;
  }

  .sync-button {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: center;
    width: 38px;
    height: 38px;
    border-radius: var(--radius-md);
    border: 1px solid var(--md-sys-color-outline-variant);
    background-color: var(--md-sys-color-surface-container);
    color: var(--md-sys-color-on-surface);
    cursor: pointer;
  }

  .sync-button:hover {
    background-color: var(--md-sys-color-surface-container-high);
  }

  .sync-button.syncing .sync-icon {
    animation: spin 1s linear infinite;
    color: var(--accent-lavender);
  }

  .badge {
    position: absolute;
    top: -4px;
    right: -4px;
    min-width: 18px;
    height: 18px;
    padding: 0 4px;
    border-radius: var(--radius-full);
    background-color: var(--accent-pink);
    color: #5c002f;
    font-size: 0.65rem;
    font-weight: 700;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  @keyframes spin {
    from { transform: rotate(0deg); }
    to { transform: rotate(360deg); }
  }
</style>
