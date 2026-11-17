/**
 * IdeViewController manages the embedded openvscode-server workbench pane,
 * status telemetry, and server startup/restart operations.
 */
class IdeViewController {
  constructor(containerId) {
    this.container = document.getElementById(containerId);
    this.status = null;
  }

  async init() {
    await this.refresh();
  }

  async refresh() {
    if (!window.whiskerDesktop || !window.whiskerDesktop.ide) return;
    try {
      this.status = await window.whiskerDesktop.ide.getStatus();
      this.render();
    } catch (err) {
      this.container.innerHTML = `<div class="card"><div class="card-title">IDE Controller Error</div><div class="card-content">${err.message}</div></div>`;
    }
  }

  async startServer() {
    if (!window.whiskerDesktop || !window.whiskerDesktop.ide) return;
    this.container.innerHTML = `
      <div style="display:flex; flex-direction:column; align-items:center; justify-content:center; height:100%; gap:12px;">
        <span class="pill live"><span class="status-dot green"></span>Starting openvscode-server on 127.0.0.1...</span>
        <div style="font-size:12px; color:var(--text-secondary);">Inheriting direnv and uv virtual environment...</div>
      </div>
    `;
    await window.whiskerDesktop.ide.start();
    await this.refresh();
  }

  render() {
    if (!this.status) return;

    if (this.status.status === 'running') {
      this.container.innerHTML = `
        <div style="display:flex; flex-direction:column; width:100%; height:100%;">
          <div style="height:32px; background:var(--surface-lowest); border-bottom:1px solid var(--border-subtle); display:flex; align-items:center; justify-content:space-between; padding:0 12px; font-size:11px;">
            <div style="display:flex; align-items:center; gap:8px;">
              <span class="pill live"><span class="status-dot green"></span>127.0.0.1:${this.status.port}</span>
              ${this.status.hasVenv ? '<span class="pill" style="color:var(--accent-lavender); border-color:rgba(174,137,255,0.3);">uv .venv</span>' : ''}
              ${this.status.hasDirenv ? '<span class="pill" style="color:var(--accent-pink); border-color:rgba(253,125,166,0.3);">direnv active</span>' : ''}
            </div>
            <div style="display:flex; gap:6px;">
              <button class="btn btn-secondary" id="restartIdeBtn" style="padding:2px 8px; font-size:10px;">Restart</button>
            </div>
          </div>
          <iframe src="${this.status.url}" style="flex:1; width:100%; height:100%; border:none;" allow="clipboard-read; clipboard-write"></iframe>
        </div>
      `;

      document.getElementById('restartIdeBtn').addEventListener('click', () => this.startServer());
    } else {
      // Stopped or starting view
      this.container.innerHTML = `
        <div class="card" style="margin:24px auto; max-width:640px;">
          <div class="card-title">
            <span>WhiskerCode (Embedded Code-OSS)</span>
            <span class="pill">${this.status.status.toUpperCase()}</span>
          </div>
          <div class="card-content">
            <p style="margin-bottom:12px;">Local openvscode-server / Code-OSS bound to <code>127.0.0.1:${this.status.port}</code> with integrated terminal inheritance for <code>direnv</code> and <code>uv</code>.</p>
            <div style="display:flex; gap:8px; margin-bottom:16px;">
              <span class="pill">${this.status.hasVenv ? '✓ .venv detected' : '✗ No .venv'}</span>
              <span class="pill">${this.status.hasDirenv ? '✓ .envrc detected' : '✗ No .envrc'}</span>
              <span class="pill">Binary: ${this.status.binaryPath}</span>
            </div>
            <div style="display:flex; gap:8px;">
              <button class="btn btn-accent" id="startIdeBtn">Launch Embedded IDE</button>
            </div>
            ${this.status.lastError ? `<div style="margin-top:12px; color:var(--accent-pink); font-size:11px; font-family:var(--font-mono);">Notice: ${this.status.lastError}</div>` : ''}
          </div>
        </div>
      `;

      document.getElementById('startIdeBtn').addEventListener('click', () => this.startServer());
    }
  }
}

window.IdeViewController = IdeViewController;
