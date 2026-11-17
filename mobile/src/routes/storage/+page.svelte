<script lang="ts">
  import { onMount } from 'svelte';
  import { StorageBridge, type FileEntry, type StoragePermissionStatus } from '$lib/plugins/storage-bridge';
  import { offlineWAL } from '$lib/sync/offline-wal';

  let currentSubpath = $state('');
  let files = $state<FileEntry[]>([]);
  let rootPath = $state('/storage/emulated/0/systems');
  let selectedCategory = $state<'all' | 'notes' | 'coursework' | 'music'>('all');
  let permissionStatus = $state<StoragePermissionStatus | null>(null);
  let isLoading = $state(true);
  let selectedFile = $state<FileEntry | null>(null);
  let fileContent = $state<string>('');
  let isViewingFile = $state(false);

  onMount(async () => {
    await checkAndLoad();
  });

  async function checkAndLoad() {
    isLoading = true;
    try {
      permissionStatus = await StorageBridge.checkPermissions();
      const res = await StorageBridge.listSystems({ subpath: currentSubpath });
      files = res.files;
      rootPath = res.rootPath;
    } catch (err: unknown) {
      console.error('Failed listing systems storage:', err);
    } finally {
      isLoading = false;
    }
  }

  async function handleRequestPermission() {
    permissionStatus = await StorageBridge.requestPermissions();
    await checkAndLoad();
  }

  async function navigateTo(entry: FileEntry) {
    if (entry.isDirectory) {
      const rel = entry.path.replace('/storage/emulated/0/systems', '').replace(/^\/+/, '');
      currentSubpath = rel;
      await checkAndLoad();
    } else {
      await openFile(entry);
    }
  }

  async function navigateUp() {
    if (!currentSubpath) return;
    const parts = currentSubpath.split('/').filter(Boolean);
    parts.pop();
    currentSubpath = parts.join('/');
    await checkAndLoad();
  }

  async function openFile(entry: FileEntry) {
    selectedFile = entry;
    isViewingFile = true;
    try {
      const res = await StorageBridge.readFile({ path: entry.path, encoding: 'utf8' });
      fileContent = res.content;
    } catch {
      fileContent = '[Binary or protected content cannot be displayed as plain text]';
    }
  }

  function closeViewer() {
    isViewingFile = false;
    selectedFile = null;
    fileContent = '';
  }

  let actionMessage = $state('');

  function errorText(err: unknown): string {
    return err instanceof Error ? err.message : String(err);
  }

  async function openPdfFile(entry: FileEntry) {
    try {
      await StorageBridge.openPdf({ path: entry.path });
      actionMessage = 'Opened in the system PDF viewer.';
    } catch (err: unknown) {
      actionMessage = `Open failed: ${errorText(err)}`;
    }
  }

  async function playTrack(entry: FileEntry) {
    try {
      await StorageBridge.playAudio({ path: entry.path });
      actionMessage = 'Opened in the system audio player.';
    } catch (err: unknown) {
      actionMessage = `Playback failed: ${errorText(err)}`;
    }
  }

  async function queueReview(entry: FileEntry) {
    try {
      await offlineWAL.enqueue('coursework_triage', entry.path, {
        path: entry.path,
        courseCode: entry.courseCode ?? null,
        action: 'homework_review'
      });
      actionMessage = 'Queued for review. It syncs when 030 is reachable.';
    } catch (err: unknown) {
      actionMessage = `Queue failed: ${errorText(err)}`;
    }
  }

  // Queue the blacklist first so the dislike survives if the delete fails.
  async function dislikeAndPurge(entry: FileEntry) {
    try {
      await offlineWAL.enqueue('music_dislike', entry.name, {
        path: entry.path,
        trackArtist: entry.trackArtist ?? null,
        trackAlbum: entry.trackAlbum ?? null,
        action: 'blacklist_and_purge'
      });
      const res = await StorageBridge.deleteFile({ path: entry.path });
      if (!res.success) throw new Error('file could not be deleted');
      files = files.filter(f => f.path !== entry.path);
      closeViewer();
      actionMessage = 'Track purged from this device and blacklisted for 030.';
    } catch (err: unknown) {
      actionMessage = `Purge failed: ${errorText(err)}`;
    }
  }

  let filteredFiles = $derived(
    files.filter(f => {
      if (selectedCategory === 'all') return true;
      return f.category === selectedCategory;
    })
  );

  function formatBytes(bytes: number): string {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
  }
</script>

