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
  api: {
    chat: {
      listSessions: () => ipcRenderer.invoke('whisker:api:chat:sessions:list'),
      createSession: (payload) => ipcRenderer.invoke('whisker:api:chat:sessions:create', payload),
      getSession: (sessionId) => ipcRenderer.invoke('whisker:api:chat:sessions:get', sessionId),
      deleteSession: (sessionId) => ipcRenderer.invoke('whisker:api:chat:sessions:delete', sessionId),
      listMessages: (sessionId) => ipcRenderer.invoke('whisker:api:chat:messages:list', sessionId),
      appendMessage: (sessionId, payload) => ipcRenderer.invoke('whisker:api:chat:messages:append', sessionId, payload),
    },
    work: {
      listTasks: (statusFilter) => ipcRenderer.invoke('whisker:api:work:tasks:list', statusFilter),
      createTask: (payload) => ipcRenderer.invoke('whisker:api:work:tasks:create', payload),
      getTask: (taskId) => ipcRenderer.invoke('whisker:api:work:tasks:get', taskId),
      updateTask: (taskId, payload) => ipcRenderer.invoke('whisker:api:work:tasks:update', taskId, payload),
      listBubbled: (statusFilter) => ipcRenderer.invoke('whisker:api:work:bubbled:list', statusFilter),
      escalateBubbled: (payload) => ipcRenderer.invoke('whisker:api:work:bubbled:create', payload),
      appealBubbled: (queryId, payload) => ipcRenderer.invoke('whisker:api:work:bubbled:appeal', queryId, payload),
      resolveBubbled: (queryId, payload) => ipcRenderer.invoke('whisker:api:work:bubbled:resolve', queryId, payload),
      listProposals: (statusFilter) => ipcRenderer.invoke('whisker:api:work:proposals:list', statusFilter),
      createProposal: (payload) => ipcRenderer.invoke('whisker:api:work:proposals:create', payload),
      reviewProposal: (proposalId, payload) => ipcRenderer.invoke('whisker:api:work:proposals:review', proposalId, payload),
      listProposalFiles: () => ipcRenderer.invoke('whisker:api:proposals:files:list'),
      getProposalFile: (filename) => ipcRenderer.invoke('whisker:api:proposals:files:get', filename),
      reviewProposalFile: (filename, payload) => ipcRenderer.invoke('whisker:api:proposals:files:review', filename, payload),
      listClientReviews: (statusFilter) => ipcRenderer.invoke('whisker:api:work:client-reviews:list', statusFilter),
      createClientReview: (payload) => ipcRenderer.invoke('whisker:api:work:client-reviews:create', payload),
      getClientReview: (reviewId) => ipcRenderer.invoke('whisker:api:work:client-reviews:get', reviewId),
      actionClientReview: (reviewId, payload) => ipcRenderer.invoke('whisker:api:work:client-reviews:action', reviewId, payload),
    },
    backup: {
      getThrottle: () => ipcRenderer.invoke('whisker:api:backup:throttle:get'),
      setThrottle: (mode) => ipcRenderer.invoke('whisker:api:backup:throttle:set', mode),
    },
  },
  getQueryParams: () => {
    const params = new URLSearchParams(window.location.search);
    return {
      mode: params.get('mode') || 'split-horizontal',
      wmClass: params.get('wmClass') || 'WhiskerDesktop',
    };
  },
});
