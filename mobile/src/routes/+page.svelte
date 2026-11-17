<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { offlineWAL, type SyncState } from '$lib/sync/offline-wal';
  import { StorageBridge, type FileEntry } from '$lib/plugins/storage-bridge';

  let syncState = $state<SyncState>({
    isOnline: false,
    isSyncing: false,
    pendingCount: 0,
    lastSyncTimestamp: null,
    lastError: null,
    serverEndpoint: 'http://100.86.1.30:8000/api/v1/sync'
  });

  let storageFiles = $state<FileEntry[]>([]);
  let storageRoot = $state('/storage/emulated/0/systems');
  let unsubscribe: (() => void) | null = null;

  onMount(async () => {
    unsubscribe = offlineWAL.subscribe((s) => {
      syncState = s;
    });

    try {
      const res = await StorageBridge.listSystems();
      storageFiles = res.files;
      storageRoot = res.rootPath;
    } catch {
      // Storage access check
    }
  });

  onDestroy(() => {
    if (unsubscribe) unsubscribe();
  });

  let notesCount = $derived(storageFiles.filter(f => f.category === 'notes').length);
  let courseworkCount = $derived(storageFiles.filter(f => f.category === 'coursework').length);
  let musicCount = $derived(storageFiles.filter(f => f.category === 'music').length);
</script>

