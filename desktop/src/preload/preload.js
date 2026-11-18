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
  music: {
    getServices: () => ipcRenderer.invoke('whisker:music:services'),
  },
  api: {
    music: {
      getStaging: () => ipcRenderer.invoke('whisker:api:music:staging:list'),
      getEasyEffects: () => ipcRenderer.invoke('whisker:api:music:easyeffects:get'),
      toggleEasyEffects: () => ipcRenderer.invoke('whisker:api:music:easyeffects:toggle'),
      getNowPlaying: () => ipcRenderer.invoke('whisker:api:music:player:now-playing'),
    },
    system: {
      getBoundaryStatus: () => ipcRenderer.invoke('whisker:api:system:boundary:get'),
      setBoundaryOverride: (active = true) => ipcRenderer.invoke('whisker:api:system:boundary:override', active),
    },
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
      processVoiceMemo: (payload) => ipcRenderer.invoke('whisker:api:work:voice-inbox:process', payload),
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
      getToken: () => ipcRenderer.invoke('whisker:api:backup:throttle:token'),
      getStatus: () => ipcRenderer.invoke('whisker:api:backup:status'),
      triggerReviewScan: (repoNames) => ipcRenderer.invoke('whisker:api:backup:review-scan', repoNames),
    },
    clinical: {
      listMoods: (start, end) => ipcRenderer.invoke('whisker:api:clinical:moods:list', start, end),
      addMood: (payload) => ipcRenderer.invoke('whisker:api:clinical:moods:add', payload),
      listMedications: (activeOnly) => ipcRenderer.invoke('whisker:api:clinical:medications:list', activeOnly),
      addMedication: (payload) => ipcRenderer.invoke('whisker:api:clinical:medications:add', payload),
      listAdherence: (start, end) => ipcRenderer.invoke('whisker:api:clinical:adherence:list', start, end),
      addAdherence: (payload) => ipcRenderer.invoke('whisker:api:clinical:adherence:add', payload),
      listEnergySleep: (start, end) => ipcRenderer.invoke('whisker:api:clinical:energy-sleep:list', start, end),
      addEnergySleep: (payload) => ipcRenderer.invoke('whisker:api:clinical:energy-sleep:add', payload),
      listAppointments: () => ipcRenderer.invoke('whisker:api:clinical:appointments:list'),
      addAppointment: (payload) => ipcRenderer.invoke('whisker:api:clinical:appointments:add', payload),
      getPreVisitStatus: (appointmentId, asOf) => ipcRenderer.invoke('whisker:api:clinical:appointments:status', appointmentId, asOf),
      createReviewCard: (appointmentId, lookbackDays) => ipcRenderer.invoke('whisker:api:clinical:review-cards:create', appointmentId, lookbackDays),
      getReviewCard: (cardId) => ipcRenderer.invoke('whisker:api:clinical:review-cards:get', cardId),
      editReviewCardField: (cardId, fieldId, payload) => ipcRenderer.invoke('whisker:api:clinical:review-cards:edit-field', cardId, fieldId, payload),
      redactReviewCardField: (cardId, fieldId, payload) => ipcRenderer.invoke('whisker:api:clinical:review-cards:redact-field', cardId, fieldId, payload),
      annotateReviewCard: (cardId, payload) => ipcRenderer.invoke('whisker:api:clinical:review-cards:annotate', cardId, payload),
      generatePacketLatex: (cardId, paperSize) => ipcRenderer.invoke('whisker:api:clinical:review-cards:packet-latex', cardId, paperSize),
      generatePacketPdf: (cardId, paperSize) => ipcRenderer.invoke('whisker:api:clinical:review-cards:packet-pdf', cardId, paperSize),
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
