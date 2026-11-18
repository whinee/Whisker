const path = require('node:path');

let electron;
try {
  electron = require('electron');
} catch (_) {
  electron = {
    app: {
      getName: () => 'WhiskerDesktop',
      setName: () => {},
    },
    BrowserWindow: class MockBrowserWindow {
      constructor(opts = {}) {
        this.opts = opts;
        this.title = opts.title || '';
        this.bounds = { width: opts.width || 800, height: opts.height || 600 };
        this._destroyed = false;
      }
      loadFile() {}
      getTitle() { return this.title; }
      getBounds() { return this.bounds; }
      isFocused() { return false; }
      isDestroyed() { return this._destroyed; }
      focus() {}
      close() { this._destroyed = true; }
      on() {}
    },
  };
}

const { BrowserWindow, app } = electron;

/**
 * WindowManager handles in-app split-screen layout state and native multi-window spawning
 * with explicit X11 WM_CLASS hints configured for i3wm workspace assignment.
 */
class WindowManager {
  constructor() {
    this.windows = new Map();
    this.primaryWindow = null;
    this.preloadPath = path.join(__dirname, '..', 'preload', 'preload.js');
  }

  /**
   * Returns window configuration specifications for i3wm targets.
   * Distinct WM_CLASS names allow i3wm to route windows to designated workspaces:
   * WS 1 -> WhiskerChat (Unified Comms & Discord)
   * WS 3 -> WhiskerWork (Kanban & Orca Supervision) and WhiskerCode (Embedded IDE)
   */
  getWindowConfigs() {
    return {
      WhiskerWork: {
        title: 'WhiskerWork - Operational Supervision',
        wmClass: 'whisker-work',
        defaultWorkspace: 'WS 3',
        width: 1440,
        height: 900,
        minWidth: 800,
        minHeight: 600,
      },
      WhiskerChat: {
        title: 'WhiskerTalk - Unified Communications',
        wmClass: 'whisker-talk',
        defaultWorkspace: 'WS 1',
        width: 1200,
        height: 800,
        minWidth: 600,
        minHeight: 500,
      },
      WhiskerMusic: {
        title: 'WhiskerMusic - Library and Playback',
        wmClass: 'whisker-music',
        defaultWorkspace: 'WS 8',
        width: 1100,
        height: 720,
        minWidth: 640,
        minHeight: 480,
      },
      WhiskerCode: {
        title: 'WhiskerCode - Embedded IDE Workbench',
        wmClass: 'WhiskerCode',
        defaultWorkspace: 'WS 3',
        width: 1600,
        height: 1000,
        minWidth: 900,
        minHeight: 700,
      },
      WhiskerDesktop: {
        title: 'WhiskerDesktop - Cyberdeck Shell',
        wmClass: 'WhiskerDesktop',
        defaultWorkspace: 'WS 3',
        width: 1680,
        height: 1050,
        minWidth: 960,
        minHeight: 640,
      },
    };
  }

  /**
   * Creates or activates the primary consolidated application window with split-screen capability.
   */
  createMainWindow(initialMode = 'split-horizontal') {
    if (this.primaryWindow && !this.primaryWindow.isDestroyed()) {
      this.primaryWindow.focus();
      return this.primaryWindow;
    }

    const config = this.getWindowConfigs().WhiskerDesktop;
    const win = new BrowserWindow({
      title: config.title,
      width: config.width,
      height: config.height,
      minWidth: config.minWidth,
      minHeight: config.minHeight,
      backgroundColor: '#191a28',
      icon: path.join(__dirname, '..', 'renderer', 'assets', 'icon.png'),
      webPreferences: {
        preload: this.preloadPath,
        contextIsolation: true,
        nodeIntegration: false,
        sandbox: false,
        webviewTag: true,
      },
    });

    win.initialMode = initialMode;
    const indexPath = path.join(__dirname, '..', 'renderer', 'index.html');
    win.loadFile(indexPath, { query: { mode: initialMode, wmClass: config.wmClass } });

    win.on('closed', () => {
      this.windows.delete('main');
      this.primaryWindow = null;
    });

    this.windows.set('main', win);
    this.primaryWindow = win;
    return win;
  }

  /**
   * Spawns an independent native window with distinct WM_CLASS hint for i3wm.
   * @param {'WhiskerWork' | 'WhiskerChat' | 'WhiskerCode'} type
   * @param {Object} [customOptions]
   */
  spawnWindow(type, customOptions = {}) {
    const configs = this.getWindowConfigs();
    const config = configs[type] || configs.WhiskerDesktop;

    const existing = this.windows.get(type);
    if (existing && !existing.isDestroyed()) {
      existing.focus();
      return existing;
    }

    // Set app name temporarily so X11 WM_CLASS instance and class match the window role
    const originalAppName = app.getName();
    try {
      if (typeof app.setName === 'function') {
        app.setName(config.wmClass);
      }
    } catch (_) {
      // Ignore fallback if app.setName is immutable
    }

    const win = new BrowserWindow({
      title: config.title,
      width: customOptions.width || config.width,
      height: customOptions.height || config.height,
      minWidth: config.minWidth,
      minHeight: config.minHeight,
      backgroundColor: '#191a28',
      webPreferences: {
        preload: this.preloadPath,
        contextIsolation: true,
        nodeIntegration: false,
        sandbox: false,
        webviewTag: true,
      },
      ...customOptions,
    });

    // Restore app name
    try {
      if (typeof app.setName === 'function') {
        app.setName(originalAppName);
      }
    } catch (_) {}

    win.wmClass = config.wmClass;
    win.targetType = type;

    const indexPath = path.join(__dirname, '..', 'renderer', 'index.html');
    win.loadFile(indexPath, { query: { mode: `single-${type.toLowerCase().replace('whisker', '')}`, wmClass: config.wmClass } });

    win.on('closed', () => {
      this.windows.delete(type);
    });

    this.windows.set(type, win);
    return win;
  }

  /**
   * Closes or focuses a named window.
   */
  closeWindow(type) {
    const win = this.windows.get(type);
    if (win && !win.isDestroyed()) {
      win.close();
      this.windows.delete(type);
      return true;
    }
    return false;
  }

  /**
   * Returns metadata for all currently active windows.
   */
  listWindows() {
    const result = [];
    for (const [key, win] of this.windows.entries()) {
      if (!win.isDestroyed()) {
        result.push({
          key,
          title: win.getTitle(),
          wmClass: win.wmClass || 'WhiskerDesktop',
          isFocused: win.isFocused(),
          bounds: win.getBounds(),
        });
      }
    }
    return result;
  }
}

module.exports = { WindowManager };
