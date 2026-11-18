/**
 * Node.js tests for WhiskerTalk renderer logic (desktop/src/renderer/scripts/chat-view.js).
 * Tests SSE streaming parsing, failover status pill, turn branching,
 * Markdown & KaTeX mathematics rendering, and M3 tokens / accessibility.
 */

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const {
  ChatViewController,
  renderMarkdownAndKatex,
  formatLatexFallback,
  parseSseLine,
} = require('../src/renderer/scripts/chat-view');

test('parseSseLine parses standard SSE json data lines', () => {
  assert.equal(parseSseLine(''), null);
  assert.equal(parseSseLine('event: message'), null);
  assert.equal(parseSseLine('data: invalid-json'), null);

  const startEv = parseSseLine('data: {"type":"start","model":"lyra-claude-premium"}');
  assert.deepEqual(startEv, { type: 'start', model: 'lyra-claude-premium' });

  const tokenEv = parseSseLine('data: {"type":"token","text":"Hello world"}');
  assert.deepEqual(tokenEv, { type: 'token', text: 'Hello world' });

  const failoverEv = parseSseLine('data: {"type":"failover","from":"lyra-claude-premium","to":"lyra-gemini-premium","reason":"429"}');
  assert.deepEqual(failoverEv, {
    type: 'failover',
    from: 'lyra-claude-premium',
    to: 'lyra-gemini-premium',
    reason: '429',
  });
});

test('renderMarkdownAndKatex formats markdown typography safely', () => {
  const md = '# WhiskerTalk Header\n\nThis is **bold** and *italic*.\n\n> A thoughtful quote.\n\n- item one\n- item two\n\nInline `code_snippet` here.';
  const html = renderMarkdownAndKatex(md);

  assert.ok(html.includes('<h1>WhiskerTalk Header</h1>'));
  assert.ok(html.includes('<strong>bold</strong>'));
  assert.ok(html.includes('<em>italic</em>'));
  assert.ok(html.includes('<blockquote>A thoughtful quote.</blockquote>'));
  assert.ok(html.includes('<li>item one</li>'));
  assert.ok(html.includes('<li>item two</li>'));
  assert.ok(html.includes('<code class="inline-code">code_snippet</code>'));
});

test('renderMarkdownAndKatex formats code blocks with language and copy button', () => {
  const codeBlock = '```python\ndef hello():\n    return "world"\n```';
  const html = renderMarkdownAndKatex(codeBlock);

  assert.ok(html.includes('pre class="code-block"'));
  assert.ok(html.includes('class="code-lang">python</span>'));
  assert.ok(html.includes('Copy'));
  assert.ok(html.includes('def hello():'));
});

test('renderMarkdownAndKatex formats inline and block KaTeX math formulas', () => {
  const mathText = 'Calculus: $E = mc^2$ and block equation:\n\n$$\\frac{a}{b} + \\sqrt{x}$$';
  const html = renderMarkdownAndKatex(mathText);

  // Inline math
  assert.ok(html.includes('class="katex-inline katex-math"'));
  assert.ok(html.includes('role="math"'));
  assert.ok(html.includes('mc<sup>2</sup>'));

  // Block math
  assert.ok(html.includes('class="katex-display katex-math"'));
  assert.ok(html.includes('class="katex-frac"'));
  assert.ok(html.includes('class="katex-num">a</span>'));
  assert.ok(html.includes('class="katex-denom">b</span>'));
  assert.ok(html.includes('class="katex-sqrt"'));
});

test('formatLatexFallback converts Greek and mathematical operators', () => {
  const out = formatLatexFallback('\\alpha + \\beta \\le \\gamma \\to \\infty', false);
  assert.ok(out.includes('α + β ≤ γ → ∞'));
  assert.ok(out.includes('class="katex-inline katex-math"'));
});

test('model-routing status pill updates on failover from lyra-claude-premium to lyra-gemini-premium', () => {
  const controller = new ChatViewController(null);
  assert.equal(controller.activeModel, 'lyra-claude-premium');
  assert.equal(controller.failoverStatus, null);

  // Start event
  controller.handleSseEvent({ type: 'start', model: 'lyra-claude-premium' }, 0);
  assert.equal(controller.activeModel, 'lyra-claude-premium');

  // Circuit breaker failover event on 429 rate limit
  controller.handleSseEvent({
    type: 'failover',
    from: 'lyra-claude-premium',
    to: 'lyra-gemini-premium',
    reason: '429',
  }, 0);

  assert.equal(controller.activeModel, 'lyra-gemini-premium');
  assert.deepEqual(controller.failoverStatus, {
    from: 'lyra-claude-premium',
    to: 'lyra-gemini-premium',
    reason: '429',
  });
});

