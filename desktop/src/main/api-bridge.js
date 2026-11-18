/**
 * WhiskerDesktop FastAPI API Bridge Client & IPC Handlers.
 * Connects the Castlabs Electron main process to the local or remote Whisker core API (/api/v1/).
 */

class ApiBridgeClient {
  constructor(baseUrl = process.env.WHISKER_API_URL || 'http://127.0.0.1:8000', apiKey = process.env.WHISKER_API_KEY || '') {
    this.baseUrl = baseUrl.replace(/\/+$/, '');
    this.apiKey = apiKey.trim();
  }

  async request(endpoint, options = {}) {
    const url = `${this.baseUrl}${endpoint}`;
    const headers = {
      'Content-Type': 'application/json',
      Accept: 'application/json',
      ...(this.apiKey ? { Authorization: `Bearer ${this.apiKey}` } : {}),
      ...(options.headers || {}),
    };

    const config = {
      ...options,
      headers,
    };

    if (config.body && typeof config.body === 'object') {
      config.body = JSON.stringify(config.body);
    }

    const response = await fetch(url, config);
    if (!response.ok) {
      let errorDetail = `HTTP ${response.status} ${response.statusText}`;
      try {
        const errorJson = await response.json();
        if (errorJson && errorJson.detail) {
          errorDetail = typeof errorJson.detail === 'string' ? errorJson.detail : JSON.stringify(errorJson.detail);
        }
      } catch (_) {}
      throw new Error(errorDetail);
    }

    return await response.json();
  }

  // --- Chat Endpoints ---

  async listChatSessions() {
    return await this.request('/api/v1/chat/sessions');
  }

  async createChatSession(payload = {}) {
    return await this.request('/api/v1/chat/sessions', {
      method: 'POST',
      body: payload,
    });
  }

  async getChatSession(sessionId) {
    return await this.request(`/api/v1/chat/sessions/${encodeURIComponent(sessionId)}`);
  }

  async deleteChatSession(sessionId) {
    return await this.request(`/api/v1/chat/sessions/${encodeURIComponent(sessionId)}`, {
      method: 'DELETE',
    });
  }

  async listChatMessages(sessionId) {
    return await this.request(`/api/v1/chat/sessions/${encodeURIComponent(sessionId)}/messages`);
  }

  async appendChatMessage(sessionId, payload) {
    return await this.request(`/api/v1/chat/sessions/${encodeURIComponent(sessionId)}/messages`, {
      method: 'POST',
      body: payload,
    });
  }

  // --- Work & Kanban Endpoints ---

  async listTasks(statusFilter = null) {
    const query = statusFilter ? `?status_filter=${encodeURIComponent(statusFilter)}` : '';
    return await this.request(`/api/v1/work/tasks${query}`);
  }

  async createTask(payload) {
    return await this.request('/api/v1/work/tasks', {
      method: 'POST',
      body: payload,
    });
  }

  async getTask(taskId) {
    return await this.request(`/api/v1/work/tasks/${encodeURIComponent(taskId)}`);
  }

  async updateTask(taskId, updates) {
    return await this.request(`/api/v1/work/tasks/${encodeURIComponent(taskId)}`, {
      method: 'PATCH',
      body: updates,
    });
  }

  async processVoiceMemo(payload) {
    return await this.request('/api/v1/work/voice-inbox/process', {
      method: 'POST',
      body: payload,
    });
  }

  // --- Bubbled Escalations Endpoints ---

  async listBubbled(statusFilter = null) {
    const query = statusFilter ? `?status_filter=${encodeURIComponent(statusFilter)}` : '';
    return await this.request(`/api/v1/work/bubbled${query}`);
  }

  async escalateBubbled(payload) {
    return await this.request('/api/v1/work/bubbled', {
      method: 'POST',
      body: payload,
    });
  }

  async appealBubbled(queryId, payload) {
    return await this.request(`/api/v1/work/bubbled/${encodeURIComponent(queryId)}/appeal`, {
      method: 'POST',
      body: payload,
    });
  }

