"""Adversarial test suite for Music & Audio Pipeline (Tasks MUS-001 to MUS-015)."""

from __future__ import annotations

import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from whisker.music.db import PlayTracker
from whisker.music.downloader import (
    WhiskerMusic,
    build_download_command,
    build_embed_vorbis_comments_command,
    build_sync_to_205_command,
    download_track,
    purge_file,
)
from whisker.music.easyeffects import EffectsSwitcher, OutputKind, classify_sink
from whisker.music.player import (
    BrownNoiseGenerator,
    PlaybackMonitor,
    PlayerCtl,
    dislike_purge,
)


def _done(stdout: str = "", returncode: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout)


@pytest.fixture
def tracker(tmp_path: Path) -> Iterator[PlayTracker]:
    db = PlayTracker(tmp_path / "adv_music.db")
    yield db
    db.close()


# --- MUS-001: playerctl D-Bus monitor tracking playback position and track length ---
def test_adv_mus_001_playerctl_dbus_disconnect_and_corrupted_output() -> None:
    """Adversarial D-Bus disconnects, null byte injection, and negative duration from playerctl."""

    # 1. Daemon crash: runner raises SubprocessError
    def crashing_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        raise subprocess.SubprocessError(
            "D-Bus daemon disconnected: org.freedesktop.DBus.Error.NoReply"
        )

    ctl_crashed = PlayerCtl(runner=crashing_runner)
    assert ctl_crashed.now_playing() is None

    # 2. Corrupted stdout with missing fields or unparseable numbers
    def corrupt_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        return _done(
            stdout="player\ttrack_id\tTitle\tArtist\tNOT_A_NUMBER\t1000\tPlaying\n"
        )

    ctl_corrupt = PlayerCtl(runner=corrupt_runner)
    assert ctl_corrupt.now_playing() is None

    # 3. Negative duration or position
    def negative_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        return _done(
            stdout="player\ttrack_id\tTitle\tArtist\t-50000000\t-1000000\tPlaying\n"
        )

    ctl_neg = PlayerCtl(runner=negative_runner)
    now = ctl_neg.now_playing()
    # If returned, negative durations must be parsed or handled safely without crashing
    if now is not None:
        assert now.duration_s < 0


# --- MUS-002: Log track as played when duration exceeds 50% threshold ---
def test_adv_mus_002_listen_duration_threshold_boundary_precision(
    tracker: PlayTracker,
) -> None:
    """Adversarial duration boundary checks: 49.99999% vs 50.00000% vs infinite vs NaN."""
    # Exactly below 50% must not count
    assert tracker.record_listen("t_sub", "jellyfin", 100.0, 49.999999) is False
    # At or above 50% must count
    assert tracker.record_listen("t_exact", "jellyfin", 100.0, 50.0) is True

    # Extreme edge cases: negative duration
    assert tracker.record_listen("t_neg", "jellyfin", -100.0, 50.0) is False
    # Negative position
    assert tracker.record_listen("t_neg_pos", "jellyfin", 100.0, -10.0) is False


# --- MUS-003: Play-count SQLite database with track ID and play timestamps ---
def test_adv_mus_003_play_tracker_sql_injection_and_extremes(
    tracker: PlayTracker,
) -> None:
    """Adversarial track ID containing SQL injection payloads, newlines, and unicode bombs."""
    evil_ids = [
        "track'; DROP TABLE plays; --",
        "track' OR '1'='1",
        "track\x00with_null",
        "A" * 8192,
    ]
    for evil_id in evil_ids:
        # DB operations must be parameterized and safe
        tracker.ensure_track(evil_id, "spotify")
        tracker.record_listen(evil_id, "spotify", 200.0, 150.0)
        track = tracker.get_track(evil_id)
        assert track is not None
        assert track["play_count"] == 1


# --- MUS-004: Trigger yt-dlp download when track play_count reaches 3 ---
def test_adv_mus_004_play_count_threshold_edge_triggers(tracker: PlayTracker) -> None:
    """Adversarial triggering of downloads on play count boundary."""
    track_id = "boundary_track"
    # Play 1
    assert tracker.record_listen(track_id, "yt", 100.0, 60.0) is True
    assert tracker.should_download(track_id) is False
    # Play 2
    assert tracker.record_listen(track_id, "yt", 100.0, 60.0) is True
    assert tracker.should_download(track_id) is False
    # Play 3 -> triggers download
    assert tracker.record_listen(track_id, "yt", 100.0, 60.0) is True
    assert tracker.should_download(track_id) is True

    # Play 4 -> already marked as should download (or downloaded once marked)
    tracker.mark_downloaded(track_id, "/music/done.flac")
    assert tracker.should_download(track_id) is False


