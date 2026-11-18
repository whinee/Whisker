const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const DESKTOP_DIR = path.resolve(__dirname, '..');

test('package.json conforms to Castlabs Electron configuration', () => {
  const pkgPath = path.join(DESKTOP_DIR, 'package.json');
  assert.ok(fs.existsSync(pkgPath), 'package.json must exist');
  const pkg = JSON.parse(fs.readFileSync(pkgPath, 'utf-8'));
  assert.equal(pkg.name, 'whisker-desktop');
  assert.equal(pkg.main, 'src/main/main.js');
  assert.ok(pkg.devDependencies && pkg.devDependencies.electron, 'electron dependency must be present');
});

test('.npmrc configures Castlabs Electron Widevine download mirror', () => {
  const npmrcPath = path.join(DESKTOP_DIR, '.npmrc');
  assert.ok(fs.existsSync(npmrcPath), '.npmrc must exist');
  const content = fs.readFileSync(npmrcPath, 'utf-8');
  assert.ok(content.includes('castlabs/electron-releases'), 'Must target castlabs release mirror');
  assert.ok(content.includes('electron_mirror='), 'Must define electron_mirror');
});

test('main.js registers Widevine CDM switches', () => {
  const mainPath = path.join(DESKTOP_DIR, 'src', 'main', 'main.js');
  const content = fs.readFileSync(mainPath, 'utf-8');
  assert.ok(content.includes('no-verify-widevine-cdm'), 'Must append no-verify-widevine-cdm switch');
  assert.ok(content.includes('WidevineCdm'), 'Must append WidevineCdm feature flag');
});

test('comms-partition.js configures isolated persist partitions for all 5 services', () => {
  const { COMMS_SERVICES, DISCORD_CUSTOM_CSS } = require('../src/main/comms-partition');
  const expectedServices = ['discord', 'messenger', 'telegram', 'gmail', 'protonmail'];
  for (const svc of expectedServices) {
    assert.ok(COMMS_SERVICES[svc], `Service ${svc} must be defined`);
    assert.ok(COMMS_SERVICES[svc].partition.startsWith('persist:'), `Service ${svc} partition must be persistent`);
  }

  // Verify Lyra aesthetic hex codes in Discord injected stylesheet
  assert.ok(DISCORD_CUSTOM_CSS.includes('#191a28'), 'Must include canvas blurple #191a28');
  assert.ok(DISCORD_CUSTOM_CSS.includes('#ae89ff'), 'Must include lavender #ae89ff');
  assert.ok(DISCORD_CUSTOM_CSS.includes('#fd7da6'), 'Must include pink #fd7da6');
  assert.ok(DISCORD_CUSTOM_CSS.includes('#75beff'), 'Must include baby blue #75beff');
});

test('comms partitions use exact whisker-<service> names and are unique', () => {
  const { COMMS_SERVICES } = require('../src/main/comms-partition');
  const partitions = Object.values(COMMS_SERVICES).map((svc) => svc.partition);
  for (const [key, svc] of Object.entries(COMMS_SERVICES)) {
    assert.equal(svc.partition, `persist:whisker-${key}`, `Service ${key} must use persist:whisker-${key}`);
  }
  assert.equal(new Set(partitions).size, partitions.length, 'Each service must have its own partition');
});

test('window-manager.js defines distinct WM_CLASS hints for i3wm', () => {
  const { WindowManager } = require('../src/main/window-manager');
  const wm = new WindowManager();
  const configs = wm.getWindowConfigs();

  assert.equal(configs.WhiskerWork.wmClass, 'whisker-work');
  assert.equal(configs.WhiskerWork.defaultWorkspace, 'WS 3');

  assert.equal(configs.WhiskerChat.wmClass, 'whisker-talk');
  assert.equal(configs.WhiskerChat.defaultWorkspace, 'WS 1');

  assert.equal(configs.WhiskerMusic.wmClass, 'whisker-music');
  assert.equal(configs.WhiskerMusic.defaultWorkspace, 'WS 8');

  assert.equal(configs.WhiskerCode.wmClass, 'WhiskerCode');
  assert.equal(configs.WhiskerCode.defaultWorkspace, 'WS 3');

  const classes = ['WhiskerWork', 'WhiskerChat', 'WhiskerMusic'].map((k) => configs[k].wmClass);
  assert.equal(new Set(classes).size, classes.length, 'WM_CLASS hints must be unique');
});

test('comms services expose per-service CSS and the Discord override is kept', () => {
  const { getCommsServices, SERVICE_CSS, DISCORD_CUSTOM_CSS, PASTEL_BASE_CSS } = require('../src/main/comms-partition');
  const services = getCommsServices();
  for (const key of ['discord', 'messenger', 'telegram', 'gmail', 'protonmail']) {
    assert.ok(services[key].css, `Service ${key} must have injected CSS`);
    assert.equal(services[key].css, SERVICE_CSS[key]);
  }
  assert.equal(SERVICE_CSS.discord, DISCORD_CUSTOM_CSS);
  assert.equal(SERVICE_CSS.gmail, PASTEL_BASE_CSS);
  assert.ok(PASTEL_BASE_CSS.includes('#191a28'), 'Pastel base must use the blurple canvas');
});

