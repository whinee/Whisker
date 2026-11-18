let electron;
try {
  electron = require('electron');
} catch (_) {
  electron = {
    session: {
      fromPartition: () => ({
        setUserAgent: () => {},
        webRequest: { onHeadersReceived: () => {} },
        setPermissionRequestHandler: () => {},
      }),
    },
  };
}

const { session } = electron;

/**
 * Adds 'unsafe-inline' to style directives only, so custom CSS can inject.
 * Never touches default-src or script-src (R2-02). When style-src is absent, the
 * style fallback is copied from default-src with 'unsafe-inline' appended, which
 * keeps the original fallback sources intact.
 */
function relaxStyleSrc(csp) {
  const directives = csp.split(';').map((d) => d.trim()).filter(Boolean);
  const indexOf = (name) => directives.findIndex((d) => d.split(/\s+/)[0].toLowerCase() === name);
  const relax = (d) => (/'unsafe-inline'/.test(d) ? d : `${d} 'unsafe-inline'`);

  const styleIdx = indexOf('style-src');
  if (styleIdx >= 0) {
    directives[styleIdx] = relax(directives[styleIdx]);
  } else {
    const defaultIdx = indexOf('default-src');
    if (defaultIdx >= 0) {
      const sources = directives[defaultIdx].split(/\s+/).slice(1);
      directives.push(relax(['style-src', ...sources].join(' ')));
    }
  }

  const elemIdx = indexOf('style-src-elem');
  if (elemIdx >= 0) directives[elemIdx] = relax(directives[elemIdx]);

  return directives.join('; ');
}

/**
 * Service registry specifying isolated persist partitions and target URLs
 * for unified comms and webmail instances.
 */
const COMMS_SERVICES = {
  discord: {
    id: 'discord',
    name: 'Discord',
    category: 'chat',
    partition: 'persist:whisker-discord',
    url: 'https://discord.com/app',
    icon: 'chat-bubble',
    customCssEnabled: true,
  },
  messenger: {
    id: 'messenger',
    name: 'Facebook Messenger',
    category: 'chat',
    partition: 'persist:whisker-messenger',
    url: 'https://www.messenger.com',
    icon: 'messenger',
    customCssEnabled: false,
  },
  telegram: {
    id: 'telegram',
    name: 'Telegram',
    category: 'chat',
    partition: 'persist:whisker-telegram',
    url: 'https://web.telegram.org/k/',
    icon: 'paper-plane',
    customCssEnabled: false,
  },
  gmail: {
    id: 'gmail',
    name: 'Gmail',
    category: 'mail',
    partition: 'persist:whisker-gmail',
    url: 'https://mail.google.com',
    icon: 'envelope',
    customCssEnabled: false,
  },
  protonmail: {
    id: 'protonmail',
    name: 'ProtonMail',
    category: 'mail',
    partition: 'persist:whisker-protonmail',
    url: 'https://mail.proton.me',
    icon: 'lock',
    customCssEnabled: false,
  },
};

/**
 * Lyra aesthetic CSS override for Discord client interfaces.
 * Replaces default Dark/Midnight styles with signature blurple canvas and pastel accents:
 * Base Canvas: #191a28
 * Primary Accent (Lavender): #ae89ff
 * Secondary Accent (Pink): #fd7da6
 * Tertiary Accent (Blue): #75beff
 */
