/**
 * CommsViewController manages isolated persist: partition webviews for Discord,
 * Messenger, Telegram, Gmail, and ProtonMail, injecting Lyra blurple/pastel styles.
 */
class CommsViewController {
  constructor(containerId) {
    this.container = document.getElementById(containerId);
    this.activeService = 'discord';
    this.services = {};
    this.customCss = '';
    this.webviews = new Map();
  }

  async init() {
    if (!window.whiskerDesktop || !window.whiskerDesktop.comms) return;
    this.services = await window.whiskerDesktop.comms.getServices();
    this.customCss = await window.whiskerDesktop.comms.getCustomCss();
    this.renderTabs();
    this.switchService(this.activeService);
  }

  renderTabs() {
    const tabsContainer = document.getElementById('commsTabsContainer');
    if (!tabsContainer) return;

    tabsContainer.innerHTML = Object.values(this.services)
      .map(
        (svc) => `
        <button class="pane-tab ${svc.id === this.activeService ? 'active' : ''}" data-service-id="${svc.id}">
          ${svc.name}
        </button>
      `
      )
      .join('');

    tabsContainer.querySelectorAll('[data-service-id]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const id = btn.getAttribute('data-service-id');
        this.switchService(id);
      });
    });
  }

  switchService(serviceId) {
    this.activeService = serviceId;
    const svc = this.services[serviceId];
    if (!svc) return;

    // Update tab indicators
    document.querySelectorAll('#commsTabsContainer .pane-tab').forEach((tab) => {
      tab.classList.toggle('active', tab.getAttribute('data-service-id') === serviceId);
    });

    // Hide all existing webviews in container
    for (const [id, wv] of this.webviews.entries()) {
      wv.style.display = id === serviceId ? 'flex' : 'none';
    }

    // Lazily create webview if not yet initialized
    if (!this.webviews.has(serviceId)) {
      const wv = document.createElement('webview');
      wv.setAttribute('partition', svc.partition);
      wv.setAttribute('src', svc.url);
      wv.style.width = '100%';
      wv.style.height = '100%';
      wv.style.display = 'flex';
      wv.style.border = 'none';

      // Inject custom CSS when DOM is ready (e.g. for Discord)
      if (svc.customCssEnabled && this.customCss) {
        wv.addEventListener('dom-ready', () => {
          try {
            wv.insertCSS(this.customCss);
          } catch (_) {}
        });
      }

      this.container.appendChild(wv);
      this.webviews.set(serviceId, wv);
    }
  }
}

window.CommsViewController = CommsViewController;
