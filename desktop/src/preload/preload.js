const { contextBridge, ipcRenderer } = require('electron');

/**
 * Exposes a typed, secure API interface to the renderer window.
 */
contextBridge.exposeInMainWorld('whiskerDesktop', {
  windows: {
    spawn: (type) => ipcRenderer.invoke('whisker:windows:spawn', type),
    list: () => ipcRenderer.invoke('whisker:windows:list'),
  },
  ide: {
    getStatus: () => ipcRenderer.invoke('whisker:ide:status'),
    start: (workspacePath) => ipcRenderer.invoke('whisker:ide:start', workspacePath),
    stop: () => ipcRenderer.invoke('whisker:ide:stop'),
  },
  orca: {
    getStatus: () => ipcRenderer.invoke('whisker:orca:status'),
  },
  comms: {
    getServices: () => ipcRenderer.invoke('whisker:comms:services'),
    getCustomCss: () => ipcRenderer.invoke('whisker:comms:custom-css'),
  },
  getQueryParams: () => {
    const params = new URLSearchParams(window.location.search);
    return {
      mode: params.get('mode') || 'split-horizontal',
      wmClass: params.get('wmClass') || 'WhiskerDesktop',
    };
  },
});
