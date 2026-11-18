/**
 * WorkViewController manages WhiskerWork operational supervision:
 * 1. 5-column Kanban (Backlog, Blocked / Triage, Staged Proposals, In Execution, Verified Done)
 * 2. Question-bubbling cards with verbatim root problem and middle-manager appeal thread (REQ-EXEC-02)
 * 3. Two-column memory-proposal review modal with sparring partner chat (REQ-MEM-03)
 * 4. Energy-tiered 5-minute triage bulletin (High-Dopamine, Steady, Low-Energy) (REQ-MEM-04)
 * 5. Whisker-backup-governor throttle toggle wired to PUT /api/v1/backup/throttle with Bearer token
 * 6. 6-month client review cards with cryptographic purge gate
 */

// Substring of the 403 detail returned when cross-system access needs a session override (src/privacy.py).
const BOUNDARY_OVERRIDE_TOKEN = 'override_until_session_close';

const BoundaryState = Object.freeze({
  NORMAL: 'normal',
  GATED: 'gated',
  OVERRIDDEN: 'overridden',
  DISMISSED: 'dismissed',
});

const TriageTier = Object.freeze({
  ALL: 'all',
  HIGH_DOPAMINE: 'high_dopamine',
  STEADY: 'steady',
  LOW_ENERGY: 'low_energy',
});