  async resolveBubbled(queryId, payload) {
    return await this.request(`/api/v1/work/bubbled/${encodeURIComponent(queryId)}/resolve`, {
      method: 'POST',
      body: payload,
    });
  }

  // --- Memory Proposals Endpoints ---

  async listProposals(statusFilter = 'quarantined') {
    const query = statusFilter ? `?status_filter=${encodeURIComponent(statusFilter)}` : '';
    return await this.request(`/api/v1/work/proposals${query}`);
  }

  async createProposal(payload) {
    return await this.request('/api/v1/work/proposals', {
      method: 'POST',
      body: payload,
    });
  }

  async reviewProposal(proposalId, payload) {
    return await this.request(`/api/v1/work/proposals/${encodeURIComponent(proposalId)}/review`, {
      method: 'POST',
      body: payload,
    });
  }

  // --- Quarantined Markdown Proposal Files (REQ-MEM-03) ---

  async listProposalFiles() {
    return await this.request('/api/v1/proposals');
  }

  async getProposalFile(filename) {
    return await this.request(`/api/v1/proposals/${encodeURIComponent(filename)}`);
  }

  async reviewProposalFile(filename, payload) {
    return await this.request(`/api/v1/proposals/${encodeURIComponent(filename)}/review`, {
      method: 'POST',
      body: payload,
    });
  }

  // --- 6-Month Client Review Endpoints (Purge Gate) ---

  async listClientReviews(statusFilter = null) {
    const query = statusFilter ? `?status_filter=${encodeURIComponent(statusFilter)}` : '';
    return await this.request(`/api/v1/work/client-reviews${query}`);
  }

  async createClientReview(payload) {
    return await this.request('/api/v1/work/client-reviews', {
      method: 'POST',
      body: payload,
    });
  }

  async getClientReview(reviewId) {
    return await this.request(`/api/v1/work/client-reviews/${encodeURIComponent(reviewId)}`);
  }

  async actionClientReview(reviewId, payload) {
    return await this.request(`/api/v1/work/client-reviews/${encodeURIComponent(reviewId)}/action`, {
      method: 'POST',
      body: payload,
    });
  }

  // --- Backup Throttle Endpoints ---

  async getBackupThrottle() {
    return await this.request('/api/v1/backup/throttle');
  }

  async setBackupThrottle(mode) {
    return await this.request('/api/v1/backup/throttle', {
      method: 'PUT',
      body: { mode },
    });
  }

  // --- Clinical Pebble Endpoints (LIFE-02A & LIFE-03A) ---

  async listMoods(start = null, end = null) {
    const params = new URLSearchParams();
    if (start) params.set('start', start);
    if (end) params.set('end', end);
    const qs = params.toString() ? `?${params.toString()}` : '';
    return await this.request(`/api/v1/clinical/moods${qs}`);
  }

  async addMood(payload) {
    return await this.request('/api/v1/clinical/moods', {
      method: 'POST',
      body: payload,
    });
  }

  async listMedications(activeOnly = true) {
    const qs = activeOnly ? '?active_only=true' : '?active_only=false';
    return await this.request(`/api/v1/clinical/medications${qs}`);
  }

  async addMedication(payload) {
    return await this.request('/api/v1/clinical/medications', {
      method: 'POST',
      body: payload,
    });
  }

  async listAdherenceLogs(start = null, end = null) {
    const params = new URLSearchParams();
    if (start) params.set('start', start);
    if (end) params.set('end', end);
    const qs = params.toString() ? `?${params.toString()}` : '';
    return await this.request(`/api/v1/clinical/medications/logs${qs}`);
  }

  async addAdherence(payload) {
    return await this.request('/api/v1/clinical/medications/logs', {
      method: 'POST',
      body: payload,
    });
  }