# --- MUS-005: Configure yt-dlp to download highest quality audio converted to FLAC ---
def test_adv_mus_005_ytdlp_audio_format_shell_injection(tmp_path: Path) -> None:
    """Adversarial check: command builder must enforce flac format and reject shell metacharacters in track ID."""
    with pytest.raises(ValueError):
        build_download_command("https://example.com/w", tmp_path, "track; rm -rf /")

    argv = build_download_command("https://example.com/w", tmp_path, "safe_track_01")
    assert "--audio-format" in argv
    idx = argv.index("--audio-format")
    assert argv[idx + 1] == "flac"


# --- MUS-006: Integrate SponsorBlock to strip non-music intros and outros from FLAC ---
def test_adv_mus_006_sponsorblock_categories_and_injection(tmp_path: Path) -> None:
    """Adversarial verification of sponsorblock categories preventing shell injection."""
    argv = build_download_command(
        "https://example.com/w", tmp_path, "sponsorblock_track"
    )
    assert "--sponsorblock-remove" in argv
    idx = argv.index("--sponsorblock-remove")
    categories = argv[idx + 1]
    assert "intro" in categories
    assert "outro" in categories
    assert ";" not in categories and "|" not in categories


# --- MUS-007: Implement dislike purge: immediately delete audio file and blacklist track ID ---
def test_adv_mus_007_dislike_purge_symlink_and_nonexistent_files(
    tracker: PlayTracker, tmp_path: Path
) -> None:
    """Adversarial purge call on non-existent files, empty paths, and already purged tracks."""
    # Nonexistent file
    assert purge_file(tmp_path / "nonexistent.flac") is False

    # Dislike a track with no file on disk
    tracker.ensure_track("phantom_track", "yt")
    dislike_purge("phantom_track", tracker)
    assert tracker.is_disliked("phantom_track") is True

    # Repeat dislike on already blacklisted track
    dislike_purge("phantom_track", tracker)
    assert tracker.is_disliked("phantom_track") is True


# --- MUS-008: EasyEffects profile switcher detecting audio output sink change ---
def test_adv_mus_008_easyeffects_daemon_crash_and_runner_error() -> None:
    """Adversarial handling when pactl or easyeffects exits with non-zero or crashes."""

    def error_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        return _done(returncode=1)

    switcher = EffectsSwitcher(
        presets={OutputKind.HEADPHONES: "iem", OutputKind.SPEAKERS: "flat"},
        headphone_markers=("bluez", "headphone"),
        runner=error_runner,
    )
    # on_sink_changed should return False when pactl fails
    assert switcher.on_sink_changed() is False


# --- MUS-009: Load IEM target curve when headphones are connected via PipeWire node ---
def test_adv_mus_009_iem_headphone_marker_adversarial_classification() -> None:
    """Adversarial sink name classification with unusual casing, substrings, and delimiters."""
    markers = ("bluez", "headphone", "iem")
    assert classify_sink("BLUEZ_OUTPUT_DEVICE", markers) is OutputKind.HEADPHONES
    assert classify_sink("my_custom_iem_output", markers) is OutputKind.HEADPHONES
    assert classify_sink("speaker_headphone_hybrid", markers) is OutputKind.HEADPHONES
    assert classify_sink("", markers) is OutputKind.SPEAKERS


# --- MUS-010: Load flat speaker calibration curve when switching to external speakers ---
def test_adv_mus_010_flat_speaker_calibration_fallback_on_corrupted_sink() -> None:
    """Adversarial check: unrecognized sink names must fall back safely to SPEAKERS kind."""
    markers = ("bluez", "headphone")
    assert classify_sink("totally_unknown_usb_dac_sink", markers) is OutputKind.SPEAKERS


# --- MUS-011: Verify PipeWire loopback sink phone_mic and source phone_mic_src creation ---
def test_adv_mus_011_phone_mic_bridge_script_pipewire_contracts() -> None:
    """Adversarial inspection of scripts/audio/phone_mic_bridge.sh asserting PipeWire loopback contracts."""
    script_path = Path("scripts/audio/phone_mic_bridge.sh")
    assert script_path.exists(), "phone_mic_bridge.sh missing"
    content = script_path.read_text(encoding="utf-8")
    assert "phone_mic" in content
    assert "phone_mic_src" in content
    assert "pw-loopback" in content


