# Workstream: Music & Audio Pipeline

Target Domain File: `docs/dev/ai/tasks/05-music-sound.md`
Total Tasks: 15

---

- [x] **MUS-001** (`src/music/player.py`): Implement playerctl D-Bus monitor tracking playback position and track length
  - *Verification:* `uv run pytest tests/test_music.py`
- [x] **MUS-002** (`src/music/player.py`): Log track as played when duration exceeds 50% threshold
  - *Verification:* `uv run pytest tests/test_music.py`
- [x] **MUS-003** (`src/music/db.py`): Implement play-count SQLite database with track ID and play timestamps
  - *Verification:* `uv run pytest tests/test_music.py`
- [x] **MUS-004** (`src/music/downloader.py`): Trigger yt-dlp download when track play_count reaches 3
  - *Verification:* `uv run pytest tests/test_music.py`
- [x] **MUS-005** (`src/music/downloader.py`): Configure yt-dlp to download highest quality audio converted to FLAC
  - *Verification:* `uv run pytest tests/test_music.py`
- [x] **MUS-006** (`src/music/downloader.py`): Integrate SponsorBlock to strip non-music intros and outros from FLAC
  - *Verification:* `uv run pytest tests/test_music.py`
- [x] **MUS-007** (`src/music/player.py`): Implement dislike purge: immediately delete audio file and blacklist track ID
  - *Verification:* `uv run pytest tests/test_music.py`
- [x] **MUS-008** (`src/music/easyeffects.py`): Implement EasyEffects profile switcher detecting audio output sink change
  - *Verification:* `uv run pytest tests/test_music.py`
- [x] **MUS-009** (`src/music/easyeffects.py`): Load IEM target curve when headphones are connected via PipeWire node
  - *Verification:* `uv run pytest tests/test_music.py`
- [x] **MUS-010** (`src/music/easyeffects.py`): Load flat speaker calibration curve when switching to external speakers
  - *Verification:* `uv run pytest tests/test_music.py`
- [x] **MUS-011** (`scripts/audio/phone_mic_bridge.sh`): Verify PipeWire loopback sink phone_mic and source phone_mic_src creation
  - *Verification:* `bash -n scripts/audio/phone_mic_bridge.sh`
- [x] **MUS-012** (`scripts/audio/phone_mic_bridge.sh`): Implement ADB wireless connection loop with auto-reconnect on port 5555
  - *Verification:* `bash -n scripts/audio/phone_mic_bridge.sh`
- [x] **MUS-013** (`src/music/sync.py`): Implement incremental rsync sync of downloaded FLAC tracks to phone node 205
  - *Verification:* `uv run pytest tests/test_music.py`
- [x] **MUS-014** (`src/music/downloader.py`): Embed Vorbis comments for Artist, Album, Title, Year, and BPM into FLAC
  - *Verification:* `uv run pytest tests/test_music.py`
- [x] **MUS-015** (`src/music/player.py`): Implement ambient brown noise generator loop for deep focus sessions
  - *Verification:* `uv run pytest tests/test_music.py`
