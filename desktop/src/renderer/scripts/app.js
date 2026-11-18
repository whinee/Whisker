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

  const workView = new window.WorkViewController('whiskerWorkContainer');
  await workView.init();

  const orcaView = new window.OrcaViewController('orcaSupervisorContainer');
  await orcaView.init();

  const chatView = new window.ChatViewController('whiskerTalkContainer');
  await chatView.init();

  const ideView = new window.IdeViewController('whiskerCodeContainer');
  await ideView.init();

  const commsView = new window.CommsViewController('whiskerChatContainer');
  await commsView.init();

  // Left pane tab switcher (WhiskerWork vs Orca vs WhiskerTalk)
  const leftWorkTab = document.getElementById('leftTabWork');
  const leftOrcaTab = document.getElementById('leftTabOrca');
  const leftTalkTab = document.getElementById('leftTabTalk');
  const workContainer = document.getElementById('whiskerWorkContainer');
  const orcaContainer = document.getElementById('orcaSupervisorContainer');
  const talkContainer = document.getElementById('whiskerTalkContainer');

  if (leftWorkTab && leftOrcaTab && leftTalkTab) {
    leftWorkTab.addEventListener('click', () => {
      leftWorkTab.classList.add('active');
      leftOrcaTab.classList.remove('active');
      leftTalkTab.classList.remove('active');
      workContainer.style.display = 'block';
      orcaContainer.style.display = 'none';
      talkContainer.style.display = 'none';
    });

    leftOrcaTab.addEventListener('click', () => {
      leftOrcaTab.classList.add('active');
      leftWorkTab.classList.remove('active');
      leftTalkTab.classList.remove('active');
      workContainer.style.display = 'none';
      orcaContainer.style.display = 'block';
      talkContainer.style.display = 'none';
    });

    leftTalkTab.addEventListener('click', () => {
      leftTalkTab.classList.add('active');
      leftWorkTab.classList.remove('active');
      leftOrcaTab.classList.remove('active');
      workContainer.style.display = 'none';
      orcaContainer.style.display = 'none';
      talkContainer.style.display = 'block';
    });
  }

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

  // WhiskerMusic right-pane tab (YouTube Music, Spotify Web, Jellyfin, staging, EasyEffects)
  const musicTab = document.getElementById('rightTabMusic');
  const musicPane = document.getElementById('whiskerMusicContainer');
  const musicView = new window.MusicViewController('whiskerMusicContainer');
  await musicView.init();

  if (musicTab && musicPane) {
    musicTab.addEventListener('click', () => {
      musicTab.classList.add('active');
      codeTab.classList.remove('active');
      chatTab.classList.remove('active');
      codePane.style.display = 'none';
      chatPane.style.display = 'none';
      musicPane.style.display = 'flex';
      commsTabs.style.display = 'none';
    });
    // Code and chat tabs must hide the music pane too.
    for (const tab of [codeTab, chatTab]) {
      tab.addEventListener('click', () => {
        musicTab.classList.remove('active');
        musicPane.style.display = 'none';
      });
    }
  }

  // Initial tab selection
  if (params.mode === 'single-chat') {
    chatTab.click();
  } else {
    codeTab.click();
  }
});
