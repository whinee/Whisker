"""WhiskerMusic backend: play tracking, offline acquisition, player and EasyEffects control."""

from .db import COUNT_THRESHOLD, DEFAULT_DB_PATH, DOWNLOAD_PLAY_COUNT, PlayTracker
from .downloader import (
    AUDIO_FORMAT,
    SPONSORBLOCK_CATEGORIES,
    TARGET_205_HOST,
    TARGET_205_PATH,
    WhiskerMusic,
    build_download_command,
    build_purge_from_205_command,
    build_sync_to_205_command,
    download_track,
    purge_file,
    purge_from_205,
    sync_to_205,
    validate_track_id,
)
from .easyeffects import (
    DEFAULT_HEADPHONE_MARKERS,
    DEFAULT_PRESETS,
    EffectsSwitcher,
    OutputKind,
    classify_sink,
    get_effects_switcher,
)
from .player import NowPlaying, PlayerCtl

__all__ = [
    "AUDIO_FORMAT",
    "COUNT_THRESHOLD",
    "DEFAULT_DB_PATH",
    "DEFAULT_HEADPHONE_MARKERS",
    "DEFAULT_PRESETS",
    "DOWNLOAD_PLAY_COUNT",
    "SPONSORBLOCK_CATEGORIES",
    "TARGET_205_HOST",
    "TARGET_205_PATH",
    "EffectsSwitcher",
    "NowPlaying",
    "OutputKind",
    "PlayTracker",
    "PlayerCtl",
    "WhiskerMusic",
    "build_download_command",
    "build_purge_from_205_command",
    "build_sync_to_205_command",
    "classify_sink",
    "download_track",
    "get_effects_switcher",
    "purge_file",
    "purge_from_205",
    "sync_to_205",
    "validate_track_id",
]
