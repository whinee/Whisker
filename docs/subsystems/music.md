# WhiskerMusic Pipeline

WhiskerMusic is the audio telemetry, lossless acquisition, and DSP profile automation subsystem of Whisker. It tracks media consumption across workstation sessions, manages an offline audio library, and adjusts PipeWire DSP calibration based on active output devices.

---

## 1. Architectural Overview

WhiskerMusic runs as a background daemon on the workstation, interfacing with the desktop session bus and local audio engine:

```
┌────────────────────────────────────────────────────────┐
│ Desktop Media Players (Spotify Web, MPD, Firefox)     │
│ Interfaced via MPRIS2 D-Bus Interface                  │
└───────────────────────────┬────────────────────────────┘
                            │ Playback Events & Position
                            ▼
┌────────────────────────────────────────────────────────┐
│ WhiskerMusic MPRIS2 Daemon (src/music/daemon.py)       │
│                                                        │
│  - Playback Timer & Position Tracker                   │
│  - 50% Duration Playback Threshold Gate                │
│  - Like / Dislike Event Listener                       │
└─────────────┬────────────────────────────┬─────────────┘
              │ Logged Play                │ Dislike Event
              ▼                            ▼
┌───────────────────────────┐┌───────────────────────────┐
│ SQLite Database           ││ Disk Purge & Blacklist    │
│ (whisker_music.db)        ││ Remove FLAC, drop record  │
└─────────────┬─────────────┘└───────────────────────────┘
              │ Play Count >= 3 OR User Like
              ▼
┌────────────────────────────────────────────────────────┐
│ Acquisition Worker (yt-dlp + SponsorBlock)            │
│ Fetch Lossless FLAC -> Embed Vorbis Tags -> Sync Mobile│
└────────────────────────────────────────────────────────┘
```

---

## 2. MPRIS2 Playback Telemetry & 50% Duration Rule

WhiskerMusic monitors the D-Bus `org.mpris.MediaPlayer2` session bus to track listening activity:

### The 50% Playback Invariant
To prevent playlists, preview skips, or accidental track changes from polluting listening statistics:
1. The daemon polls playback position every 1,000 milliseconds via `Position` and `Metadata` properties.
2. A track is registered as a validated play **only after continuous playback exceeds 50% of total track duration**.
3. Tracks skipped prior to the 50% threshold are discarded and do not count toward play tallies.

---

## 3. Automated Lossless FLAC Acquisition Pipeline

When a track demonstrates genuine listener interest, WhiskerMusic automatically archives a high-fidelity copy for offline listening:

### Acquisition Trigger Criteria:
- Track reaches **3 validated plays** within 14 days, OR
- The user triggers an explicit **Like** action in the interface or via desktop hotkey.

### Ingestion Execution:
The background worker executes `yt-dlp` with the following parameters:
- **Audio Extraction:** `--extract-audio --audio-format flac --audio-quality 0`
- **SponsorBlock Stripping:** `--sponsorblock-remove music_section,sponsor,intro,outro`
- **Metadata Tagging:** Embeds Vorbis tags (`TITLE`, `ARTIST`, `ALBUM`, `DATE`, `TRACKNUMBER`) and album art directly into the container.
- **Storage Path:** `/srv/whisker/media/music/Library/<Artist>/<Album>/<Track_Num> - <Title>.flac`
- **Mobile Synchronization:** Idempotently mirrors the library to the mobile device storage path via `rsync` over local Wi-Fi.

---

## 4. Dislike Purge & Blacklist Invariant

User preferences are absolute. When a track is marked with a **Dislike** action:
1. If an audio file exists in the local library, the worker immediately deletes it from disk.
2. The track title, artist, and acoustic fingerprint are inserted into `blacklist_tracks` in `whisker_music.db`.
3. The track is permanently excluded from future automated downloads and auto-generated playlist mixes.

---

## 5. PipeWire & EasyEffects Dynamic DSP Switching

WhiskerMusic monitors the active PipeWire audio sink using `pactl subscribe` or PipeWire API events:

```
┌──────────────────────────────────────────────┐
│ PipeWire Default Sink Change Event Detected  │
└──────────────────────┬───────────────────────┘
                       │
        ┌──────────────┴──────────────┐
        ▼                             ▼
[ Sink: Headphones / IEMs ]   [ Sink: External Desktop Speakers ]
        │                             │
        ▼                             ▼
EasyEffects Command:          EasyEffects Command:
Load Profile: "IEM-AutoEQ"    Load Profile: "Desktop-Speakers-Flat"
(Applies parametric EQ &      (Applies room correction &
 Crossfeed curves)             Subwoofer crossover)
```

Profiles switch within 250 milliseconds of physical jack insertion or Bluetooth device connection.
