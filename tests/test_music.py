"""Unit tests for the WhiskerMusic backend. No real audio, network or playerctl calls."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from whisker.music.db import PlayTracker
from whisker.music.downloader import (
    WhiskerMusic,
    build_download_command,
    build_embed_vorbis_comments_command,
    build_purge_from_205_command,
    build_sync_to_205_command,
    download_track,
    embed_vorbis_comments,
    purge_file,
    purge_from_205,
    sync_to_205,
    validate_track_id,
)
from whisker.music.easyeffects import EffectsSwitcher, OutputKind, classify_sink
from whisker.music.player import (
    BrownNoiseGenerator,
    NowPlaying,
    PlaybackMonitor,
    PlayerCtl,
    dislike_purge,
    generate_brown_noise_pcm,
)
from whisker.music.sync import (
    build_incremental_rsync_command,
    incremental_sync_flac,
    sync_pending_tracks,
)


def _done(stdout: str = "", returncode: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout)


@pytest.fixture
def tracker(tmp_path: Path) -> PlayTracker:
    db = PlayTracker(tmp_path / "whisker_music.db")
    yield db
    db.close()


def test_listen_counts_at_exactly_half(tracker: PlayTracker) -> None:
    assert tracker.record_listen("abc", "youtube_music", 200.0, 100.0) is True


def test_listen_below_half_does_not_count(tracker: PlayTracker) -> None:
    assert tracker.record_listen("abc", "youtube_music", 200.0, 99.9) is False
    assert tracker.get_track("abc")["play_count"] == 0  # type: ignore[index]


def test_skip_or_thumbs_down_never_counts(tracker: PlayTracker) -> None:
    assert tracker.record_listen("a", "jellyfin", 100.0, 100.0, skipped=True) is False
    assert (
        tracker.record_listen("b", "jellyfin", 100.0, 100.0, thumbs_down=True) is False
    )


def test_zero_duration_does_not_count(tracker: PlayTracker) -> None:
    assert tracker.record_listen("z", "jellyfin", 0.0, 0.0) is False


def test_third_counted_listen_triggers_download(tracker: PlayTracker) -> None:
    for _ in range(2):
        tracker.record_listen("t", "spotify_web", 100.0, 60.0)
    assert tracker.should_download("t") is False
    tracker.record_listen("t", "spotify_web", 100.0, 60.0)
    assert tracker.should_download("t") is True


def test_liked_track_downloads_without_plays(tracker: PlayTracker) -> None:
    tracker.ensure_track("liked", "youtube_music")
    assert tracker.should_download("liked") is False
    tracker.set_liked("liked", True)
    assert tracker.should_download("liked") is True


def test_downloaded_track_is_not_queued_again(tracker: PlayTracker) -> None:
    tracker.set_liked("done", True)
    tracker.mark_downloaded("done", "/lib/done.flac")
    assert tracker.should_download("done") is False
    assert tracker.pending_sync() == ["/lib/done.flac"]
    tracker.mark_synced("done")
    assert tracker.pending_sync() == []


def test_blacklist_clears_state_and_returns_file_to_purge(tracker: PlayTracker) -> None:
    tracker.set_liked("bad", True)
    tracker.mark_downloaded("bad", "/lib/bad.flac")
    assert tracker.blacklist("bad") == "/lib/bad.flac"
    track = tracker.get_track("bad")
    assert track is not None
    assert track["blacklisted"] == 1
    assert track["liked"] == 0
    assert track["file_path"] is None
    assert tracker.pending_sync() == []
    assert tracker.should_download("bad") is False


def test_blacklisted_track_never_counts_again(tracker: PlayTracker) -> None:
    tracker.blacklist("gone")
    assert tracker.record_listen("gone", "jellyfin", 100.0, 100.0) is False


def test_blacklist_unknown_track_returns_none(tracker: PlayTracker) -> None:
    assert tracker.blacklist("never-seen") is None
    track = tracker.get_track("never-seen")
    assert track is not None
    assert track["blacklisted"] == 1


def test_build_command_strips_intro_outro_and_embeds_flac(tmp_path: Path) -> None:
    argv = build_download_command("https://example.invalid/w", tmp_path, "vid_01")
    assert argv[0] == "yt-dlp"
    assert argv[argv.index("--audio-format") + 1] == "flac"
    assert "--embed-metadata" in argv
    assert "--embed-thumbnail" in argv
    assert argv[argv.index("--sponsorblock-remove") + 1] == "intro,outro,music_offtopic"
    assert argv[-1] == "https://example.invalid/w"


def test_build_command_rejects_unsafe_track_id(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        build_download_command("https://example.invalid/w", tmp_path, "../etc")


def test_validate_track_id_rejects_mpris_path_and_slash() -> None:
    with pytest.raises(ValueError):
        validate_track_id("/org/mpris/MediaPlayer2/Track/1")
    with pytest.raises(ValueError):
        validate_track_id("/a/b")
    validate_track_id("yt_abc-123")


def test_download_track_returns_path_on_success(tmp_path: Path) -> None:
    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        (tmp_path / "vid_02.flac").write_bytes(b"fLaC")
        return _done()

    result = download_track(
        "https://example.invalid/x", tmp_path, "vid_02", runner=fake_runner
    )
    assert result == tmp_path / "vid_02.flac"


def test_download_track_returns_none_on_failure(tmp_path: Path) -> None:
    result = download_track(
        "https://example.invalid/x",
        tmp_path,
        "vid_03",
        runner=lambda _: _done(returncode=1),
    )
    assert result is None


def test_purge_file_removes_and_reports(tmp_path: Path) -> None:
    target = tmp_path / "gone.flac"
    target.write_bytes(b"x")
    assert purge_file(target) is True
    assert not target.exists()
    assert purge_file(target) is False


def test_player_now_playing_parses_metadata() -> None:
    line = "chromium\t/org/mpris/x\tSong\tArtist\t215000000\t1000000\tPlaying"

    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        return _done(stdout=line + "\n")

    now = PlayerCtl(runner=fake_runner).now_playing()
    assert now is not None
    assert now.player == "chromium"
    assert now.duration_s == 215.0
    assert now.position_s == 1.0
    assert now.status == "Playing"


def test_player_returns_none_when_nothing_plays() -> None:
    assert PlayerCtl(runner=lambda _: _done(returncode=1)).now_playing() is None


def test_player_targets_source_with_argv_list() -> None:
    calls: list[list[str]] = []

    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        return _done()

    PlayerCtl(runner=fake_runner, source="jellyfin").play_pause()
    assert calls == [["playerctl", "--player", "jellyfin", "play-pause"]]


def test_classify_sink_matches_configured_markers() -> None:
    markers = ("bluez", "headphone", "iem")
    assert classify_sink("bluez_output.AA_BB.1", markers) is OutputKind.HEADPHONES
    assert (
        classify_sink("alsa_output.pci-0000.analog-stereo", markers)
        is OutputKind.SPEAKERS
    )


def _switcher(sink: str, calls: list[list[str]]) -> EffectsSwitcher:
    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        if argv[:2] == ["pactl", "get-default-sink"]:
            return _done(stdout=sink)
        return _done()

    return EffectsSwitcher(
        presets={OutputKind.HEADPHONES: "phones", OutputKind.SPEAKERS: "speakers"},
        headphone_markers=("bluez",),
        runner=fake_runner,
    )


def test_sink_change_loads_matching_preset() -> None:
    calls: list[list[str]] = []
    switcher = _switcher("bluez_output.x", calls)
    assert switcher.on_sink_changed() is True
    assert ["easyeffects", "-l", "phones"] in calls


def test_manual_toggle_overrides_then_sink_change_resets() -> None:
    calls: list[list[str]] = []
    switcher = _switcher("alsa_output.speakers", calls)
    assert switcher.active_kind() is OutputKind.SPEAKERS
    assert switcher.toggle() is OutputKind.HEADPHONES
    assert ["easyeffects", "-l", "phones"] in calls
    assert switcher.on_sink_changed() is True
    assert switcher.active_kind() is OutputKind.SPEAKERS


def test_dislike_records_in_disliked_tracks_and_returns_file(
    tracker: PlayTracker,
) -> None:
    tracker.set_liked("disliked_01", True)
    tracker.mark_downloaded("disliked_01", "/lib/disliked_01.flac")
    assert tracker.is_disliked("disliked_01") is False
    old_file = tracker.dislike("disliked_01")
    assert old_file == "/lib/disliked_01.flac"
    assert tracker.is_disliked("disliked_01") is True
    assert "disliked_01" in tracker.disliked_tracks()
    track = tracker.get_track("disliked_01")
    assert track is not None
    assert track["blacklisted"] == 1
    assert track["liked"] == 0
    assert track["file_path"] is None


def test_build_sync_to_205_command(tmp_path: Path) -> None:
    flac_file = tmp_path / "song.flac"
    flac_file.write_bytes(b"flac")
    argv_rsync = build_sync_to_205_command(flac_file)
    assert argv_rsync[0] == "rsync"
    assert argv_rsync[1] == "-avz"
    assert argv_rsync[2] == str(flac_file)
    assert "tapas-aoi-neko.local:/storage/emulated/0/systems/Music/" in argv_rsync[3]

    argv_adb = build_sync_to_205_command(flac_file, method="adb")
    assert argv_adb == [
        "adb",
        "push",
        str(flac_file),
        "/storage/emulated/0/systems/Music/",
    ]


def test_sync_to_205_runner(tmp_path: Path) -> None:
    flac_file = tmp_path / "song.flac"
    flac_file.write_bytes(b"flac")
    calls: list[list[str]] = []

    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        return _done()

    assert sync_to_205(flac_file, runner=fake_runner) is True
    assert len(calls) == 1
    assert calls[0][0] == "rsync"


def test_build_purge_from_205_command() -> None:
    argv_ssh = build_purge_from_205_command("track123")
    assert argv_ssh == [
        "ssh",
        "-o",
        "ConnectTimeout=5",
        "-o",
        "BatchMode=yes",
        "tapas-aoi-neko.local",
        "rm -f /storage/emulated/0/systems/Music/track123.flac",
    ]

    argv_adb = build_purge_from_205_command("track123", method="adb")
    assert argv_adb == [
        "adb",
        "shell",
        "rm",
        "-f",
        "/storage/emulated/0/systems/Music/track123.flac",
    ]


def test_purge_from_205_runner() -> None:
    calls: list[list[str]] = []

    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        return _done()

    assert purge_from_205("track123", runner=fake_runner) is True
    assert len(calls) == 1
    assert calls[0][0] == "ssh"


def test_whisker_music_third_listen_downloads_and_syncs(
    tracker: PlayTracker, tmp_path: Path
) -> None:
    calls: list[list[str]] = []

    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        if argv[0] == "yt-dlp":
            (tmp_path / "hit_01.flac").write_bytes(b"fLaC")
        return _done()

    wm = WhiskerMusic(tracker, tmp_path, runner=fake_runner)
    url = "https://youtube.com/watch?v=hit_01"

    # 1st listen: counts, should not download
    assert wm.on_listen("hit_01", "youtube_music", 200.0, 110.0, url=url) is True
    assert tracker.should_download("hit_01") is False

    # 2nd listen: counts, should not download
    assert wm.on_listen("hit_01", "youtube_music", 200.0, 120.0, url=url) is True
    assert tracker.should_download("hit_01") is False

    # 3rd listen: counts, reaches threshold >= 3 -> triggers download & sync
    assert wm.on_listen("hit_01", "youtube_music", 200.0, 105.0, url=url) is True
    track = tracker.get_track("hit_01")
    assert track is not None
    assert track["play_count"] == 3
    assert track["file_path"] == str(tmp_path / "hit_01.flac")
    assert tracker.pending_sync() == []  # sync_to_205 succeeded so mark_synced called
    # Verify yt-dlp was run
    assert any(c[0] == "yt-dlp" and "hit_01" in " ".join(c) for c in calls)
    # Verify sync to 205 was run
    assert any(c[0] == "rsync" and str(tmp_path / "hit_01.flac") in c for c in calls)


def test_whisker_music_like_triggers_download_and_sync(
    tracker: PlayTracker, tmp_path: Path
) -> None:
    calls: list[list[str]] = []

    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        if argv[0] == "yt-dlp":
            (tmp_path / "liked_01.flac").write_bytes(b"fLaC")
        return _done()

    wm = WhiskerMusic(tracker, tmp_path, runner=fake_runner)
    assert (
        wm.on_like(
            "liked_01",
            url="https://youtube.com/watch?v=liked_01",
            source="youtube_music",
        )
        is True
    )
    track = tracker.get_track("liked_01")
    assert track is not None
    assert track["liked"] == 1
    assert track["file_path"] == str(tmp_path / "liked_01.flac")
    assert tracker.pending_sync() == []


def test_whisker_music_dislike_purges_local_and_remote(
    tracker: PlayTracker, tmp_path: Path
) -> None:
    calls: list[list[str]] = []
    local_file = tmp_path / "unwanted.flac"
    local_file.write_bytes(b"fLaC")

    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        return _done()

    wm = WhiskerMusic(tracker, tmp_path, runner=fake_runner)
    tracker.ensure_track("unwanted", "youtube_music")
    tracker.mark_downloaded("unwanted", str(local_file))

    # Dislike purges local file, purges from 205, and adds to disliked_tracks blacklist
    assert wm.on_dislike("unwanted") is True
    assert not local_file.exists()
    assert tracker.is_disliked("unwanted") is True
    assert "unwanted" in tracker.disliked_tracks()
    track = tracker.get_track("unwanted")
    assert track is not None
    assert track["blacklisted"] == 1
    assert track["file_path"] is None
    # Verify remote purge on 205 was called
    assert any(
        c[0] == "ssh" and "rm -f" in " ".join(c) and "unwanted.flac" in " ".join(c)
        for c in calls
    )


def test_whisker_music_listen_thumbs_down_triggers_dislike(
    tracker: PlayTracker, tmp_path: Path
) -> None:
    calls: list[list[str]] = []
    local_file = tmp_path / "thumbed_down.flac"
    local_file.write_bytes(b"fLaC")

    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        return _done()

    wm = WhiskerMusic(tracker, tmp_path, runner=fake_runner)
    tracker.mark_downloaded("thumbed_down", str(local_file))

    # Listen with thumbs_down=True immediately triggers dislike and purge
    assert (
        wm.on_listen("thumbed_down", "youtube_music", 200.0, 180.0, thumbs_down=True)
        is False
    )
    assert not local_file.exists()
    assert tracker.is_disliked("thumbed_down") is True


def test_playerctl_mpris_extended_bindings() -> None:
    calls: list[list[str]] = []

    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        if argv[-1] == "-l":
            return _done(stdout="chromium\njellyfin\n")
        if argv[-1] == "volume":
            return _done(stdout="0.75\n")
        if argv[-1] == "position":
            return _done(stdout="42.5\n")
        return _done()

    player = PlayerCtl(runner=fake_runner, source="chromium")
    assert player.play() is True
    assert calls[-1] == ["playerctl", "--player", "chromium", "play"]

    assert player.pause() is True
    assert calls[-1] == ["playerctl", "--player", "chromium", "pause"]

    assert player.stop() is True
    assert calls[-1] == ["playerctl", "--player", "chromium", "stop"]

    assert player.volume_up(0.05) is True
    assert calls[-1] == ["playerctl", "--player", "chromium", "volume", "+0.05"]

    assert player.volume_down(0.05) is True
    assert calls[-1] == ["playerctl", "--player", "chromium", "volume", "-0.05"]

    assert player.volume(0.8) == 0.8
    assert calls[-1] == ["playerctl", "--player", "chromium", "volume", "0.80"]

    assert player.volume() == 0.75
    assert calls[-1] == ["playerctl", "--player", "chromium", "volume"]

    assert player.position() == 42.5
    assert calls[-1] == ["playerctl", "--player", "chromium", "position"]

    assert player.position(100.0) == 100.0
    assert calls[-1] == ["playerctl", "--player", "chromium", "position", "100.0"]

    players = player.list_players()
    assert players == ["chromium", "jellyfin"]
    assert calls[-1] == ["playerctl", "-l"]


def test_tracker_get_play_count_and_staging_list(tracker: PlayTracker) -> None:
    tracker.ensure_track(
        "t1", "youtube_music", title="Song 1", artist="Artist 1", duration_s=200.0
    )
    assert tracker.get_play_count("t1") == 0

    # Under 50%: does not count
    tracker.record_listen("t1", "youtube_music", 200.0, 50.0)
    assert tracker.get_play_count("t1") == 0

    # Over 50%: counts
    tracker.record_listen("t1", "youtube_music", 200.0, 110.0)
    assert tracker.get_play_count("t1") == 1

    # Mark downloaded adds to staging list
    tracker.mark_downloaded("t1", "/music/t1.flac")
    staged = tracker.staging_list()
    assert len(staged) == 1
    assert staged[0]["track_id"] == "t1"
    assert staged[0]["file_path"] == "/music/t1.flac"
    assert staged[0]["title"] == "Song 1"
    assert staged[0]["artist"] == "Artist 1"


def test_whisker_music_staging_list_delegates(
    tracker: PlayTracker, tmp_path: Path
) -> None:
    wm = WhiskerMusic(tracker, tmp_path, runner=lambda _: _done())
    tracker.ensure_track("track_staged", "jellyfin", title="Jelly", artist="Fin")
    tracker.mark_downloaded("track_staged", str(tmp_path / "staged.flac"))
    staged = wm.staging_list()
    assert len(staged) == 1
    assert staged[0]["track_id"] == "track_staged"


def test_disliked_track_never_counts_even_if_not_marked_skipped(
    tracker: PlayTracker,
) -> None:
    tracker.dislike("dis_01")
    assert tracker.is_disliked("dis_01") is True
    # Listen over 50% should NOT count
    assert tracker.record_listen("dis_01", "youtube_music", 200.0, 150.0) is False
    assert tracker.get_play_count("dis_01") == 0


def test_get_effects_switcher_defaults() -> None:
    calls: list[list[str]] = []

    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        if argv[:2] == ["pactl", "get-default-sink"]:
            return _done(stdout="bluez_output.headphones")
        return _done()

    from whisker.music.easyeffects import get_effects_switcher

    switcher = get_effects_switcher(runner=fake_runner)
    assert switcher.detected_kind() is OutputKind.HEADPHONES
    assert switcher.active_kind() is OutputKind.HEADPHONES
    assert switcher.toggle() is OutputKind.SPEAKERS
    assert ["easyeffects", "-l", "Speaker-Preset"] in calls


def test_default_runner_gives_yt_dlp_longer_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from whisker.music import downloader

    seen: dict[str, float] = {}

    def fake_run(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen[argv[0]] = float(kwargs["timeout"])  # type: ignore[arg-type]
        return _done()

    monkeypatch.setattr(downloader.subprocess, "run", fake_run)
    downloader.default_runner(["yt-dlp", "--version"])
    downloader.default_runner(["ssh", "host", "true"])
    assert seen["yt-dlp"] >= 600.0
    assert seen["ssh"] == 15.0


def test_db_play_timestamps_and_history(tracker: PlayTracker) -> None:
    tracker.ensure_track("track_time", "youtube_music", duration_s=100.0)
    assert tracker.get_play_timestamps("track_time") == []
    # Play below 50% does not add timestamp
    tracker.record_listen("track_time", "youtube_music", 100.0, 40.0)
    assert tracker.get_play_timestamps("track_time") == []
    # Play above 50% adds timestamp
    tracker.record_listen("track_time", "youtube_music", 100.0, 60.0)
    ts = tracker.get_play_timestamps("track_time")
    assert len(ts) == 1
    assert "T" in ts[0]
    # Check history
    history = tracker.get_play_history("track_time")
    assert len(history) == 2
    assert history[0]["counted"] == 0
    assert history[1]["counted"] == 1


def test_playerctl_dbus_monitor_tracking_threshold(tracker: PlayTracker) -> None:
    events: list[tuple[str, str, float, float]] = []

    def on_played(tid: str, player: str, dur: float, pos: float) -> None:
        events.append((tid, player, dur, pos))

    monitor = PlaybackMonitor(tracker=tracker, threshold=0.5, on_played=on_played)

    # 1. Below 50%: does not trigger log
    now1 = NowPlaying(
        player="chromium",
        track_id="mpris_01",
        title="Title 1",
        artist="Artist 1",
        duration_s=200.0,
        position_s=80.0,
        status="Playing",
    )
    assert monitor.update(now1) is False
    assert tracker.get_play_count("mpris_01") == 0
    assert events == []

    # 2. Exceeds 50%: triggers log
    now2 = NowPlaying(
        player="chromium",
        track_id="mpris_01",
        title="Title 1",
        artist="Artist 1",
        duration_s=200.0,
        position_s=105.0,
        status="Playing",
    )
    assert monitor.update(now2) is True
    assert tracker.get_play_count("mpris_01") == 1
    assert len(events) == 1
    assert events[0][0] == "mpris_01"

    # 3. Continued play of same track above 50%: idempotent, does not log duplicate
    now3 = NowPlaying(
        player="chromium",
        track_id="mpris_01",
        title="Title 1",
        artist="Artist 1",
        duration_s=200.0,
        position_s=150.0,
        status="Playing",
    )
    assert monitor.update(now3) is False
    assert tracker.get_play_count("mpris_01") == 1


def test_playerctl_monitor_build_command() -> None:
    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        return _done()

    player = PlayerCtl(runner=fake_runner, source="spotify")
    cmd = player.build_monitor_command()
    assert cmd[0] == "playerctl"
    assert "--follow" in cmd
    assert "metadata" in cmd
    assert "--player" in cmd
    assert cmd[cmd.index("--player") + 1] == "spotify"


def test_player_dislike_purge_deletes_file_and_blacklists(
    tracker: PlayTracker, tmp_path: Path
) -> None:
    calls: list[list[str]] = []

    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        return _done()

    flac_file = tmp_path / "bad_song.flac"
    flac_file.write_bytes(b"flac")
    tracker.ensure_track("bad_song", "spotify")
    tracker.mark_downloaded("bad_song", str(flac_file))

    assert (
        dislike_purge("bad_song", tracker, library_dir=tmp_path, runner=fake_runner)
        is True
    )
    assert not flac_file.exists()
    assert tracker.is_disliked("bad_song") is True
    assert tracker.get_track("bad_song")["blacklisted"] == 1  # type: ignore[index]
    # Check remote purge call on 205
    assert any("ssh" in c and "bad_song.flac" in " ".join(c) for c in calls)


def test_playerctl_dislike_purge_method(tracker: PlayTracker, tmp_path: Path) -> None:
    line = "chromium\tnow_bad\tBadSong\tBadArtist\t120000000\t10000000\tPlaying"
    calls: list[list[str]] = []

    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        if "metadata" in argv:
            return _done(stdout=line + "\n")
        return _done()

    player = PlayerCtl(runner=fake_runner, source="chromium")
    flac_file = tmp_path / "now_bad.flac"
    flac_file.write_bytes(b"flac")
    tracker.ensure_track("now_bad", "chromium")
    tracker.mark_downloaded("now_bad", str(flac_file))

    assert player.dislike_purge(tracker=tracker, library_dir=tmp_path) is True
    assert not flac_file.exists()
    assert tracker.is_disliked("now_bad") is True


def test_easyeffects_iem_target_and_speaker_curves() -> None:
    calls: list[list[str]] = []

    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        return _done()

    switcher = EffectsSwitcher(
        presets={
            OutputKind.HEADPHONES: "IEM-Target-Curve",
            OutputKind.SPEAKERS: "Flat-Speaker-Calibration",
        },
        headphone_markers=("bluez", "headphone", "iem", "analog-output-headphones"),
        runner=fake_runner,
    )

    # 1. PipeWire headphone node -> loads IEM target curve
    assert (
        switcher.on_sink_changed(
            "alsa_output.pci-0000_00_1f.3.analog-output-headphones"
        )
        is True
    )
    assert ["easyeffects", "-l", "IEM-Target-Curve"] in calls

    # 2. Speaker node -> loads flat speaker calibration curve
    assert (
        switcher.on_sink_changed("alsa_output.pci-0000_00_1f.3.analog-stereo") is True
    )
    assert ["easyeffects", "-l", "Flat-Speaker-Calibration"] in calls


def test_sync_to_205_incremental_commands(tmp_path: Path) -> None:
    lib_dir = tmp_path / "music"
    lib_dir.mkdir()
    (lib_dir / "song1.flac").write_bytes(b"fLaC")

    argv = build_incremental_rsync_command(lib_dir)
    assert argv[0] == "rsync"
    assert "-avz" in argv
    assert "--partial" in argv
    assert "--update" in argv
    assert "tapas-aoi-neko.local:/storage/emulated/0/systems/Music/" in argv[-1]

    calls: list[list[str]] = []

    def fake_runner(a: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(a)
        return _done()

    assert incremental_sync_flac(lib_dir, runner=fake_runner) is True
    assert len(calls) == 1
    assert calls[0][0] == "rsync"


def test_sync_pending_tracks(tracker: PlayTracker, tmp_path: Path) -> None:
    f1 = tmp_path / "s1.flac"
    f1.write_bytes(b"flac")
    tracker.ensure_track("s1", "yt")
    tracker.mark_downloaded("s1", str(f1))

    calls: list[list[str]] = []

    def fake_runner(a: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(a)
        return _done()

    synced = sync_pending_tracks(tracker, runner=fake_runner)
    assert synced == [str(f1)]
    assert tracker.pending_sync() == []


def test_vorbis_comments_embedding(tmp_path: Path) -> None:
    src_flac = tmp_path / "track_tag.flac"
    src_flac.write_bytes(b"flac")
    calls: list[list[str]] = []

    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        # Simulate creating tagged output file
        out_path = Path(argv[-1])
        out_path.write_bytes(b"tagged_flac")
        return _done()

    cmd = build_embed_vorbis_comments_command(
        src_flac,
        tmp_path / "out.flac",
        artist="ArtistX",
        album="AlbumY",
        title="TitleZ",
        year=2026,
        bpm=128,
    )
    assert cmd[0] == "ffmpeg"
    assert "-metadata" in cmd
    assert "ARTIST=ArtistX" in cmd
    assert "ALBUM=AlbumY" in cmd
    assert "TITLE=TitleZ" in cmd
    assert "DATE=2026" in cmd
    assert "BPM=128" in cmd

    assert (
        embed_vorbis_comments(
            src_flac,
            artist="ArtistX",
            album="AlbumY",
            title="TitleZ",
            year=2026,
            bpm=128,
            runner=fake_runner,
        )
        is True
    )
    assert src_flac.read_bytes() == b"tagged_flac"


def test_brown_noise_generator_and_pcm() -> None:
    # Test PCM generation
    wav_bytes = generate_brown_noise_pcm(duration_s=0.05, sample_rate=8000)
    assert wav_bytes[:4] == b"RIFF"
    assert b"WAVE" in wav_bytes[:16]

    calls: list[list[str]] = []

    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        return _done()

    gen = BrownNoiseGenerator(runner=fake_runner)
    cmd = gen.build_command(duration_s=30.0, amplitude=0.4)
    assert cmd[0] == "ffmpeg"
    assert any("anoisesrc=" in arg and "c=brown" in arg for arg in cmd)

    class FakeProc:
        def poll(self) -> None:
            return None

        def terminate(self) -> None:
            pass

        def wait(self, timeout: float = 2.0) -> None:
            pass

    assert gen.start(popen_fn=lambda *args, **kwargs: FakeProc()) is True
    assert gen.is_running() is True
    assert gen.stop() is True
    assert gen.is_running() is False


def test_playerctl_brown_noise_integration() -> None:
    player = PlayerCtl(runner=lambda _: _done())

    class FakeProc:
        def poll(self) -> None:
            return None

        def terminate(self) -> None:
            pass

        def wait(self, timeout: float = 2.0) -> None:
            pass

    assert player.start_brown_noise(popen_fn=lambda *args, **kwargs: FakeProc()) is True
    assert player.is_brown_noise_running() is True
    assert player.stop_brown_noise() is True
    assert player.is_brown_noise_running() is False


def test_phone_mic_bridge_script_syntax_and_structure() -> None:
    script_path = Path("scripts/audio/phone_mic_bridge.sh")
    assert script_path.exists()
    content = script_path.read_text()
    assert "node.name=phone_mic" in content
    assert "node.name=phone_mic_src" in content
    assert "5555" in content
    assert "adb connect" in content
    res = subprocess.run(
        ["bash", "-n", str(script_path)], check=False, capture_output=True, text=True
    )
    assert res.returncode == 0


def test_playerctl_missing_binary_graceful_fallback_and_typed_error() -> None:
    from whisker.music.player import PlayerCtl, PlayerNotFoundError

    def broken_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        raise FileNotFoundError(2, "No such file or directory: 'playerctl'")

    # Default: graceful fallback status without unhandled crash
    player = PlayerCtl(runner=broken_runner)
    assert player.play_pause() is False
    assert player.play() is False
    assert player.pause() is False
    assert player.stop() is False
    assert player.next() is False
    assert player.previous() is False
    assert player.status() is None
    assert player.volume() is None
    assert player.list_players() == []
    assert player.now_playing() is None

    # Explicit raise_on_missing: raises typed PlayerNotFoundError
    strict_player = PlayerCtl(runner=broken_runner, raise_on_missing=True)
    with pytest.raises(
        PlayerNotFoundError, match=r"playerctl binary not found in PATH"
    ):
        strict_player.play_pause()
    with pytest.raises(
        PlayerNotFoundError, match=r"playerctl binary not found in PATH"
    ):
        strict_player.list_players()
