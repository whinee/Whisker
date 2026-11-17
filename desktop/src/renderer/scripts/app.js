/**
 * Main application entrypoint coordinating panes, multi-window triggers, and view controllers.
 */
document.addEventListener('DOMContentLoaded', async () => {
  const params = window.whiskerDesktop ? window.whiskerDesktop.getQueryParams() : { mode: 'split-horizontal', wmClass: 'WhiskerDesktop' };

  // Set WM_CLASS visual tag in header
  const wmTag = document.getElementById('wmClassTag');
  if (wmTag) {
    wmTag.textContent = params.wmClass;
  }

  // Initialize controllers
  const panes = new window.PanesController();
  panes.setMode(params.mode);

  const orcaView = new window.OrcaViewController('orcaSupervisorContainer');
  await orcaView.init();

  const ideView = new window.IdeViewController('whiskerCodeContainer');
  await ideView.init();

  const commsView = new window.CommsViewController('whiskerChatContainer');
  await commsView.init();

  // Layout switcher buttons
  document.querySelectorAll('[data-layout-mode]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const mode = btn.getAttribute('data-layout-mode');
      panes.setMode(mode);
    });
  });

  // Native window spawner buttons (with distinct WM_CLASS for i3wm)
  document.getElementById('spawnWorkBtn').addEventListener('click', async () => {
    if (window.whiskerDesktop) {
      await window.whiskerDesktop.windows.spawn('WhiskerWork');
    }
  });

  document.getElementById('spawnChatBtn').addEventListener('click', async () => {
    if (window.whiskerDesktop) {
      await window.whiskerDesktop.windows.spawn('WhiskerChat');
    }
  });

  document.getElementById('spawnCodeBtn').addEventListener('click', async () => {
    if (window.whiskerDesktop) {
      await window.whiskerDesktop.windows.spawn('WhiskerCode');
    }
  });

  // Right pane tab switcher (WhiskerCode vs WhiskerChat)
  const codeTab = document.getElementById('rightTabCode');
  const chatTab = document.getElementById('rightTabChat');
  const codePane = document.getElementById('whiskerCodeContainer');
  const chatPane = document.getElementById('whiskerChatContainer');
  const commsTabs = document.getElementById('commsTabsContainer');

  codeTab.addEventListener('click', () => {
    codeTab.classList.add('active');
    chatTab.classList.remove('active');
    codePane.style.display = 'flex';
    chatPane.style.display = 'none';
    commsTabs.style.display = 'none';
  });

  chatTab.addEventListener('click', () => {
    chatTab.classList.add('active');
    codeTab.classList.remove('active');
    codePane.style.display = 'none';
    chatPane.style.display = 'flex';
    commsTabs.style.display = 'flex';
  });

  // Initial tab selection
  if (params.mode === 'single-chat') {
    chatTab.click();
  } else {
    codeTab.click();
  }
});
