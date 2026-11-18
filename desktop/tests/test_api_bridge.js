const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');

const { ApiBridgeClient, registerApiIpc } = require('../src/main/api-bridge');

// Starts a recording HTTP server. Each reply is keyed by "METHOD path" (query stripped).
async function startRecorder(replies) {
  const seen = [];
  const server = http.createServer((req, res) => {
    let body = '';
    req.on('data', (chunk) => { body += chunk; });
    req.on('end', () => {
      const url = new URL(req.url, 'http://127.0.0.1');
      seen.push({
        method: req.method,
        path: url.pathname,
        query: url.searchParams,
        auth: req.headers.authorization,
        body: body ? JSON.parse(body) : null,
      });
      const key = `${req.method} ${url.pathname}`;
      res.setHeader('Content-Type', 'application/json');
      if (!(key in replies)) {
        res.statusCode = 404;
        res.end(JSON.stringify({ detail: `no stub for ${key}` }));
        return;
      }
      const reply = replies[key];
      res.statusCode = reply.status || 200;
      res.end(JSON.stringify(reply.json));
    });
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const baseUrl = `http://127.0.0.1:${server.address().port}`;
  return { seen, baseUrl, close: () => new Promise((resolve) => server.close(resolve)) };
}

test('chat route group: sessions and messages send the expected method, path and body', async () => {
  const rec = await startRecorder({
    'GET /api/v1/chat/sessions': { json: [{ session_id: 's1' }] },
    'POST /api/v1/chat/sessions': { status: 201, json: { session_id: 's2' } },
    'GET /api/v1/chat/sessions/s1': { json: { session_id: 's1' } },
    'DELETE /api/v1/chat/sessions/s1': { json: { status: 'deleted', session_id: 's1' } },
    'GET /api/v1/chat/sessions/s1/messages': { json: [{ content: 'hi' }] },
    'POST /api/v1/chat/sessions/s1/messages': { status: 201, json: { content: 'hi', tokens: 1 } },
  });
  const client = new ApiBridgeClient(rec.baseUrl, 'k');
  try {
    assert.equal((await client.listChatSessions())[0].session_id, 's1');
    assert.equal((await client.createChatSession({ title: 'T', model: 'm' })).session_id, 's2');
    assert.equal((await client.getChatSession('s1')).session_id, 's1');
    assert.equal((await client.deleteChatSession('s1')).status, 'deleted');
    assert.equal((await client.listChatMessages('s1'))[0].content, 'hi');
    assert.equal((await client.appendChatMessage('s1', { role: 'user', content: 'hi' })).tokens, 1);

    assert.deepEqual(rec.seen[1].body, { title: 'T', model: 'm' });
    assert.deepEqual(rec.seen[5].body, { role: 'user', content: 'hi' });
    assert.ok(rec.seen.every((r) => r.auth === 'Bearer k'));
  } finally {
    await rec.close();
  }
});

test('work Kanban route group: list with status filter, create, get and patch', async () => {
  const rec = await startRecorder({
    'GET /api/v1/work/tasks': { json: [{ card_id: 'c1', status: 'backlog' }] },
    'POST /api/v1/work/tasks': { status: 201, json: { card_id: 'c1' } },
    'GET /api/v1/work/tasks/c1': { json: { card_id: 'c1' } },
    'PATCH /api/v1/work/tasks/c1': { json: { card_id: 'c1', status: 'done' } },
    'POST /api/v1/work/voice-inbox/process': { status: 201, json: { card_id: 'v1', category: 'ideas_bin', is_pinned: true } },
  });
  const client = new ApiBridgeClient(rec.baseUrl, 'k');
  try {
    await client.listTasks('backlog');
    assert.equal(rec.seen[0].query.get('status_filter'), 'backlog');
    await client.listTasks();
    assert.equal(rec.seen[1].query.get('status_filter'), null);
    assert.equal((await client.createTask({ title: 'x' })).card_id, 'c1');
    assert.equal((await client.getTask('c1')).card_id, 'c1');
    assert.equal((await client.updateTask('c1', { status: 'done' })).status, 'done');
    assert.equal(rec.seen[4].method, 'PATCH');
    assert.deepEqual(rec.seen[4].body, { status: 'done' });
    const voiceCard = await client.processVoiceMemo({ audio_path: '/tmp/note.wav' });
    assert.equal(voiceCard.card_id, 'v1');
    assert.equal(voiceCard.category, 'ideas_bin');
  } finally {
    await rec.close();
  }
});

test('bubbled escalation route group: list, escalate, appeal and resolve', async () => {
  const rec = await startRecorder({
    'GET /api/v1/work/bubbled': { json: [{ query_id: 'q1', status: 'pending' }] },
    'POST /api/v1/work/bubbled': { status: 201, json: { query_id: 'q1' } },
    'POST /api/v1/work/bubbled/q1/appeal': { json: { query_id: 'q1' } },
    'POST /api/v1/work/bubbled/q1/resolve': { json: { query_id: 'q1', status: 'resolved' } },
  });
  const client = new ApiBridgeClient(rec.baseUrl, 'k');
  try {
    assert.equal((await client.listBubbled('pending'))[0].status, 'pending');
    assert.equal(rec.seen[0].query.get('status_filter'), 'pending');
    assert.equal((await client.escalateBubbled({ root_problem: 'p' })).query_id, 'q1');
    await client.appealBubbled('q1', { thought: 't' });
    assert.deepEqual(rec.seen[2].body, { thought: 't' });
    assert.equal((await client.resolveBubbled('q1', { resolution: 'r', status: 'resolved' })).status, 'resolved');
    assert.deepEqual(rec.seen[3].body, { resolution: 'r', status: 'resolved' });
  } finally {
    await rec.close();
  }
});

test('memory proposal route group: list defaults to quarantined, create and review', async () => {
  const rec = await startRecorder({
    'GET /api/v1/work/proposals': { json: [{ proposal_id: 'p1' }] },
    'POST /api/v1/work/proposals': { status: 201, json: { proposal_id: 'p1' } },
    'POST /api/v1/work/proposals/p1/review': { json: { proposal_id: 'p1', status: 'approved' } },
  });
  const client = new ApiBridgeClient(rec.baseUrl, 'k');
  try {
    await client.listProposals();
    assert.equal(rec.seen[0].query.get('status_filter'), 'quarantined');
    assert.equal((await client.createProposal({ source_chunk: 's', proposed_fact: 'f' })).proposal_id, 'p1');
    assert.equal((await client.reviewProposal('p1', { action: 'approve' })).status, 'approved');
    assert.deepEqual(rec.seen[2].body, { action: 'approve' });
  } finally {
    await rec.close();
  }
});

test('client review route group: list, create, get and purge-gated action', async () => {
  const rec = await startRecorder({
    'GET /api/v1/work/client-reviews': { json: [{ review_id: 'r1', status: 'open' }] },
    'POST /api/v1/work/client-reviews': { status: 201, json: { review_id: 'r1' } },
    'GET /api/v1/work/client-reviews/r1': { json: { review_id: 'r1' } },
    'POST /api/v1/work/client-reviews/r1/action': { json: { review_id: 'r1', status: 'resolved' } },
  });
  const client = new ApiBridgeClient(rec.baseUrl, 'k');
  try {
    assert.equal((await client.listClientReviews('open'))[0].review_id, 'r1');
    assert.equal(rec.seen[0].query.get('status_filter'), 'open');
    assert.equal((await client.createClientReview({ repo_name: 'placeholder' })).review_id, 'r1');
    assert.equal((await client.getClientReview('r1')).review_id, 'r1');
    const result = await client.actionClientReview('r1', { action: 'purge', confirmed: true });
    assert.equal(result.status, 'resolved');
    assert.deepEqual(rec.seen[3].body, { action: 'purge', confirmed: true });
  } finally {
    await rec.close();
  }
});

test('backup throttle route group: get and set send the mode in the body', async () => {
  const rec = await startRecorder({
    'GET /api/v1/backup/throttle': { json: { mode: 'on' } },
    'PUT /api/v1/backup/throttle': { json: { mode: 'pause' } },
  });
  const client = new ApiBridgeClient(rec.baseUrl, 'k');
  try {
    assert.equal((await client.getBackupThrottle()).mode, 'on');
    assert.equal((await client.setBackupThrottle('pause')).mode, 'pause');
    assert.deepEqual(rec.seen[1].body, { mode: 'pause' });
  } finally {
    await rec.close();
  }
});

test('clinical route group: mood, adherence, energy-sleep, appointments and review card routes', async () => {
  const rec = await startRecorder({
    'GET /api/v1/clinical/moods': { json: [{ log_id: 'm1', valence: 0.2 }] },
    'POST /api/v1/clinical/moods': { status: 201, json: { log_id: 'm1' } },
    'GET /api/v1/clinical/medications': { json: [{ name: 'Escitalopram' }] },
    'POST /api/v1/clinical/medications': { status: 201, json: { name: 'Escitalopram' } },
    'GET /api/v1/clinical/medications/logs': { json: [{ taken: true }] },
    'POST /api/v1/clinical/medications/logs': { status: 201, json: { taken: true } },
    'GET /api/v1/clinical/energy-sleep': { json: [{ sleep_hours: 8.0 }] },
    'POST /api/v1/clinical/energy-sleep': { status: 201, json: { sleep_hours: 8.0 } },
    'GET /api/v1/clinical/appointments': { json: [{ appointment_id: 'a1' }] },
    'POST /api/v1/clinical/appointments': { status: 201, json: { appointment_id: 'a1' } },
    'GET /api/v1/clinical/appointments/a1/pre-visit-status': { json: { in_pre_visit_window: true } },
    'POST /api/v1/clinical/appointments/a1/review-card': { status: 201, json: { card_id: 'rc1' } },
    'GET /api/v1/clinical/review-cards/rc1': { json: { card_id: 'rc1' } },
    'PATCH /api/v1/clinical/review-cards/rc1/fields/f1': { json: { card_id: 'rc1' } },
    'POST /api/v1/clinical/review-cards/rc1/fields/f1/redact': { json: { card_id: 'rc1' } },
    'PATCH /api/v1/clinical/review-cards/rc1/annotations': { json: { card_id: 'rc1' } },
    'POST /api/v1/clinical/review-cards/rc1/packet/latex': { json: { tex: '\\documentclass{article}' } },
  });
  const client = new ApiBridgeClient(rec.baseUrl, 'k');
  try {
    assert.equal((await client.listMoods())[0].valence, 0.2);
    assert.equal((await client.addMood({ valence: 0.2, arousal: 0.1 })).log_id, 'm1');
    assert.equal((await client.listMedications())[0].name, 'Escitalopram');
    assert.equal((await client.addMedication({ name: 'Escitalopram', dosage_amount: 10, dosage_unit: 'mg' })).name, 'Escitalopram');
    assert.equal((await client.listAdherenceLogs())[0].taken, true);
    assert.equal((await client.addAdherence({ medication_name: 'Escitalopram', taken: true })).taken, true);
    assert.equal((await client.listEnergySleep())[0].sleep_hours, 8.0);
    assert.equal((await client.addEnergySleep({ sleep_hours: 8.0 })).sleep_hours, 8.0);
    assert.equal((await client.listAppointments())[0].appointment_id, 'a1');
    assert.equal((await client.addAppointment({ clinician_name: 'Dr. Cruz', visit_date: '2026-11-25T10:00:00Z' })).appointment_id, 'a1');
    assert.equal((await client.getPreVisitStatus('a1')).in_pre_visit_window, true);
    assert.equal((await client.createReviewCard('a1')).card_id, 'rc1');
    assert.equal((await client.getReviewCard('rc1')).card_id, 'rc1');
    assert.equal((await client.editReviewCardField('rc1', 'f1', { new_value: 0.5 })).card_id, 'rc1');
    assert.equal((await client.redactReviewCardField('rc1', 'f1', { redact: true })).card_id, 'rc1');
    assert.equal((await client.annotateReviewCard('rc1', { annotations: 'note' })).card_id, 'rc1');
  } finally {
    await rec.close();
  }
});

test('error responses surface the FastAPI detail string as an Error message', async () => {
  const rec = await startRecorder({
    'GET /api/v1/chat/sessions/missing': { status: 404, json: { detail: "Chat session 'missing' not found" } },
  });
  const client = new ApiBridgeClient(rec.baseUrl, 'k');
  try {
    await assert.rejects(client.getChatSession('missing'), /Chat session 'missing' not found/);
  } finally {
    await rec.close();
  }
});

test('IPC handlers forward arguments to the client methods', async () => {
  const handlers = {};
  const calls = [];
  const fake = new Proxy({}, {
    get: (_, method) => (...args) => {
      calls.push([method, ...args]);
      return Promise.resolve({ ok: true });
    },
  });
  registerApiIpc({ handle: (channel, fn) => { handlers[channel] = fn; } }, fake);

  await handlers['whisker:api:work:tasks:update']({}, 'c1', { status: 'done' });
  await handlers['whisker:api:work:client-reviews:action']({}, 'r1', { action: 'hold' });
  await handlers['whisker:api:backup:throttle:set']({}, 'off');

  assert.deepEqual(calls, [
    ['updateTask', 'c1', { status: 'done' }],
    ['actionClientReview', 'r1', { action: 'hold' }],
    ['setBackupThrottle', 'off'],
  ]);
});

test('boundary route group: status GET, override POST and DELETE', async () => {
  const rec = await startRecorder({
    'GET /api/v1/system/boundary': { json: { system: 'P01', override_active: false } },
    'POST /api/v1/system/override': { json: { status: 'active', override_active: true } },
    'DELETE /api/v1/system/override': { json: { status: 'closed', override_active: false } },
  });
  const client = new ApiBridgeClient(rec.baseUrl, 'k');
  try {
    assert.equal((await client.getBoundaryStatus()).system, 'P01');
    assert.equal((await client.setBoundaryOverride()).override_active, true);
    assert.equal((await client.setBoundaryOverride(false)).status, 'closed');

    assert.deepEqual(
      rec.seen.map((s) => `${s.method} ${s.path}`),
      [
        'GET /api/v1/system/boundary',
        'POST /api/v1/system/override',
        'DELETE /api/v1/system/override',
      ],
    );
    assert.equal(rec.seen[0].auth, 'Bearer k');
  } finally {
    await rec.close();
  }
});

test('boundary IPC channels forward status reads and override toggles', async () => {
  const handlers = {};
  const calls = [];
  const fake = new Proxy({}, {
    get: (_, method) => (...args) => {
      calls.push([method, ...args]);
      return Promise.resolve({ ok: true });
    },
  });
  registerApiIpc({ handle: (channel, fn) => { handlers[channel] = fn; } }, fake, async () => true);

  await handlers['whisker:api:system:boundary:get']({});
  await handlers['whisker:api:system:boundary:override']({}, true);
  await handlers['whisker:api:system:boundary:override']({}, false);

  assert.deepEqual(calls, [
    ['getBoundaryStatus'],
    ['setBoundaryOverride', true],
    ['setBoundaryOverride', false],
  ]);
});

test('boundary override enable is refused without main-process confirmation', async () => {
  const handlers = {};
  const calls = [];
  const fake = new Proxy({}, {
    get: (_, method) => (...args) => {
      calls.push([method, ...args]);
      return Promise.resolve({ ok: true });
    },
  });
  registerApiIpc({ handle: (channel, fn) => { handlers[channel] = fn; } }, fake, async () => false);

  await assert.rejects(handlers['whisker:api:system:boundary:override']({}, true), /not confirmed/);
  assert.deepEqual(calls, [], 'no backend call when the user declines');

  // Disabling an override needs no confirmation.
  await handlers['whisker:api:system:boundary:override']({}, false);
  assert.deepEqual(calls, [['setBoundaryOverride', false]]);
});

test('every channel invoked by preload.js has a registered IPC handler', () => {
  const preload = fs.readFileSync(
    path.resolve(__dirname, '..', 'src', 'preload', 'preload.js'),
    'utf-8',
  );
  const invoked = [...preload.matchAll(/'(whisker:api:[^']+)'/g)].map((m) => m[1]);
  assert.ok(invoked.length >= 20, 'preload must expose the api channels');

  const registered = new Set();
  registerApiIpc({ handle: (channel) => registered.add(channel) });

  for (const channel of invoked) {
    assert.ok(registered.has(channel), `preload channel ${channel} must have an IPC handler`);
  }
});