function escapeHtml(str) {
  if (str === null || str === undefined) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

class WorkViewController {
  constructor(containerId, customApi = null) {
    this.container = typeof containerId === 'string' ? document.getElementById(containerId) : containerId;
    this.customApi = customApi || null;
    this.tasks = [];
    this.bubbledQueries = [];
    this.proposals = [];
    this.proposalFiles = [];
    this.clientReviews = [];
    this.backupThrottleMode = 'on';

    // Tri-System boundary state machine (REQ-PRIV-01, DT-09)
    this.boundaryState = BoundaryState.NORMAL;
    this.boundaryError = null;

    // 5-Minute Triage Bulletin state (High-Dopamine, Steady, Low-Energy)
    this.selectedEnergyTier = TriageTier.ALL;
    this.singleMicroTriageActive = false;
    this.singleMicroTriageIndex = 0;
    this.activeTimerTaskId = null;
    this.activeTimerSeconds = 300; // 5 minutes default
    this.timerInterval = null;

    // Quarantined Proposal Modal state
    this.selectedProposalIndex = 0;
    this.modalChatMessages = [];

    this.activeModal = null;
    this.pollingInterval = null;
  }

  get boundaryGated() {
    return this.boundaryState === BoundaryState.GATED;
  }

  set boundaryGated(val) {
    this.boundaryState = val ? BoundaryState.GATED : BoundaryState.NORMAL;
  }

  get boundaryBannerDismissed() {
    return this.boundaryState === BoundaryState.DISMISSED;
  }

  set boundaryBannerDismissed(val) {
    if (val) {
      this.boundaryState = BoundaryState.DISMISSED;
    } else if (this.boundaryState === BoundaryState.DISMISSED) {
      this.boundaryState = BoundaryState.GATED;
    }
  }

  async init() {
    await this.refreshAll(false);
    if (!this.pollingInterval && typeof setInterval !== 'undefined') {
      this.pollingInterval = setInterval(() => this.refreshAll(true), 5000);
    }
  }

  destroy() {
    if (this.pollingInterval) {
      clearInterval(this.pollingInterval);
      this.pollingInterval = null;
    }
    if (this.timerInterval) {
      clearInterval(this.timerInterval);
      this.timerInterval = null;
    }
  }

  get api() {
    if (this.customApi) return this.customApi;
    return typeof window !== 'undefined' && window.whiskerDesktop && window.whiskerDesktop.api
      ? window.whiskerDesktop.api
      : null;
  }

  noteApiError(err) {
    const message = err && err.message ? String(err.message) : String(err || '');
    if (message.includes(BOUNDARY_OVERRIDE_TOKEN)) {
      this.boundaryState = BoundaryState.GATED;
    }
  }

  async authorizeBoundaryOverride() {
    if (!this.api || !this.api.system || !this.api.system.setBoundaryOverride) return;
    try {
      await this.api.system.setBoundaryOverride(true);
      this.boundaryState = BoundaryState.OVERRIDDEN;
      this.boundaryError = null;
    } catch (err) {
      this.boundaryError = `Authorization failed: ${err && err.message ? err.message : err}`;
    }
    await this.refreshAll(false);
  }

  dismissBoundaryBanner() {
    this.boundaryState = BoundaryState.DISMISSED;
    this.render();
  }

  async refreshAll(isPolling = false) {
    if (!this.api) return;

    // Prevent destructive innerHTML re-rendering while user has active input focus or modal open (DT-09)
    if (isPolling && typeof document !== 'undefined') {
      const activeEl = document.activeElement;
      const isInputActive = activeEl && (
        activeEl.tagName === 'INPUT' ||
        activeEl.tagName === 'TEXTAREA' ||
        activeEl.tagName === 'SELECT' ||
        activeEl.isContentEditable ||
        (this.container && typeof this.container.contains === 'function' && this.container.contains(activeEl))
      );
      const isModalOpen = this.activeModal !== null || Boolean(document.getElementById('proposalsModal'));

      if (isInputActive || isModalOpen) {
        try {
          const [throttleRes, tasksRes, bubbledRes, proposalsRes, reviewsRes, proposalFilesRes] = await Promise.allSettled([
            this.api.backup && this.api.backup.getThrottle ? this.api.backup.getThrottle() : Promise.resolve({ mode: 'on' }),
            this.api.work && this.api.work.listTasks ? this.api.work.listTasks() : Promise.resolve([]),
            this.api.work && this.api.work.listBubbled ? this.api.work.listBubbled() : Promise.resolve([]),
            this.api.work && this.api.work.listProposals ? this.api.work.listProposals('quarantined') : Promise.resolve([]),
            this.api.work && this.api.work.listClientReviews ? this.api.work.listClientReviews() : Promise.resolve([]),
            this.api.work && this.api.work.listProposalFiles ? this.api.work.listProposalFiles() : Promise.resolve([]),
          ]);
          if (throttleRes.status === 'fulfilled' && throttleRes.value) {
            this.backupThrottleMode = throttleRes.value.mode || 'on';
            this.updateThrottleUi();
          }
          if (tasksRes.status === 'fulfilled') this.tasks = Array.isArray(tasksRes.value) ? tasksRes.value : [];
          if (bubbledRes.status === 'fulfilled') this.bubbledQueries = Array.isArray(bubbledRes.value) ? bubbledRes.value : [];
          if (proposalsRes.status === 'fulfilled') this.proposals = Array.isArray(proposalsRes.value) ? proposalsRes.value : [];
          if (reviewsRes.status === 'fulfilled') this.clientReviews = Array.isArray(reviewsRes.value) ? reviewsRes.value : [];
          if (proposalFilesRes.status === 'fulfilled') this.proposalFiles = Array.isArray(proposalFilesRes.value) ? proposalFilesRes.value : [];
        } catch (_) {}
        return;
      }
    }

    try {
      const [throttleRes, tasksRes, bubbledRes, proposalsRes, reviewsRes, proposalFilesRes] = await Promise.allSettled([
        this.api.backup && this.api.backup.getThrottle ? this.api.backup.getThrottle() : Promise.resolve({ mode: 'on' }),
        this.api.work && this.api.work.listTasks ? this.api.work.listTasks() : Promise.resolve([]),
        this.api.work && this.api.work.listBubbled ? this.api.work.listBubbled() : Promise.resolve([]),
        this.api.work && this.api.work.listProposals ? this.api.work.listProposals('quarantined') : Promise.resolve([]),
        this.api.work && this.api.work.listClientReviews ? this.api.work.listClientReviews() : Promise.resolve([]),
        this.api.work && this.api.work.listProposalFiles ? this.api.work.listProposalFiles() : Promise.resolve([]),
      ]);

      for (const res of [throttleRes, tasksRes, bubbledRes, proposalsRes, reviewsRes, proposalFilesRes]) {
        if (res.status === 'rejected') this.noteApiError(res.reason);
      }

      if (throttleRes.status === 'fulfilled' && throttleRes.value) {
        this.backupThrottleMode = throttleRes.value.mode || 'on';
        this.updateThrottleUi();
      }
      if (tasksRes.status === 'fulfilled') {
        this.tasks = Array.isArray(tasksRes.value) ? tasksRes.value : [];
      }
      if (bubbledRes.status === 'fulfilled') {
        this.bubbledQueries = Array.isArray(bubbledRes.value) ? bubbledRes.value : [];
      }
      if (proposalsRes.status === 'fulfilled') {
        this.proposals = Array.isArray(proposalsRes.value) ? proposalsRes.value : [];
      }
      if (reviewsRes.status === 'fulfilled') {
        this.clientReviews = Array.isArray(reviewsRes.value) ? reviewsRes.value : [];
      }
      if (proposalFilesRes.status === 'fulfilled') {
        this.proposalFiles = Array.isArray(proposalFilesRes.value) ? proposalFilesRes.value : [];
      }

      this.render();
    } catch (err) {
      console.error('[WorkViewController] Refresh error:', err);
    }
  }

  updateThrottleUi() {
    if (typeof document === 'undefined') return;
    const modes = ['on', 'off', 'pause'];
    for (const m of modes) {
      const btn = document.getElementById(`throttleBtn_${m}`);
      if (btn) {
        btn.classList.toggle('active', this.backupThrottleMode === m);
        btn.setAttribute('aria-pressed', this.backupThrottleMode === m ? 'true' : 'false');
      }
    }
    const indicator = document.getElementById('throttleModeIndicator');
    if (indicator) {
      indicator.textContent = `THROTTLE: ${this.backupThrottleMode.toUpperCase()}`;
    }
  }

  async setThrottle(mode) {
    if (!this.api || !this.api.backup || !this.api.backup.setThrottle) return;
    try {
      const res = await this.api.backup.setThrottle(mode);
      this.backupThrottleMode = res && res.mode ? res.mode : mode;
      this.updateThrottleUi();
    } catch (err) {
      if (typeof alert !== 'undefined') {
        alert(`Failed to set throttle mode: ${err.message}`);
      }
      console.error('[WorkViewController] setThrottle error:', err);
    }
  }

  /**
   * Derives 5-minute triage items categorized by energy tier.
   * High-Dopamine: high cognition, creative micro-decisions, high priority
   * Steady: standard operational tasks, medium priority
   * Low-Energy: low cognition, formatting, housekeeping, low priority
   */
  getTriageItems() {
    const candidateTasks = this.tasks.filter((t) => t.status === 'backlog' || t.status === 'blocked');
    return candidateTasks.map((task) => {
      let energy = 'steady';
      const p = (task.priority || '').toLowerCase();
      const tier = (task.assigned_tier || '').toLowerCase();
      const text = `${task.title} ${task.description || ''}`.toLowerCase();

      if (
        p === 'high' ||
        tier === 'tier_1' ||
        text.includes('dopamine') ||
        text.includes('decision') ||
        text.includes('architecture') ||
        text.includes('design') ||
        text.includes('creative')
      ) {
        energy = 'high_dopamine';
      } else if (
        p === 'low' ||
        tier === 'tier_3' ||
        text.includes('clean') ||
        text.includes('format') ||
        text.includes('lint') ||
        text.includes('archive') ||
        text.includes('cache') ||
        text.includes('scratch')
      ) {
        energy = 'low_energy';
      } else {
        energy = 'steady';
      }

      return {
        ...task,
        energyTier: energy,
      };
    });
  }

  startMicroTimer(taskId, durationSeconds = 300) {
    if (this.timerInterval) {
      clearInterval(this.timerInterval);
    }
    this.activeTimerTaskId = taskId;
    this.activeTimerSeconds = durationSeconds;
    this.timerInterval = setInterval(() => {
      this.activeTimerSeconds -= 1;
      if (this.activeTimerSeconds <= 0) {
        clearInterval(this.timerInterval);
        this.timerInterval = null;
        this.activeTimerTaskId = null;
      }
      this.updateTimerDisplay();
    }, 1000);
    this.render();
  }

  stopMicroTimer() {
    if (this.timerInterval) {
      clearInterval(this.timerInterval);
      this.timerInterval = null;
    }
    this.activeTimerTaskId = null;
    this.render();
  }

  updateTimerDisplay() {
    if (typeof document === 'undefined') return;
    const timerText = document.getElementById('microTimerDisplay');
    if (timerText) {
      const m = Math.floor(Math.max(0, this.activeTimerSeconds) / 60);
      const s = Math.max(0, this.activeTimerSeconds) % 60;
      timerText.textContent = `${m}:${s < 10 ? '0' : ''}${s}`;
    }
  }

  formatTime(seconds) {
    const m = Math.floor(Math.max(0, seconds) / 60);
    const s = Math.max(0, seconds) % 60;
    return `${m}:${s < 10 ? '0' : ''}${s}`;
  }

  renderBoundaryBanner() {
    if (!this.boundaryGated || this.boundaryBannerDismissed) return '';
    const errorLine = this.boundaryError
      ? `<div style="font-size:11px; color:var(--text-primary); margin-top:6px;">${escapeHtml(this.boundaryError)}</div>`
      : '';
    return `
        <div class="card" role="alert" style="margin:0; border-left:3px solid var(--accent-yellow);">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
            <span style="font-size:12px; font-weight:700; color:var(--text-primary);">⚠️ Tri-System Boundary Gated: Cross-system access between P01/K11/R41 requires session override.</span>
            <div style="display:flex; gap:8px;">
              <button id="boundaryAuthorizeBtn" class="btn btn-secondary" style="padding:6px 12px; font-size:11px; min-height:36px;">Authorize Session Override</button>
              <button id="boundaryDismissBtn" class="btn btn-secondary" style="padding:6px 12px; font-size:11px; min-height:36px;">Dismiss</button>
            </div>
          </div>
          ${errorLine}
        </div>`;
  }

  renderIdeasBinShelf(items) {
    if (items.length === 0) return '';
    const cards = items
      .map(
        (item) => `
          <div class="ideas-bin-item" data-card-id="${escapeHtml(item.card_id)}" style="background:var(--surface-container); border:1px solid var(--border-subtle); border-radius:var(--radius-sm); padding:8px; display:flex; flex-direction:column; gap:6px;">
            <div style="font-size:11px; font-weight:600; color:var(--text-primary);">${escapeHtml(item.title)}</div>
            <div style="font-size:10px; color:var(--text-muted);">Captured: ${escapeHtml(item.created_at || 'unknown time')}</div>
            <div style="font-size:10px; color:var(--text-muted); font-family:var(--font-mono); overflow-wrap:anywhere;">Source: ${escapeHtml(item.description || 'no source path recorded')}</div>
            <button class="btn btn-secondary ideas-bin-unpin-btn" data-card-id="${escapeHtml(item.card_id)}" aria-label="Convert ${escapeHtml(item.title)} to a standard backlog task" style="padding:4px 8px; font-size:10px; min-height:32px; align-self:flex-start;">Convert to Backlog Task</button>
          </div>`
      )
      .join('');
    return `
        <div class="card" style="margin:0; border-left:3px solid var(--accent-lavender);">
          <div class="card-title">
            <span style="font-weight:700;">Ideas Bin (pinned voice memos)</span>
            <span class="pill" style="color:var(--accent-lavender);">${items.length} Pinned</span>
          </div>
          <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(220px, 1fr)); gap:10px;">${cards}</div>
        </div>`;
  }

  render() {
    if (!this.container) return;

    // Remember the focused control so the innerHTML rewrite does not drop focus (DT-09)
    const focusState = this.captureFocus();

    // 1. Map tasks into the 5 binding Kanban columns
    const columns = {
      backlog: { title: 'Backlog', color: 'var(--accent-blue)', items: [] },
      blocked: { title: 'Blocked / Triage', color: 'var(--accent-yellow)', items: [] },
      needs_review: { title: 'Staged Proposals', color: 'var(--accent-lavender)', items: [] },
      in_progress: { title: 'In Execution', color: 'var(--accent-pink)', items: [] },
      done: { title: 'Verified Done', color: '#5af78e', items: [] },
    };

    // Ideas Bin cards render in the pinned shelf, not in the Kanban columns.
    const isIdeaPin = (task) => task.is_pinned === true || task.pinned === true || task.category === 'ideas_bin';
    const pinnedIdeas = this.tasks.filter(isIdeaPin);
    for (const task of this.tasks) {
      if (isIdeaPin(task)) continue;
      const col = columns[task.status] || columns.backlog;
      col.items.push(task);
    }

    // 2. Compute Triage Bulletin data
    const allTriageItems = this.getTriageItems();
    const highDopamineItems = allTriageItems.filter((it) => it.energyTier === 'high_dopamine');
    const steadyItems = allTriageItems.filter((it) => it.energyTier === 'steady');
    const lowEnergyItems = allTriageItems.filter((it) => it.energyTier === 'low_energy');

    let visibleTriageItems = allTriageItems;
    if (this.selectedEnergyTier === 'high_dopamine') visibleTriageItems = highDopamineItems;
    else if (this.selectedEnergyTier === 'steady') visibleTriageItems = steadyItems;
    else if (this.selectedEnergyTier === 'low_energy') visibleTriageItems = lowEnergyItems;

    const pendingBubbled = this.bubbledQueries.filter((q) => q.status === 'pending');
    const totalProposalCount = (this.proposalFiles.length || 0) + (this.proposals.length || 0);
    const openReviews = this.clientReviews.filter((r) => r.status === 'open');

    this.container.innerHTML = `
      <div style="display:flex; flex-direction:column; gap:16px;">
        ${this.renderBoundaryBanner()}
        <!-- 1. Top Control Bar: Backup Throttle Toggle & Quick Actions -->
        <div class="card" style="margin:0; padding:12px 16px;">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
            <div style="display:flex; align-items:center; gap:10px;">
              <span style="font-size:12px; font-weight:700; color:var(--text-secondary); text-transform:uppercase; letter-spacing:0.5px;">
                Whisker Backup Governor Throttle:
              </span>
              <div class="button-group" role="group" aria-label="Backup Governor Throttle Mode">
                <button
                  id="throttleBtn_on"
                  class="btn ${this.backupThrottleMode === 'on' ? 'active' : ''}"
                  style="padding:5px 12px; font-size:11px; min-height:32px;"
                  aria-pressed="${this.backupThrottleMode === 'on' ? 'true' : 'false'}"
                >
                  ON
                </button>
                <button
                  id="throttleBtn_off"
                  class="btn ${this.backupThrottleMode === 'off' ? 'active' : ''}"
                  style="padding:5px 12px; font-size:11px; min-height:32px;"
                  aria-pressed="${this.backupThrottleMode === 'off' ? 'true' : 'false'}"
                >
                  OFF
                </button>
                <button
                  id="throttleBtn_pause"
                  class="btn ${this.backupThrottleMode === 'pause' ? 'active' : ''}"
                  style="padding:5px 12px; font-size:11px; min-height:32px;"
                  aria-pressed="${this.backupThrottleMode === 'pause' ? 'true' : 'false'}"
                >
                  PAUSE
                </button>
              </div>
              <span id="throttleModeIndicator" class="pill" style="color:var(--accent-lavender); font-size:10px;">
                THROTTLE: ${this.backupThrottleMode.toUpperCase()}
              </span>
              <span class="pill live" title="PUT /api/v1/backup/throttle with Bearer token">
                <span class="status-dot green"></span>BEARER ROUTE WIRED
              </span>
            </div>

            <div style="display:flex; gap:8px; align-items:center;">
              <button
                id="openProposalsModalBtn"
                class="btn btn-secondary"
                aria-label="Open Quarantined Proposals Review Modal"
                style="padding:6px 14px; font-size:11px; display:inline-flex; align-items:center; gap:6px; min-height:36px;"
              >
                <span>Quarantined Proposals</span>
                <span class="pill" style="font-size:9px; padding:1px 6px; color:var(--accent-yellow); border-color:var(--accent-yellow);">
                  ${totalProposalCount}
                </span>
              </button>
            </div>
          </div>
        </div>

        <!-- 2. Energy-Tiered 5-Minute Triage Bulletin (REQ-MEM-04) -->
        <div class="card" style="margin:0; border-left:3px solid var(--accent-pink);">
          <div class="card-title">
            <div style="display:flex; align-items:center; gap:8px;">
              <span style="font-weight:700;">5-Minute Triage Bulletin (REQ-MEM-04)</span>
              <span style="font-size:11px; color:var(--text-muted); font-weight:400;">Energy-Calibrated Micro-Decisions (&le; 5 min)</span>
            </div>
            <div style="display:flex; align-items:center; gap:8px;">
              <button
                id="toggleSingleMicroBtn"
                class="btn ${this.singleMicroTriageActive ? 'btn-accent' : 'btn-secondary'}"
                style="padding:4px 10px; font-size:11px; min-height:30px;"
                title="Present single micro-item to avoid ADHD cognitive overwhelm (Question A.05)"
              >
                ${this.singleMicroTriageActive ? '✕ Exit Single Focus' : '⚡ 120s Single Micro-Triage Mode'}
              </button>
            </div>
          </div>

          <!-- Energy Tier Tabs -->
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; flex-wrap:wrap; gap:8px;">
            <div class="button-group" role="tablist" aria-label="Energy Tier Filters">
              <button
                class="btn ${this.selectedEnergyTier === 'all' ? 'active' : ''} energy-tab-btn"
                data-tier="all"
                role="tab"
                aria-selected="${this.selectedEnergyTier === 'all'}"
                style="font-size:11px; padding:4px 10px;"
              >
                All (${allTriageItems.length})
              </button>
              <button
                class="btn ${this.selectedEnergyTier === 'high_dopamine' ? 'active' : ''} energy-tab-btn"
                data-tier="high_dopamine"
                role="tab"
                aria-selected="${this.selectedEnergyTier === 'high_dopamine'}"
                style="font-size:11px; padding:4px 10px; color:var(--accent-lavender);"
              >
                ⚡ High-Dopamine (${highDopamineItems.length})
              </button>
              <button
                class="btn ${this.selectedEnergyTier === 'steady' ? 'active' : ''} energy-tab-btn"
                data-tier="steady"
                role="tab"
                aria-selected="${this.selectedEnergyTier === 'steady'}"
                style="font-size:11px; padding:4px 10px; color:var(--accent-blue);"
              >
                ⚖ Steady (${steadyItems.length})
              </button>
              <button
                class="btn ${this.selectedEnergyTier === 'low_energy' ? 'active' : ''} energy-tab-btn"
                data-tier="low_energy"
                role="tab"
                aria-selected="${this.selectedEnergyTier === 'low_energy'}"
                style="font-size:11px; padding:4px 10px; color:var(--accent-yellow);"
              >
                ☕ Low-Energy (${lowEnergyItems.length})
              </button>
            </div>

            <!-- Quick Add Micro-Triage Form -->
            <form id="quickAddTriageForm" style="display:flex; gap:6px; align-items:center;">
              <input
                id="quickAddTriageTitle"
                type="text"
                placeholder="Quick 5-min micro-task or decision..."
                aria-label="New 5-minute micro task title"
                style="background:var(--surface-lowest); border:1px solid var(--border-subtle); border-radius:var(--radius-sm); padding:4px 8px; font-size:11px; color:var(--text-primary); width:200px;"
                required
              />
              <select
                id="quickAddTriageTier"
                aria-label="Energy tier selection"
                style="background:var(--surface-lowest); border:1px solid var(--border-subtle); border-radius:var(--radius-sm); padding:4px 6px; font-size:11px; color:var(--text-secondary);"
              >
                <option value="high_dopamine">⚡ High-Dopamine</option>
                <option value="steady" selected>⚖ Steady</option>
                <option value="low_energy">☕ Low-Energy</option>
              </select>
              <button type="submit" class="btn btn-secondary" style="padding:4px 10px; font-size:11px;">+ Add</button>
            </form>
          </div>

          <!-- Active Micro-Execution Timer Banner -->
          ${
            this.activeTimerTaskId
              ? `
            <div class="micro-timer-banner">
              <div style="display:flex; align-items:center; gap:10px;">
                <span class="status-dot" style="background:var(--accent-pink);"></span>
                <span style="font-size:12px; font-weight:700; color:var(--accent-pink);">Active 5-Minute Sprint:</span>
                <span id="microTimerDisplay" style="font-family:var(--font-mono); font-size:14px; font-weight:700; color:var(--text-primary);">
                  ${this.formatTime(this.activeTimerSeconds)}
                </span>
                <span style="font-size:11px; color:var(--text-secondary);">
                  ${escapeHtml((this.tasks.find((t) => t.card_id === this.activeTimerTaskId) || {}).title || 'Micro Sprint')}
                </span>
              </div>
              <div style="display:flex; gap:6px;">
                <button id="completeActiveTimerBtn" class="btn btn-accent" style="padding:3px 10px; font-size:11px;">✓ Complete</button>
                <button id="stopActiveTimerBtn" class="btn btn-secondary" style="padding:3px 10px; font-size:11px;">Stop</button>
              </div>
            </div>
          `
              : ''
          }

          <!-- Triage Items Body (Single Focus vs Grid) -->
          ${
            this.singleMicroTriageActive
              ? `
            <!-- Single Micro-Triage View (Question A.05: 120s Bounded Micro-Decision) -->
            ${
              visibleTriageItems.length === 0
                ? '<div style="font-size:12px; color:var(--text-muted); text-align:center; padding:16px;">No micro-triage items in this tier. Great job!</div>'
                : (() => {
                    const idx = Math.min(this.singleMicroTriageIndex, visibleTriageItems.length - 1);
                    const item = visibleTriageItems[idx];
                    const energyBadge =
                      item.energyTier === 'high_dopamine'
                        ? '<span class="pill" style="color:var(--accent-lavender); border-color:var(--accent-lavender);">⚡ HIGH-DOPAMINE</span>'
                        : item.energyTier === 'low_energy'
                        ? '<span class="pill" style="color:var(--accent-yellow); border-color:var(--accent-yellow);">☕ LOW-ENERGY</span>'
                        : '<span class="pill" style="color:var(--accent-blue); border-color:var(--accent-blue);">⚖ STEADY</span>';

                    return `
                      <div class="triage-card" style="background:var(--surface-lowest); border:1px solid var(--border-subtle); border-radius:var(--radius-md); padding:14px; display:flex; flex-direction:column; gap:8px;">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                          <div style="display:flex; align-items:center; gap:8px;">
                            ${energyBadge}
                            <span class="pill" style="font-size:10px;">⏱ &le; 5 min micro-decision</span>
                            <span style="font-size:11px; color:var(--text-muted);">Item ${idx + 1} of ${visibleTriageItems.length}</span>
                          </div>
                          <span class="pill" style="color:var(--accent-yellow); border-color:var(--accent-yellow);">120s FOCUS GATE</span>
                        </div>
                        <div style="font-size:13px; font-weight:700; color:var(--text-primary); margin-top:4px;">
                          ${escapeHtml(item.title)}
                        </div>
                        <div style="font-size:11px; color:var(--text-secondary); line-height:1.4;">
                          ${escapeHtml(item.description || 'No description provided.')}
                        </div>
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-top:8px; pt:8px; border-top:1px solid var(--border-subtle);">
                          <div style="display:flex; gap:6px;">
                            <button class="btn btn-accent single-action-done" data-task-id="${escapeHtml(item.card_id)}" style="padding:5px 12px; font-size:11px;">✓ Complete</button>
                            <button class="btn btn-secondary single-action-timer" data-task-id="${escapeHtml(item.card_id)}" style="padding:5px 12px; font-size:11px;">⏱ Start (5m)</button>
                            <button class="btn btn-secondary single-action-defer" data-task-id="${escapeHtml(item.card_id)}" style="padding:5px 12px; font-size:11px;">Park / Defer</button>
                          </div>
                          <button id="nextSingleMicroBtn" class="btn btn-secondary" style="padding:5px 12px; font-size:11px;">Next Item &rarr;</button>
                        </div>
                      </div>
                    `;
                  })()
            }
          `
              : `
            <!-- Standard Multi-Item Triage Grid -->
            <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(240px, 1fr)); gap:10px;">
              ${visibleTriageItems.length === 0 ? '<div style="font-size:12px; color:var(--text-muted); padding:10px 0;">No pending triage items for selected energy tier.</div>' : ''}
              ${visibleTriageItems
                .slice(0, 6)
                .map((it) => {
                  const energyBadge =
                    it.energyTier === 'high_dopamine'
                      ? '<span class="pill" style="font-size:9px; color:var(--accent-lavender); border-color:var(--accent-lavender);">⚡ HIGH-DOPAMINE</span>'
                      : it.energyTier === 'low_energy'
                      ? '<span class="pill" style="font-size:9px; color:var(--accent-yellow); border-color:var(--accent-yellow);">☕ LOW-ENERGY</span>'
                      : '<span class="pill" style="font-size:9px; color:var(--accent-blue); border-color:var(--accent-blue);">⚖ STEADY</span>';

                  return `
                    <div
                      class="triage-card"
                      tabindex="0"
                      role="article"
                      aria-label="Triage item: ${escapeHtml(it.title)}"
                      style="background:var(--surface-lowest); border:1px solid var(--border-subtle); border-radius:var(--radius-sm); padding:10px; display:flex; flex-direction:column; justify-content:space-between; gap:6px;"
                    >
                      <div>
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
                          ${energyBadge}
                          <span class="pill" style="font-size:9px;">⏱ &le; 5m</span>
                        </div>
                        <div style="font-size:11px; font-weight:600; color:var(--text-primary); line-height:1.3; margin-bottom:2px;">
                          ${escapeHtml(it.title)}
                        </div>
                        <div style="font-size:10px; color:var(--text-muted); line-height:1.3; overflow:hidden; text-overflow:ellipsis; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical;">
                          ${escapeHtml(it.description || '')}
                        </div>
                      </div>
                      <div style="display:flex; justify-content:space-between; align-items:center; margin-top:4px; pt:4px; border-top:1px solid var(--border-subtle);">
                        <button class="btn btn-secondary micro-action-timer" data-task-id="${escapeHtml(it.card_id)}" style="padding:2px 6px; font-size:10px;">⏱ 5m Sprint</button>
                        <div style="display:flex; gap:4px;">
                          <button class="btn btn-secondary micro-action-done" data-task-id="${escapeHtml(it.card_id)}" style="padding:2px 6px; font-size:10px; color:#5af78e;">✓ Done</button>
                          <button class="btn btn-secondary micro-action-park" data-task-id="${escapeHtml(it.card_id)}" style="padding:2px 6px; font-size:10px;">Park</button>
                        </div>
                      </div>
                    </div>
                  `;
                })
                .join('')}
            </div>
          `
          }
        </div>

        ${this.renderIdeasBinShelf(pinnedIdeas)}
        <!-- 3. 5-Column Kanban Board -->
        <div class="card" style="margin:0;">
          <div class="card-title">
            <div style="display:flex; align-items:center; gap:8px;">
              <span>WhiskerWork 5-Column Supervision Kanban</span>
              <span class="pill" style="color:var(--accent-lavender);">${this.tasks.length} Total Cards</span>
            </div>
            <div style="font-size:11px; color:var(--text-muted); font-weight:400;">
              Keyboard: Tab to cards &bull; Enter to transition &bull; Space to inspect
            </div>
          </div>
          <div style="display:grid; grid-template-columns:repeat(5, 1fr); gap:10px; margin-top:8px;">
            ${Object.entries(columns)
              .map(
                ([statusKey, col]) => `
                <div style="background:var(--surface-lowest); border-radius:var(--radius-sm); border:1px solid var(--border-subtle); display:flex; flex-direction:column; min-height:180px; max-height:300px;">
                  <div style="padding:8px 10px; border-bottom:1px solid var(--border-subtle); display:flex; justify-content:space-between; align-items:center;">
                    <span style="font-size:11px; font-weight:700; color:${col.color};">${col.title}</span>
                    <span class="pill" style="font-size:9px; padding:1px 6px;">${col.items.length}</span>
                  </div>
                  <div style="flex:1; overflow-y:auto; padding:8px; display:flex; flex-direction:column; gap:6px;">
                    ${col.items.length === 0 ? '<div style="font-size:10px; color:var(--text-muted); text-align:center; padding:14px 0;">No cards</div>' : ''}
                    ${col.items
                      .map(
                        (item) => `
                        <div
                          class="kanban-item"
                          tabindex="0"
                          role="article"
                          aria-label="Kanban card: ${escapeHtml(item.title)}, Status: ${escapeHtml(col.title)}"
                          data-card-id="${escapeHtml(item.card_id)}"
                          data-card-status="${escapeHtml(item.status)}"
                          style="background:var(--surface-container); border:1px solid var(--border-subtle); border-radius:var(--radius-sm); padding:8px; cursor:pointer;"
                        >
                          <div style="font-size:11px; font-weight:600; color:var(--text-primary); margin-bottom:4px; line-height:1.3;">
                            ${escapeHtml(item.title)}
                          </div>
                          <div style="font-size:10px; color:var(--text-muted); line-height:1.3; overflow:hidden; text-overflow:ellipsis; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical;">
                            ${escapeHtml(item.description || 'No description')}
                          </div>
                          <div style="display:flex; justify-content:space-between; align-items:center; margin-top:6px; font-size:9px; color:var(--accent-lavender);">
                            <span>${escapeHtml(item.priority || 'medium')}</span>
                            <span style="color:var(--text-muted); font-family:var(--font-mono);">${escapeHtml(item.assigned_tier || 'tier_1')}</span>
                          </div>
                        </div>
                      `
                      )
                      .join('')}
                  </div>
                </div>
              `
              )
              .join('')}
          </div>
        </div>

        <!-- 4. Bubbled Escalation Question Cards (REQ-EXEC-02) -->
        <div class="card" style="margin:0;">
          <div class="card-title">
            <div style="display:flex; align-items:center; gap:8px;">
              <span>Escalation Question Cards (REQ-EXEC-02)</span>
              <span class="pill" style="color:var(--accent-yellow); border-color:var(--accent-yellow);">
                ${pendingBubbled.length} ${pendingBubbled.length === 1 ? 'Pending Decision' : 'Pending Decisions'}
              </span>
            </div>
            <div style="font-size:11px; color:var(--text-muted); font-weight:400;">
              Verbatim Root Problem &bull; Cumulative Middle-Manager Appeal Thread
            </div>
          </div>
          <div class="card-content" style="display:flex; flex-direction:column; gap:10px;">
            ${pendingBubbled.length === 0 ? '<div style="font-size:12px; color:var(--text-muted);">No ambiguous decisions currently bubbled. Fleet autonomous threshold nominal (&le; 25% doubt).</div>' : ''}
            ${pendingBubbled
              .map((q) => {
                const options = Array.isArray(q.options) && q.options.length ? q.options : [];
                const appealThoughts = Array.isArray(q.appeal_thoughts) ? q.appeal_thoughts : [];

                return `
                <div style="background:var(--surface-lowest); border:1px solid var(--border-subtle); border-left:3px solid var(--accent-yellow); border-radius:var(--radius-sm); padding:12px;">
                  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                    <div style="display:flex; align-items:center; gap:8px;">
                      <span class="pill" style="color:var(--accent-yellow); border-color:var(--accent-yellow); font-size:10px; font-weight:700;">
                        DECISION GATE &bull; DOUBT &gt; 25%
                      </span>
                      <span class="pill" style="font-size:10px;">⏱ 120s Micro-Action Timer Active</span>
                    </div>
                    <span style="font-size:10px; color:var(--text-muted); font-family:var(--font-mono);">${escapeHtml(q.query_id.slice(0, 8))}</span>
                  </div>

                  <!-- A. Verbatim Root Problem Display (Never Rephrased) -->
                  <div style="margin-bottom:8px;">
                    <div style="font-size:10px; font-weight:800; color:var(--accent-yellow); letter-spacing:0.8px; text-transform:uppercase; margin-bottom:4px;">
                      VERBATIM ROOT PROBLEM (Lowest Level - Never Rephrased)
                    </div>
                    <pre class="verbatim-root-problem" tabindex="0" style="padding:10px; border-radius:var(--radius-sm); font-size:11px; margin:0; line-height:1.45; white-space:pre-wrap; word-break:break-word;">${escapeHtml(q.root_problem)}</pre>
                  </div>

                  <!-- B. Cumulative Middle-Manager Appeal Thread -->
                  <div style="margin-bottom:10px;">
                    <div style="font-size:10px; font-weight:800; color:var(--accent-lavender); letter-spacing:0.8px; text-transform:uppercase; margin-bottom:6px;">
                      MIDDLE-MANAGER APPEAL THREAD (${appealThoughts.length} ${appealThoughts.length === 1 ? 'thought' : 'thoughts'})
                    </div>
                    <div class="appeal-thread">
                      ${
                        appealThoughts.length === 0
                          ? '<div style="font-size:11px; color:var(--text-muted); font-style:italic;">No middle-manager appeal entries appended. Escalation originated at threshold boundary.</div>'
                          : appealThoughts
                              .map((t, idx) => {
                                const agentBadge = t.agent || `Layer ${4 - Math.min(idx, 2)} Manager`;
                                const thoughtText = t.thought || t.reasoning || (typeof t === 'string' ? t : JSON.stringify(t));
                                const timeStr = t.timestamp ? new Date(t.timestamp).toLocaleTimeString() : 'Recent';
                                return `
                                <div class="appeal-thought-card">
                                  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px; font-size:10px;">
                                    <span style="font-weight:700; color:var(--accent-lavender);">${escapeHtml(agentBadge)}</span>
                                    <span style="color:var(--text-muted);">${escapeHtml(timeStr)}</span>
                                  </div>
                                  <div style="font-size:11px; color:var(--text-secondary); line-height:1.4;">
                                    ${escapeHtml(thoughtText)}
                                  </div>
                                </div>
                              `;
                              })
                              .join('')
                      }
                    </div>
                  </div>

                  <!-- C. Concrete Options (2-3 Discrete Choices with Recommended Default) -->
                  ${
                    options.length
                      ? `
                    <div style="display:flex; flex-direction:column; gap:6px; margin-bottom:10px;">
                      <div style="font-size:10px; font-weight:700; color:var(--text-muted); text-transform:uppercase; letter-spacing:0.5px;">
                        Concrete Resolution Options (Recommended Default Highlighted)
                      </div>
                      <div style="display:flex; gap:6px; flex-wrap:wrap;">
                        ${options
                          .map(
                            (opt) => `
                          <button
                            class="btn ${opt.recommended ? 'btn-accent' : 'btn-secondary'} select-option-btn"
                            data-query-id="${escapeHtml(q.query_id)}"
                            data-option-label="${escapeHtml(opt.label)}"
                            style="padding:6px 12px; font-size:11px; display:inline-flex; align-items:center; gap:6px; min-height:36px;"
                          >
                            <span>${escapeHtml(opt.label)}</span>
                            ${opt.recommended ? '<span style="font-size:9px; font-weight:800; background:rgba(0,0,0,0.25); padding:2px 5px; border-radius:3px;">RECOMMENDED</span>' : ''}
                          </button>
                        `
                          )
                          .join('')}
                      </div>
                    </div>
                  `
                      : ''
                  }

                  <!-- D. Action Controls -->
                  <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
                    <button class="btn btn-secondary resolve-bubbled-btn" data-query-id="${escapeHtml(q.query_id)}" style="padding:4px 10px; font-size:11px;">
                      Resolve Custom Directive
                    </button>
                    <button class="btn btn-secondary appeal-bubbled-btn" data-query-id="${escapeHtml(q.query_id)}" style="padding:4px 10px; font-size:11px;">
                      + Append Appeal Thought
                    </button>
                  </div>
                </div>
              `;
              })
              .join('')}
          </div>
        </div>

        <!-- 4b. Finance: Cooling-Off Vault and Trial Countdown Alarms -->
        ${this.renderFinanceSection()}

        <!-- 5. 6-Month Client Review Cards (Purge Gate) -->
        <div class="card" style="margin:0;">
          <div class="card-title">
            <div style="display:flex; align-items:center; gap:8px;">
              <span>6-Month Client Review Cards (Purge Gate)</span>
              <span class="pill" style="color:var(--accent-pink);">${openReviews.length} Action Required</span>
            </div>
            <div style="font-size:11px; color:var(--text-muted); font-weight:400;">
              RA 10173 Section 16 &bull; Cryptographic Purge Gate
            </div>
          </div>
          <div class="card-content" style="display:flex; flex-direction:column; gap:8px;">
            ${this.clientReviews.length === 0 ? '<div style="font-size:12px; color:var(--text-muted);">No client repos currently due for 180-day review.</div>' : ''}
            ${this.clientReviews
              .map(
                (rev) => `
                <div style="background:var(--surface-lowest); border:1px solid var(--border-subtle); border-left:3px solid ${rev.status === 'resolved' ? '#5af78e' : 'var(--accent-pink)'}; border-radius:var(--radius-sm); padding:10px;">
                  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                    <div style="font-weight:700; font-size:12px; color:var(--text-primary);">Repo: <code>${escapeHtml(rev.repo_name)}</code></div>
                    <span class="pill" style="color:${rev.status === 'resolved' ? '#5af78e' : 'var(--accent-pink)'};">${escapeHtml(rev.status.toUpperCase())}</span>
                  </div>
                  <div style="font-size:11px; color:var(--text-secondary); margin-bottom:4px;">
                    Snapshots: <strong>${escapeHtml(rev.snapshot_count)}</strong> | First: ${escapeHtml(rev.first_snapshot_at.slice(0, 10))} | Last: ${escapeHtml(rev.last_snapshot_at.slice(0, 10))}
                  </div>
                  <div style="font-size:11px; color:var(--text-muted); margin-bottom:8px;">
                    Notes: ${escapeHtml(rev.contract_notes || 'No contract notes')} ${rev.last_action ? `(Last: ${escapeHtml(rev.last_action)})` : ''}
                  </div>
                  ${
                    rev.status === 'open'
                      ? `
                    <div style="display:flex; gap:6px; flex-wrap:wrap;">
                      <button class="btn btn-secondary client-action-btn" data-review-id="${escapeHtml(rev.review_id)}" data-action="extend" style="padding:3px 10px; font-size:11px;">Extend (+180d)</button>
                      <button class="btn btn-secondary client-action-btn" data-review-id="${escapeHtml(rev.review_id)}" data-action="anonymize" style="padding:3px 10px; font-size:11px;">Anonymize</button>
                      <button class="btn btn-secondary client-action-btn" data-review-id="${escapeHtml(rev.review_id)}" data-action="hold" style="padding:3px 10px; font-size:11px;">Hold (Weekly)</button>
                      <button class="btn btn-secondary client-purge-btn" data-review-id="${escapeHtml(rev.review_id)}" data-repo-name="${escapeHtml(rev.repo_name)}" style="padding:3px 10px; font-size:11px; color:var(--accent-pink); border-color:var(--accent-pink);">Purge (Permanent)</button>
                    </div>
                  `
                      : '<div style="font-size:10px; color:#5af78e;">Resolved. Action logged to audit trail.</div>'
                  }
                </div>
              `
              )
              .join('')}
          </div>
        </div>
      </div>
    `;

    this.bindEvents();
    this.restoreFocus(focusState);
  }

  captureFocus() {
    if (typeof document === 'undefined' || !this.container) return null;
    const el = document.activeElement;
    if (!el || !el.id || !this.container.contains(el)) return null;
    const hasSelection = el.tagName === 'INPUT' || el.tagName === 'TEXTAREA';
    return {
      id: el.id,
      selectionStart: hasSelection ? el.selectionStart : null,
      selectionEnd: hasSelection ? el.selectionEnd : null,
    };
  }

  restoreFocus(state) {
    if (!state || typeof document === 'undefined') return;
    const el = document.getElementById(state.id);
    if (!el || typeof el.focus !== 'function') return;
    el.focus();
    if (state.selectionStart !== null && typeof el.setSelectionRange === 'function') {
      try {
        el.setSelectionRange(state.selectionStart, state.selectionEnd);
      } catch (_) {}
    }
  }

  renderFinanceSection() {
    const vaultCards = this.tasks.filter((t) => typeof t.title === 'string' && t.title.startsWith('Cooling-Off: ') && t.status !== 'cancelled');
    const alarmCards = this.tasks.filter((t) => typeof t.title === 'string' && /^Cancel .+ \(T-(72h|24h|2h)\)$/.test(t.title) && t.status !== 'done');
    const now = Date.now();

    const vaultHtml = vaultCards.length === 0
      ? '<div style="font-size:12px; color:var(--text-muted);">No items in the cooling-off vault.</div>'
      : vaultCards.map((t) => {
          const match = /Cooldown Until:\*\*\s*(\S+)/.exec(t.description || '');
          const until = match ? Date.parse(match[1]) : NaN;
          const remainingMs = Number.isNaN(until) ? 0 : until - now;
          const locked = remainingMs > 0;
          const countdown = Number.isNaN(until)
            ? 'Cooldown date unknown'
            : locked
              ? `Locked. ${formatCooldownMs(roundRemainingCooldownMs(remainingMs))} left (rounded)`
              : 'Cooldown elapsed';
          return `
            <div style="background:var(--surface-lowest); border:1px solid var(--border-subtle); border-left:3px solid var(--accent-yellow); border-radius:var(--radius-sm); padding:10px;">
              <div style="font-weight:700; font-size:12px; color:var(--text-primary); margin-bottom:4px;">${escapeHtml(t.title.replace(/^Cooling-Off: /, ''))}</div>
              <div style="font-size:11px; color:var(--text-secondary); margin-bottom:8px;">${escapeHtml(countdown)}</div>
              <div style="display:flex; gap:6px; flex-wrap:wrap;">
                <button class="btn btn-secondary finance-unlock-btn" data-task-id="${escapeHtml(t.task_id || t.id)}" ${locked ? 'disabled aria-disabled="true"' : ''} style="padding:3px 10px; font-size:11px;">Unlock</button>
                <button class="btn btn-secondary finance-reject-btn" data-task-id="${escapeHtml(t.task_id || t.id)}" style="padding:3px 10px; font-size:11px;">Reject</button>
              </div>
              ${locked ? '<div role="status" style="font-size:11px; color:var(--accent-pink); margin-top:6px;">Bypass prevented: unlock stays disabled until the cooldown ends.</div>' : ''}
            </div>`;
        }).join('');

    const alarmHtml = alarmCards.length === 0
      ? '<div style="font-size:12px; color:var(--text-muted);">No trial or renewal alarms pending.</div>'
      : alarmCards.map((t) => {
          const link = /Cancellation Link:\*\* \[([^\]]+)\]/.exec(t.description || '');
          const stage = /\((T-\w+)\)$/.exec(t.title || '');
          return `
            <div style="background:var(--surface-lowest); border:1px solid var(--border-subtle); border-left:3px solid var(--accent-pink); border-radius:var(--radius-sm); padding:10px;">
              <div style="font-weight:700; font-size:12px; color:var(--text-primary); margin-bottom:4px;">${escapeHtml(t.title)}</div>
              <div style="font-size:11px; color:var(--text-secondary); margin-bottom:8px;">Stage ${escapeHtml(stage ? stage[1] : 'unknown')}. Cancel before renewal.</div>
              ${link && /^https?:\/\//.test(link[1]) ? `<div style="font-size:11px; margin-bottom:8px;"><a href="${escapeHtml(link[1])}" target="_blank" rel="noopener noreferrer">${escapeHtml(link[1])}</a></div>` : ''}
              <div style="display:flex; gap:6px; flex-wrap:wrap;">
                <button class="btn btn-secondary finance-alarm-done-btn" data-task-id="${escapeHtml(t.task_id || t.id)}" style="padding:3px 10px; font-size:11px;">Mark Resolved</button>
              </div>
            </div>`;
        }).join('');

    return `
        <div class="card" style="margin:0;">
          <div class="card-title">
            <span>Finance: Cooling-Off Vault and Trial Alarms</span>
            <span class="pill">${vaultCards.length} vault / ${alarmCards.length} alarms</span>
          </div>
          <div class="card-content" style="display:flex; flex-direction:column; gap:8px;">
            <div style="font-size:11px; color:var(--text-muted);">Cooling-off vault</div>
            ${vaultHtml}
            <div style="font-size:11px; color:var(--text-muted);">Trial and renewal alarms</div>
            ${alarmHtml}
          </div>
        </div>`;
  }

  bindEvents() {
    if (typeof document === 'undefined') return;

    // Finance: vault and alarm actions, wired to /api/v1/work/tasks via api.work.updateTask
    const financeUpdate = (taskId, payload) => {
      if (taskId && this.api && this.api.work && this.api.work.updateTask) {
        return this.api.work.updateTask(taskId, payload).then(() => this.refreshAll());
      }
      return undefined;
    };
    document.querySelectorAll('.finance-unlock-btn').forEach((btn) => {
      btn.addEventListener('click', () => financeUpdate(btn.getAttribute('data-task-id'), { status: 'done' }));
    });
    document.querySelectorAll('.finance-reject-btn').forEach((btn) => {
      btn.addEventListener('click', () => financeUpdate(btn.getAttribute('data-task-id'), { status: 'cancelled' }));
    });
    document.querySelectorAll('.finance-alarm-done-btn').forEach((btn) => {
      btn.addEventListener('click', () => financeUpdate(btn.getAttribute('data-task-id'), { status: 'done' }));
    });

    // 1. Throttle Button Event Listeners
    ['on', 'off', 'pause'].forEach((mode) => {
      const btn = document.getElementById(`throttleBtn_${mode}`);
      if (btn) {
        btn.addEventListener('click', () => this.setThrottle(mode));
      }
    });

    // 2. Open Proposals Modal Button
    const openProposalsBtn = document.getElementById('openProposalsModalBtn');
    if (openProposalsBtn) {
      openProposalsBtn.addEventListener('click', () => this.showProposalsModal());
    }

    // 3. Triage Bulletin Filter Tabs
    document.querySelectorAll('.energy-tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const tier = btn.getAttribute('data-tier') || 'all';
        this.selectedEnergyTier = tier;
        this.render();
      });
    });

    // 4. Toggle Single Micro-Triage Mode Button
    const toggleSingleBtn = document.getElementById('toggleSingleMicroBtn');
    if (toggleSingleBtn) {
      toggleSingleBtn.addEventListener('click', () => {
        this.singleMicroTriageActive = !this.singleMicroTriageActive;
        this.singleMicroTriageIndex = 0;
        this.render();
      });
    }

    // Next Single Micro Button
    const nextSingleBtn = document.getElementById('nextSingleMicroBtn');
    if (nextSingleBtn) {
      nextSingleBtn.addEventListener('click', () => {
        this.singleMicroTriageIndex += 1;
        this.render();
      });
    }

    // 5. Quick Add Triage Task Form
    const quickAddForm = document.getElementById('quickAddTriageForm');
    if (quickAddForm) {
      quickAddForm.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const titleInput = document.getElementById('quickAddTriageTitle');
        const tierSelect = document.getElementById('quickAddTriageTier');
        const title = titleInput ? titleInput.value.trim() : '';
        const tier = tierSelect ? tierSelect.value : 'steady';
        if (!title || !this.api || !this.api.work || !this.api.work.createTask) return;

        const assignedTier = tier === 'high_dopamine' ? 'tier_1' : tier === 'low_energy' ? 'tier_3' : 'tier_2';
        const priority = tier === 'high_dopamine' ? 'high' : tier === 'low_energy' ? 'low' : 'medium';

        try {
          await this.api.work.createTask({
            title,
            description: `5-minute micro triage task (${tier})`,
            status: 'backlog',
            priority,
            assigned_tier: assignedTier,
          });
          if (titleInput) titleInput.value = '';
          await this.refreshAll();
        } catch (err) {
          console.error('[WorkViewController] Quick add failed:', err);
        }
      });
    }

    // 6. Micro-Timer actions (Start sprint, Done, Park, Stop)
    document.querySelectorAll('.micro-action-timer, .single-action-timer').forEach((btn) => {
      btn.addEventListener('click', () => {
        const taskId = btn.getAttribute('data-task-id');
        if (taskId) {
          this.startMicroTimer(taskId, 300);
        }
      });
    });

    const stopTimerBtn = document.getElementById('stopActiveTimerBtn');
    if (stopTimerBtn) {
      stopTimerBtn.addEventListener('click', () => this.stopMicroTimer());
    }

    const completeTimerBtn = document.getElementById('completeActiveTimerBtn');
    if (completeTimerBtn) {
      completeTimerBtn.addEventListener('click', async () => {
        if (this.activeTimerTaskId && this.api && this.api.work && this.api.work.updateTask) {
          await this.api.work.updateTask(this.activeTimerTaskId, { status: 'done' });
          this.stopMicroTimer();
          await this.refreshAll();
        }
      });
    }

    document.querySelectorAll('.micro-action-done, .single-action-done').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const taskId = btn.getAttribute('data-task-id');
        if (taskId && this.api && this.api.work && this.api.work.updateTask) {
          await this.api.work.updateTask(taskId, { status: 'done' });
          await this.refreshAll();
        }
      });
    });

    document.querySelectorAll('.micro-action-park, .single-action-defer').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const taskId = btn.getAttribute('data-task-id');
        if (taskId && this.api && this.api.work && this.api.work.updateTask) {
          await this.api.work.updateTask(taskId, { status: 'backlog' });
          if (this.singleMicroTriageActive) {
            this.singleMicroTriageIndex += 1;
          }
          await this.refreshAll();
        }
      });
    });

    // Ideas Bin: convert a pinned memo to a standard backlog task by clearing the pin
    document.querySelectorAll('.ideas-bin-unpin-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const cardId = btn.getAttribute('data-card-id');
        if (!cardId || !this.api || !this.api.work || !this.api.work.updateTask) return;
        try {
          await this.api.work.updateTask(cardId, { is_pinned: false });
        } catch (err) {
          this.noteApiError(err);
          console.error('[WorkViewController] Unpin failed:', err);
        }
        await this.refreshAll();
      });
    });

    // Tri-System boundary banner (REQ-PRIV-01)
    const boundaryAuthBtn = document.getElementById('boundaryAuthorizeBtn');
    if (boundaryAuthBtn) boundaryAuthBtn.addEventListener('click', () => this.authorizeBoundaryOverride());
    const boundaryDismissBtn = document.getElementById('boundaryDismissBtn');
    if (boundaryDismissBtn) boundaryDismissBtn.addEventListener('click', () => this.dismissBoundaryBanner());

    // 7. Kanban Card Keyboard Navigation & Interaction
    document.querySelectorAll('.kanban-item').forEach((card) => {
      card.addEventListener('keydown', async (ev) => {
        if (ev.key === 'Enter' || ev.key === ' ') {
          ev.preventDefault();
          const cardId = card.getAttribute('data-card-id');
          const currentStatus = card.getAttribute('data-card-status');
          // Cycle forward status on Enter if authorized
          if (cardId && this.api && this.api.work && this.api.work.updateTask) {
            const nextStatusMap = {
              backlog: 'in_progress',
              in_progress: 'done',
              blocked: 'in_progress',
              needs_review: 'done',
            };
            const next = nextStatusMap[currentStatus];
            if (next) {
              await this.api.work.updateTask(cardId, { status: next });
              await this.refreshAll();
            }
          }
        }
      });
    });

    // 8. Bubbled Escalation Actions
    document.querySelectorAll('.select-option-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const queryId = btn.getAttribute('data-query-id');
        const optionLabel = btn.getAttribute('data-option-label');
        if (queryId && optionLabel && this.api && this.api.work && this.api.work.resolveBubbled) {
          await this.api.work.resolveBubbled(queryId, {
            resolution: `Selected option: ${optionLabel}`,
            status: 'resolved',
          });
          await this.refreshAll();
        }
      });
    });

    document.querySelectorAll('.resolve-bubbled-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const queryId = btn.getAttribute('data-query-id');
        const resolution = typeof prompt !== 'undefined' ? prompt('Enter resolution directive for agent:') : null;
        if (resolution && this.api && this.api.work && this.api.work.resolveBubbled) {
          await this.api.work.resolveBubbled(queryId, { resolution, status: 'resolved' });
          await this.refreshAll();
        }
      });
    });

    document.querySelectorAll('.appeal-bubbled-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const queryId = btn.getAttribute('data-query-id');
        const thought = typeof prompt !== 'undefined' ? prompt('Enter appeal reasoning:') : null;
        if (thought && this.api && this.api.work && this.api.work.appealBubbled) {
          await this.api.work.appealBubbled(queryId, {
            thought,
            agent: 'Layer 0 Operator (Lyra)',
            timestamp: new Date().toISOString(),
          });
          await this.refreshAll();
        }
      });
    });

    // 9. Client Review Actions
    document.querySelectorAll('.client-action-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const reviewId = btn.getAttribute('data-review-id');
        const action = btn.getAttribute('data-action');
        if (reviewId && action && this.api && this.api.work && this.api.work.actionClientReview) {
          await this.api.work.actionClientReview(reviewId, {
            action,
            operator: 'Lyra',
            notes: `Operator action: ${action}`,
          });
          await this.refreshAll();
        }
      });
    });

    // Client Review Purge (Requires explicit confirmed: true second confirmation)
    document.querySelectorAll('.client-purge-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const reviewId = btn.getAttribute('data-review-id');
        const repoName = btn.getAttribute('data-repo-name');
        const confirmed =
          typeof confirm !== 'undefined'
            ? confirm(
                `PERMANENTLY PURGE '${repoName}'?\n\nThis deletes the client's Restic key from Vaultwarden and removes the remote repository directory. It cannot be undone.\n\nProceed?`
              )
            : false;
        if (confirmed && this.api && this.api.work && this.api.work.actionClientReview) {
          try {
            await this.api.work.actionClientReview(reviewId, {
              action: 'purge',
              confirmed: true,
              operator: 'Lyra',
              notes: 'Operator confirmed purge in WhiskerDesktop',
            });
            await this.refreshAll();
          } catch (err) {
            if (typeof alert !== 'undefined') {
              alert(`Purge failed: ${err.message}`);
            }
          }
        }
      });
    });
  }

  /**
   * Two-column memory proposal review modal with interactive AI sparring chat (REQ-MEM-03).
   */
  showProposalsModal() {
    if (typeof document === 'undefined') return;

    let modalEl = document.getElementById('proposalsModal');
    if (!modalEl) {
      modalEl = document.createElement('div');
      modalEl.id = 'proposalsModal';
      modalEl.setAttribute('role', 'dialog');
      modalEl.setAttribute('aria-modal', 'true');
      modalEl.setAttribute('aria-labelledby', 'proposalsModalTitle');
      modalEl.style.position = 'fixed';
      modalEl.style.top = '0';
      modalEl.style.left = '0';
      modalEl.style.width = '100vw';
      modalEl.style.height = '100vh';
      modalEl.style.background = 'rgba(14, 15, 24, 0.88)';
      modalEl.style.zIndex = '1000';
      modalEl.style.display = 'flex';
      modalEl.style.alignItems = 'center';
      modalEl.style.justifyContent = 'center';
      document.body.appendChild(modalEl);
    }

    // Unified list of proposals (both markdown files and db records)
    const items = [];
    if (this.proposalFiles && this.proposalFiles.length) {
      for (const pf of this.proposalFiles) {
        items.push({
          type: 'file',
          id: pf.filename,
          filename: pf.filename,
          summary: pf.summary || pf.stem,
          source_citations: pf.source_citations || [],
          confidence: pf.confidence,
          content: pf.content || '',
        });
      }
    }
    if (this.proposals && this.proposals.length) {
      for (const p of this.proposals) {
        items.push({
          type: 'db',
          id: p.proposal_id,
          proposal_id: p.proposal_id,
          summary: p.proposed_fact,
          source_citations: p.source_chunk ? [p.source_chunk] : [],
          confidence: null,
          content: p.proposed_fact,
          status: p.status,
        });
      }
    }

    if (this.selectedProposalIndex >= items.length) {
      this.selectedProposalIndex = 0;
    }
    const current = items[this.selectedProposalIndex] || null;

    if (!this.modalChatMessages || this.modalChatMessages.length === 0) {
      this.modalChatMessages = [
        {
          role: 'assistant',
          content: current
            ? `I prepared this quarantined memory proposal: "${current.summary}". How would you like to refine, challenge, or test it before promotion?`
            : 'No proposals currently quarantined in 00.05 AI/12 memory-proposals/.',
        },
      ];
    }

    const renderModalInner = () => {
      const active = items[this.selectedProposalIndex] || null;
      modalEl.innerHTML = `
        <div style="background:var(--surface); border:1px solid var(--border-subtle); border-radius:var(--radius-md); width:88vw; max-width:1040px; height:82vh; display:flex; flex-direction:column; overflow:hidden; box-shadow:0 16px 40px rgba(0,0,0,0.7);">
          <!-- Modal Header -->
          <div style="padding:12px 18px; background:var(--surface-low); border-bottom:1px solid var(--border-subtle); display:flex; justify-content:space-between; align-items:center;">
            <div style="display:flex; align-items:center; gap:12px;">
              <h2 id="proposalsModalTitle" style="margin:0; font-weight:700; font-size:14px; color:var(--accent-lavender);">
                Quarantined Memory Proposal Review (REQ-MEM-03)
              </h2>
              <span class="pill" style="color:var(--accent-yellow); border-color:var(--accent-yellow); font-size:10px;">
                ${items.length} ${items.length === 1 ? 'Proposal' : 'Proposals'}
              </span>
            </div>
            <button id="closeProposalsModalBtn" class="btn btn-secondary" aria-label="Close review modal" style="padding:4px 10px; font-size:11px;">
              ✕ Close (Esc)
            </button>
          </div>

          <!-- Selector Tabs if Multiple Items -->
          ${
            items.length > 1
              ? `
            <div style="display:flex; gap:6px; padding:8px 16px; background:var(--surface-lowest); border-bottom:1px solid var(--border-subtle); overflow-x:auto;">
              ${items
                .map(
                  (it, idx) => `
                <button
                  class="btn ${idx === this.selectedProposalIndex ? 'btn-accent' : 'btn-secondary'} proposal-tab-btn"
                  data-index="${idx}"
                  style="padding:4px 10px; font-size:11px; white-space:nowrap;"
                >
                  ${escapeHtml(it.summary.slice(0, 32))}${it.summary.length > 32 ? '...' : ''}
                </button>
              `
                )
                .join('')}
            </div>
          `
              : ''
          }

          <!-- Two-Pane Body -->
          <div style="flex:1; display:flex; overflow:hidden;">
            <!-- Left Pane: Summary, Quarantine Banner and Citations -->
            <div style="flex:1; border-right:1px solid var(--border-subtle); padding:18px; overflow-y:auto; display:flex; flex-direction:column; gap:12px;">
              <!-- Quarantine Status Banner -->
              <div style="background:rgba(255, 224, 130, 0.08); border:1px solid var(--accent-yellow); border-radius:var(--radius-sm); padding:10px 12px; font-size:11px; color:var(--accent-yellow); line-height:1.4;">
                <div style="font-weight:700; margin-bottom:2px;">QUARANTINE ENFORCEMENT &bull; REQ-MEM-03</div>
                <div>Stored in <code>00.05 AI/12 memory-proposals/</code>. Strictly excluded from active vector retrieval until approved.</div>
              </div>

              ${
                active
                  ? `
                <div>
                  <div style="font-size:10px; font-weight:800; color:var(--accent-pink); letter-spacing:0.8px; text-transform:uppercase; margin-bottom:6px;">
                    Proposal Summary
                  </div>
                  <div style="background:var(--surface-container); border:1px solid var(--border-subtle); border-radius:var(--radius-sm); padding:12px; font-size:13px; font-weight:600; color:var(--text-primary); line-height:1.4;">
                    ${escapeHtml(active.summary)}
                  </div>
                </div>

                ${
                  active.confidence !== null && active.confidence !== undefined
                    ? `
                  <div>
                    <span style="font-size:11px; color:var(--text-secondary);">Confidence Score:</span>
                    <span class="pill" style="color:var(--accent-blue); border-color:var(--accent-blue); margin-left:6px;">
                      ${(active.confidence * 100).toFixed(0)}%
                    </span>
                  </div>
                `
                    : ''
                }

                <div>
                  <div style="font-size:10px; font-weight:800; color:var(--accent-blue); letter-spacing:0.8px; text-transform:uppercase; margin-bottom:6px;">
                    Source Citations (${active.source_citations.length})
                  </div>
                  ${
                    active.source_citations && active.source_citations.length
                      ? `
                    <div style="display:flex; flex-direction:column; gap:6px;">
                      ${active.source_citations
                        .map(
                          (cit) => `
                        <div style="background:var(--surface-lowest); border:1px solid var(--border-subtle); border-left:3px solid var(--accent-blue); border-radius:var(--radius-sm); padding:8px 10px; font-family:var(--font-mono); font-size:11px; color:var(--text-secondary); word-break:break-all;">
                          ${escapeHtml(cit)}
                        </div>
                      `
                        )
                        .join('')}
                    </div>
                  `
                      : '<div style="font-size:11px; color:var(--text-muted); font-style:italic;">No source citations attached.</div>'
                  }
                </div>

                <div style="flex:1;">
                  <div style="font-size:10px; font-weight:800; color:var(--text-muted); letter-spacing:0.8px; text-transform:uppercase; margin-bottom:6px;">
                    Markdown Content (00.05 AI/12 memory-proposals/)
                  </div>
                  <pre tabindex="0" style="background:var(--surface-lowest); border:1px solid var(--border-subtle); border-radius:var(--radius-sm); padding:10px; font-family:var(--font-mono); font-size:11px; color:var(--text-secondary); white-space:pre-wrap; max-height:200px; overflow-y:auto; line-height:1.45;">${escapeHtml(active.content)}</pre>
                </div>
              `
                  : '<div style="font-size:13px; color:var(--text-muted); padding:20px 0;">No quarantined memory proposals pending human review.</div>'
              }
            </div>

            <!-- Right Pane: Interactive Sparring Chat -->
            <div style="flex:1; display:flex; flex-direction:column; overflow:hidden;">
              <div style="padding:10px 14px; background:var(--surface-lowest); border-bottom:1px solid var(--border-subtle); font-size:11px; font-weight:700; color:var(--accent-lavender); display:flex; justify-content:space-between; align-items:center;">
                <span>Interactive Sparring Partner (Lyra Sparring)</span>
                <span style="font-size:10px; color:var(--text-muted);">REQ-MEM-03</span>
              </div>

              <!-- Chat Messages Thread -->
              <div id="modalChatThread" role="log" aria-live="polite" style="flex:1; padding:12px; overflow-y:auto; display:flex; flex-direction:column; gap:8px;">
                ${this.modalChatMessages
                  .map(
                    (m) => `
                  <div style="display:flex; flex-direction:column; align-self:${m.role === 'user' ? 'flex-end' : 'flex-start'}; max-width:85%;">
                    <div style="font-size:9px; color:var(--text-muted); margin-bottom:2px; align-self:${m.role === 'user' ? 'flex-end' : 'flex-start'};">
                      ${m.role === 'user' ? 'LYRA' : 'SPARRING AI'}
                    </div>
                    <div style="background:${m.role === 'user' ? 'var(--surface-high)' : 'var(--surface-container)'}; border:1px solid var(--border-subtle); border-radius:var(--radius-sm); padding:8px 12px; font-size:12px; color:var(--text-primary); line-height:1.4;">
                      ${escapeHtml(m.content)}
                    </div>
                  </div>
                `
                  )
                  .join('')}
              </div>

              <!-- Chat Input Box -->
              <div style="padding:10px 14px; background:var(--surface-low); border-top:1px solid var(--border-subtle); display:flex; gap:8px;">
                <input
                  id="modalChatInput"
                  type="text"
                  placeholder="Critique, refine, or spar on this fact..."
                  aria-label="Critique or spar on this memory proposal"
                  style="flex:1; background:var(--surface-lowest); border:1px solid var(--border-subtle); border-radius:var(--radius-sm); padding:8px 10px; color:var(--text-primary); font-size:12px;"
                />
                <button id="modalChatSendBtn" class="btn btn-secondary" style="padding:8px 14px; font-size:12px;">
                  Send
                </button>
              </div>

              <!-- Review Decision Action Bar -->
              <div style="padding:12px 14px; background:var(--surface); border-top:1px solid var(--border-subtle); display:flex; gap:10px; align-items:center;">
                <button
                  id="approveProposalBtn"
                  class="btn btn-accent"
                  style="flex:1; padding:9px 12px; font-size:12px; font-weight:700;"
                  ${!active ? 'disabled' : ''}
                >
                  ✓ Approve (Promote to 13 memory-logs)
                </button>
                <button
                  id="rejectProposalBtn"
                  class="btn btn-secondary"
                  style="flex:1; padding:9px 12px; font-size:12px; color:var(--accent-pink); border-color:var(--accent-pink);"
                  ${!active ? 'disabled' : ''}
                >
                  ✕ Reject Proposal
                </button>
              </div>
            </div>
          </div>
        </div>
      `;

      // Wire Tab Clicks
      modalEl.querySelectorAll('.proposal-tab-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
          this.selectedProposalIndex = parseInt(btn.getAttribute('data-index') || '0', 10);
          renderModalInner();
        });
      });

      // Wire Close
      const closeBtn = document.getElementById('closeProposalsModalBtn');
      if (closeBtn) {
        closeBtn.addEventListener('click', () => modalEl.remove());
      }

      // Wire Chat Input and Send
      const chatInput = document.getElementById('modalChatInput');
      const chatSendBtn = document.getElementById('modalChatSendBtn');
      const handleSendMessage = () => {
        const text = chatInput ? chatInput.value.trim() : '';
        if (!text) return;
        this.modalChatMessages.push({ role: 'user', content: text });
        chatInput.value = '';

        // Generate immediate sparring critique response
        // Stub: canned replies only, no backend call yet (R2-07)
        const sparResponses = [
          `Examining assumption in "${text}": What primary evidence in the source chunk confirms this beyond reasonable doubt?`,
          `Skeptic check on "${text}": If this memory entry is promoted, could it contradict any active life admin records?`,
          `Noted refinement: "${text}". Checked for least-privilege facts; no unsolicited abstractions detected.`,
        ];
        const reply = sparResponses[this.modalChatMessages.length % sparResponses.length];
        this.modalChatMessages.push({ role: 'assistant', content: reply });
        renderModalInner();

        const threadEl = document.getElementById('modalChatThread');
        if (threadEl) {
          threadEl.scrollTop = threadEl.scrollHeight;
        }
      };

      if (chatSendBtn) {
        chatSendBtn.addEventListener('click', handleSendMessage);
      }
      if (chatInput) {
        chatInput.addEventListener('keydown', (ev) => {
          if (ev.key === 'Enter') {
            ev.preventDefault();
            handleSendMessage();
          }
        });
        chatInput.focus();
      }

      // Wire Approve and Reject Actions
      const approveBtn = document.getElementById('approveProposalBtn');
      if (approveBtn && active) {
        approveBtn.addEventListener('click', async () => {
          if (this.api) {
            if (active.type === 'file' && this.api.work && this.api.work.reviewProposalFile) {
              await this.api.work.reviewProposalFile(active.filename, {
                action: 'approve',
                operator: 'Lyra',
                reason: 'Approved via WhiskerWork Review Modal',
              });
            } else if (this.api.work && this.api.work.reviewProposal) {
              await this.api.work.reviewProposal(active.id, { target_status: 'approved', action: 'approve' });
            }
            modalEl.remove();
            await this.refreshAll();
          }
        });
      }

      const rejectBtn = document.getElementById('rejectProposalBtn');
      if (rejectBtn && active) {
        rejectBtn.addEventListener('click', async () => {
          if (this.api) {
            if (active.type === 'file' && this.api.work && this.api.work.reviewProposalFile) {
              await this.api.work.reviewProposalFile(active.filename, {
                action: 'reject',
                operator: 'Lyra',
                reason: 'Rejected via WhiskerWork Review Modal',
              });
            } else if (this.api.work && this.api.work.reviewProposal) {
              await this.api.work.reviewProposal(active.id, { target_status: 'rejected', action: 'reject' });
            }
            modalEl.remove();
            await this.refreshAll();
          }
        });
      }
    };

    // Keyboard navigation: Escape key closes modal
    const keydownHandler = (ev) => {
      if (ev.key === 'Escape') {
        modalEl.remove();
        document.removeEventListener('keydown', keydownHandler);
      }
    };
    document.addEventListener('keydown', keydownHandler);

    renderModalInner();
  }
}

if (typeof window !== 'undefined') {
  window.WorkViewController = WorkViewController;
}
/**
 * Rounds a remaining cooldown the same way as src/finance/cooling_off.py round_remaining_cooldown:
 * up to the whole day when at least 12 hours remain, else up to the whole hour. Non-positive is 0.
 */
function roundRemainingCooldownMs(ms) {
  if (!(ms > 0)) return 0;
  const HOUR = 3600000;
  const DAY = 24 * HOUR;
  if (ms >= 12 * HOUR) return Math.ceil(ms / DAY) * DAY;
  return Math.ceil(ms / HOUR) * HOUR;
}

function formatCooldownMs(ms) {
  const totalHours = Math.floor(ms / 3600000);
  const days = Math.floor(totalHours / 24);
  const hours = totalHours % 24;
  return days > 0 ? `${days}d ${hours}h` : `${hours}h`;
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = { WorkViewController, escapeHtml, roundRemainingCooldownMs, formatCooldownMs };
}
