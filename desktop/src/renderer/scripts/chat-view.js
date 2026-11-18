/**
 * ChatViewController manages WhiskerTalk conversational surface:
 * - Real-time SSE streaming from POST /api/v1/chat/stream
 * - Start / Stop / Pause streaming controls and dynamic turn regeneration
 * - Non-destructive turn branching from any historical message
 * - Markdown typography and KaTeX mathematics rendering
 * - Resilient model-routing status pill showing failover from lyra-claude-premium to lyra-gemini-premium
 * - M3 design tokens (#191a28, #ae89ff, #fd7da6, #75beff) and WCAG AA accessibility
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

/**
 * Formats LaTeX mathematical expressions to semantic HTML/KaTeX markup.
 */
function formatLatexFallback(tex, isBlock) {
  // Escape first so every later regex only ever inserts markup we wrote ourselves.
  let s = escapeHtml(String(tex || '').trim());
  s = s.replace(/\\frac\{([^}]+)\}\{([^}]+)\}/g, '<span class="katex-frac"><span class="katex-num">$1</span><span class="katex-denom">$2</span></span>');
  s = s.replace(/\\sqrt\{([^}]+)\}/g, '<span class="katex-sqrt">√<span class="katex-radicand">$1</span></span>');
  s = s.replace(/([a-zA-Z0-9]+)\^\{([^}]+)\}/g, '$1<sup>$2</sup>');
  s = s.replace(/([a-zA-Z0-9]+)\^([a-zA-Z0-9]+)/g, '$1<sup>$2</sup>');
  s = s.replace(/([a-zA-Z0-9]+)_\{([^}]+)\}/g, '$1<sub>$2</sub>');
  s = s.replace(/([a-zA-Z0-9]+)_([a-zA-Z0-9]+)/g, '$1<sub>$2</sub>');

  const symbols = {
    alpha: 'α', beta: 'β', gamma: 'γ', delta: 'δ', epsilon: 'ε',
    zeta: 'ζ', eta: 'η', theta: 'θ', iota: 'ι', kappa: 'κ',
    lambda: 'λ', mu: 'μ', nu: 'ν', xi: 'ξ', pi: 'π',
    rho: 'ρ', sigma: 'σ', tau: 'τ', phi: 'φ', chi: 'χ',
    psi: 'ψ', omega: 'ω', Delta: 'Δ', Sigma: 'Σ', Omega: 'Ω',
    sum: '∑', prod: '∏', int: '∫', infty: '∞', times: '×',
    cdot: '·', pm: '±', mp: '∓', le: '≤', leq: '≤',
    ge: '≥', geq: '≥', neq: '≠', approx: '≈', equiv: '≡',
    to: '→', rightarrow: '→', gets: '←', leftarrow: '←',
    forall: '∀', exists: '∃', in: '∈', notin: '∉', subset: '⊂'
  };

  for (const [cmd, char] of Object.entries(symbols)) {
    s = s.replace(new RegExp('\\\\' + cmd + '\\b', 'g'), char);
  }

  const cleanTex = escapeHtml(String(tex || ''));
  if (isBlock) {
    return `<div class="katex-display katex-math" role="math" aria-label="${cleanTex}">${s}</div>`;
  }
  return `<span class="katex-inline katex-math" role="math" aria-label="${cleanTex}">${s}</span>`;
}

/**
 * Renders Markdown formatting and KaTeX expressions safely.
 */