test('index.html references all required view controllers and containers', () => {
  const indexPath = path.join(DESKTOP_DIR, 'src', 'renderer', 'index.html');
  assert.ok(fs.existsSync(indexPath), 'index.html must exist');
  const html = fs.readFileSync(indexPath, 'utf-8');

  // Verify scripts
  assert.ok(html.includes('scripts/work-view.js'), 'Must include work-view.js');
  assert.ok(html.includes('scripts/chat-view.js'), 'Must include chat-view.js');
  assert.ok(html.includes('scripts/orca-view.js'), 'Must include orca-view.js');
  assert.ok(html.includes('scripts/ide-view.js'), 'Must include ide-view.js');
  assert.ok(html.includes('scripts/comms-view.js'), 'Must include comms-view.js');
  assert.ok(html.includes('scripts/app.js'), 'Must include app.js');

  // Verify DOM containers
  assert.ok(html.includes('id="whiskerWorkContainer"'), 'Must define whiskerWorkContainer');
  assert.ok(html.includes('id="whiskerTalkContainer"'), 'Must define whiskerTalkContainer');
  assert.ok(html.includes('id="whiskerCodeContainer"'), 'Must define whiskerCodeContainer');
  assert.ok(html.includes('id="whiskerChatContainer"'), 'Must define whiskerChatContainer');
});

test('preload.js and api-bridge.js export complete API bridge contract', () => {
  const preloadPath = path.join(DESKTOP_DIR, 'src', 'preload', 'preload.js');
  const content = fs.readFileSync(preloadPath, 'utf-8');
  assert.ok(content.includes('whisker:api:chat:sessions:list'));
  assert.ok(content.includes('whisker:api:work:tasks:list'));
  assert.ok(content.includes('whisker:api:work:bubbled:list'));
  assert.ok(content.includes('whisker:api:work:proposals:list'));
  assert.ok(content.includes('whisker:api:work:client-reviews:list'));
  assert.ok(content.includes('whisker:api:backup:throttle:get'));
  assert.ok(content.includes('whisker:api:backup:throttle:set'));

  const { ApiBridgeClient, registerApiIpc } = require('../src/main/api-bridge');
  assert.equal(typeof ApiBridgeClient, 'function');
  assert.equal(typeof registerApiIpc, 'function');
});


test('Discord CSP relaxation touches style directives only (R2-02)', () => {
  const { relaxStyleSrc } = require('../src/main/comms-partition');
  const withStyle = relaxStyleSrc("default-src 'self'; script-src 'self'; style-src 'self'");
  assert.ok(withStyle.includes("style-src 'self' 'unsafe-inline'"));
  assert.ok(withStyle.includes("default-src 'self'; script-src 'self'"), 'default-src and script-src unchanged');

  const noStyle = relaxStyleSrc("default-src 'self'; script-src 'self'");
  assert.ok(!/default-src[^;]*'unsafe-inline'/.test(noStyle), "default-src must not gain 'unsafe-inline'");
  assert.ok(!/script-src[^;]*'unsafe-inline'/.test(noStyle), "script-src must not gain 'unsafe-inline'");
  assert.ok(noStyle.includes("style-src 'self' 'unsafe-inline'"), 'style fallback relaxed');
});

test('tooltip WM_CLASS hints match the window config (R2-06)', () => {
  const html = fs.readFileSync(path.join(DESKTOP_DIR, 'src', 'renderer', 'index.html'), 'utf-8');
  const { WindowManager } = require('../src/main/window-manager');
  const configs = new WindowManager().getWindowConfigs();
  for (const [id, cls] of [['spawnWorkBtn', configs.WhiskerWork.wmClass], ['spawnChatBtn', configs.WhiskerChat.wmClass]]) {
    const m = html.match(new RegExp(`id="${id}"[^>]*title="([^"]*)"`));
    assert.ok(m && m[1].includes(`WM_CLASS=${cls}`), `${id} tooltip must name WM_CLASS=${cls}`);
  }
});

test('renderMarkdownAndKatex strips NUL bytes so placeholders cannot be forged (R2-08)', () => {
  const { renderMarkdownAndKatex } = require('../src/renderer/scripts/chat-view');
  const out = renderMarkdownAndKatex('a\x00KATEX_INLINE_0\x00 b');
  assert.ok(out.includes('aKATEX_INLINE_0 b'), `got: ${out}`);
  assert.ok(!out.includes('katex-math'), 'no math span forged');
});