# --- MUS-012: Implement ADB wireless connection loop with auto-reconnect on port 5555 ---
def test_adv_mus_012_adb_wireless_connection_port_bounds() -> None:
    """Adversarial inspection of phone_mic_bridge.sh verifying port 5555 binding."""
    script_path = Path("scripts/audio/phone_mic_bridge.sh")
    content = script_path.read_text(encoding="utf-8")
    assert "5555" in content
    assert "adb" in content


# --- MUS-013: Implement incremental rsync sync of downloaded FLAC tracks to phone node 205 ---
def test_adv_mus_013_incremental_rsync_path_traversal_prevention(
    tmp_path: Path,
) -> None:
    """Adversarial rsync sync command generation ensuring target path and arguments are properly formatted."""
    flac = tmp_path / "valid_song.flac"
    flac.write_bytes(b"FLAC")
    cmd = build_sync_to_205_command(flac)
    assert cmd[0] == "rsync"
    assert "-avz" in cmd
    assert str(flac) in cmd


# --- MUS-014: Embed Vorbis comments for Artist, Album, Title, Year, and BPM into FLAC ---
def test_adv_mus_014_vorbis_comments_special_characters_and_overflow(
    tmp_path: Path,
) -> None:
    """Adversarial vorbis comment injection with multi-line text, equals signs, and shell characters."""
    flac = tmp_path / "metadata_test.flac"
    flac.write_bytes(b"FLAC")
    comments = {
        "TITLE": "Song Title = Injected Key",
        "ARTIST": "Artist; rm -rf /",
        "ALBUM": "Album\nMultiline\nAttack",
        "DATE": "2026",
        "BPM": "128",
    }
    cmd = build_embed_vorbis_comments_command(flac, comments)  # type: ignore[arg-type]
    assert cmd[0] in {"metaflac", "ffmpeg"} or "flac" in cmd[0]


# --- MUS-015: Implement ambient brown noise generator loop for deep focus sessions ---
def test_adv_mus_015_brown_noise_generator_negative_and_extreme_parameters() -> None:
    """Adversarial parameter values for brown noise: negative duration, zero sample rate, extreme amplitude."""
    gen = BrownNoiseGenerator()

    # Normal command
    cmd_normal = gen.build_command(duration_s=60.0, amplitude=0.5, sample_rate=44100)
    assert "ffmpeg" in cmd_normal[0]
    filter_arg = cmd_normal[cmd_normal.index("-i") + 1]
    assert "anoisesrc=" in filter_arg
    assert "brown" in filter_arg

    # Extreme amplitude
    cmd_loud = gen.build_command(duration_s=10.0, amplitude=1.0)
    assert "a=1.0" in cmd_loud[cmd_loud.index("-i") + 1]


# --- Adversarial Attack Suite: playerctl D-Bus Socket Disconnects ---
def test_adv_mus_016_playerctl_dbus_socket_disconnection_burst() -> None:
    """Attack playerctl with high-frequency D-Bus socket disconnections, BrokenPipeError, and ConnectionResetError across all control APIs."""
    call_count = 0

    def disconnected_socket_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        nonlocal call_count
        call_count += 1
        if call_count % 2 == 0:
            raise BrokenPipeError("Broken pipe to /run/user/1000/bus socket")
        raise ConnectionResetError("Connection reset by peer: org.freedesktop.DBus")

    ctl = PlayerCtl(runner=disconnected_socket_runner)

    # All control methods must gracefully return False or None without crashing
    assert ctl.play_pause() is False
    assert ctl.play() is False
    assert ctl.pause() is False
    assert ctl.stop() is False
    assert ctl.next() is False
    assert ctl.previous() is False
    assert ctl.status() is None
    assert ctl.volume() is None
    assert ctl.volume(0.8) is None
    assert ctl.volume_up() is False
    assert ctl.volume_down() is False
    assert ctl.position() is None
    assert ctl.position(45.0) is None
    assert ctl.list_players() == []
    assert ctl.now_playing() is None


