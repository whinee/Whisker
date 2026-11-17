/**
 * WorkViewController manages WhiskerWork operational supervision:
 * 5-column Kanban board, bubbled escalations, quarantined proposals modal,
 * backup throttle toggle, and 6-month client review cards (purge gate).
 */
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
  constructor(containerId) {
    this.container = document.getElementById(containerId);
    this.tasks = [];
    this.bubbledQueries = [];
    this.proposals = [];
    this.clientReviews = [];
    this.backupThrottleMode = 'on';
    this.activeModal = null;
    this.pollingInterval = null;
  }

  async init() {
    await this.refreshAll();
    this.pollingInterval = setInterval(() => this.refreshAll(), 5000);
  }

  get api() {
    return window.whiskerDesktop && window.whiskerDesktop.api ? window.whiskerDesktop.api : null;
  }

  async refreshAll() {
    if (!this.api) return;
    try {
      const [throttleRes, tasksRes, bubbledRes, proposalsRes, reviewsRes] = await Promise.allSettled([
        this.api.backup.getThrottle(),
        this.api.work.listTasks(),
        this.api.work.listBubbled(),
        this.api.work.listProposals('quarantined'),
        this.api.work.listClientReviews(),
      ]);

      if (throttleRes.status === 'fulfilled') {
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

      this.render();
    } catch (err) {
      console.error('[WorkViewController] Refresh error:', err);
    }
  }

  updateThrottleUi() {
    const modes = ['on', 'off', 'pause'];
    for (const m of modes) {
      const btn = document.getElementById(`throttleBtn_${m}`);
      if (btn) {
        btn.classList.toggle('active', this.backupThrottleMode === m);
      }
    }
  }

  async setThrottle(mode) {
    if (!this.api) return;
    try {
      const res = await this.api.backup.setThrottle(mode);
      this.backupThrottleMode = res.mode;
      this.updateThrottleUi();
    } catch (err) {
      alert(`Failed to set throttle mode: ${err.message}`);
    }
  }

  render() {
    if (!this.container) return;

    // Categorize tasks into 5 columns
    const columns = {
      backlog: { title: 'Backlog', color: 'var(--accent-blue)', items: [] },
      blocked: { title: 'Blocked / Triage', color: 'var(--accent-yellow)', items: [] },
      needs_review: { title: 'Staged Proposals', color: 'var(--accent-lavender)', items: [] },
      in_progress: { title: 'In Execution', color: 'var(--accent-pink)', items: [] },
      done: { title: 'Done', color: '#5af78e', items: [] },
    };

    for (const task of this.tasks) {
      const col = columns[task.status] || columns.backlog;
      col.items.push(task);
    }

    this.container.innerHTML = `
      <div style="display:flex; flex-direction:column; gap:16px;">
        <!-- Backup Throttle & Quick Action Bar -->
        <div class="card" style="margin:0; padding:12px 16px;">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <div style="display:flex; align-items:center; gap:8px;">
              <span style="font-size:12px; font-weight:700; color:var(--text-secondary); text-transform:uppercase;">Backup Governor Throttle:</span>
              <div class="button-group">
                <button id="throttleBtn_on" class="btn ${this.backupThrottleMode === 'on' ? 'active' : ''}" style="padding:4px 10px; font-size:11px;">ON</button>
                <button id="throttleBtn_off" class="btn ${this.backupThrottleMode === 'off' ? 'active' : ''}" style="padding:4px 10px; font-size:11px;">OFF</button>
                <button id="throttleBtn_pause" class="btn ${this.backupThrottleMode === 'pause' ? 'active' : ''}" style="padding:4px 10px; font-size:11px;">PAUSE</button>
              </div>
            </div>
            <div style="display:flex; gap:8px;">
              <button id="openProposalsModalBtn" class="btn btn-secondary" style="padding:4px 10px; font-size:11px;">
                Quarantined Proposals (${this.proposals.length})
              </button>
            </div>
          </div>
        </div>

        <!-- 5-Column Kanban Board -->
        <div class="card" style="margin:0;">
          <div class="card-title">
            <span>WhiskerWork 5-Column Supervision Kanban</span>
            <span class="pill" style="color:var(--accent-lavender);">${this.tasks.length} Total Cards</span>
          </div>
          <div style="display:grid; grid-template-columns:repeat(5, 1fr); gap:10px; margin-top:8px;">
            ${Object.entries(columns)
              .map(
                ([statusKey, col]) => `
                <div style="background:var(--surface-lowest); border-radius:var(--radius-sm); border:1px solid var(--border-subtle); display:flex; flex-direction:column; min-height:160px; max-height:280px;">
                  <div style="padding:8px 10px; border-bottom:1px solid var(--border-subtle); display:flex; justify-content:space-between; align-items:center;">
                    <span style="font-size:11px; font-weight:700; color:${col.color};">${col.title}</span>
                    <span class="pill" style="font-size:9px; padding:1px 6px;">${col.items.length}</span>
                  </div>
                  <div style="flex:1; overflow-y:auto; padding:8px; display:flex; flex-direction:column; gap:6px;">
                    ${col.items.length === 0 ? '<div style="font-size:10px; color:var(--text-muted); text-align:center; padding:12px 0;">No cards</div>' : ''}
                    ${col.items
                      .map(
                        (item) => `
                        <div class="kanban-item" data-card-id="${escapeHtml(item.card_id)}" style="background:var(--surface-container); border:1px solid var(--border-subtle); border-radius:var(--radius-sm); padding:8px; cursor:pointer;">
                          <div style="font-size:11px; font-weight:600; color:var(--text-primary); margin-bottom:4px;">${escapeHtml(item.title)}</div>
                          <div style="font-size:10px; color:var(--text-muted); line-height:1.3; overflow:hidden; text-overflow:ellipsis; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical;">${escapeHtml(item.description || 'No description')}</div>
                          <div style="display:flex; justify-content:space-between; align-items:center; margin-top:6px; font-size:9px; color:var(--accent-lavender);">
                            <span>${escapeHtml(item.priority || 'medium')}</span>
                            <span style="color:var(--text-muted);">${escapeHtml(item.assigned_tier || 'tier_1')}</span>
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

        <!-- Bubbled Escalations Section -->
        <div class="card" style="margin:0;">
          <div class="card-title">
            <span>Escalation Question Cards (REQ-EXEC-02)</span>
            <span class="pill" style="color:var(--accent-yellow);">${this.bubbledQueries.filter((q) => q.status === 'pending').length} Pending</span>
          </div>
          <div class="card-content" style="display:flex; flex-direction:column; gap:8px;">
            ${this.bubbledQueries.filter((q) => q.status === 'pending').length === 0 ? '<div style="font-size:12px; color:var(--text-muted);">No ambiguous decisions currently bubbled.</div>' : ''}
            ${this.bubbledQueries
              .filter((q) => q.status === 'pending')
              .map(
                (q) => `
                <div style="background:var(--surface-lowest); border:1px solid var(--border-subtle); border-left:3px solid var(--accent-yellow); border-radius:var(--radius-sm); padding:10px;">
                  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                    <span style="font-weight:700; font-size:12px; color:var(--text-primary);">${escapeHtml(q.root_problem)}</span>
                    <span class="pill" style="color:var(--accent-yellow); border-color:var(--accent-yellow);">DECISION GATE</span>
                  </div>
                  <div style="font-size:11px; color:var(--text-secondary); margin-bottom:8px;">
                    Thoughts: ${escapeHtml((q.appeal_thoughts || []).map((t) => t.thought || JSON.stringify(t)).join('; ') || 'Autonomous threshold exceeded 25%')}
                  </div>
                  <div style="display:flex; gap:6px;">
                    <button class="btn btn-secondary resolve-bubbled-btn" data-query-id="${escapeHtml(q.query_id)}" style="padding:2px 8px; font-size:10px;">Resolve</button>
                    <button class="btn btn-secondary appeal-bubbled-btn" data-query-id="${escapeHtml(q.query_id)}" style="padding:2px 8px; font-size:10px;">Add Thought</button>
                  </div>
                </div>
              `
              )
              .join('')}
          </div>
        </div>

        <!-- 6-Month Client Review Cards (Purge Gate) Section -->
        <div class="card" style="margin:0;">
          <div class="card-title">
            <span>6-Month Client Review Cards (Audit-Only Gate)</span>
            <span class="pill" style="color:var(--accent-pink);">${this.clientReviews.filter((r) => r.status === 'open').length} Action Required</span>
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
                      <button class="btn btn-secondary client-action-btn" data-review-id="${escapeHtml(rev.review_id)}" data-action="extend" style="padding:2px 8px; font-size:10px;">Record Extend</button>
                      <button class="btn btn-secondary client-action-btn" data-review-id="${escapeHtml(rev.review_id)}" data-action="anonymize" style="padding:2px 8px; font-size:10px;">Anonymize</button>
                      <button class="btn btn-secondary client-action-btn" data-review-id="${escapeHtml(rev.review_id)}" data-action="hold" style="padding:2px 8px; font-size:10px;">Hold (Weekly)</button>
                      <button class="btn btn-secondary client-purge-btn" data-review-id="${escapeHtml(rev.review_id)}" data-repo-name="${escapeHtml(rev.repo_name)}" style="padding:2px 8px; font-size:10px; color:var(--accent-pink); border-color:var(--accent-pink);">Record Purge Decision</button>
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
  }

  bindEvents() {
    // Throttle button clicks
    ['on', 'off', 'pause'].forEach((mode) => {
      const btn = document.getElementById(`throttleBtn_${mode}`);
      if (btn) {
        btn.addEventListener('click', () => this.setThrottle(mode));
      }
    });

    // Proposals modal open button
    const openProposalsBtn = document.getElementById('openProposalsModalBtn');
    if (openProposalsBtn) {
      openProposalsBtn.addEventListener('click', () => this.showProposalsModal());
    }

    // Bubbled escalation actions
    document.querySelectorAll('.resolve-bubbled-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const queryId = btn.getAttribute('data-query-id');
        const resolution = prompt('Enter resolution directive for agent:');
        if (resolution && this.api) {
          await this.api.work.resolveBubbled(queryId, { resolution, status: 'resolved' });
          await this.refreshAll();
        }
      });
    });

    document.querySelectorAll('.appeal-bubbled-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const queryId = btn.getAttribute('data-query-id');
        const thought = prompt('Enter appeal reasoning:');
        if (thought && this.api) {
          await this.api.work.appealBubbled(queryId, { thought, agent: 'Operator', timestamp: new Date().toISOString() });
          await this.refreshAll();
        }
      });
    });

    // Client review actions
    document.querySelectorAll('.client-action-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const reviewId = btn.getAttribute('data-review-id');
        const action = btn.getAttribute('data-action');
        if (this.api) {
          await this.api.work.actionClientReview(reviewId, { action, operator: 'Lyra', notes: `Operator action: ${action}` });
          await this.refreshAll();
        }
      });
    });

    // Client review purge (requires explicit 2nd confirmation)
    document.querySelectorAll('.client-purge-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const reviewId = btn.getAttribute('data-review-id');
        const repoName = btn.getAttribute('data-repo-name');
    const confirmed = confirm(
          `Record purge decision for '${repoName}'?\n\nThis only records the decision in the audit log. It does not delete data, destroy keys, or remove the remote repo. Shredding is not implemented yet.\n\nProceed?`
        );
        if (confirmed && this.api) {
          try {
            await this.api.work.actionClientReview(reviewId, {
              action: 'purge',
              confirmed: true,
              operator: 'Lyra',
              notes: 'Confirmed 2nd-gate cryptographic shred',
            });
            await this.refreshAll();
          } catch (err) {
            alert(`Purge failed: ${err.message}`);
          }
        }
      });
    });
  }

  showProposalsModal() {
    let modalEl = document.getElementById('proposalsModal');
    if (!modalEl) {
      modalEl = document.createElement('div');
      modalEl.id = 'proposalsModal';
      modalEl.style.position = 'fixed';
      modalEl.style.top = '0';
      modalEl.style.left = '0';
      modalEl.style.width = '100vw';
      modalEl.style.height = '100vh';
      modalEl.style.background = 'rgba(14, 15, 24, 0.85)';
      modalEl.style.zIndex = '1000';
      modalEl.style.display = 'flex';
      modalEl.style.alignItems = 'center';
      modalEl.style.justifyContent = 'center';
      document.body.appendChild(modalEl);
    }

    const firstProp = this.proposals[0];

    modalEl.innerHTML = `
      <div style="background:var(--surface); border:1px solid var(--border-subtle); border-radius:var(--radius-md); width:80vw; max-width:900px; height:70vh; display:flex; flex-direction:column; overflow:hidden; box-shadow:0 12px 32px rgba(0,0,0,0.6);">
        <div style="padding:12px 16px; background:var(--surface-low); border-bottom:1px solid var(--border-subtle); display:flex; justify-content:space-between; align-items:center;">
          <div style="font-weight:700; font-size:14px; color:var(--accent-lavender);">Quarantined Memory Proposals (${this.proposals.length})</div>
          <button id="closeProposalsModalBtn" class="btn btn-secondary" style="padding:2px 8px;">✕ Close</button>
        </div>
        <div style="flex:1; display:flex; overflow:hidden;">
          <!-- Left Pane: Proposal Summary & Extracted Fact -->
          <div style="flex:1; border-right:1px solid var(--border-subtle); padding:16px; overflow-y:auto;">
            <div style="font-size:12px; font-weight:700; color:var(--accent-pink); margin-bottom:8px;">PROPOSED FACT (REQ-MEM-03)</div>
            ${
              firstProp
                ? `
              <div style="background:var(--surface-container); border:1px solid var(--border-subtle); border-radius:var(--radius-sm); padding:12px; margin-bottom:12px;">
                <div style="font-size:13px; font-weight:600; color:var(--text-primary); margin-bottom:6px;">${escapeHtml(firstProp.proposed_fact)}</div>
                <div style="font-size:11px; color:var(--text-muted); font-family:var(--font-mono);">${escapeHtml(firstProp.source_chunk)}</div>
              </div>
              <div style="font-size:11px; color:var(--text-secondary);">
                Status: <span class="pill" style="color:var(--accent-yellow);">${escapeHtml(firstProp.status)}</span>
              </div>
            `
                : '<div style="font-size:12px; color:var(--text-muted);">No proposals currently in quarantine.</div>'
            }
          </div>
          <!-- Right Pane: Review Decision & Sparring -->
          <div style="flex:1; padding:16px; display:flex; flex-direction:column; justify-content:space-between;">
            <div>
              <div style="font-size:12px; font-weight:700; color:var(--accent-blue); margin-bottom:8px;">OPERATOR REVIEW</div>
              <p style="font-size:12px; color:var(--text-secondary); line-height:1.4;">
                Approve to promote fact to active memory (<code>00.05 AI/13 memory-logs/</code>) or Reject to discard.
              </p>
            </div>
            ${
              firstProp
                ? `
              <div style="display:flex; gap:10px; margin-top:16px;">
                <button id="approvePropBtn" class="btn btn-accent" style="flex:1;">Approve Fact</button>
                <button id="rejectPropBtn" class="btn btn-secondary" style="flex:1; color:var(--accent-pink); border-color:var(--accent-pink);">Reject Fact</button>
              </div>
            `
                : ''
            }
          </div>
        </div>
      </div>
    `;

    document.getElementById('closeProposalsModalBtn').addEventListener('click', () => {
      modalEl.remove();
    });

    if (firstProp) {
      document.getElementById('approvePropBtn').addEventListener('click', async () => {
        if (this.api) {
          await this.api.work.reviewProposal(firstProp.proposal_id, { action: 'approve' });
          modalEl.remove();
          await this.refreshAll();
        }
      });
      document.getElementById('rejectPropBtn').addEventListener('click', async () => {
        if (this.api) {
          await this.api.work.reviewProposal(firstProp.proposal_id, { action: 'reject' });
          modalEl.remove();
          await this.refreshAll();
        }
      });
    }
  }
}

window.WorkViewController = WorkViewController;
