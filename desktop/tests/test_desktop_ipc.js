const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');

const { WindowManager } = require('../src/main/window-manager');
const { IdeServerManager } = require('../src/main/ide-server');
const { OrcaSupervisor } = require('../src/main/orca-supervisor');
const { getCommsServices, getDiscordCustomCss } = require('../src/main/comms-partition');
const { ApiBridgeClient, registerApiIpc } = require('../src/main/api-bridge');
const http = require('node:http');

test('WindowManager lists windows correctly', () => {
  const wm = new WindowManager();
  const list = wm.listWindows();
  assert.ok(Array.isArray(list), 'Window list must be an array');
});

test('IdeServerManager initializes with correct bind port and environment inheritance', () => {
  const ide = new IdeServerManager({ port: 9888 });
  const status = ide.getStatus();
  assert.equal(status.port, 9888);
  assert.equal(status.host, '127.0.0.1');
  assert.ok(status.url.includes('127.0.0.1:9888'));

  // Test environment resolution
  const testWorkspace = path.resolve(__dirname, '..', '..');
  const env = ide.resolveEnvironment(testWorkspace);
  assert.ok(env.PATH, 'PATH must be defined in inherited environment');
  if (fs.existsSync(path.join(testWorkspace, '.venv'))) {
    assert.equal(env.VIRTUAL_ENV, path.join(testWorkspace, '.venv'));
  }
});

test('OrcaSupervisor generates supervision telemetry', async () => {
  const supervisor = new OrcaSupervisor({ workspaceRoot: path.resolve(__dirname, '..', '..') });
  const status = await supervisor.getStatus();
  assert.ok(status.timestamp, 'Timestamp must be present');
  assert.ok(Array.isArray(status.activeWorktrees), 'Active worktrees must be an array');
  assert.ok(Array.isArray(status.activeAgents), 'Active agents must be an array');
  assert.equal(status.telemetry.workspace, 'WS 3');
});

test('Comms partitions service registry and CSS accessor', () => {
  const services = getCommsServices();
  assert.equal(Object.keys(services).length, 5);
  const css = getDiscordCustomCss();
  assert.ok(css.length > 50);
});

