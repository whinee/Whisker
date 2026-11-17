"""Unit tests for the WhiskerMusic backend. No real audio, network or playerctl calls."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from whisker.music.db import PlayTracker
from whisker.music.downloader import build_download_command, download_track, purge_file
from whisker.music.easyeffects import EffectsSwitcher, OutputKind, classify_sink
from whisker.music.player import PlayerCtl


def _done(
    stdout: str = "", returncode: int = 0
) -> subprocess.CompletedProcess[str]:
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
    assert tracker.record_listen("b", "jellyfin", 100.0, 100.0, thumbs_down=True) is False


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
    assert argv[argv.index("--sponsorblock-remove") + 1] == "intro,outro"
    assert argv[-1] == "https://example.invalid/w"


def test_build_command_rejects_unsafe_track_id(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        build_download_command("https://example.invalid/w", tmp_path, "../etc")


def test_download_track_returns_path_on_success(tmp_path: Path) -> None:
    def fake_runner(argv: list[str]) -> subprocess.CompletedProcess[str]:
        (tmp_path / "vid_02.flac").write_bytes(b"fLaC")
        return _done()

    result = download_track("https://example.invalid/x", tmp_path, "vid_02", runner=fake_runner)
    assert result == tmp_path / "vid_02.flac"


def test_download_track_returns_none_on_failure(tmp_path: Path) -> None:
    result = download_track(
        "https://example.invalid/x", tmp_path, "vid_03", runner=lambda _: _done(returncode=1)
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
    assert classify_sink("alsa_output.pci-0000.analog-stereo", markers) is OutputKind.SPEAKERS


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