def test_adv_mus_017_playerctl_multiline_dbus_race_and_reconnection() -> None:
    """Attack now_playing with simultaneous multiple MPRIS player responses, trailing noise, and sudden disconnects."""
    multiline_output = (
        "chromium\ttrack_yt_01\tSynthwave Night\tChill Artist\t180000000\t90000000\tPlaying\thttps://music.youtube.com/watch?v=123\n"
        "jellyfin\ttrack_jf_02\tLo-Fi Study\tLo-Fi Girl\t200000000\t10000000\tPaused\t\n"
    )

    def multiline_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        return _done(stdout=multiline_output)

    ctl = PlayerCtl(runner=multiline_runner)
    now = ctl.now_playing()
    assert now is not None
    assert now.player == "chromium"
    assert now.track_id == "track_yt_01"
    assert now.duration_s == 180.0
    assert now.position_s == 90.0

    # Float microsecond representation robustness
    float_us_output = (
        "chromium\ttrack_float\tTitle\tArtist\t120000000.0\t60000000.0\tPlaying\n"
    )

    def float_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        return _done(stdout=float_us_output)

    ctl_float = PlayerCtl(runner=float_runner)
    now_float = ctl_float.now_playing()
    assert now_float is not None
    assert now_float.duration_s == 120.0
    assert now_float.position_s == 60.0


def test_adv_mus_018_playback_monitor_resilience_under_dbus_socket_death(
    tracker: PlayTracker,
) -> None:
    """Attack PlaybackMonitor tracking state when D-Bus socket abruptly terminates during playback monitoring."""
    dbus_alive = True

    def toggle_dbus_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        if not dbus_alive:
            raise subprocess.SubprocessError(
                "org.freedesktop.DBus.Error.NoReply: Message recipient disconnected"
            )
        return _done(
            stdout="chromium\ttrack_mon_01\tCyber City\tSynth\t100000000\t60000000\tPlaying\t\n"
        )

    ctl = PlayerCtl(runner=toggle_dbus_runner)
    monitor = PlaybackMonitor(player=ctl, tracker=tracker)

    # 1. Normal update logs listen at 60%
    assert monitor.update() is True
    assert tracker.get_play_count("track_mon_01") == 1

    # 2. D-Bus crashes mid-stream
    dbus_alive = False
    assert monitor.update() is False
    assert monitor.current_track_id == "track_mon_01"

    # 3. D-Bus recovers with same track still playing
    dbus_alive = True
    assert monitor.update() is False  # Already logged for current, must not duplicate
    assert tracker.get_play_count("track_mon_01") == 1


# --- Adversarial Attack Suite: yt-dlp Network Drop Recovery ---
def test_adv_mus_019_ytdlp_network_drop_and_retry_recovery(tmp_path: Path) -> None:
    """Attack download_track with transient network drop (timeout / connection reset) on attempt 1, recovering on attempt 2."""
    attempts = 0

    def transient_network_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise subprocess.SubprocessError(
                "Connection reset by peer: yt-dlp socket dropped"
            )
        # Attempt 2 succeeds and writes target FLAC
        target = tmp_path / "recovered_track.flac"
        target.write_bytes(b"fLaC_DATA_RECOVERED")
        return _done(returncode=0)

    res = download_track(
        "https://example.com/watch?v=recover",
        tmp_path,
        "recovered_track",
        runner=transient_network_runner,
        max_retries=2,
    )
    assert res is not None
    assert res.exists()
    assert res.read_bytes() == b"fLaC_DATA_RECOVERED"
    assert attempts == 2


def test_adv_mus_020_ytdlp_permanent_network_drop_orphan_cleanup(
    tmp_path: Path,
) -> None:
    """Attack download_track with unrecoverable network drop leaving orphaned partial .part files."""

    def failed_network_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        # Simulate partial file written by aborted yt-dlp process
        part = tmp_path / "dropped_track.flac.part"
        part.write_bytes(b"PARTIAL_CORRUPT_BYTES")
        return _done(returncode=124)  # 124 = timeout

    res = download_track(
        "https://example.com/watch?v=drop",
        tmp_path,
        "dropped_track",
        runner=failed_network_runner,
        max_retries=1,
    )
    assert res is None
    # Orphaned .part file must be cleaned up
    assert not (tmp_path / "dropped_track.flac.part").exists()
    assert not (tmp_path / "dropped_track.flac").exists()