const DISCORD_CUSTOM_CSS = `
:root {
  --color-blurple-brand: #3b3fa8 !important;
  --background-primary: #191a28 !important;
  --background-secondary: #161724 !important;
  --background-secondary-alt: #12131f !important;
  --background-tertiary: #0e0f18 !important;
  --background-floating: #1f2030 !important;
  --background-accent: #2a2b3c !important;
  --channeltextarea-background: #1f2030 !important;
  --text-normal: #e4e1ee !important;
  --text-muted: #c7c4d5 !important;
  --text-link: #75beff !important;
  --header-primary: #ffffff !important;
  --header-secondary: #e4e1ee !important;
  --brand-experiment: #ae89ff !important;
  --brand-experiment-560: #ae89ff !important;
  --brand-experiment-hover: #fd7da6 !important;
  --interactive-normal: #c7c4d5 !important;
  --interactive-hover: #fd7da6 !important;
  --interactive-active: #ae89ff !important;
  --scrollbar-auto-thumb: #353648 !important;
  --scrollbar-auto-track: #191a28 !important;
}

body, [class*="appMount_"], [class*="app_"], [class*="bg_"] {
  background-color: #191a28 !important;
}

a, [class*="anchor_"] {
  color: #75beff !important;
}

[class*="sidebar_"] {
  background-color: #161724 !important;
  border-right: 1px solid #2a2b3c !important;
}

[class*="panels_"] {
  background-color: #12131f !important;
}

[class*="chat_"], [class*="chatContent_"] {
  background-color: #191a28 !important;
}

[class*="form_"] [class*="channelTextArea_"] {
  background-color: #1f2030 !important;
  border: 1px solid #353648 !important;
  border-radius: 8px !important;
}

[class*="mentioned_"] {
  background: rgba(174, 137, 255, 0.12) !important;
  border-left: 3px solid #ae89ff !important;
}

[class*="botTagRegular_"] {
  background-color: #ae89ff !important;
  color: #191a28 !important;
}

[class*="selected_"][class*="channel_"] {
  background-color: rgba(253, 125, 166, 0.15) !important;
  color: #fd7da6 !important;
}

[class*="numberBadge_"] {
  background-color: #fd7da6 !important;
  color: #191a28 !important;
}
`;

/**
 * Blurple/pastel base injected into non-Discord services. Webmail and third-party
 * web clients use hashed or inline styles, so these rules are best-effort overrides
 * on the document root, not full theme replacements.
 */
const PASTEL_BASE_CSS = `
:root {
  --color-blurple-brand: #3b3fa8 !important;
}

html, body {
  background-color: #191a28 !important;
  color: #e4e1ee !important;
}

a {
  color: #75beff !important;
}

::selection {
  background: rgba(174, 137, 255, 0.35) !important;
}

::-webkit-scrollbar-thumb {
  background-color: #353648 !important;
  border-radius: 8px;
}
`;

/**
 * Per-service CSS injected into each webview on dom-ready. Discord gets its full
 * override; the rest get the shared pastel base.
 */
const SERVICE_CSS = {
  discord: DISCORD_CUSTOM_CSS,
  messenger: PASTEL_BASE_CSS,
  telegram: PASTEL_BASE_CSS,
  gmail: PASTEL_BASE_CSS,
  protonmail: PASTEL_BASE_CSS,
};

/**
 * Sets up isolated web sessions for each registered communication service.
 */
function setupCommsPartitions() {
  for (const [key, svc] of Object.entries(COMMS_SERVICES)) {
    const sess = session.fromPartition(svc.partition);

    // Apply standard browser User-Agent so Google/Discord accept web client sign-ins
    sess.setUserAgent(
      'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36'
    );

    // Restrict permissions on third-party comms sessions (deny camera, microphone, geolocation, midi)
    if (typeof sess.setPermissionRequestHandler === 'function') {
      sess.setPermissionRequestHandler((webContents, permission, callback) => {
        const allowedPermissions = ['notifications'];
        callback(allowedPermissions.includes(permission));
      });
    }

    // Handle Discord CSS injection if enabled
    if (svc.customCssEnabled) {
      if (sess.webRequest && typeof sess.webRequest.onHeadersReceived === 'function') {
        sess.webRequest.onHeadersReceived((details, callback) => {
          // Relax strict CSP style-src and style-src-elem so custom CSS injects reliably
          const responseHeaders = { ...details.responseHeaders };
          const cspKey = Object.keys(responseHeaders).find(
            (k) => k.toLowerCase() === 'content-security-policy'
          );
          if (cspKey && Array.isArray(responseHeaders[cspKey])) {
            responseHeaders[cspKey] = responseHeaders[cspKey].map((csp) => relaxStyleSrc(csp));
          }
          callback({ responseHeaders });
        });
      }
    }
  }
}

/**
 * Returns service list and partition definitions.
 */
function getCommsServices() {
  return Object.fromEntries(
    Object.entries(COMMS_SERVICES).map(([key, svc]) => [key, { ...svc, css: SERVICE_CSS[key] || '' }])
  );
}

/**
 * Returns Discord custom CSS override text.
 */
function getDiscordCustomCss() {
  return DISCORD_CUSTOM_CSS;
}

module.exports = {
  COMMS_SERVICES,
  DISCORD_CUSTOM_CSS,
  PASTEL_BASE_CSS,
  SERVICE_CSS,
  setupCommsPartitions,
  getCommsServices,
  getDiscordCustomCss,
  relaxStyleSrc,
};
