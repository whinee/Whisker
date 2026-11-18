const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const { WorkViewController, escapeHtml } = require(
  path.resolve(__dirname, '..', 'src', 'renderer', 'scripts', 'work-view.js'),
);

// Container stub: the controller only reads `container` when it is not a string.
const stubContainer = () => ({ innerHTML: '' });

test('escapeHtml neutralises markup characters', () => {
  assert.equal(escapeHtml('<b>"x" & \'y\'</b>'), '&lt;b&gt;&quot;x&quot; &amp; &#39;y&#39;&lt;/b&gt;');
  assert.equal(escapeHtml(null), '');
  assert.equal(escapeHtml(undefined), '');
});

test('getTriageItems assigns energy tiers from priority, tier and keywords', () => {
  const wv = new WorkViewController(stubContainer(), { work: {}, backup: {} });
  wv.tasks = [
    { card_id: 'a', title: 'Design the sync protocol', status: 'backlog', priority: 'medium' },
    { card_id: 'b', title: 'Clean cache folder', status: 'backlog', priority: 'medium' },
    { card_id: 'c', title: 'Renew passport', status: 'blocked', priority: 'high' },
    { card_id: 'd', title: 'Reply to email', status: 'backlog', priority: 'medium', assigned_tier: 'tier_2' },
    { card_id: 'e', title: 'Shipped item', status: 'done', priority: 'high' },
  ];
  const items = wv.getTriageItems();
  const tierOf = (id) => items.find((i) => i.card_id === id).energyTier;

  assert.equal(tierOf('a'), 'high_dopamine');
  assert.equal(tierOf('b'), 'low_energy');
  assert.equal(tierOf('c'), 'high_dopamine');
  assert.equal(tierOf('d'), 'steady');
  assert.equal(items.some((i) => i.card_id === 'e'), false, 'done tasks are not triaged');
});

test('setThrottle forwards the mode through the bridge and updates state', async () => {
  const calls = [];
  const api = {
    backup: {
      setThrottle: async (mode) => {
        calls.push(mode);
        return { mode };
      },
    },
  };
  const wv = new WorkViewController(stubContainer(), api);
  await wv.setThrottle('pause');
  assert.deepEqual(calls, ['pause']);
  assert.equal(wv.backupThrottleMode, 'pause');
});

test('setThrottle without a bridge is a no-op', async () => {
  const wv = new WorkViewController(stubContainer(), null);
  wv.api = null;
  await wv.setThrottle('off');
  assert.equal(wv.backupThrottleMode, 'on');
});

test('render groups tasks into the five required Kanban columns', () => {
  const container = stubContainer();
  const wv = new WorkViewController(container, { work: {}, backup: {} });
  wv.tasks = [{ card_id: 'x', title: 'T', status: 'needs_review', priority: 'medium' }];
  wv.render();
  for (const label of ['Backlog', 'Blocked / Triage', 'Staged Proposals', 'In Execution', 'Verified Done']) {
    assert.ok(container.innerHTML.includes(label), `column "${label}" must render`);
  }
});

test('render shows the verbatim root problem without rephrasing or raw HTML', () => {
  const container = stubContainer();
  const wv = new WorkViewController(container, { work: {}, backup: {} });
  wv.bubbledQueries = [
    {
      query_id: 'abcdef1234',
      status: 'pending',
      root_problem: 'Why <script>x</script> & "y"?',
      options: [{ label: 'Keep', recommended: true }, { label: 'Drop', recommended: false }],
      appeal_thoughts: [{ agent: 'Layer 2', thought: 'Checked the ledger' }],
    },
  ];
  wv.render();
  assert.ok(container.innerHTML.includes('Why &lt;script&gt;x&lt;/script&gt; &amp; &quot;y&quot;?'));
  assert.ok(!container.innerHTML.includes('<script>x</script>'));
  assert.ok(container.innerHTML.includes('RECOMMENDED'));
  assert.ok(container.innerHTML.includes('Checked the ledger'));
});

test('render exposes keyboard-focusable cards and the throttle group', () => {
  const container = stubContainer();
  const wv = new WorkViewController(container, { work: {}, backup: {} });
  wv.tasks = [{ card_id: 'k', title: 'Card', status: 'backlog', priority: 'low' }];
  wv.render();
  assert.match(container.innerHTML, /class="kanban-item"\s+tabindex="0"/);
  assert.ok(container.innerHTML.includes('role="group" aria-label="Backup Governor Throttle Mode"'));
  assert.ok(container.innerHTML.includes('aria-pressed="true"'));
});

