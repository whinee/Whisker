/**
 * OrcaViewController renders Orca IDE telemetry, git worktrees, and active agent supervision.
 */
class OrcaViewController {
  constructor(containerId) {
    this.container = document.getElementById(containerId);
    this.timer = null;
  }

  async init() {
    await this.refresh();
    this.timer = setInterval(() => this.refresh(), 4000);
  }

  async refresh() {
    if (!window.whiskerDesktop || !window.whiskerDesktop.orca) return;
    try {
      const data = await window.whiskerDesktop.orca.getStatus();
      this.render(data);
    } catch (err) {
      this.container.innerHTML = `<div class="card"><div class="card-title">Orca IDE Telemetry Offline</div><div class="card-content">${err.message}</div></div>`;
    }
  }

  render(data) {
    const worktreesHtml = (data.activeWorktrees || [])
      .map(
        (wt) => `
        <div style="display:flex; justify-content:space-between; align-items:center; padding:8px 0; border-bottom:1px solid var(--border-subtle);">
          <div>
            <div style="font-weight:600; color:var(--text-primary); font-size:12px;">${wt.branch}</div>
            <div style="font-family:var(--font-mono); font-size:10px; color:var(--text-muted);">${wt.path}</div>
          </div>
          ${wt.isCurrent ? '<span class="pill" style="color:var(--accent-lavender); border-color:var(--accent-lavender);">ACTIVE</span>' : ''}
        </div>
      `
      )
      .join('');

    const agentsHtml = (data.activeAgents || [])
      .map(
        (ag) => `
        <div style="background:var(--surface-high); border-radius:var(--radius-sm); padding:10px; margin-bottom:8px; border:1px solid var(--border-subtle);">
          <div style="display:flex; justify-content:space-between; margin-bottom:4px;">
            <span style="font-weight:700; color:var(--accent-pink); font-size:12px;">${ag.name}</span>
            <span class="pill live"><span class="status-dot green"></span>${ag.state.toUpperCase()}</span>
          </div>
          <div style="font-size:11px; color:var(--text-secondary); margin-bottom:4px;">Model: <strong style="color:var(--accent-blue);">${ag.model}</strong> | Workspace: <strong style="color:var(--accent-lavender);">${ag.targetWorkspace}</strong></div>
          <div style="font-family:var(--font-mono); font-size:10px; color:var(--text-muted);">${ag.task}</div>
        </div>
      `
      )
      .join('');

    this.container.innerHTML = `
      <div class="card">
        <div class="card-title">
          <span>Orca Supervision Fleet</span>
          <span class="pill">${data.telemetry ? data.telemetry.workspace : 'WS 3'}</span>
        </div>
        <div class="card-content">
          <div style="margin-bottom:12px;">
            <div style="font-size:11px; text-transform:uppercase; letter-spacing:0.5px; color:var(--accent-blue); font-weight:700; margin-bottom:6px;">Active Subagents (${(data.activeAgents || []).length})</div>
            ${agentsHtml}
          </div>
          <div>
            <div style="font-size:11px; text-transform:uppercase; letter-spacing:0.5px; color:var(--accent-blue); font-weight:700; margin-bottom:6px;">Worktree Workspaces</div>
            ${worktreesHtml}
          </div>
        </div>
      </div>
    `;
  }

  destroy() {
    if (this.timer) {
      clearInterval(this.timer);
      this.timer = null;
    }
  }
}

window.OrcaViewController = OrcaViewController;