test('turn branching forks conversation up to selected turn into a new session', async () => {
  const createdSessions = [];
  const sessionMessages = new Map();

  const mockApi = {
    chat: {
      async listSessions() {
        return createdSessions;
      },
      async createSession(payload) {
        const s = { session_id: `sess-${createdSessions.length + 1}`, ...payload };
        createdSessions.push(s);
        sessionMessages.set(s.session_id, []);
        return s;
      },
      async listMessages(sessionId) {
        return sessionMessages.get(sessionId) || [];
      },
      async appendMessage(sessionId, payload) {
        const msg = { message_id: `msg-${Math.random()}`, sessionId, ...payload };
        const list = sessionMessages.get(sessionId) || [];
        list.push(msg);
        sessionMessages.set(sessionId, list);
        return msg;
      },
    },
  };

  const controller = new ChatViewController(null, { api: mockApi });
  const rootSession = await controller.createNewSession('Original Thread');
  assert.ok(rootSession);

  // Add 3 turns to root session
  controller.messages = [
    { role: 'user', content: 'Turn 1 User' },
    { role: 'assistant', content: 'Turn 1 Assistant' },
    { role: 'user', content: 'Turn 2 User' },
    { role: 'assistant', content: 'Turn 2 Assistant' },
  ];

  // Branch at turn index 1 (Turn 1 Assistant)
  const branchedSession = await controller.branchFromTurn(1);
  assert.ok(branchedSession);
  assert.ok(branchedSession.title.includes('Branch:'));
  assert.ok(branchedSession.title.includes('Turn 2'));

  // Verify only 2 messages (index 0 and 1) were copied to new branch
  const branchedMessages = sessionMessages.get(branchedSession.session_id);
  assert.equal(branchedMessages.length, 2);
  assert.equal(branchedMessages[0].content, 'Turn 1 User');
  assert.equal(branchedMessages[1].content, 'Turn 1 Assistant');
  assert.equal(controller.activeSessionId, branchedSession.session_id);
});

test('streaming controls pause, resume, and stop state transitions', () => {
  const controller = new ChatViewController(null);
  controller.isStreaming = true;
  controller.isPaused = false;
  controller.streamBuffer = 'Partial model reply';

  // Pause
  controller.togglePauseStream();
  assert.equal(controller.isPaused, true);

  // Resume
  controller.togglePauseStream();
  assert.equal(controller.isPaused, false);

  // Stop
  let aborted = false;
  controller.abortController = {
    abort() { aborted = true; },
  };
  controller.stopStreaming();
  assert.equal(aborted, true);
  assert.equal(controller.isStreaming, false);
});

test('M3 design tokens and WCAG AA contrast colors are present in stylesheet', () => {
  const tokensPath = path.resolve(__dirname, '..', 'src', 'renderer', 'styles', 'tokens.css');
  const layoutPath = path.resolve(__dirname, '..', 'src', 'renderer', 'styles', 'layout.css');

  const tokensCss = fs.readFileSync(tokensPath, 'utf-8');
  const layoutCss = fs.readFileSync(layoutPath, 'utf-8');

  // Verify the 4 exact required M3 tokens
  assert.ok(tokensCss.includes('#191a28'), 'Must include #191a28 surface token');
  assert.ok(tokensCss.includes('#ae89ff'), 'Must include #ae89ff lavender token');
  assert.ok(tokensCss.includes('#fd7da6'), 'Must include #fd7da6 pink token');
  assert.ok(tokensCss.includes('#75beff'), 'Must include #75beff blue token');

  // Verify layout styling uses M3 tokens and model routing pill
  assert.ok(layoutCss.includes('.model-routing-pill'), 'Must style model-routing-pill');
  assert.ok(layoutCss.includes('failover'), 'Must define failover pill style');
  assert.ok(layoutCss.includes('#191a28') || layoutCss.includes('var(--surface)'), 'Must reference #191a28');
  assert.ok(layoutCss.includes('outline: 2px solid var(--accent-lavender)'), 'Must define accessible focus-visible outline');
});