<div class="dashboard-page">
  <div class="hero-card">
    <div class="hero-header">
      <div class="tag-row">
        <span class="cute-badge">Cute L10 Blurple</span>
        <span class="device-badge">205 tapas-aoi-neko</span>
      </div>
      <h1 class="hero-title">WhiskerMobile</h1>
      <p class="hero-desc">Offline-first mobile client with native Android SAF bridge, local SQLite WAL, and hibi.garden.</p>
    </div>

    <div class="netbird-strip" class:connected={syncState.isOnline}>
      <div class="netbird-info">
        <span class="pulse-indicator"></span>
        <div class="netbird-text">
          <span class="netbird-title">NetBird Mesh VPN (100.86.0.0/16)</span>
          <span class="netbird-sub">{syncState.isOnline ? 'Active link to 030 (ckn-omv-main)' : 'Offline / Standalone WAL Buffer'}</span>
        </div>
      </div>
      <button class="action-chip" onclick={() => offlineWAL.checkNetBirdConnection()}>Check</button>
    </div>
  </div>

  <section class="section">
    <h2 class="section-title">Offline WAL Queue</h2>
    <div class="card wal-card">
      <div class="wal-header">
        <div>
          <span class="metric-number">{syncState.pendingCount}</span>
          <span class="metric-label">Pending Local Mutations</span>
        </div>
        <button
          class="btn-primary"
          disabled={syncState.isSyncing}
          onclick={() => offlineWAL.drainQueue()}
        >
          {syncState.isSyncing ? 'Replaying...' : 'Replay to 030'}
        </button>
      </div>

      <div class="wal-details">
        <div class="detail-row">
          <span class="detail-name">Replay Target:</span>
          <span class="detail-value">{syncState.serverEndpoint}</span>
        </div>
        <div class="detail-row">
          <span class="detail-name">Last Synced:</span>
          <span class="detail-value">
            {syncState.lastSyncTimestamp ? new Date(syncState.lastSyncTimestamp).toLocaleTimeString() : 'Never'}
          </span>
        </div>
        {#if syncState.lastError}
          <div class="error-strip">{syncState.lastError}</div>
        {/if}
      </div>
    </div>
  </section>

  <section class="section">
    <div class="section-header-row">
      <h2 class="section-title">Offline Systems Storage</h2>
      <a href="/storage/" class="see-all-link">Browse SAF &rarr;</a>
    </div>

    <div class="storage-cards-grid">
      <a href="/storage/?category=notes" class="category-card notes-card">
        <div class="card-icon">
          <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
            <polyline points="14 2 14 8 20 8"/>
          </svg>
        </div>
        <div class="card-title">P01d Notes</div>
        <div class="card-count">{notesCount} local items</div>
        <div class="card-path">/systems/P01d</div>
      </a>

      <a href="/storage/?category=coursework" class="category-card coursework-card">
        <div class="card-icon">
          <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/>
            <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>
          </svg>
        </div>
        <div class="card-title">Coursework & PDFs</div>
        <div class="card-count">{courseworkCount} local items</div>
        <div class="card-path">/systems/30-39 Education</div>
      </a>

      <a href="/storage/?category=music" class="category-card music-card">
        <div class="card-icon">
          <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="5.5" cy="17.5" r="3.5"/>
            <circle cx="17.5" cy="15.5" r="3.5"/>
            <path d="M9 17.5V5l12-2v12.5"/>
          </svg>
        </div>
        <div class="card-title">FLAC Audio (>=3 Plays)</div>
        <div class="card-count">{musicCount} tracks</div>
        <div class="card-path">/systems/Music</div>
      </a>
    </div>
  </section>

  <section class="section">
    <h2 class="section-title">Quick Actions</h2>
    <div class="quick-action-row">
      <a href="/hibi/" class="quick-action-btn">
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M12 20h9M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/>
        </svg>
        <span>Open hibi.garden</span>
      </a>

      <a href="/triage/" class="quick-action-btn secondary">
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2">
          <polyline points="9 11 12 14 22 4"/>
          <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
        </svg>
        <span>5-Minute Triage</span>
      </a>
    </div>
  </section>
</div>

<style>
  .dashboard-page {
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 20px;
    max-width: 640px;
    margin: 0 auto;
  }

  .hero-card {
    background-color: var(--md-sys-color-surface-container);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-lg);
    padding: 18px;
    display: flex;
    flex-direction: column;
    gap: 14px;
    box-shadow: var(--elevation-1);
  }

  .tag-row {
    display: flex;
    gap: 8px;
    margin-bottom: 6px;
  }

  .cute-badge {
    background-color: rgba(253, 125, 166, 0.2);
    color: var(--accent-pink);
    font-size: 0.7rem;
    font-weight: 700;
    padding: 2px 8px;
    border-radius: var(--radius-full);
    border: 1px solid rgba(253, 125, 166, 0.35);
  }

  .device-badge {
    background-color: rgba(174, 137, 255, 0.2);
    color: var(--accent-lavender);
    font-family: var(--font-mono);
    font-size: 0.7rem;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: var(--radius-full);
    border: 1px solid rgba(174, 137, 255, 0.35);
  }

  .hero-title {
    font-size: 1.5rem;
    font-weight: 700;
    color: var(--md-sys-color-on-surface);
  }

  .hero-desc {
    font-size: 0.85rem;
    color: var(--md-sys-color-on-surface-variant);
    line-height: 1.4;
  }

  .netbird-strip {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 12px;
    border-radius: var(--radius-md);
    background-color: var(--md-sys-color-surface-dim);
    border: 1px solid var(--md-sys-color-outline-variant);
  }

  .netbird-strip.connected {
    border-color: rgba(117, 190, 255, 0.4);
    background-color: rgba(0, 73, 121, 0.2);
  }

  .netbird-info {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .pulse-indicator {
    width: 8px;
    height: 8px;
    border-radius: var(--radius-full);
    background-color: var(--accent-yellow);
  }

  .netbird-strip.connected .pulse-indicator {
    background-color: var(--accent-blue);
    box-shadow: 0 0 6px var(--accent-blue);
  }

  .netbird-text {
    display: flex;
    flex-direction: column;
  }

  .netbird-title {
    font-size: 0.78rem;
    font-weight: 700;
    color: var(--md-sys-color-on-surface);
  }

  .netbird-sub {
    font-size: 0.7rem;
    color: var(--md-sys-color-on-surface-variant);
  }

  .action-chip {
    padding: 4px 10px;
    font-size: 0.72rem;
    font-weight: 600;
    border-radius: var(--radius-sm);
    background-color: var(--md-sys-color-surface-container);
    border: 1px solid var(--md-sys-color-outline-variant);
    color: var(--md-sys-color-on-surface);
    cursor: pointer;
  }

  .section {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .section-header-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .section-title {
    font-size: 0.95rem;
    font-weight: 700;
    color: var(--accent-lavender);
    text-transform: uppercase;
    letter-spacing: 0.5px;
  }

  .see-all-link {
    font-size: 0.78rem;
    color: var(--accent-blue);
    text-decoration: none;
    font-weight: 600;
  }

  .card {
    background-color: var(--md-sys-color-surface-container);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-md);
    padding: 14px;
  }

  .wal-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 12px;
  }

  .metric-number {
    font-size: 1.8rem;
    font-weight: 800;
    color: var(--accent-pink);
    margin-right: 8px;
  }

  .metric-label {
    font-size: 0.8rem;
    color: var(--md-sys-color-on-surface-variant);
  }

  .btn-primary {
    background-color: var(--accent-lavender);
    color: #2a0068;
    border: none;
    padding: 8px 14px;
    border-radius: var(--radius-sm);
    font-size: 0.8rem;
    font-weight: 700;
    cursor: pointer;
    min-height: 44px;
  }

  .wal-details {
    display: flex;
    flex-direction: column;
    gap: 6px;
    font-size: 0.75rem;
    border-top: 1px solid var(--md-sys-color-outline-variant);
    padding-top: 10px;
  }

  .detail-row {
    display: flex;
    justify-content: space-between;
  }

  .detail-name {
    color: var(--md-sys-color-outline);
  }

  .detail-value {
    font-family: var(--font-mono);
    color: var(--md-sys-color-on-surface-variant);
  }

  .error-strip {
    padding: 6px 10px;
    background-color: rgba(255, 180, 171, 0.15);
    color: var(--md-sys-color-error);
    border-radius: var(--radius-sm);
    margin-top: 4px;
  }

  .storage-cards-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
    gap: 10px;
  }

  .category-card {
    background-color: var(--md-sys-color-surface-container);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-md);
    padding: 12px;
    text-decoration: none;
    color: var(--md-sys-color-on-surface);
    display: flex;
    flex-direction: column;
    gap: 4px;
    transition: transform 0.15s ease, border-color 0.15s ease;
    min-height: 100px;
  }

  .category-card:hover {
    transform: translateY(-2px);
    border-color: var(--accent-lavender);
  }

  .notes-card .card-icon { color: var(--accent-lavender); }
  .coursework-card .card-icon { color: var(--accent-blue); }
  .music-card .card-icon { color: var(--accent-pink); }

  .card-title {
    font-size: 0.82rem;
    font-weight: 700;
    margin-top: 2px;
  }

  .card-count {
    font-size: 0.72rem;
    color: var(--md-sys-color-on-surface-variant);
  }

  .card-path {
    font-family: var(--font-mono);
    font-size: 0.65rem;
    color: var(--md-sys-color-outline);
    margin-top: auto;
  }

  .quick-action-row {
    display: flex;
    gap: 10px;
  }

  .quick-action-btn {
    flex: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    padding: 12px 14px;
    background-color: var(--accent-lavender);
    color: #2a0068;
    text-decoration: none;
    border-radius: var(--radius-md);
    font-size: 0.82rem;
    font-weight: 700;
    min-height: 48px;
  }

  .quick-action-btn.secondary {
    background-color: var(--md-sys-color-surface-container-high);
    color: var(--md-sys-color-on-surface);
    border: 1px solid var(--md-sys-color-outline-variant);
  }
</style>
