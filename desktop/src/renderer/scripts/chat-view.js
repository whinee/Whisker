/**
 * ChatViewController manages WhiskerTalk conversational surface:
 * session management, message timeline, turn authoring, and model telemetry.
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

class ChatViewController {
  constructor(containerId) {
    this.container = document.getElementById(containerId);
    this.sessions = [];
    this.activeSessionId = null;
    this.messages = [];
  }

  get api() {
    return window.whiskerDesktop && window.whiskerDesktop.api ? window.whiskerDesktop.api : null;
  }

  async init() {
    if (!this.api) return;
    await this.refreshSessions();
    if (this.sessions.length > 0 && !this.activeSessionId) {
      await this.selectSession(this.sessions[0].session_id);
    } else {
      this.render();
    }
  }

  async refreshSessions() {
    if (!this.api) return;
    try {
      this.sessions = await this.api.chat.listSessions();
    } catch (err) {
      console.error('[ChatViewController] Failed to list sessions:', err);
      this.sessions = [];
    }
  }

  async selectSession(sessionId) {
    this.activeSessionId = sessionId;
    if (!this.api) return;
    try {
      this.messages = await this.api.chat.listMessages(sessionId);
    } catch (err) {
      console.error('[ChatViewController] Failed to list messages:', err);
      this.messages = [];
    }
    this.render();
  }

  async createNewSession() {
    if (!this.api) return;
    try {
      const session = await this.api.chat.createSession({
        title: `Chat ${new Date().toLocaleDateString()}`,
        model: 'lyra-claude-premium',
      });
      await this.refreshSessions();
      await this.selectSession(session.session_id);
    } catch (err) {
      alert(`Failed to create chat session: ${err.message}`);
    }
  }

  async sendMessage(content) {
    if (!this.api || !this.activeSessionId || !content.trim()) return;
    try {
      await this.api.chat.appendMessage(this.activeSessionId, {
        role: 'user',
        content: content.trim(),
      });
      this.messages = await this.api.chat.listMessages(this.activeSessionId);
      this.render();
    } catch (err) {
      alert(`Failed to send message: ${err.message}`);
    }
  }

  render() {
    if (!this.container) return;

    this.container.innerHTML = `
      <div style="display:flex; height:100%; width:100%; background:var(--surface);">
        <!-- Sessions Sidebar -->
        <div style="width:200px; border-right:1px solid var(--border-subtle); display:flex; flex-direction:column; background:var(--surface-lowest);">
          <div style="padding:10px; border-bottom:1px solid var(--border-subtle); display:flex; justify-content:space-between; align-items:center;">
            <span style="font-size:11px; font-weight:700; color:var(--accent-lavender); text-transform:uppercase;">Threads</span>
            <button id="newChatSessionBtn" class="btn btn-secondary" style="padding:2px 8px; font-size:10px;">+ New</button>
          </div>
          <div style="flex:1; overflow-y:auto; padding:6px; display:flex; flex-direction:column; gap:4px;">
            ${this.sessions.length === 0 ? '<div style="font-size:10px; color:var(--text-muted); padding:8px;">No sessions</div>' : ''}
            ${this.sessions
              .map(
                (s) => `
                <div class="session-item ${s.session_id === this.activeSessionId ? 'active' : ''}" data-session-id="${escapeHtml(s.session_id)}" style="padding:8px 10px; border-radius:var(--radius-sm); font-size:11px; cursor:pointer; background:${s.session_id === this.activeSessionId ? 'var(--surface-high)' : 'transparent'}; color:${s.session_id === this.activeSessionId ? 'var(--accent-pink)' : 'var(--text-secondary)'}; border:1px solid ${s.session_id === this.activeSessionId ? 'var(--border-subtle)' : 'transparent'};">
                  <div style="font-weight:600; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${escapeHtml(s.title || 'Untitled Session')}</div>
                  <div style="font-size:9px; color:var(--text-muted); margin-top:2px;">${escapeHtml(s.model || 'default')}</div>
                </div>
              `
              )
              .join('')}
          </div>
        </div>

        <!-- Messages Timeline & Authoring -->
        <div style="flex:1; display:flex; flex-direction:column; height:100%;">
          <!-- Header -->
          <div style="height:38px; border-bottom:1px solid var(--border-subtle); display:flex; align-items:center; justify-content:space-between; padding:0 12px; background:var(--surface-low);">
            <div style="display:flex; align-items:center; gap:8px;">
              <span style="font-weight:700; font-size:12px; color:var(--text-primary);">WhiskerTalk</span>
              <span class="pill live" style="font-size:9px;"><span class="status-dot green"></span>SSE READY</span>
            </div>
            <div class="telemetry-pills">
              <span class="pill" style="color:var(--accent-blue); font-size:9px;">lyra-claude-premium</span>
            </div>
          </div>

          <!-- Message History -->
          <div id="chatMessagesList" style="flex:1; overflow-y:auto; padding:12px; display:flex; flex-direction:column; gap:10px;">
            ${this.messages.length === 0 ? '<div style="font-size:11px; color:var(--text-muted); text-align:center; padding:24px 0;">No messages in this session. Start sparring or drafting.</div>' : ''}
            ${this.messages
              .map(
                (m) => `
                <div style="display:flex; flex-direction:column; align-self:${m.role === 'user' ? 'flex-end' : 'flex-start'}; max-width:85%;">
                  <div style="font-size:9px; color:var(--text-muted); margin-bottom:2px; align-self:${m.role === 'user' ? 'flex-end' : 'flex-start'};">
                    ${escapeHtml(m.role.toUpperCase())} ${m.tokens ? `(${escapeHtml(m.tokens)} tok)` : ''}
                  </div>
                  <div style="background:${m.role === 'user' ? 'var(--surface-high)' : 'var(--surface-container)'}; border:1px solid var(--border-subtle); border-radius:var(--radius-sm); padding:8px 12px; font-size:12px; color:var(--text-primary); line-height:1.4;">
                    ${escapeHtml(m.content)}
                  </div>
                </div>
              `
              )
              .join('')}
          </div>

          <!-- Input Box -->
          <div style="padding:10px; border-top:1px solid var(--border-subtle); background:var(--surface-low); display:flex; gap:8px;">
            <input id="chatInputText" type="text" placeholder="Send turn to WhiskerTalk (Enter to send)..." style="flex:1; background:var(--surface-lowest); border:1px solid var(--border-subtle); border-radius:var(--radius-sm); color:var(--text-primary); padding:6px 10px; font-size:12px;">
            <button id="sendChatBtn" class="btn btn-accent" style="padding:6px 14px; font-size:11px;">Send</button>
          </div>
        </div>
      </div>
    `;

    this.bindEvents();
  }

  bindEvents() {
    const newBtn = document.getElementById('newChatSessionBtn');
    if (newBtn) {
      newBtn.addEventListener('click', () => this.createNewSession());
    }

    document.querySelectorAll('.session-item').forEach((item) => {
      item.addEventListener('click', () => {
        const id = item.getAttribute('data-session-id');
        this.selectSession(id);
      });
    });

    const sendBtn = document.getElementById('sendChatBtn');
    const inputEl = document.getElementById('chatInputText');

    const handleSend = async () => {
      if (inputEl && inputEl.value) {
        const text = inputEl.value;
        inputEl.value = '';
        await this.sendMessage(text);
      }
    };

    if (sendBtn) {
      sendBtn.addEventListener('click', handleSend);
    }
    if (inputEl) {
      inputEl.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          handleSend();
        }
      });
    }
  }
}

window.ChatViewController = ChatViewController;
