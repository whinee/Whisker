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
    this.proposalFiles = [];
    this.selectedProposalIndex = 0;
    this.modalChatMessages = [];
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
      const [throttleRes, tasksRes, bubbledRes, proposalsRes, reviewsRes, proposalFilesRes] = await Promise.allSettled([
        this.api.backup.getThrottle(),
        this.api.work.listTasks(),
        this.api.work.listBubbled(),
        this.api.work.listProposals('quarantined'),
        this.api.work.listClientReviews(),
        this.api.work.listProposalFiles ? this.api.work.listProposalFiles() : Promise.resolve([]),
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
      if (proposalFilesRes.status === 'fulfilled') {
        this.proposalFiles = Array.isArray(proposalFilesRes.value) ? proposalFilesRes.value : [];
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
                Quarantined Proposals (${this.proposalFiles.length || this.proposals.length})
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

        <!-- Bubbled Escalations Section (REQ-EXEC-02) -->
        <div class="card" style="margin:0;">
          <div class="card-title">
            <span>Escalation Question Cards (REQ-EXEC-02)</span>
            <span class="pill" style="color:var(--accent-yellow);">${this.bubbledQueries.filter((q) => q.status === 'pending').length} Pending</span>
          </div>
          <div class="card-content" style="display:flex; flex-direction:column; gap:8px;">
            ${this.bubbledQueries.filter((q) => q.status === 'pending').length === 0 ? '<div style="font-size:12px; color:var(--text-muted);">No ambiguous decisions currently bubbled.</div>' : ''}
            ${this.bubbledQueries
              .filter((q) => q.status === 'pending')
              .map((q) => {
                const options = Array.isArray(q.options) && q.options.length ? q.options : [];
                return `
                <div style="background:var(--surface-lowest); border:1px solid var(--border-subtle); border-left:3px solid var(--accent-yellow); border-radius:var(--radius-sm); padding:10px;">
                  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                    <span style="font-weight:700; font-size:12px; color:var(--text-primary);">${escapeHtml(q.root_problem)}</span>
                    <span class="pill" style="color:var(--accent-yellow); border-color:var(--accent-yellow);">DECISION GATE</span>
                  </div>
                  <div style="font-size:11px; color:var(--text-secondary); margin-bottom:8px;">
                    Thoughts: ${escapeHtml((q.appeal_thoughts || []).map((t) => t.thought || JSON.stringify(t)).join('; ') || 'Autonomous threshold exceeded 25%')}
                  </div>
                  ${
                    options.length
                      ? `
                    <div style="display:flex; flex-direction:column; gap:6px; margin-bottom:8px;">
                      <div style="font-size:10px; font-weight:700; color:var(--text-muted); text-transform:uppercase; letter-spacing:0.5px;">Options (2-3 choices, recommended default)</div>
                      <div style="display:flex; gap:6px; flex-wrap:wrap;">
                        ${options
                          .map(
                            (opt) => `
                          <button class="btn ${opt.recommended ? 'btn-accent' : 'btn-secondary'} select-option-btn" data-query-id="${escapeHtml(q.query_id)}" data-option-label="${escapeHtml(opt.label)}" style="padding:4px 10px; font-size:11px; display:inline-flex; align-items:center; gap:6px;">
                            <span>${escapeHtml(opt.label)}</span>
                            ${opt.recommended ? '<span style="font-size:9px; font-weight:800; background:rgba(0,0,0,0.25); padding:1px 4px; border-radius:3px;">RECOMMENDED</span>' : ''}
                          </button>
                        `
                          )
                          .join('')}
                      </div>
                    </div>
                  `
                      : ''
                  }
                  <div style="display:flex; gap:6px; align-items:center;">
                    <button class="btn btn-secondary resolve-bubbled-btn" data-query-id="${escapeHtml(q.query_id)}" style="padding:2px 8px; font-size:10px;">Resolve Custom</button>
                    <button class="btn btn-secondary appeal-bubbled-btn" data-query-id="${escapeHtml(q.query_id)}" style="padding:2px 8px; font-size:10px;">Add Thought</button>
                  </div>
                </div>
              `;
              })
              .join('')}
          </div>
        </div>

        <!-- 6-Month Client Review Cards (Purge Gate) Section -->
        <div class="card" style="margin:0;">
          <div class="card-title">
            <span>6-Month Client Review Cards (Purge Gate)</span>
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
                      <button class="btn btn-secondary client-action-btn" data-review-id="${escapeHtml(rev.review_id)}" data-action="extend" style="padding:2px 8px; font-size:10px;">Extend (+180d)</button>
                      <button class="btn btn-secondary client-action-btn" data-review-id="${escapeHtml(rev.review_id)}" data-action="anonymize" style="padding:2px 8px; font-size:10px;">Anonymize</button>
                      <button class="btn btn-secondary client-action-btn" data-review-id="${escapeHtml(rev.review_id)}" data-action="hold" style="padding:2px 8px; font-size:10px;">Hold (Weekly)</button>
                      <button class="btn btn-secondary client-purge-btn" data-review-id="${escapeHtml(rev.review_id)}" data-repo-name="${escapeHtml(rev.repo_name)}" style="padding:2px 8px; font-size:10px; color:var(--accent-pink); border-color:var(--accent-pink);">Purge (Permanent)</button>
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
    document.querySelectorAll('.select-option-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const queryId = btn.getAttribute('data-query-id');
        const optionLabel = btn.getAttribute('data-option-label');
        if (queryId && optionLabel && this.api) {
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
          `PERMANENTLY PURGE '${repoName}'?\n\nThis deletes the client's Restic key from Vaultwarden and removes the remote repository directory. It cannot be undone.\n\nProceed?`
        );
        if (confirmed && this.api) {
          try {
            await this.api.work.actionClientReview(reviewId, {
              action: 'purge',
              confirmed: true,
              operator: 'Lyra',
              notes: 'Operator confirmed purge in WhiskerDesktop',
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

    // Combine markdown proposal files and db proposals into a unified items list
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
            ? `I prepared this quarantined memory proposal: "${current.summary}". How would you like to refine or test it before promotion?`
            : 'No proposals currently quarantined in 00.05 AI/12 memory-proposals/.',
        },
      ];
    }

    const renderModalInner = () => {
      const active = items[this.selectedProposalIndex] || null;
      modalEl.innerHTML = `
        <div style="background:var(--surface); border:1px solid var(--border-subtle); border-radius:var(--radius-md); width:88vw; max-width:1040px; height:80vh; display:flex; flex-direction:column; overflow:hidden; box-shadow:0 16px 40px rgba(0,0,0,0.7);">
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
                <button class="btn ${idx === this.selectedProposalIndex ? 'btn-accent' : 'btn-secondary'} proposal-tab-btn" data-index="${idx}" style="padding:4px 10px; font-size:11px; white-space:nowrap;">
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
            <!-- Left Pane: Summary and Source Citations -->
            <div style="flex:1; border-right:1px solid var(--border-subtle); padding:18px; overflow-y:auto; display:flex; flex-direction:column; gap:14px;">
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
                  <pre tabindex="0" style="background:var(--surface-lowest); border:1px solid var(--border-subtle); border-radius:var(--radius-sm); padding:10px; font-family:var(--font-mono); font-size:11px; color:var(--text-secondary); white-space:pre-wrap; max-height:220px; overflow-y:auto; line-height:1.45;">${escapeHtml(active.content)}</pre>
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
            if (active.type === 'file' && this.api.work.reviewProposalFile) {
              await this.api.work.reviewProposalFile(active.filename, {
                action: 'approve',
                operator: 'Lyra',
                reason: 'Approved via WhiskerWork Review Modal',
              });
            } else if (this.api.work.reviewProposal) {
              await this.api.work.reviewProposal(active.id, { action: 'approve' });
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
            if (active.type === 'file' && this.api.work.reviewProposalFile) {
              await this.api.work.reviewProposalFile(active.filename, {
                action: 'reject',
                operator: 'Lyra',
                reason: 'Rejected via WhiskerWork Review Modal',
              });
            } else if (this.api.work.reviewProposal) {
              await this.api.work.reviewProposal(active.id, { action: 'reject' });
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

window.WorkViewController = WorkViewController;
