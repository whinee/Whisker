const { app, ipcMain } = require('electron');
const path = require('node:path');
const { WindowManager } = require('./window-manager');
const { setupCommsPartitions, getCommsServices, getDiscordCustomCss } = require('./comms-partition');
const { setupMusicPartitions, getMusicServices } = require('./music-partition');
const { IdeServerManager } = require('./ide-server');
const { OrcaSupervisor } = require('./orca-supervisor');
const { registerApiIpc } = require('./api-bridge');

// Configure Castlabs Electron Widevine DRM switches before app ready
app.commandLine.appendSwitch('no-verify-widevine-cdm');
app.commandLine.appendSwitch('enable-features', 'WidevineCdm');
app.commandLine.appendSwitch('autoplay-policy', 'no-user-gesture-required');

if (process.env.WIDEVINE_CDM_PATH) {
  app.commandLine.appendSwitch('widevine-cdm-path', process.env.WIDEVINE_CDM_PATH);
}
if (process.env.WIDEVINE_CDM_VERSION) {
  app.commandLine.appendSwitch('widevine-cdm-version', process.env.WIDEVINE_CDM_VERSION);
}

// Single instance lock
const gotTheLock = app.requestSingleInstanceLock();
if (!gotTheLock) {
  app.quit();
}

const windowManager = new WindowManager();
const ideServer = new IdeServerManager();
const orcaSupervisor = new OrcaSupervisor();

/**
 * Parses startup arguments to determine launch mode and WM_CLASS routing.
 */
function parseStartupArgs() {
  const args = process.argv.slice(1);
  let mode = 'split-horizontal';
  let windowType = null;

  for (const arg of args) {
    if (arg.startsWith('--mode=')) {
      mode = arg.split('=')[1];
    } else if (arg.startsWith('--window-type=')) {
      windowType = arg.split('=')[1];
    } else if (arg.startsWith('--class=')) {
      windowType = arg.split('=')[1];
    }
  }

  return { mode, windowType };
}

app.whenReady().then(() => {
  // Setup isolated persist sessions for Discord, Messenger, Telegram, Gmail, ProtonMail
  setupCommsPartitions();
  setupMusicPartitions();

  const { mode, windowType } = parseStartupArgs();

  if (windowType && ['WhiskerWork', 'WhiskerChat', 'WhiskerCode', 'WhiskerMusic'].includes(windowType)) {
    windowManager.spawnWindow(windowType);
  } else {
    windowManager.createMainWindow(mode);
  }

  app.on('activate', () => {
    if (windowManager.listWindows().length === 0) {
      windowManager.createMainWindow();
    }
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    ideServer.stop();
    app.quit();
  }
});

// Castlabs Electron Widevine readiness hook
if (typeof app.on === 'function') {
  app.on('widevine-ready', (version, lastVersion) => {
    console.log(`[WhiskerDesktop] Widevine DRM verified ready: ${version} (previous: ${lastVersion || 'none'})`);
  });
}

// --- IPC Registration ---

ipcMain.handle('whisker:windows:spawn', (event, type) => {
  const win = windowManager.spawnWindow(type);
  return { success: Boolean(win), type };
});

ipcMain.handle('whisker:windows:list', () => {
  return windowManager.listWindows();
});

ipcMain.handle('whisker:ide:status', () => {
  return ideServer.getStatus();
});

ipcMain.handle('whisker:ide:start', async (event, workspacePath) => {
  return await ideServer.start(workspacePath);
});

ipcMain.handle('whisker:ide:stop', () => {
  return ideServer.stop();
});

ipcMain.handle('whisker:orca:status', () => {
  return orcaSupervisor.getStatus();
});

ipcMain.handle('whisker:comms:services', () => {
  return getCommsServices();
});

ipcMain.handle('whisker:comms:custom-css', () => {
  return getDiscordCustomCss();
});

ipcMain.handle('whisker:music:services', () => {
  return getMusicServices();
});

// Register FastAPI Core API (/api/v1/) Bridge IPC Handlers
registerApiIpc(ipcMain);

