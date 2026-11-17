"""WhiskerMusic backend: play tracking, offline acquisition, player and EasyEffects control."""

from .db import COUNT_THRESHOLD, DOWNLOAD_PLAY_COUNT, PlayTracker
from .downloader import (
    AUDIO_FORMAT,
    SPONSORBLOCK_CATEGORIES,
    build_download_command,
    download_track,
    purge_file,
)
from .easyeffects import EffectsSwitcher, OutputKind, classify_sink
from .player import NowPlaying, PlayerCtl

__all__ = [
    "AUDIO_FORMAT",
    "COUNT_THRESHOLD",
    "DOWNLOAD_PLAY_COUNT",
    "SPONSORBLOCK_CATEGORIES",
    "EffectsSwitcher",
    "NowPlaying",
    "OutputKind",
    "PlayTracker",
    "PlayerCtl",
    "build_download_command",
    "classify_sink",
    "download_track",
    "purge_file",
]
