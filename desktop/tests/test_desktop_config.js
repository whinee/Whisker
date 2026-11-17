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

test('window-manager.js defines distinct WM_CLASS hints for i3wm', () => {
  const { WindowManager } = require('../src/main/window-manager');
  const wm = new WindowManager();
  const configs = wm.getWindowConfigs();

  assert.equal(configs.WhiskerWork.wmClass, 'WhiskerWork');
  assert.equal(configs.WhiskerWork.defaultWorkspace, 'WS 3');

  assert.equal(configs.WhiskerChat.wmClass, 'WhiskerChat');
  assert.equal(configs.WhiskerChat.defaultWorkspace, 'WS 1');

  assert.equal(configs.WhiskerCode.wmClass, 'WhiskerCode');
  assert.equal(configs.WhiskerCode.defaultWorkspace, 'WS 3');
});