  async listEnergySleep(start = null, end = null) {
    const params = new URLSearchParams();
    if (start) params.set('start', start);
    if (end) params.set('end', end);
    const qs = params.toString() ? `?${params.toString()}` : '';
    return await this.request(`/api/v1/clinical/energy-sleep${qs}`);
  }

  async addEnergySleep(payload) {
    return await this.request('/api/v1/clinical/energy-sleep', {
      method: 'POST',
      body: payload,
    });
  }

  async listAppointments() {
    return await this.request('/api/v1/clinical/appointments');
  }

  async addAppointment(payload) {
    return await this.request('/api/v1/clinical/appointments', {
      method: 'POST',
      body: payload,
    });
  }

  async getPreVisitStatus(appointmentId, asOf = null) {
    const qs = asOf ? `?as_of=${encodeURIComponent(asOf)}` : '';
    return await this.request(`/api/v1/clinical/appointments/${encodeURIComponent(appointmentId)}/pre-visit-status${qs}`);
  }

  async createReviewCard(appointmentId, lookbackDays = 30) {
    return await this.request(`/api/v1/clinical/appointments/${encodeURIComponent(appointmentId)}/review-card?lookback_days=${lookbackDays}`, {
      method: 'POST',
    });
  }

  async getReviewCard(cardId) {
    return await this.request(`/api/v1/clinical/review-cards/${encodeURIComponent(cardId)}`);
  }

  async editReviewCardField(cardId, fieldId, payload) {
    return await this.request(`/api/v1/clinical/review-cards/${encodeURIComponent(cardId)}/fields/${encodeURIComponent(fieldId)}`, {
      method: 'PATCH',
      body: payload,
    });
  }

  async redactReviewCardField(cardId, fieldId, payload) {
    return await this.request(`/api/v1/clinical/review-cards/${encodeURIComponent(cardId)}/fields/${encodeURIComponent(fieldId)}/redact`, {
      method: 'POST',
      body: payload,
    });
  }

  async annotateReviewCard(cardId, payload) {
    return await this.request(`/api/v1/clinical/review-cards/${encodeURIComponent(cardId)}/annotations`, {
      method: 'PATCH',
      body: payload,
    });
  }

  async generatePacketLatex(cardId, paperSize = 'a4') {
    return await this.request(`/api/v1/clinical/review-cards/${encodeURIComponent(cardId)}/packet/latex?paper_size=${paperSize}`, {
      method: 'POST',
    });
  }

  // Returns the compiled packet as base64, because IPC cannot carry a binary Response body.
  async generatePacketPdf(cardId, paperSize = 'a4') {
    const url = `${this.baseUrl}/api/v1/clinical/review-cards/${encodeURIComponent(cardId)}/packet/pdf?paper_size=${paperSize}`;
    const headers = this.apiKey ? { Authorization: `Bearer ${this.apiKey}` } : {};
    const response = await fetch(url, { method: 'POST', headers });
    if (!response.ok) {
      let errorDetail = `HTTP ${response.status} ${response.statusText}`;
      try {
        const errorJson = await response.json();
        if (errorJson && errorJson.detail) errorDetail = String(errorJson.detail);
      } catch (_) {}
      throw new Error(errorDetail);
    }
    const bytes = Buffer.from(await response.arrayBuffer());
    return { contentType: 'application/pdf', base64: bytes.toString('base64') };
  }

  // --- Backup status and client review scan ---

  async getBackupStatus() {
    return await this.request('/api/v1/backup/status');
  }

  async triggerClientReviewScan(repoNames) {
    return await this.request('/api/v1/backup/review-scan', {
      method: 'POST',
      body: { repo_names: repoNames },
    });
  }

  // WhiskerMusic routes
  async getMusicStaging() {
    return await this.request('/api/v1/music/staging');
  }

  async getEasyEffects() {
    return await this.request('/api/v1/music/easyeffects');
  }

  async toggleEasyEffects() {
    return await this.request('/api/v1/music/easyeffects/toggle', { method: 'POST' });
  }

