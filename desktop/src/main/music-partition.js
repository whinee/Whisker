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
 * Service registry specifying isolated persist partitions and target URLs
 * for WhiskerMusic streaming sources: YouTube Music, Spotify Web, and Jellyfin.
 */
const MUSIC_SERVICES = {
  youtube_music: {
    id: 'youtube_music',
    name: 'YouTube Music',
    partition: 'persist:whisker-music-ytm',
    url: 'https://music.youtube.com',
    icon: 'youtube',
  },
  spotify_web: {
    id: 'spotify_web',
    name: 'Spotify Web',
    partition: 'persist:whisker-music-spotify',
    url: 'https://open.spotify.com',
    icon: 'spotify',
  },
  jellyfin: {
    id: 'jellyfin',
    name: 'Jellyfin',
    partition: 'persist:whisker-music-jellyfin',
    url: process.env.JELLYFIN_WEB_URL || 'http://localhost:8096',
    icon: 'server',
  },
};

/**
 * Sets up isolated web sessions for each registered music streaming service.
 */
function setupMusicPartitions() {
  for (const svc of Object.values(MUSIC_SERVICES)) {
    const sess = session.fromPartition(svc.partition);
    sess.setUserAgent(
      'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36'
    );
    if (typeof sess.setPermissionRequestHandler === 'function') {
      sess.setPermissionRequestHandler((webContents, permission, callback) => {
        // Restrict hardware access; allow audio playback permissions
        const allowedPermissions = ['notifications', 'media'];
        callback(allowedPermissions.includes(permission));
      });
    }
  }
}

/**
 * Returns registered music services and partition definitions.
 */
function getMusicServices() {
  return { ...MUSIC_SERVICES };
}

module.exports = {
  MUSIC_SERVICES,
  setupMusicPartitions,
  getMusicServices,
};
