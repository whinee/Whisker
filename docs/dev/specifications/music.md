# WhiskerMusic Specification

WhiskerMusic is the audio telemetry daemon, lossless media acquisition pipeline, and digital signal processing (DSP) profile manager for Whisker workstation and mobile nodes.

## 1. MPRIS2 Telemetry and Playback Tracking

The daemon tracks listening activity by interfacing with the desktop session bus over the standard MPRIS2 D-Bus interface:
- **Polling Interval:** The daemon inspects `org.mpris.MediaPlayer2.Player` properties every 1,000 milliseconds, logging position and metadata deltas.
- **50% Playback Invariant:** Tracks are recorded into `whisker_music.db` only when continuous playback reaches or exceeds 50% of total duration. Skips occurring before this threshold are dropped to prevent playlist skips from distorting analytics.

## 2. Lossless Media Acquisition Pipeline

When a track registers 3 verified plays within 14 days or receives an explicit Like action, the ingestion worker downloads a local archival copy:
- **Audio Extraction:** The worker invokes `yt-dlp` configured with lossless FLAC extraction parameters (`--extract-audio --audio-format flac --audio-quality 0`).
- **SponsorBlock Stripping:** Non-music segments (sponsors, intros, dialogue) are automatically cut using `--sponsorblock-remove music_section,sponsor,intro,outro`.
- **Vorbis Tag Injection:** Canonical metadata tags (`TITLE`, `ARTIST`, `ALBUM`, `DATE`, `TRACKNUMBER`) and cover art are embedded directly into the container.
- **Mobile Synchronization:** Tracks are mirrored across the local network to mobile storage targets via `rsync` over SSH.

## 3. Dislike Purge and Acoustic Blacklisting

User taste boundaries are strictly enforced:
- Marking a track with Dislike immediately removes any matching FLAC file from storage.
- The track identifier and metadata are inserted into `blacklist_tracks`, permanently preventing automated re-downloads.

## 4. PipeWire and EasyEffects DSP Switching

WhiskerMusic listens for PipeWire audio sink changes using `pactl subscribe` events, providing automatic profile switching:
- **Headphones / IEMs:** Activates the `IEM-AutoEQ` profile with parametric equalization and crossfeed filters.
- **External Speakers:** Activates the `Desktop-Speakers-Flat` profile with room correction and subwoofer crossovers.
- Switching executes within 250 milliseconds of physical jack insertion or Bluetooth connection.