test('Ideas Bin cards render in the pinned shelf and not in a Kanban column', () => {
  const container = stubContainer();
  const wv = new WorkViewController(container, { work: {}, backup: {} });
  wv.tasks = [
    { card_id: 'idea1', title: 'Voice idea alpha', description: 'Source: memo.md', status: 'backlog', priority: 'medium', category: 'ideas_bin', is_pinned: true, created_at: '2026-11-18T09:00:00+00:00' },
    { card_id: 'idea2', title: 'Legacy pinned beta', status: 'backlog', priority: 'medium', pinned: true },
    { card_id: 'plain', title: 'Plain backlog gamma', status: 'backlog', priority: 'medium' },
  ];
  wv.render();
  const html = container.innerHTML;
  const shelfStart = html.indexOf('Ideas Bin (pinned voice memos)');
  assert.ok(shelfStart >= 0, 'pinned shelf must render');
  const shelf = html.slice(shelfStart, html.indexOf('5-Column Supervision Kanban'));
  assert.ok(shelf.includes('Voice idea alpha'), 'category ideas_bin card in shelf');
  assert.ok(shelf.includes('Legacy pinned beta'), 'pinned === true card in shelf');
  assert.ok(!shelf.includes('Plain backlog gamma'), 'unpinned card stays out of shelf');
  assert.ok(shelf.includes('2 Pinned'));
  assert.ok(shelf.includes('Captured: 2026-11-18T09:00:00+00:00'), 'timestamp shown');
  assert.ok(shelf.includes('Source: memo.md'), 'source path shown');
  assert.ok(shelf.includes('ideas-bin-unpin-btn'), 'convert button rendered');
  const kanban = html.slice(html.indexOf('5-Column Supervision Kanban'));
  assert.ok(!kanban.includes('Voice idea alpha'), 'pinned card not duplicated in Kanban');
  assert.ok(kanban.includes('Plain backlog gamma'));
});

test('boundary banner renders with the authorization button only when gated', () => {
  const container = stubContainer();
  const wv = new WorkViewController(container, { work: {}, backup: {} });
  wv.render();
  assert.ok(!container.innerHTML.includes('Tri-System Boundary Gated'), 'hidden by default');

  wv.noteApiError(new Error('{"detail":"BOUNDARY WARNING: P01 is accessing K11 data. Cross-system access is refused without override_until_session_close."}'));
  wv.render();
  const html = container.innerHTML;
  assert.ok(html.includes('Tri-System Boundary Gated: Cross-system access between P01/K11/R41 requires session override.'));
  assert.ok(html.includes('id="boundaryAuthorizeBtn"'));
  assert.ok(html.includes('Authorize Session Override'));
  assert.ok(html.includes('id="boundaryDismissBtn"'));
});

test('authorizing the boundary override calls the bridge and clears the banner', async () => {
  const calls = [];
  const api = {
    system: { setBoundaryOverride: async (active) => { calls.push(active); return { override_active: true }; } },
    work: { listTasks: async () => [] },
  };
  const wv = new WorkViewController(stubContainer(), api);
  wv.boundaryGated = true;
  await wv.authorizeBoundaryOverride();
  assert.deepEqual(calls, [true]);
  assert.equal(wv.boundaryGated, false);
});

test('dismissing the boundary banner hides it until the next 403', () => {
  const container = stubContainer();
  const wv = new WorkViewController(container, null);
  wv.boundaryGated = true;
  wv.dismissBoundaryBanner();
  assert.ok(!container.innerHTML.includes('Tri-System Boundary Gated'));
  wv.noteApiError(new Error('HTTP 403 Forbidden override_until_session_close'));
  assert.equal(wv.boundaryBannerDismissed, false);
  assert.equal(wv.boundaryGated, true);
});

test('non-boundary errors do not trigger the boundary banner', () => {
  const wv = new WorkViewController(stubContainer(), null);
  wv.noteApiError(new Error('HTTP 500 Internal Server Error'));
  assert.equal(wv.boundaryGated, false);
});
