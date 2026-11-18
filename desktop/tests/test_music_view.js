const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const DESKTOP_DIR = path.resolve(__dirname, '..');
const read = (...parts) => fs.readFileSync(path.join(DESKTOP_DIR, ...parts), 'utf-8');

test('music services use isolated persist partitions with unique names', () => {
  const { MUSIC_SERVICES, getMusicServices } = require('../src/main/music-partition');
  const services = getMusicServices();
  for (const key of ['youtube_music', 'spotify_web', 'jellyfin']) {
    assert.ok(MUSIC_SERVICES[key], `service ${key} must be defined`);
    assert.equal(services[key].partition, `persist:whisker-music-${key === 'youtube_music' ? 'ytm' : key === 'spotify_web' ? 'spotify' : 'jellyfin'}`);
    assert.ok(services[key].partition.startsWith('persist:'));
  }
  const partitions = Object.values(MUSIC_SERVICES).map((svc) => svc.partition);
  assert.equal(new Set(partitions).size, partitions.length);
});

test('music service URLs point at the expected hosts', () => {
  const { MUSIC_SERVICES } = require('../src/main/music-partition');
  assert.equal(new URL(MUSIC_SERVICES.youtube_music.url).hostname, 'music.youtube.com');
  assert.equal(new URL(MUSIC_SERVICES.spotify_web.url).hostname, 'open.spotify.com');
});

test('music-partition.js keeps the Jellyfin URL configurable through the environment', () => {
  const src = read('src', 'main', 'music-partition.js');
  assert.ok(src.includes('process.env.JELLYFIN_WEB_URL'), 'Jellyfin URL must read JELLYFIN_WEB_URL');
});

test('every music api channel invoked by preload.js has an IPC handler', () => {
  const { registerApiIpc } = require('../src/main/api-bridge');
  const preload = read('src', 'preload', 'preload.js');
  const musicChannels = [...preload.matchAll(/'(whisker:api:music:[^']+)'/g)].map((m) => m[1]);
  assert.equal(musicChannels.length, 4);

  const registered = new Set();
  registerApiIpc({ handle: (channel) => registered.add(channel) });
  for (const channel of musicChannels) {
    assert.ok(registered.has(channel), `${channel} must be handled in api-bridge.js`);
  }
});

test('music API client routes hit the FastAPI music endpoints', async () => {
  const http = require('node:http');
  const { ApiBridgeClient } = require('../src/main/api-bridge');
  const seen = [];
  const server = http.createServer((req, res) => {
    seen.push(`${req.method} ${req.url}`);
    res.setHeader('Content-Type', 'application/json');
    res.end(JSON.stringify([]));
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const client = new ApiBridgeClient(`http://127.0.0.1:${server.address().port}`, 'k');
  try {
    await client.getMusicStaging();
    await client.getEasyEffects();
    await client.toggleEasyEffects();
    await client.getNowPlaying();
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
  assert.deepEqual(seen, [
    'GET /api/v1/music/staging',
    'GET /api/v1/music/easyeffects',
    'POST /api/v1/music/easyeffects/toggle',
    'GET /api/v1/music/player',
  ]);
});

test('index.html loads music-view.js and defines the WhiskerMusic tab and container', () => {
  const html = read('src', 'renderer', 'index.html');
  assert.ok(html.includes('scripts/music-view.js'));
  assert.ok(html.includes('id="rightTabMusic"'));
  assert.ok(html.includes('id="whiskerMusicContainer"'));
});

test('app.js wires the music controller to its container', () => {
  const app = read('src', 'renderer', 'scripts', 'app.js');
  assert.ok(app.includes("new window.MusicViewController('whiskerMusicContainer')"));
});