test('ApiBridgeClient routes requests to mock FastAPI server correctly', async () => {
  const requests = [];
  const server = http.createServer((req, res) => {
    let body = '';
    req.on('data', (chunk) => { body += chunk; });
    req.on('end', () => {
      requests.push({ method: req.method, url: req.url, auth: req.headers.authorization, body: body ? JSON.parse(body) : null });
      res.setHeader('Content-Type', 'application/json');
      if (req.url === '/api/v1/backup/throttle' && req.method === 'GET') {
        res.end(JSON.stringify({ mode: 'on' }));
      } else if (req.url === '/api/v1/backup/throttle' && req.method === 'PUT') {
        res.end(JSON.stringify({ mode: 'off' }));
      } else if (req.url === '/api/v1/work/client-reviews' && req.method === 'GET') {
        res.end(JSON.stringify([{ review_id: 'rev-01', repo_name: 'test-repo', status: 'pending' }]));
      } else if (req.url === '/api/v1/work/client-reviews/rev-01/action' && req.method === 'POST') {
        res.end(JSON.stringify({ review_id: 'rev-01', status: 'resolved', last_action: 'extend' }));
      } else if (req.url === '/api/v1/proposals' && req.method === 'GET') {
        res.end(JSON.stringify([{
          filename: 'prop-001.md',
          stem: 'prop-001',
          content: '---\nsummary: Test Memory\nsources:\n  - 00.05/doc.md\nconfidence: 0.9\n---\nTest fact body',
          summary: 'Test Memory',
          source_citations: ['00.05/doc.md'],
          confidence: 0.9,
        }]));
      } else if (req.url === '/api/v1/proposals/prop-001.md' && req.method === 'GET') {
        res.end(JSON.stringify({
          filename: 'prop-001.md',
          stem: 'prop-001',
          content: 'Test fact body',
          summary: 'Test Memory',
          source_citations: ['00.05/doc.md'],
          confidence: 0.9,
        }));
      } else if (req.url === '/api/v1/proposals/prop-001.md/review' && req.method === 'POST') {
        res.end(JSON.stringify({
          filename: 'prop-001.md',
          action: 'approve',
          destination: '13 memory-logs/prop-001.md',
        }));
      } else {
        res.end(JSON.stringify({ status: 'ok' }));
      }
    });
  });

  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const port = server.address().port;
  const client = new ApiBridgeClient(`http://127.0.0.1:${port}`, 'desktop-test-key');

  try {
    const throttle = await client.getBackupThrottle();
    assert.ok(requests.length > 0);
    assert.equal(requests[0].auth, 'Bearer desktop-test-key');
    assert.equal(throttle.mode, 'on');

    const updatedThrottle = await client.setBackupThrottle('off');
    assert.equal(updatedThrottle.mode, 'off');

    const reviews = await client.listClientReviews();
    assert.equal(reviews.length, 1);
    assert.equal(reviews[0].repo_name, 'test-repo');

    const actionResult = await client.actionClientReview('rev-01', { action: 'extend', operator: 'Lyra' });
    assert.equal(actionResult.status, 'resolved');
    assert.equal(actionResult.last_action, 'extend');

    // Test REQ-MEM-03 proposal files endpoints
    const proposalFiles = await client.listProposalFiles();
    assert.equal(proposalFiles.length, 1);
    assert.equal(proposalFiles[0].filename, 'prop-001.md');
    assert.equal(proposalFiles[0].summary, 'Test Memory');
    assert.equal(proposalFiles[0].confidence, 0.9);

    const singleProposal = await client.getProposalFile('prop-001.md');
    assert.equal(singleProposal.filename, 'prop-001.md');

    const reviewRes = await client.reviewProposalFile('prop-001.md', {
      action: 'approve',
      operator: 'Lyra',
      reason: 'Approved via test',
    });
    assert.equal(reviewRes.action, 'approve');
    assert.equal(reviewRes.destination, '13 memory-logs/prop-001.md');
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
});

test('registerApiIpc registers all required IPC channels', () => {
  const registeredChannels = new Set();
  const mockIpcMain = {
    handle: (channel) => {
      registeredChannels.add(channel);
    },
  };

  registerApiIpc(mockIpcMain);

  const requiredChannels = [
    'whisker:api:chat:sessions:list',
    'whisker:api:chat:sessions:create',
    'whisker:api:chat:messages:list',
    'whisker:api:chat:messages:append',
    'whisker:api:work:tasks:list',
    'whisker:api:work:tasks:create',
    'whisker:api:work:tasks:update',
    'whisker:api:work:bubbled:list',
    'whisker:api:work:bubbled:create',
    'whisker:api:work:bubbled:resolve',
    'whisker:api:work:proposals:list',
    'whisker:api:work:proposals:review',
    'whisker:api:proposals:files:list',
    'whisker:api:proposals:files:get',
    'whisker:api:proposals:files:review',
    'whisker:api:work:client-reviews:list',
    'whisker:api:work:client-reviews:action',
    'whisker:api:backup:throttle:get',
    'whisker:api:backup:throttle:set',
  ];

  for (const channel of requiredChannels) {
    assert.ok(registeredChannels.has(channel), `Channel ${channel} must be registered`);
  }
});


test('webview policy allows only registered partitions and their service origins (R2-01)', () => {
  const { isAllowedWebview } = require('../src/main/webview-policy');
  const services = [
    { partition: 'persist:whisker-gmail', url: 'https://mail.google.com' },
    { partition: 'persist:whisker-music-ytm', url: 'https://music.youtube.com' },
  ];
  const ok = { partition: 'persist:whisker-gmail' };
  assert.equal(isAllowedWebview(ok, { src: 'https://mail.google.com/mail/u/0' }, services), true);
  assert.equal(isAllowedWebview(ok, { src: 'https://evil.example' }, services), false, 'foreign src refused');
  assert.equal(isAllowedWebview({ partition: 'persist:default' }, { src: 'https://mail.google.com' }, services), false, 'unknown partition refused');
  assert.equal(isAllowedWebview({}, { src: 'https://mail.google.com' }, services), false, 'default partition refused');
  assert.equal(isAllowedWebview(ok, { src: 'not a url' }, services), false, 'malformed src refused');
});