<div class="storage-page">
  <div class="header-bar">
    <div>
      <h1 class="page-title">Systems SAF Bridge</h1>
      <p class="current-path">{rootPath}</p>
    </div>
    {#if currentSubpath}
      <button class="up-btn" onclick={navigateUp}>&larr; Up</button>
    {/if}
  </div>

  {#if actionMessage}
    <p class="action-message" role="status">{actionMessage}</p>
  {/if}

  {#if permissionStatus && !permissionStatus.granted}
    <div class="perm-card">
      <div class="perm-title">Permission Required</div>
      <p class="perm-desc">Android 11+ MANAGE_EXTERNAL_STORAGE is required to read /storage/emulated/0/systems/ offline.</p>
      <button class="perm-action-btn" onclick={handleRequestPermission}>Grant Storage Permission</button>
    </div>
  {/if}

  <div class="filter-strip" role="tablist">
    <button
      class="filter-chip"
      class:active={selectedCategory === 'all'}
      onclick={() => (selectedCategory = 'all')}
    >All</button>
    <button
      class="filter-chip"
      class:active={selectedCategory === 'notes'}
      onclick={() => (selectedCategory = 'notes')}
    >P01d Notes</button>
    <button
      class="filter-chip"
      class:active={selectedCategory === 'coursework'}
      onclick={() => (selectedCategory = 'coursework')}
    >Coursework</button>
    <button
      class="filter-chip"
      class:active={selectedCategory === 'music'}
      onclick={() => (selectedCategory = 'music')}
    >FLAC Music</button>
  </div>

  {#if isLoading}
    <div class="loading-state">Scanning /storage/emulated/0/systems/...</div>
  {:else if filteredFiles.length === 0}
    <div class="empty-state">
      <p>No items found in this directory.</p>
      <button class="btn-refresh" onclick={checkAndLoad}>Refresh</button>
    </div>
  {:else}
    <div class="file-list">
      {#each filteredFiles as entry}
        <div
          class="file-row"
          class:is-dir={entry.isDirectory}
          onclick={() => navigateTo(entry)}
          role="button"
          tabindex="0"
          onkeydown={(e) => { if (e.key === 'Enter') navigateTo(entry); }}
        >
          <div class="file-icon" class:music={entry.category === 'music'} class:notes={entry.category === 'notes'} class:coursework={entry.category === 'coursework'}>
            {#if entry.isDirectory}
              <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z" />
              </svg>
            {:else if entry.category === 'music'}
              <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="5.5" cy="17.5" r="3.5"/>
                <circle cx="17.5" cy="15.5" r="3.5"/>
                <path d="M9 17.5V5l12-2v12.5"/>
              </svg>
            {:else if entry.category === 'coursework'}
              <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                <polyline points="14 2 14 8 20 8"/>
                <line x1="16" y1="13" x2="8" y2="13"/>
                <line x1="16" y1="17" x2="8" y2="17"/>
              </svg>
            {:else}
              <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                <polyline points="14 2 14 8 20 8"/>
              </svg>
            {/if}
          </div>

          <div class="file-meta">
            <span class="file-name">{entry.name}</span>
            <div class="file-sub">
              {#if entry.isDirectory}
                <span class="file-badge dir-badge">Directory</span>
              {:else}
                <span class="file-size">{formatBytes(entry.size)}</span>
                <span class="file-badge {entry.category}">{entry.category}</span>
              {/if}
            </div>
          </div>

          <div class="file-arrow">&rarr;</div>
        </div>
      {/each}
    </div>
  {/if}

  {#if isViewingFile && selectedFile}
    <div
      class="modal-backdrop"
      onclick={(e) => { if (e.target === e.currentTarget) closeViewer(); }}
      onkeydown={(e) => { if (e.key === 'Escape') closeViewer(); }}
      role="dialog"
      aria-modal="true"
      tabindex="-1"
    >
      <div class="modal-card" role="document">
        <div class="modal-header">
          <div class="modal-title-group">
            <h3 class="modal-title">{selectedFile.name}</h3>
            <span class="modal-path">{selectedFile.path}</span>
          </div>
          <button class="modal-close-btn" onclick={closeViewer}>&times;</button>
        </div>

        <div class="modal-body">
          {#if selectedFile.name.endsWith('.md')}
            <div class="modal-preview-text">
              <pre><code>{fileContent}</code></pre>
            </div>
            <div class="modal-actions">
              <a href={`/hibi/?path=${encodeURIComponent(selectedFile.path)}`} class="btn-primary">
                Edit in hibi.garden &rarr;
              </a>
            </div>
          {:else if selectedFile.category === 'music'}
            <div class="music-player-preview">
              <div class="flac-badge">FLAC Lossless</div>
              <div class="track-title">{selectedFile.trackArtist ?? 'Unknown artist'}: {selectedFile.name.replace(/\.[^/.]+$/, '')}</div>
              <p class="audio-rule-hint">
                {selectedFile.playCount ?? 0} plays{selectedFile.isLiked ? ', liked' : ''}{selectedFile.sponsorBlockClean ? ', SponsorBlock stripped' : ''}
              </p>
              <div class="modal-actions">
                <button class="btn-primary" onclick={() => playTrack(selectedFile!)}>Play in system player</button>
                <button class="btn-danger" onclick={() => dislikeAndPurge(selectedFile!)}>Dislike and purge</button>
              </div>
            </div>
          {:else if selectedFile.category === 'coursework'}
            <div class="generic-file-info">
              <p>Course: {selectedFile.courseCode ?? 'unassigned'}</p>
              <p>Size: {formatBytes(selectedFile.size)}</p>
              <p>{selectedFile.latexCompiled ? 'Compiled with latexmk -xelatex' : 'Not compiled'}{selectedFile.biberVerified ? ', Biber references verified' : ''}</p>
              <div class="modal-actions">
                <button class="btn-primary" onclick={() => openPdfFile(selectedFile!)}>Open PDF</button>
                <button class="btn-primary" onclick={() => queueReview(selectedFile!)}>Queue homework review</button>
              </div>
            </div>
          {:else}
            <div class="generic-file-info">
              <p>Type: {selectedFile.extension ? selectedFile.extension.toUpperCase() : 'Binary File'}</p>
              <p>Size: {formatBytes(selectedFile.size)}</p>
              <pre class="file-raw-content"><code>{fileContent}</code></pre>
            </div>
          {/if}
        </div>
      </div>
    </div>
  {/if}
</div>

<style>
  .storage-page {
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 14px;
    max-width: 640px;
    margin: 0 auto;
  }

  .header-bar {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 8px;
  }

  .page-title {
    font-size: 1.35rem;
    font-weight: 700;
    color: var(--md-sys-color-on-surface);
  }

  .action-message {
    font-size: 0.85rem;
    color: var(--md-sys-color-on-surface);
    background-color: var(--md-sys-color-surface-container);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-md);
    padding: 10px 12px;
  }

  .btn-danger {
    padding: 10px 14px;
    border: none;
    border-radius: var(--radius-md);
    background-color: var(--accent-pink);
    color: #5c002f;
    font-weight: 700;
    cursor: pointer;
  }

  .btn-danger:focus-visible,
  .btn-primary:focus-visible {
    outline: 2px solid var(--accent-lavender);
    outline-offset: 2px;
  }

  .current-path {
    font-family: var(--font-mono);
    font-size: 0.72rem;
    color: var(--accent-lavender);
    word-break: break-all;
    margin-top: 2px;
  }

  .up-btn {
    padding: 6px 12px;
    background-color: var(--md-sys-color-surface-container);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-sm);
    color: var(--accent-blue);
    font-size: 0.78rem;
    font-weight: 700;
    cursor: pointer;
    min-height: 38px;
  }

  .perm-card {
    background-color: rgba(248, 231, 137, 0.1);
    border: 1px solid var(--accent-yellow);
    border-radius: var(--radius-md);
    padding: 12px;
  }

  .perm-title {
    font-weight: 700;
    color: var(--accent-yellow);
    font-size: 0.85rem;
  }

  .perm-desc {
    font-size: 0.78rem;
    color: var(--md-sys-color-on-surface-variant);
    margin: 4px 0 8px 0;
  }

  .perm-action-btn {
    background-color: var(--accent-yellow);
    color: #3c2f00;
    border: none;
    padding: 8px 12px;
    border-radius: var(--radius-sm);
    font-weight: 700;
    font-size: 0.78rem;
    cursor: pointer;
    min-height: 44px;
  }

  .filter-strip {
    display: flex;
    gap: 6px;
    overflow-x: auto;
    padding-bottom: 2px;
  }

  .filter-chip {
    padding: 6px 12px;
    background-color: var(--md-sys-color-surface-container);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-full);
    color: var(--md-sys-color-on-surface-variant);
    font-size: 0.75rem;
    font-weight: 600;
    white-space: nowrap;
    cursor: pointer;
    min-height: 36px;
  }

  .filter-chip.active {
    background-color: var(--accent-lavender);
    color: #2a0068;
    border-color: var(--accent-lavender);
  }

  .loading-state, .empty-state {
    padding: 30px 16px;
    text-align: center;
    color: var(--md-sys-color-on-surface-variant);
    font-size: 0.85rem;
  }

  .btn-refresh {
    margin-top: 10px;
    padding: 8px 16px;
    background-color: var(--md-sys-color-surface-container-high);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-sm);
    color: var(--md-sys-color-on-surface);
    cursor: pointer;
    min-height: 44px;
  }

  .file-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .file-row {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 12px;
    background-color: var(--md-sys-color-surface-container);
    border: 1px solid var(--md-sys-color-outline-variant);
    border-radius: var(--radius-md);
    cursor: pointer;
    min-height: 52px;
    transition: background-color 0.15s ease;
  }

  .file-row:hover {
    background-color: var(--md-sys-color-surface-container-high);
  }

  .file-icon {
    display: flex;
    align-items: center;
    justify-content: center;
    color: var(--accent-lavender);
  }

  .file-icon.music { color: var(--accent-pink); }
  .file-icon.coursework { color: var(--accent-blue); }
  .file-icon.notes { color: var(--accent-lavender); }

  .file-meta {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 2px;
    overflow: hidden;
  }

  .file-name {
    font-size: 0.85rem;
    font-weight: 600;
    color: var(--md-sys-color-on-surface);
    text-overflow: ellipsis;
    overflow: hidden;
    white-space: nowrap;
  }

  .file-sub {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 0.7rem;
    color: var(--md-sys-color-outline);
  }

  .file-badge {
    font-size: 0.65rem;
    padding: 1px 6px;
    border-radius: var(--radius-sm);
    text-transform: uppercase;
    font-weight: 700;
  }

  .file-badge.dir-badge {
    background-color: rgba(174, 137, 255, 0.15);
    color: var(--accent-lavender);
  }

  .file-badge.music {
    background-color: rgba(253, 125, 166, 0.15);
    color: var(--accent-pink);
  }

  .file-badge.coursework {
    background-color: rgba(117, 190, 255, 0.15);
    color: var(--accent-blue);
  }

  .file-badge.notes {
    background-color: rgba(174, 137, 255, 0.15);
    color: var(--accent-lavender);
  }

  .file-arrow {
    color: var(--md-sys-color-outline);
    font-size: 1rem;
  }

  .modal-backdrop {
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background-color: rgba(0, 0, 0, 0.7);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 16px;
    z-index: 200;
  }

  .modal-card {
    background-color: var(--md-sys-color-surface-container);
    border: 1px solid var(--md-sys-color-outline);
    border-radius: var(--radius-lg);
    width: 100%;
    max-width: 500px;
    max-height: 80vh;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    box-shadow: var(--elevation-5);
  }

  .modal-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    padding: 14px;
    border-bottom: 1px solid var(--md-sys-color-outline-variant);
  }

  .modal-title-group {
    overflow: hidden;
  }

  .modal-title {
    font-size: 1rem;
    font-weight: 700;
    color: var(--md-sys-color-on-surface);
    text-overflow: ellipsis;
    overflow: hidden;
    white-space: nowrap;
  }

  .modal-path {
    font-family: var(--font-mono);
    font-size: 0.68rem;
    color: var(--accent-lavender);
  }

  .modal-close-btn {
    background: none;
    border: none;
    color: var(--md-sys-color-on-surface-variant);
    font-size: 1.5rem;
    line-height: 1;
    cursor: pointer;
    min-width: 36px;
    min-height: 36px;
  }

  .modal-body {
    padding: 14px;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .modal-preview-text pre, .file-raw-content {
    background-color: var(--md-sys-color-surface-dim);
    padding: 10px;
    border-radius: var(--radius-sm);
    font-family: var(--font-mono);
    font-size: 0.75rem;
    max-height: 250px;
    overflow-y: auto;
    color: var(--md-sys-color-on-surface);
    white-space: pre-wrap;
  }

  .modal-actions {
    display: flex;
    justify-content: flex-end;
  }

  .btn-primary {
    background-color: var(--accent-pink);
    color: #5c002f;
    border: none;
    padding: 10px 16px;
    border-radius: var(--radius-sm);
    font-size: 0.82rem;
    font-weight: 700;
    text-decoration: none;
    display: inline-flex;
    align-items: center;
    min-height: 44px;
  }

  .music-player-preview {
    text-align: center;
    padding: 20px;
    background-color: var(--md-sys-color-surface-dim);
    border-radius: var(--radius-md);
    display: flex;
    flex-direction: column;
    gap: 8px;
    align-items: center;
  }

  .flac-badge {
    background-color: rgba(253, 125, 166, 0.2);
    color: var(--accent-pink);
    font-size: 0.7rem;
    font-weight: 700;
    padding: 2px 8px;
    border-radius: var(--radius-full);
  }

  .track-title {
    font-size: 1.05rem;
    font-weight: 700;
    color: var(--md-sys-color-on-surface);
  }

  .play-btn {
    background-color: var(--accent-pink);
    color: #5c002f;
    border: none;
    padding: 10px 20px;
    border-radius: var(--radius-full);
    font-weight: 700;
    cursor: pointer;
    margin-top: 6px;
    min-height: 44px;
  }

  .audio-rule-hint {
    font-size: 0.7rem;
    color: var(--md-sys-color-outline);
  }
</style>
