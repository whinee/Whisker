<script lang="ts">
  import { onDestroy } from 'svelte';
  import { StorageBridge, type FileEntry } from '$lib/plugins/storage-bridge';
  import { offlineWAL } from '$lib/sync/offline-wal';

  interface Props {
    entry: FileEntry;
    onpurged?: (path: string) => void;
    onclose?: () => void;
  }

  let { entry, onpurged, onclose }: Props = $props();

  let audio: HTMLAudioElement | null = $state(null);
  let objectUrl = $state<string | null>(null);
  let playing = $state(false);
  let currentTime = $state(0);
  let duration = $state(0);
  let volume = $state(1);
  let loop = $state(false);
  let localLiked = $state<boolean | null>(null);
  let status = $state('');
  let loadError = $state('');

  let liked = $derived(localLiked ?? entry.isLiked ?? false);
  let title = $derived(entry.name.replace(/\.[^/.]+$/, ''));

  function fmt(sec: number): string {
    if (!Number.isFinite(sec) || sec < 0) return '0:00';
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60).toString().padStart(2, '0');
    return `${m}:${s}`;
  }

  function base64ToBlob(b64: string, mime: string): Blob {
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new Blob([bytes], { type: mime });
  }

  // Load the FLAC bytes from the systems root and expose them as an object URL.
  async function load(path: string) {
    loadError = '';
    try {
      const res = await StorageBridge.readFile({ path, encoding: 'base64' });
      if (objectUrl) URL.revokeObjectURL(objectUrl);
      objectUrl = URL.createObjectURL(base64ToBlob(res.content, 'audio/flac'));
    } catch (err: unknown) {
      loadError = `Could not load track: ${err instanceof Error ? err.message : String(err)}`;
    }
  }

  $effect(() => {
    // Reset local like override when the active entry changes.
    entry.path;
    localLiked = null;
    load(entry.path);
  });

  onDestroy(() => {
    if (objectUrl) URL.revokeObjectURL(objectUrl);
  });

  function toggle() {
    if (!audio) return;
    if (audio.paused) audio.play();
    else audio.pause();
  }

  function seek(e: Event) {
    if (!audio) return;
    audio.currentTime = Number((e.currentTarget as HTMLInputElement).value);
  }

  function setVolume(e: Event) {
    volume = Number((e.currentTarget as HTMLInputElement).value);
    if (audio) audio.volume = volume;
  }

  async function like() {
    try {
      await offlineWAL.enqueue('music_like', entry.name, {
        path: entry.path,
        trackArtist: entry.trackArtist ?? null,
        trackAlbum: entry.trackAlbum ?? null
      });
      localLiked = true;
      status = 'Liked. Queued for 030.';
    } catch (err: unknown) {
      status = `Like failed: ${err instanceof Error ? err.message : String(err)}`;
    }
  }

  // Queue the blacklist first so the dislike survives if the delete fails.
  async function dislike() {
    try {
      audio?.pause();
      await offlineWAL.enqueue('music_dislike', entry.name, {
        path: entry.path,
        trackArtist: entry.trackArtist ?? null,
        trackAlbum: entry.trackAlbum ?? null,
        action: 'blacklist_and_purge'
      });
      const res = await StorageBridge.deleteFile({ path: entry.path });
      if (!res.success) throw new Error('file could not be deleted');
      onpurged?.(entry.path);
      onclose?.();
    } catch (err: unknown) {
      status = `Purge failed: ${err instanceof Error ? err.message : String(err)}`;
    }
  }
</script>

