/**
 * MusicViewController shows WhiskerMusic: one isolated persist: webview per streaming
 * source (YouTube Music, Spotify Web, Jellyfin), the 205 staging queue, and the
 * EasyEffects headphone/speaker toggle. All API data is rendered with textContent.
 */
class MusicViewController {
  constructor(containerId) {
    this.container = document.getElementById(containerId);
    this.activeService = 'youtube_music';
    this.services = {};
    this.webviews = new Map();
  }

  async init() {
    if (!this.container) return;
    this.renderShell();
    if (window.whiskerDesktop && window.whiskerDesktop.music) {
      this.services = await window.whiskerDesktop.music.getServices();
    }
    this.renderTabs();
    this.switchService(this.activeService);
    await this.refreshStaging();
    await this.refreshEffects();
  }

  renderShell() {
    this.container.innerHTML = `
      <div class="music-tabs pane-tabs" id="musicTabsContainer"></div>
      <div class="music-webviews" id="musicWebviewContainer"></div>
      <section class="music-panel" aria-labelledby="musicStagingHeading">
        <h3 id="musicStagingHeading">205 staging queue</h3>
        <p id="musicStagingStatus" role="status"></p>
        <ul id="musicStagingList"></ul>
        <button type="button" id="musicStagingRefresh" class="btn btn-secondary">Refresh queue</button>
      </section>
      <section class="music-panel" aria-labelledby="musicEffectsHeading">
        <h3 id="musicEffectsHeading">EasyEffects output</h3>
        <p id="musicEffectsStatus" role="status"></p>
        <button type="button" id="musicEffectsToggle" class="btn btn-secondary">Switch preset</button>
      </section>
    `;
    this.container.querySelector('#musicStagingRefresh').addEventListener('click', () => this.refreshStaging());
    this.container.querySelector('#musicEffectsToggle').addEventListener('click', () => this.toggleEffects());
  }

  renderTabs() {
    const tabs = this.container.querySelector('#musicTabsContainer');
    tabs.innerHTML = '';
    for (const svc of Object.values(this.services)) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'pane-tab';
      btn.dataset.serviceId = svc.id;
      btn.textContent = svc.name;
      btn.addEventListener('click', () => this.switchService(svc.id));
      tabs.appendChild(btn);
    }
  }

  switchService(serviceId) {
    const svc = this.services[serviceId];
    if (!svc) return;
    this.activeService = serviceId;

    this.container.querySelectorAll('#musicTabsContainer .pane-tab').forEach((tab) => {
      tab.classList.toggle('active', tab.dataset.serviceId === serviceId);
    });
    for (const [id, wv] of this.webviews.entries()) {
      wv.style.display = id === serviceId ? 'flex' : 'none';
    }
    if (!this.webviews.has(serviceId)) {
      const wv = document.createElement('webview');
      wv.setAttribute('partition', svc.partition);
      wv.setAttribute('src', svc.url);
      wv.style.width = '100%';
      wv.style.height = '100%';
      wv.style.display = 'flex';
      wv.style.border = 'none';
      this.container.querySelector('#musicWebviewContainer').appendChild(wv);
      this.webviews.set(serviceId, wv);
    }
  }

  async refreshStaging() {
    const list = this.container.querySelector('#musicStagingList');
    const status = this.container.querySelector('#musicStagingStatus');
    if (!window.whiskerDesktop || !window.whiskerDesktop.api) return;
    list.replaceChildren();
    status.textContent = 'Loading queue...';
    try {
      const rows = await window.whiskerDesktop.api.music.getStaging();
      status.textContent = rows.length === 0 ? 'Queue is empty.' : `${rows.length} file(s) waiting for 205 sync.`;
      for (const row of rows) {
        const li = document.createElement('li');
        const label = [row.artist, row.title].filter(Boolean).join(' - ') || row.track_id;
        li.textContent = `${label} (${row.source || 'unknown source'})`;
        list.appendChild(li);
      }
    } catch (err) {
      status.textContent = `Could not load queue: ${err.message}`;
    }
  }

  async refreshEffects() {
    const status = this.container.querySelector('#musicEffectsStatus');
    if (!window.whiskerDesktop || !window.whiskerDesktop.api) return;
    try {
      const state = await window.whiskerDesktop.api.music.getEasyEffects();
      status.textContent = `Active preset: ${state.active} (detected output: ${state.detected})`;
    } catch (err) {
      status.textContent = `EasyEffects status unavailable: ${err.message}`;
    }
  }

  async toggleEffects() {
    const status = this.container.querySelector('#musicEffectsStatus');
    try {
      const state = await window.whiskerDesktop.api.music.toggleEasyEffects();
      status.textContent = `Active preset: ${state.active}`;
    } catch (err) {
      status.textContent = `Toggle failed: ${err.message}`;
    }
  }
}

window.MusicViewController = MusicViewController;