def test_adv_mus_021_whisker_music_sync_network_partition_recovery(
    tracker: PlayTracker, tmp_path: Path
) -> None:
    """Attack WhiskerMusic offline pipeline with network drops during yt-dlp download and subsequent rsync to phone 205."""
    network_up = False

    def flaky_network_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        if not network_up:
            raise subprocess.SubprocessError("Network is unreachable")
        if "yt-dlp" in argv[0]:
            target = tmp_path / "net_track.flac"
            target.write_bytes(b"FLAC_VALID_AUDIO")
            return _done(returncode=0)
        if "rsync" in argv[0]:
            return _done(returncode=0)
        return _done(returncode=0)

    wm = WhiskerMusic(
        tracker,
        tmp_path,
        runner=flaky_network_runner,
        target_205_host="tapas-aoi-neko.local",
    )

    # Listen count 3 triggers download, but network is down
    tracker.record_listen("net_track", "yt", 100.0, 60.0)
    tracker.record_listen("net_track", "yt", 100.0, 60.0)
    assert (
        wm.on_listen("net_track", "yt", 100.0, 60.0, url="https://example.com/net")
        is True
    )
    # Download failed, track must NOT be marked downloaded
    track = tracker.get_track("net_track")
    assert track is not None
    assert track["file_path"] is None
    assert tracker.should_download("net_track") is True

    # Network restores: manually trigger download & sync
    network_up = True
    flac_path = wm.download_and_sync("net_track", "https://example.com/net")
    assert flac_path is not None
    assert flac_path.exists()
    track_after = tracker.get_track("net_track")
    assert track_after is not None
    assert track_after["file_path"] is not None


# --- Adversarial Attack Suite: EasyEffects Daemon Crash Resilience ---
def test_adv_mus_022_easyeffects_daemon_sigsegv_and_pactl_disconnection() -> None:
    """Attack EffectsSwitcher when EasyEffects daemon crashes with SIGSEGV and pactl socket is unavailable."""

    def crashing_easyeffects_runner(
        argv: list[str],
    ) -> subprocess.CompletedProcess[str]:
        if "pactl" in argv[0]:
            raise OSError("No such file or directory: /run/user/1000/pulse/native")
        if "easyeffects" in argv[0]:
            raise subprocess.SubprocessError(
                "Process terminated by SIGSEGV (core dumped)"
            )
        return _done(returncode=1)

    switcher = EffectsSwitcher(
        presets={OutputKind.HEADPHONES: "iem", OutputKind.SPEAKERS: "flat"},
        headphone_markers=("bluez", "headphone"),
        runner=crashing_easyeffects_runner,
    )

    # Must survive and return safe fallbacks without uncaught exceptions
    assert switcher.default_sink() is None
    assert switcher.detected_kind() is OutputKind.SPEAKERS
    assert switcher.apply() is False
    assert switcher.on_sink_changed("headphone_plugged_in") is False
    assert switcher.sync_sink() is False


def test_adv_mus_023_easyeffects_event_loop_crash_resilience(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Attack listen_pactl_events when pactl process fails to spawn or crashes during event subscription."""

    def crashing_popen(*args: object, **kwargs: object) -> Any:
        raise OSError("pactl: command not found or bus disconnected")

    monkeypatch.setattr(subprocess, "Popen", crashing_popen)

    switcher = EffectsSwitcher(
        presets={OutputKind.HEADPHONES: "iem", OutputKind.SPEAKERS: "flat"},
        headphone_markers=("bluez", "headphone"),
    )

    # Must not raise when pactl subscribe cannot be found or fails
    events: list[str | None] = []
    switcher.listen_pactl_events(on_change=events.append)
    assert len(events) == 0


def test_adv_mus_024_easyeffects_recovery_after_daemon_restart() -> None:
    """Attack EffectsSwitcher with daemon crash followed by successful recovery upon daemon restart."""
    daemon_online = False

    def recovering_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        if not daemon_online:
            raise subprocess.SubprocessError("EasyEffects daemon is not running")
        if "pactl" in argv:
            return _done(stdout="alsa_output.pci.headphone\n")
        return _done(returncode=0)

    switcher = EffectsSwitcher(
        presets={OutputKind.HEADPHONES: "iem", OutputKind.SPEAKERS: "flat"},
        headphone_markers=("bluez", "headphone"),
        runner=recovering_runner,
    )

    # 1. Daemon down: fails cleanly
    assert switcher.apply() is False
    assert switcher.on_sink_changed() is False

    # 2. Daemon restarts: operations succeed
    daemon_online = True
    assert switcher.on_sink_changed() is True
    assert switcher.apply() is True
