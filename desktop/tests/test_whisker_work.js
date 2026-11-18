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
