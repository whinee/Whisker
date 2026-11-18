const { app, dialog, ipcMain } = require('electron');
const path = require('node:path');
const { WindowManager } = require('./window-manager');
const { setupCommsPartitions, getCommsServices, getDiscordCustomCss } = require('./comms-partition');
const { setupMusicPartitions, getMusicServices } = require('./music-partition');
const { IdeServerManager } = require('./ide-server');
const { OrcaSupervisor } = require('./orca-supervisor');
const { registerApiIpc } = require('./api-bridge');
const { isAllowedWebview } = require('./webview-policy');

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

  // Security containment for embedded webviews and renderer windows (DT-05)
  app.on('web-contents-created', (event, contents) => {
    contents.on('will-attach-webview', (wvEvent, webPreferences, params) => {
      // Only registered comms/music partitions and their service origins may attach (R2-01)
      const services = [...Object.values(getCommsServices()), ...Object.values(getMusicServices())];
      if (!isAllowedWebview(webPreferences, params, services)) {
        wvEvent.preventDefault();
        return;
      }

      // Strip potentially malicious preloads and enforce strict process isolation
      delete webPreferences.preload;
      delete webPreferences.preloadURL;
      webPreferences.nodeIntegration = false;
      webPreferences.nodeIntegrationInSubFrames = false;
      webPreferences.contextIsolation = true;
      webPreferences.sandbox = true;
      webPreferences.webSecurity = true;
      webPreferences.allowRunningInsecureContent = false;
    });

    // Prevent rogue navigation to non-HTTP/HTTPS URLs
    contents.on('will-navigate', (navEvent, navigationUrl) => {
      try {
        const parsed = new URL(navigationUrl);
        if (!['http:', 'https:', 'file:'].includes(parsed.protocol)) {
          navEvent.preventDefault();
        }
      } catch (_) {
        navEvent.preventDefault();
      }
    });

    // Deny unauthorized new window creation
    contents.setWindowOpenHandler(({ url }) => {
      try {
        const parsed = new URL(url);
        if (['http:', 'https:'].includes(parsed.protocol)) {
          return { action: 'allow' };
        }
      } catch (_) {}
      return { action: 'deny' };
    });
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
// Boundary override requires a native confirmation dialog owned by the main process (R2-03).
registerApiIpc(ipcMain, undefined, async () => {
  const { response } = await dialog.showMessageBox({
    type: 'warning',
    buttons: ['Cancel', 'Authorize Session Override'],
    defaultId: 0,
    cancelId: 0,
    message: 'Authorize a tri-system boundary override for this session?',
    detail: 'Cross-system access between P01, K11 and R41 stays open until the session closes.',
  });
  return response === 1;
});

