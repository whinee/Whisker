const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');

const { WindowManager } = require('../src/main/window-manager');
const { IdeServerManager } = require('../src/main/ide-server');
const { OrcaSupervisor } = require('../src/main/orca-supervisor');
const { getCommsServices, getDiscordCustomCss } = require('../src/main/comms-partition');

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

test('OrcaSupervisor generates supervision telemetry', () => {
  const supervisor = new OrcaSupervisor({ workspaceRoot: path.resolve(__dirname, '..', '..') });
  const status = supervisor.getStatus();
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