function renderMarkdownAndKatex(rawText) {
  if (!rawText) return '';
  let text = String(rawText).replace(/\x00/g, '');

  // 1. Extract KaTeX block math $$...$$
  const mathBlocks = [];
  text = text.replace(/\$\$([\s\S]*?)\$\$/g, (_, math) => {
    mathBlocks.push(math);
    return `\x00KATEX_BLOCK_${mathBlocks.length - 1}\x00`;
  });

  // 2. Extract KaTeX inline math $...$
  const mathInlines = [];
  text = text.replace(/\$([^\$\n]+?)\$/g, (_, math) => {
    mathInlines.push(math);
    return `\x00KATEX_INLINE_${mathInlines.length - 1}\x00`;
  });

  // 3. Extract code blocks ```lang\n...```
  const codeBlocks = [];
  text = text.replace(/```(\w*)\n([\s\S]*?)```/g, (_, lang, code) => {
    codeBlocks.push({ lang: lang.trim(), code: code.replace(/\n$/, '') });
    return `\x00CODE_BLOCK_${codeBlocks.length - 1}\x00`;
  });

  // 4. Extract inline code `...`
  const inlineCodes = [];
  text = text.replace(/`([^`\n]+)`/g, (_, code) => {
    inlineCodes.push(code);
    return `\x00INLINE_CODE_${inlineCodes.length - 1}\x00`;
  });

  // 5. Escape raw text for HTML security
  text = escapeHtml(text);

  // 6. Headings
  text = text.replace(/^### (.*$)/gim, '<h3>$1</h3>');
  text = text.replace(/^## (.*$)/gim, '<h2>$1</h2>');
  text = text.replace(/^# (.*$)/gim, '<h1>$1</h1>');

  // 7. Bold and Italic
  text = text.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  text = text.replace(/\*([^*]+)\*/g, '<em>$1</em>');

  // 8. Blockquotes
  text = text.replace(/^&gt; (.*$)/gim, '<blockquote>$1</blockquote>');

  // 9. Lists
  text = text.replace(/^\s*[-*]\s+(.*)$/gim, '<ul><li>$1</li></ul>');
  text = text.replace(/<\/ul>\s*<ul>/g, '');

  text = text.replace(/^\s*\d+\.\s+(.*)$/gim, '<ol><li>$1</li></ol>');
  text = text.replace(/<\/ol>\s*<ol>/g, '');

  // 10. Paragraphs & line breaks
  const paragraphs = text.split(/\n{2,}/);
  text = paragraphs
    .map((p) => {
      const trimmed = p.trim();
      if (!trimmed) return '';
      if (/^(<h\d|<ul>|<ol>|<blockquote>|<pre)/i.test(trimmed)) {
        return trimmed;
      }
      return `<p>${trimmed.replace(/\n/g, '<br>')}</p>`;
    })
    .join('');

  // 11. Restore inline code
  text = text.replace(/\x00INLINE_CODE_(\d+)\x00/g, (_, idx) => {
    const item = inlineCodes[Number(idx)];
    return `<code class="inline-code">${escapeHtml(item)}</code>`;
  });

  // 12. Restore code blocks
  text = text.replace(/\x00CODE_BLOCK_(\d+)\x00/g, (_, idx) => {
    const item = codeBlocks[Number(idx)];
    const lang = item.lang || 'code';
    return `<pre class="code-block" tabindex="0"><div class="code-header"><span class="code-lang">${escapeHtml(lang)}</span><button class="btn btn-secondary copy-code-btn" type="button" aria-label="Copy code">Copy</button></div><code class="code-content">${escapeHtml(item.code)}</code></pre>`;
  });

  // 13. Restore KaTeX formulas
  text = text.replace(/\x00KATEX_BLOCK_(\d+)\x00/g, (_, idx) => {
    const math = mathBlocks[Number(idx)];
    if (typeof window !== 'undefined' && window.katex && typeof window.katex.renderToString === 'function') {
      try {
        return window.katex.renderToString(math, { displayMode: true, throwOnError: false });
      } catch (_) {}
    }
    return formatLatexFallback(math, true);
  });

  text = text.replace(/\x00KATEX_INLINE_(\d+)\x00/g, (_, idx) => {
    const math = mathInlines[Number(idx)];
    if (typeof window !== 'undefined' && window.katex && typeof window.katex.renderToString === 'function') {
      try {
        return window.katex.renderToString(math, { displayMode: false, throwOnError: false });
      } catch (_) {}
    }
    return formatLatexFallback(math, false);
  });

  return text;
}

/**
 * Parses a single SSE line or chunk payload.
 */
function parseSseLine(line) {
  const trimmed = line.trim();
  if (!trimmed.startsWith('data: ')) return null;
  const jsonStr = trimmed.slice(6).trim();
  if (!jsonStr) return null;
  try {
    return JSON.parse(jsonStr);
  } catch (_) {
    return null;
  }
}

const StreamState = Object.freeze({
  IDLE: 'idle',
  STREAMING: 'streaming',
  PAUSED: 'paused',
  COMPLETED: 'completed',
  ERROR: 'error',
});

class ChatViewController {
  constructor(containerId, options = {}) {
    this.containerId = containerId;
    this.container = typeof document !== 'undefined' && containerId ? document.getElementById(containerId) : null;
    this.sessions = [];
    this.activeSessionId = null;
    this.messages = [];

    // Stream finite state machine (DT-09)
    this.streamState = StreamState.IDLE;
    this.streamBuffer = '';
    this.pausedBuffer = '';
    this.abortController = null;
    this.activeModel = 'lyra-claude-premium';
    this.failoverStatus = null; // { from, to, reason }

    // API configuration
    this.customApi = options.api || null;
    this.baseUrl = options.baseUrl || (typeof process !== 'undefined' && process.env.WHISKER_API_URL) || 'http://127.0.0.1:8000';
    this.apiKey = options.apiKey || (typeof process !== 'undefined' && process.env.WHISKER_API_KEY) || '';
  }

  get isStreaming() {
    return this.streamState === StreamState.STREAMING || this.streamState === StreamState.PAUSED;
  }

  set isStreaming(val) {
    if (val && this.streamState === StreamState.IDLE) {
      this.streamState = StreamState.STREAMING;
    } else if (!val) {
      this.streamState = StreamState.IDLE;
    }
  }

  get isPaused() {
    return this.streamState === StreamState.PAUSED;
  }

  set isPaused(val) {
    if (val) {
      this.streamState = StreamState.PAUSED;
    } else if (this.streamState === StreamState.PAUSED) {
      this.streamState = StreamState.STREAMING;
    }
  }

  get api() {
    if (this.customApi) return this.customApi;
    return typeof window !== 'undefined' && window.whiskerDesktop && window.whiskerDesktop.api ? window.whiskerDesktop.api : null;
  }

  async init() {
    await this.refreshSessions();
    if (this.sessions.length > 0 && !this.activeSessionId) {
      await this.selectSession(this.sessions[0].session_id);
    } else {
      this.render();
    }
  }

  // --- Session & Message API Operations ---

  async refreshSessions() {
    try {
      if (this.api && this.api.chat && this.api.chat.listSessions) {
        this.sessions = await this.api.chat.listSessions();
      } else {
        const res = await fetch(`${this.baseUrl}/api/v1/chat/sessions`, {
          headers: this.apiKey ? { Authorization: `Bearer ${this.apiKey}` } : {},
        });
        if (res.ok) {
          this.sessions = await res.json();
        } else {
          this.sessions = [];
        }
      }
    } catch (err) {
      this.sessions = [];
    }
  }

  async selectSession(sessionId) {
    this.activeSessionId = sessionId;
    try {
      if (this.api && this.api.chat && this.api.chat.listMessages) {
        this.messages = await this.api.chat.listMessages(sessionId);
      } else {
        const res = await fetch(`${this.baseUrl}/api/v1/chat/sessions/${encodeURIComponent(sessionId)}/messages`, {
          headers: this.apiKey ? { Authorization: `Bearer ${this.apiKey}` } : {},
        });
        if (res.ok) {
          this.messages = await res.json();
        } else {
          this.messages = [];
        }
      }
    } catch (err) {
      this.messages = [];
    }
    this.failoverStatus = null;
    this.render();
  }

  async createNewSession(customTitle = null) {
    const title = customTitle || `Chat ${new Date().toLocaleDateString()}`;
    const payload = {
      title,
      model: this.activeModel,
    };
    try {
      let created = null;
      if (this.api && this.api.chat && this.api.chat.createSession) {
        created = await this.api.chat.createSession(payload);
      } else {
        const res = await fetch(`${this.baseUrl}/api/v1/chat/sessions`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            ...(this.apiKey ? { Authorization: `Bearer ${this.apiKey}` } : {}),
          },
          body: JSON.stringify(payload),
        });
        if (res.ok) {
          created = await res.json();
        }
      }
      await this.refreshSessions();
      if (created && created.session_id) {
        await this.selectSession(created.session_id);
      }
      return created;
    } catch (err) {
      return null;
    }
  }

  async appendMessageDirect(sessionId, role, content) {
    const payload = { role, content };
    if (this.api && this.api.chat && this.api.chat.appendMessage) {
      return await this.api.chat.appendMessage(sessionId, payload);
    }
    const res = await fetch(`${this.baseUrl}/api/v1/chat/sessions/${encodeURIComponent(sessionId)}/messages`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(this.apiKey ? { Authorization: `Bearer ${this.apiKey}` } : {}),
      },
      body: JSON.stringify(payload),
    });
    if (res.ok) {
      return await res.json();
    }
    return null;
  }

  // --- Turn Branching ---

  /**
   * Forks the conversation from the specified turn index into a new branch.
   */
  async branchFromTurn(turnIndex) {
    if (turnIndex < 0 || turnIndex >= this.messages.length) return null;

    // Snapshot turns to branch before session switch
    const branchMessages = this.messages.slice(0, turnIndex + 1);

    const currentSession = this.sessions.find((s) => s.session_id === this.activeSessionId);
    const baseTitle = currentSession && currentSession.title ? currentSession.title : 'Chat';
    const branchTitle = `Branch: ${baseTitle} (Turn ${turnIndex + 1})`;

    // Create the new branched session
    const newSession = await this.createNewSession(branchTitle);
    if (!newSession || !newSession.session_id) return null;

    // Copy historical turns up to turnIndex into the new branch
    for (const msg of branchMessages) {
      await this.appendMessageDirect(newSession.session_id, msg.role, msg.content);
    }

    // Select and render the new branched session
    await this.selectSession(newSession.session_id);
    return newSession;
  }

  // --- Real-Time SSE Streaming ---

  /**
   * Starts SSE streaming from POST /api/v1/chat/stream
   */
  async startStream(content) {
    if (!content || !content.trim() || this.isStreaming) return;

    if (!this.activeSessionId) {
      const newSession = await this.createNewSession();
      if (!newSession) return;
    }

    const trimmed = content.trim();
    this.streamState = StreamState.STREAMING;
    this.streamBuffer = '';
    this.pausedBuffer = '';
    this.failoverStatus = null;
    this.abortController = new AbortController();

    // Optimistically show user message and empty assistant bubble
    this.messages.push({
      role: 'user',
      content: trimmed,
      created_at: new Date().toISOString(),
      tokens: trimmed.split(/\s+/).length,
    });

    const liveAssistantIndex = this.messages.length;
    this.messages.push({
      role: 'assistant',
      content: '',
      created_at: new Date().toISOString(),
      tokens: 0,
      streaming: true,
    });

    this.render();

    try {
      const response = await fetch(`${this.baseUrl}/api/v1/chat/stream`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'text/event-stream',
          ...(this.apiKey ? { Authorization: `Bearer ${this.apiKey}` } : {}),
        },
        body: JSON.stringify({
          session_id: this.activeSessionId,
          content: trimmed,
        }),
        signal: this.abortController.signal,
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status} ${response.statusText}`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let partialChunk = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        const chunkText = decoder.decode(value, { stream: true });
        partialChunk += chunkText;

        const lines = partialChunk.split('\n\n');
        partialChunk = lines.pop() || '';

        for (const line of lines) {
          const event = parseSseLine(line);
          if (event) {
            this.handleSseEvent(event, liveAssistantIndex);
          }
        }
      }

      if (partialChunk.trim()) {
        const event = parseSseLine(partialChunk);
        if (event) {
          this.handleSseEvent(event, liveAssistantIndex);
        }
      }
    } catch (err) {
      if (err.name === 'AbortError') {
        // Stream aborted by user via Stop control
      } else {
        if (this.messages[liveAssistantIndex]) {
          this.messages[liveAssistantIndex].content = (this.streamBuffer ? this.streamBuffer + '\n\n' : '') + `*Error: ${escapeHtml(err.message)}*`;
        }
      }
    } finally {
      if (this.pausedBuffer) {
        this.streamBuffer += this.pausedBuffer;
        this.pausedBuffer = '';
      }
      this.streamState = StreamState.IDLE;
      this.abortController = null;
      if (this.messages[liveAssistantIndex]) {
        this.messages[liveAssistantIndex].streaming = false;
        this.messages[liveAssistantIndex].content = this.streamBuffer || this.messages[liveAssistantIndex].content;
      }
      this.render();
    }
  }

  handleSseEvent(event, liveIndex) {
    if (!event) return;

    switch (event.type) {
      case 'start':
        this.activeModel = event.model || 'lyra-claude-premium';
        this.failoverStatus = null;
        this.updateModelStatusPill();
        break;

      case 'token':
        if (this.streamState === StreamState.PAUSED) {
          // Buffer tokens received while paused to prevent data loss (DT-09)
          this.pausedBuffer += event.text;
        } else {
          this.streamBuffer += event.text;
          if (this.messages[liveIndex]) {
            this.messages[liveIndex].content = this.streamBuffer;
          }
          this.updateLiveBubble(liveIndex);
        }
        break;

      case 'failover':
        // Circuit breaker failover from lyra-claude-premium to lyra-gemini-premium
        this.failoverStatus = {
          from: event.from || 'lyra-claude-premium',
          to: event.to || 'lyra-gemini-premium',
          reason: event.reason || 'error',
        };
        this.activeModel = event.to || 'lyra-gemini-premium';
        this.updateModelStatusPill();
        break;

      case 'done':
        this.activeModel = event.model || this.activeModel;
        if (this.pausedBuffer) {
          this.streamBuffer += this.pausedBuffer;
          this.pausedBuffer = '';
        }
        this.streamState = StreamState.COMPLETED;
        if (this.messages[liveIndex]) {
          this.messages[liveIndex].content = this.streamBuffer;
          this.messages[liveIndex].tokens = this.streamBuffer.split(/\s+/).length;
        }
        this.updateModelStatusPill();
        break;

      case 'error':
        this.streamState = StreamState.ERROR;
        if (this.messages[liveIndex]) {
          this.messages[liveIndex].content = (this.streamBuffer ? this.streamBuffer + '\n\n' : '') + `*Stream Error: ${escapeHtml(event.detail || 'Unknown error')}*`;
        }
        break;
    }
  }

  updateLiveBubble(liveIndex) {
    if (typeof document === 'undefined') return;
    const bubbleEl = document.getElementById(`messageBubble_${liveIndex}`);
    if (bubbleEl) {
      bubbleEl.innerHTML = renderMarkdownAndKatex(this.streamBuffer);
    }
    const container = document.getElementById('chatMessagesList');
    if (container) {
      container.scrollTop = container.scrollHeight;
    }
  }

  stopStreaming() {
    if (this.abortController) {
      this.abortController.abort();
    }
    if (this.pausedBuffer) {
      this.streamBuffer += this.pausedBuffer;
      this.pausedBuffer = '';
    }
    this.streamState = StreamState.IDLE;
    this.render();
  }

  togglePauseStream() {
    if (this.streamState === StreamState.STREAMING) {
      this.streamState = StreamState.PAUSED;
    } else if (this.streamState === StreamState.PAUSED) {
      this.streamState = StreamState.STREAMING;
      if (this.pausedBuffer) {
        this.streamBuffer += this.pausedBuffer;
        this.pausedBuffer = '';
        const liveIndex = this.messages.length - 1;
        if (this.messages[liveIndex] && this.messages[liveIndex].role === 'assistant') {
          this.messages[liveIndex].content = this.streamBuffer;
        }
        this.updateLiveBubble(liveIndex);
      }
    } else {
      return;
    }

    if (typeof document !== 'undefined') {
      const pauseBtn = document.getElementById('pauseStreamBtn');
      if (pauseBtn) {
        pauseBtn.textContent = this.isPaused ? '▶ Resume' : '⏸ Pause';
        pauseBtn.setAttribute('aria-label', this.isPaused ? 'Resume streaming output' : 'Pause streaming output');
      }
    }
  }

  async regenerateTurn() {
    if (this.isStreaming || this.messages.length === 0) return;

    // Find the last user turn
    let lastUserPrompt = '';
    for (let i = this.messages.length - 1; i >= 0; i--) {
      if (this.messages[i].role === 'user') {
        lastUserPrompt = this.messages[i].content;
        break;
      }
    }

    if (!lastUserPrompt) return;

    // If last message was assistant, pop it
    if (this.messages[this.messages.length - 1].role === 'assistant') {
      this.messages.pop();
    }
    // Also pop the user message from memory so startStream re-adds it
    if (this.messages.length > 0 && this.messages[this.messages.length - 1].role === 'user') {
      this.messages.pop();
    }

    await this.startStream(lastUserPrompt);
  }

  updateModelStatusPill() {
    if (typeof document === 'undefined') return;
    const pill = document.getElementById('whiskerTalkModelPill');
    if (!pill) return;

    if (this.failoverStatus) {
      pill.className = 'model-routing-pill failover';
      pill.innerHTML = `
        <span class="status-dot pink" aria-hidden="true"></span>
        <span class="pill-model-from">${escapeHtml(this.failoverStatus.from)}</span>
        <span class="pill-arrow" aria-hidden="true">→</span>
        <span class="pill-model-to">${escapeHtml(this.failoverStatus.to)}</span>
        <span class="pill-failover-reason">${escapeHtml(this.failoverStatus.reason)}</span>
      `;
      pill.setAttribute('title', `Failover active: ${this.failoverStatus.from} failed (${this.failoverStatus.reason}), routed to ${this.failoverStatus.to}`);
    } else {
      pill.className = 'model-routing-pill';
      pill.innerHTML = `
        <span class="status-dot green" aria-hidden="true"></span>
        <span class="pill-model-name">${escapeHtml(this.activeModel)}</span>
      `;
      pill.setAttribute('title', `Active model: ${this.activeModel}`);
    }
  }

  // --- UI Rendering & DOM Binding ---

  render() {
    if (!this.container) return;

    this.container.innerHTML = `
      <div class="whiskertalk-container">
        <!-- Sessions Sidebar -->
        <div class="whiskertalk-sidebar">
          <div style="padding:10px; border-bottom:1px solid var(--border-subtle); display:flex; justify-content:space-between; align-items:center;">
            <span style="font-size:11px; font-weight:700; color:var(--accent-lavender); text-transform:uppercase;">Threads</span>
            <button id="newChatSessionBtn" class="btn btn-secondary" style="padding:2px 8px; font-size:10px;" aria-label="Create new chat session">+ New</button>
          </div>
          <div style="flex:1; overflow-y:auto; padding:6px; display:flex; flex-direction:column; gap:4px;" role="navigation" aria-label="Chat threads list">
            ${this.sessions.length === 0 ? '<div style="font-size:10px; color:var(--text-muted); padding:8px;">No sessions</div>' : ''}
            ${this.sessions
              .map(
                (s) => `
                <div class="session-item ${s.session_id === this.activeSessionId ? 'active' : ''}" data-session-id="${escapeHtml(s.session_id)}" tabindex="0" role="button" aria-pressed="${s.session_id === this.activeSessionId}" style="padding:8px 10px; border-radius:var(--radius-sm); font-size:11px; cursor:pointer; background:${s.session_id === this.activeSessionId ? 'var(--surface-high)' : 'transparent'}; color:${s.session_id === this.activeSessionId ? 'var(--accent-pink)' : 'var(--text-secondary)'}; border:1px solid ${s.session_id === this.activeSessionId ? 'var(--border-subtle)' : 'transparent'};">
                  <div style="font-weight:600; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">${escapeHtml(s.title || 'Untitled Session')}</div>
                  <div style="font-size:9px; color:var(--text-muted); margin-top:2px;">${escapeHtml(s.model || 'default')}</div>
                </div>
              `
              )
              .join('')}
          </div>
        </div>

        <!-- Messages Timeline & Authoring Surface -->
        <div class="whiskertalk-timeline-area">
          <!-- WhiskerTalk Header with Model Status Pill -->
          <div class="whiskertalk-header">
            <div style="display:flex; align-items:center; gap:8px;">
              <span style="font-weight:700; font-size:12px; color:var(--text-primary);">WhiskerTalk</span>
              <span class="pill live" style="font-size:9px;"><span class="status-dot green"></span>SSE READY</span>
            </div>
            <div class="telemetry-pills">
              <div id="whiskerTalkModelPill" class="model-routing-pill ${this.failoverStatus ? 'failover' : ''}" role="status" aria-live="polite">
                ${
                  this.failoverStatus
                    ? `<span class="status-dot pink" aria-hidden="true"></span>
                       <span class="pill-model-from">${escapeHtml(this.failoverStatus.from)}</span>
                       <span class="pill-arrow" aria-hidden="true">→</span>
                       <span class="pill-model-to">${escapeHtml(this.failoverStatus.to)}</span>
                       <span class="pill-failover-reason">${escapeHtml(this.failoverStatus.reason)}</span>`
                    : `<span class="status-dot green" aria-hidden="true"></span>
                       <span class="pill-model-name">${escapeHtml(this.activeModel)}</span>`
                }
              </div>
            </div>
          </div>

          <!-- Message History Timeline -->
          <div id="chatMessagesList" class="whiskertalk-messages" role="log" aria-live="polite" aria-label="Conversation timeline">
            ${this.messages.length === 0 ? '<div style="font-size:11px; color:var(--text-muted); text-align:center; padding:32px 0;">No turns in this session. Start sparring, planning, or drafting.</div>' : ''}
            ${this.messages
              .map(
                (m, idx) => `
                <div class="chat-message-row ${m.role === 'user' ? 'user' : 'assistant'}">
                  <div class="chat-message-header">
                    <span style="font-weight:600; color:${m.role === 'user' ? 'var(--accent-pink)' : 'var(--accent-lavender)'};">${escapeHtml(m.role.toUpperCase())}</span>
                    ${m.tokens ? `<span>(${escapeHtml(m.tokens)} tok)</span>` : ''}
                    ${m.streaming ? '<span style="color:var(--accent-blue);">(streaming...)</span>' : ''}
                  </div>
                  <div id="messageBubble_${idx}" class="chat-message-bubble markdown-body">
                    ${renderMarkdownAndKatex(m.content)}
                  </div>
                  <div class="chat-turn-actions">
                    <button class="btn btn-secondary branch-btn" data-turn-index="${idx}" type="button" aria-label="Branch conversation from turn ${idx + 1}">
                      ⑂ Branch
                    </button>
                    ${
                      m.role === 'assistant' && idx === this.messages.length - 1 && !this.isStreaming
                        ? `<button id="regenerateBtn" class="btn btn-secondary regenerate-btn" type="button" aria-label="Regenerate last turn">
                            ↻ Regenerate
                           </button>`
                        : ''
                    }
                  </div>
                </div>
              `
              )
              .join('')}
          </div>

          <!-- Live Streaming Controls Banner -->
          ${
            this.isStreaming
              ? `
              <div class="chat-stream-controls-bar" role="toolbar" aria-label="Active stream controls">
                <span style="display:flex; align-items:center; gap:6px; color:var(--accent-blue);">
                  <span class="status-dot ${this.isPaused ? 'pink' : 'green'}"></span>
                  ${this.isPaused ? 'Stream Paused' : 'Streaming response...'}
                </span>
                <div style="display:flex; gap:6px;">
                  <button id="pauseStreamBtn" class="btn btn-secondary" style="padding:2px 8px; font-size:10px;" type="button" aria-label="${this.isPaused ? 'Resume streaming output' : 'Pause streaming output'}">
                    ${this.isPaused ? '▶ Resume' : '⏸ Pause'}
                  </button>
                  <button id="stopStreamBtn" class="btn btn-secondary" style="padding:2px 8px; font-size:10px; border-color:var(--accent-pink); color:var(--accent-pink);" type="button" aria-label="Stop generation">
                    ⏹ Stop
                  </button>
                </div>
              </div>
            `
              : ''
          }

          <!-- Input Composer Row -->
          <div class="chat-input-row">
            <textarea id="chatInputText" class="chat-input-textarea" placeholder="Send turn to WhiskerTalk (Enter to send, Shift+Enter for newline)..." rows="1" aria-label="WhiskerTalk message input"></textarea>
            <button id="sendChatBtn" class="btn btn-accent" style="padding:8px 16px; font-size:12px; height:38px;" type="button" aria-label="Send message">
              Send
            </button>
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

    // Thread item selection
    document.querySelectorAll('.session-item').forEach((item) => {
      const select = () => {
        const id = item.getAttribute('data-session-id');
        this.selectSession(id);
      };
      item.addEventListener('click', select);
      item.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          select();
        }
      });
    });

    // Branch buttons
    document.querySelectorAll('.branch-btn').forEach((btn) => {
      btn.addEventListener('click', async (e) => {
        const turnIdx = Number(btn.getAttribute('data-turn-index'));
        await this.branchFromTurn(turnIdx);
      });
    });

    // Regenerate button
    const regenBtn = document.getElementById('regenerateBtn');
    if (regenBtn) {
      regenBtn.addEventListener('click', () => this.regenerateTurn());
    }

    // Stream controls (Stop / Pause)
    const stopBtn = document.getElementById('stopStreamBtn');
    if (stopBtn) {
      stopBtn.addEventListener('click', () => this.stopStreaming());
    }

    const pauseBtn = document.getElementById('pauseStreamBtn');
    if (pauseBtn) {
      pauseBtn.addEventListener('click', () => this.togglePauseStream());
    }

    // Code copy buttons
    document.querySelectorAll('.copy-code-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const pre = btn.closest('pre');
        const code = pre ? pre.querySelector('code') : null;
        if (code && typeof navigator !== 'undefined' && navigator.clipboard) {
          navigator.clipboard.writeText(code.textContent || '');
          btn.textContent = 'Copied!';
          setTimeout(() => { btn.textContent = 'Copy'; }, 2000);
        }
      });
    });

    // Input Composer Handling
    const sendBtn = document.getElementById('sendChatBtn');
    const inputEl = document.getElementById('chatInputText');

    const handleSend = async () => {
      if (inputEl && inputEl.value.trim() && !this.isStreaming) {
        const text = inputEl.value.trim();
        inputEl.value = '';
        await this.startStream(text);
      }
    };

    if (sendBtn) {
      sendBtn.addEventListener('click', handleSend);
    }

    if (inputEl) {
      inputEl.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
          e.preventDefault();
          handleSend();
        } else if (e.key === 'Escape' && this.isStreaming) {
          e.preventDefault();
          this.stopStreaming();
        }
      });
    }
  }
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    ChatViewController,
    StreamState,
    renderMarkdownAndKatex,
    formatLatexFallback,
    parseSseLine,
  };
}

if (typeof window !== 'undefined') {
  window.ChatViewController = ChatViewController;
  window.StreamState = StreamState;
  window.renderMarkdownAndKatex = renderMarkdownAndKatex;
}