<section class="flac-player" aria-label="FLAC player">
  <div class="badges">
    <span class="badge lossless">FLAC Lossless</span>
    {#if entry.sponsorBlockClean}
      <span class="badge sponsor">SponsorBlock</span>
    {/if}
  </div>

  <h3 class="track-title">{title}</h3>
  <p class="track-meta">
    {entry.trackArtist ?? 'Unknown artist'}{entry.trackAlbum ? ` / ${entry.trackAlbum}` : ''}
  </p>
  <p class="track-meta">{entry.playCount ?? 0} plays{liked ? ', liked' : ''}</p>

  {#if loadError}
    <p class="error" role="alert">{loadError}</p>
  {:else if objectUrl}
    <!-- svelte-ignore a11y_media_has_caption -->
    <audio
      bind:this={audio}
      src={objectUrl}
      loop={loop}
      preload="metadata"
      onplay={() => (playing = true)}
      onpause={() => (playing = false)}
      ontimeupdate={(e) => (currentTime = e.currentTarget.currentTime)}
      onloadedmetadata={(e) => (duration = e.currentTarget.duration)}
      onended={() => (playing = false)}
    ></audio>

    <div class="transport">
      <button class="play-btn" onclick={toggle} aria-label={playing ? 'Pause' : 'Play'}>
        {playing ? 'Pause' : 'Play'}
      </button>
      <span class="time">{fmt(currentTime)}</span>
      <input
        class="seek"
        type="range"
        min="0"
        max={duration || 0}
        step="0.1"
        value={currentTime}
        oninput={seek}
        aria-label="Seek"
      />
      <span class="time">{fmt(duration)}</span>
    </div>

    <div class="options">
      <label class="volume">
        Volume
        <input type="range" min="0" max="1" step="0.05" value={volume} oninput={setVolume} />
      </label>
      <label class="loop">
        <input type="checkbox" bind:checked={loop} /> Loop
      </label>
    </div>
  {:else}
    <p class="loading">Loading track...</p>
  {/if}

  <div class="actions">
    <button class="action-btn" onclick={like} disabled={liked}>
      {liked ? 'Liked' : 'Like'}
    </button>
    <button class="action-btn danger" onclick={dislike}>Dislike and purge</button>
  </div>

  {#if status}
    <p class="status" role="status">{status}</p>
  {/if}
</section>

<style>
  .flac-player {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .badges {
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
  }

  .badge {
    font-size: 0.7rem;
    font-weight: 700;
    padding: 3px 8px;
    border-radius: var(--radius-sm);
    border: 1px solid currentColor;
  }

  .badge.lossless {
    color: var(--accent-blue);
  }

  .badge.sponsor {
    color: var(--accent-yellow);
  }

  .track-title {
    font-size: 1.1rem;
    font-weight: 700;
    color: var(--md-sys-color-on-surface);
    overflow-wrap: anywhere;
  }

  .track-meta {
    font-size: 0.85rem;
    color: var(--md-sys-color-on-surface-variant);
  }

  .transport,
  .options,
  .actions {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }

  .play-btn,
  .action-btn {
    min-height: 44px;
    min-width: 44px;
    padding: 0 14px;
    border-radius: var(--radius-md);
    border: 1px solid var(--md-sys-color-outline-variant);
    background-color: var(--md-sys-color-surface-container);
    color: var(--md-sys-color-on-surface);
    font-weight: 700;
    cursor: pointer;
  }

  .action-btn.danger {
    background-color: var(--accent-pink);
    color: #5c002f;
    border-color: transparent;
  }

  .action-btn:disabled {
    opacity: 0.6;
    cursor: default;
  }

  .play-btn:focus-visible,
  .action-btn:focus-visible,
  input:focus-visible {
    outline: 2px solid var(--accent-lavender);
    outline-offset: 2px;
  }

  .seek {
    flex: 1;
    min-width: 120px;
    min-height: 44px;
  }

  .time {
    font-family: var(--font-mono);
    font-size: 0.78rem;
    min-width: 4ch;
  }

  .volume,
  .loop {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 0.82rem;
    min-height: 44px;
  }

  .error {
    color: var(--accent-pink);
    font-size: 0.85rem;
  }

  .loading,
  .status {
    font-size: 0.82rem;
    color: var(--md-sys-color-on-surface-variant);
  }
</style>