  async getNowPlaying() {
    return await this.request('/api/v1/music/player');
  }

  // --- Tri-system boundary (REQ-PRIV-01) ---

  async getBoundaryStatus() {
    return await this.request('/api/v1/system/boundary');
  }

  async setBoundaryOverride(active = true) {
    return await this.request('/api/v1/system/override', {
      method: active ? 'POST' : 'DELETE',
    });
  }
}

/**
 * Registers all API bridge IPC handlers on ipcMain.
 */
function registerApiIpc(ipcMain, client = new ApiBridgeClient(), confirmOverride = async () => false) {
  // Chat IPC
  ipcMain.handle('whisker:api:chat:sessions:list', () => client.listChatSessions());
  ipcMain.handle('whisker:api:chat:sessions:create', (_, payload) => client.createChatSession(payload));
  ipcMain.handle('whisker:api:chat:sessions:get', (_, sessionId) => client.getChatSession(sessionId));
  ipcMain.handle('whisker:api:chat:sessions:delete', (_, sessionId) => client.deleteChatSession(sessionId));
  ipcMain.handle('whisker:api:chat:messages:list', (_, sessionId) => client.listChatMessages(sessionId));
  ipcMain.handle('whisker:api:chat:messages:append', (_, sessionId, payload) => client.appendChatMessage(sessionId, payload));

  // Work & Tasks IPC
  ipcMain.handle('whisker:api:work:tasks:list', (_, statusFilter) => client.listTasks(statusFilter));
  ipcMain.handle('whisker:api:work:tasks:create', (_, payload) => client.createTask(payload));
  ipcMain.handle('whisker:api:work:tasks:get', (_, taskId) => client.getTask(taskId));
  ipcMain.handle('whisker:api:work:tasks:update', (_, taskId, payload) => client.updateTask(taskId, payload));
  ipcMain.handle('whisker:api:work:voice-inbox:process', (_, payload) => client.processVoiceMemo(payload));

  // Bubbled Escalations IPC
  ipcMain.handle('whisker:api:work:bubbled:list', (_, statusFilter) => client.listBubbled(statusFilter));
  ipcMain.handle('whisker:api:work:bubbled:create', (_, payload) => client.escalateBubbled(payload));
  ipcMain.handle('whisker:api:work:bubbled:appeal', (_, queryId, payload) => client.appealBubbled(queryId, payload));
  ipcMain.handle('whisker:api:work:bubbled:resolve', (_, queryId, payload) => client.resolveBubbled(queryId, payload));

  // Memory Proposals IPC
  ipcMain.handle('whisker:api:work:proposals:list', (_, statusFilter) => client.listProposals(statusFilter));
  ipcMain.handle('whisker:api:work:proposals:create', (_, payload) => client.createProposal(payload));
  ipcMain.handle('whisker:api:work:proposals:review', (_, proposalId, payload) => client.reviewProposal(proposalId, payload));
  ipcMain.handle('whisker:api:proposals:files:list', () => client.listProposalFiles());
  ipcMain.handle('whisker:api:proposals:files:get', (_, filename) => client.getProposalFile(filename));
  ipcMain.handle('whisker:api:proposals:files:review', (_, filename, payload) => client.reviewProposalFile(filename, payload));

  // 6-Month Client Review Cards IPC
  ipcMain.handle('whisker:api:work:client-reviews:list', (_, statusFilter) => client.listClientReviews(statusFilter));
  ipcMain.handle('whisker:api:work:client-reviews:create', (_, payload) => client.createClientReview(payload));
  ipcMain.handle('whisker:api:work:client-reviews:get', (_, reviewId) => client.getClientReview(reviewId));
  ipcMain.handle('whisker:api:work:client-reviews:action', (_, reviewId, payload) => client.actionClientReview(reviewId, payload));

  // Backup Throttle IPC
  ipcMain.handle('whisker:api:backup:throttle:get', () => client.getBackupThrottle());
  ipcMain.handle('whisker:api:backup:throttle:set', (_, mode) => client.setBackupThrottle(mode));
  ipcMain.handle('whisker:api:backup:status', () => client.getBackupStatus());
  ipcMain.handle('whisker:api:backup:review-scan', (_, repoNames) => client.triggerClientReviewScan(repoNames));

  // Clinical Pebble IPC (LIFE-02A & LIFE-03A)
  ipcMain.handle('whisker:api:clinical:moods:list', (_, start, end) => client.listMoods(start, end));
  ipcMain.handle('whisker:api:clinical:moods:add', (_, payload) => client.addMood(payload));
  ipcMain.handle('whisker:api:clinical:medications:list', (_, activeOnly) => client.listMedications(activeOnly));
  ipcMain.handle('whisker:api:clinical:medications:add', (_, payload) => client.addMedication(payload));
  ipcMain.handle('whisker:api:clinical:adherence:list', (_, start, end) => client.listAdherenceLogs(start, end));
  ipcMain.handle('whisker:api:clinical:adherence:add', (_, payload) => client.addAdherence(payload));
  ipcMain.handle('whisker:api:clinical:energy-sleep:list', (_, start, end) => client.listEnergySleep(start, end));
  ipcMain.handle('whisker:api:clinical:energy-sleep:add', (_, payload) => client.addEnergySleep(payload));
  ipcMain.handle('whisker:api:clinical:appointments:list', () => client.listAppointments());
  ipcMain.handle('whisker:api:clinical:appointments:add', (_, payload) => client.addAppointment(payload));
  ipcMain.handle('whisker:api:clinical:appointments:status', (_, appointmentId, asOf) => client.getPreVisitStatus(appointmentId, asOf));
  ipcMain.handle('whisker:api:clinical:review-cards:create', (_, appointmentId, lookbackDays) => client.createReviewCard(appointmentId, lookbackDays));
  ipcMain.handle('whisker:api:clinical:review-cards:get', (_, cardId) => client.getReviewCard(cardId));
  ipcMain.handle('whisker:api:clinical:review-cards:edit-field', (_, cardId, fieldId, payload) => client.editReviewCardField(cardId, fieldId, payload));
  ipcMain.handle('whisker:api:clinical:review-cards:redact-field', (_, cardId, fieldId, payload) => client.redactReviewCardField(cardId, fieldId, payload));
  ipcMain.handle('whisker:api:clinical:review-cards:annotate', (_, cardId, payload) => client.annotateReviewCard(cardId, payload));
  ipcMain.handle('whisker:api:clinical:review-cards:packet-latex', (_, cardId, paperSize) => client.generatePacketLatex(cardId, paperSize));
  ipcMain.handle('whisker:api:clinical:review-cards:packet-pdf', (_, cardId, paperSize) => client.generatePacketPdf(cardId, paperSize));

  // WhiskerMusic IPC
  ipcMain.handle('whisker:api:music:staging:list', () => client.getMusicStaging());
  ipcMain.handle('whisker:api:music:easyeffects:get', () => client.getEasyEffects());
  ipcMain.handle('whisker:api:music:easyeffects:toggle', () => client.toggleEasyEffects());
  ipcMain.handle('whisker:api:music:player:now-playing', () => client.getNowPlaying());

  // Tri-system boundary IPC (REQ-PRIV-01)
  ipcMain.handle('whisker:api:system:boundary:get', () => client.getBoundaryStatus());
  // Enabling an override needs a human confirmation in the main process (R2-03).
  // Disabling it needs no confirmation.
  ipcMain.handle('whisker:api:system:boundary:override', async (_, active) => {
    if (active && !(await confirmOverride())) {
      throw new Error('Boundary override not confirmed by the user');
    }
    return client.setBoundaryOverride(active);
  });

  return client;
}

module.exports = {
  ApiBridgeClient,
  registerApiIpc,
};
