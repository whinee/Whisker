"""Play tracking database for WhiskerMusic (`whisker_music.db`)."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

COUNT_THRESHOLD = 0.5
DOWNLOAD_PLAY_COUNT = 3

SCHEMA = """
CREATE TABLE IF NOT EXISTS tracks (
    track_id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    artist TEXT NOT NULL DEFAULT '',
    duration_s REAL NOT NULL DEFAULT 0,
    play_count INTEGER NOT NULL DEFAULT 0,
    liked INTEGER NOT NULL DEFAULT 0,
    blacklisted INTEGER NOT NULL DEFAULT 0,
    file_path TEXT
);
CREATE TABLE IF NOT EXISTS listens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    track_id TEXT NOT NULL REFERENCES tracks(track_id),
    listened_s REAL NOT NULL,
    duration_s REAL NOT NULL,
    skipped INTEGER NOT NULL,
    thumbs_down INTEGER NOT NULL,
    counted INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sync_queue (
    track_id TEXT PRIMARY KEY REFERENCES tracks(track_id),
    file_path TEXT NOT NULL,
    queued_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS disliked_tracks (
    track_id TEXT PRIMARY KEY REFERENCES tracks(track_id),
    created_at TEXT NOT NULL
);
"""


class PlayTracker:
    """Stores listens, play counts, likes, blacklist and the sync queue."""

    def __init__(self, path: str | Path) -> None:
        self._conn = sqlite3.connect(str(path))
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)

    def close(self) -> None:
        self._conn.close()

    def ensure_track(
        self,
        track_id: str,
        source: str = "unknown",
        title: str = "",
        artist: str = "",
        duration_s: float = 0.0,
    ) -> None:
        self._conn.execute(
            "INSERT OR IGNORE INTO tracks (track_id, source, title, artist, duration_s)"
            " VALUES (?, ?, ?, ?, ?)",
            (track_id, source, title, artist, duration_s),
        )
        self._conn.commit()

    def get_track(self, track_id: str) -> dict[str, object] | None:
        row = self._conn.execute(
            "SELECT * FROM tracks WHERE track_id = ?", (track_id,)
        ).fetchone()
        return dict(row) if row is not None else None

    def record_listen(
        self,
        track_id: str,
        source: str,
        duration_s: float,
        listened_s: float,
        *,
        skipped: bool = False,
        thumbs_down: bool = False,
        title: str = "",
        artist: str = "",
    ) -> bool:
        """Log a listen. Returns True when it counts toward play_count."""
        self.ensure_track(track_id, source, title, artist, duration_s)
        track = self.get_track(track_id)
        assert track is not None
        counted = (
            not skipped
            and not thumbs_down
            and not track["blacklisted"]
            and duration_s > 0
            and listened_s >= COUNT_THRESHOLD * duration_s
        )
        self._conn.execute(
            "INSERT INTO listens (track_id, listened_s, duration_s, skipped,"
            " thumbs_down, counted, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                track_id,
                listened_s,
                duration_s,
                int(skipped),
                int(thumbs_down),
                int(counted),
                datetime.now(UTC).isoformat(),
            ),
        )
        if counted:
            self._conn.execute(
                "UPDATE tracks SET play_count = play_count + 1 WHERE track_id = ?",
                (track_id,),
            )
        self._conn.commit()
        return counted

    def set_liked(self, track_id: str, liked: bool, source: str = "unknown") -> None:
        self.ensure_track(track_id, source)
        self._conn.execute(
            "UPDATE tracks SET liked = ? WHERE track_id = ?", (int(liked), track_id)
        )
        self._conn.commit()

    def should_download(self, track_id: str) -> bool:
        track = self.get_track(track_id)
        if track is None or track["blacklisted"] or track["file_path"]:
            return False
        return bool(track["liked"]) or int(track["play_count"]) >= DOWNLOAD_PLAY_COUNT  # type: ignore[call-overload]

    def mark_downloaded(
        self, track_id: str, file_path: str, source: str = "unknown"
    ) -> None:
        self.ensure_track(track_id, source)
        now = datetime.now(UTC).isoformat()
        self._conn.execute(
            "UPDATE tracks SET file_path = ? WHERE track_id = ?", (file_path, track_id)
        )
        self._conn.execute(
            "INSERT OR REPLACE INTO sync_queue (track_id, file_path, queued_at)"
            " VALUES (?, ?, ?)",
            (track_id, file_path, now),
        )
        self._conn.commit()

    def blacklist(self, track_id: str, source: str = "unknown") -> str | None:
        """Blacklist a track, clear its like and sync entry, and record in disliked_tracks. Returns its old file path."""
        self.ensure_track(track_id, source)
        track = self.get_track(track_id)
        assert track is not None
        old_file = track["file_path"]
        now = datetime.now(UTC).isoformat()
        self._conn.execute(
            "UPDATE tracks SET blacklisted = 1, liked = 0, file_path = NULL"
            " WHERE track_id = ?",
            (track_id,),
        )
        self._conn.execute("DELETE FROM sync_queue WHERE track_id = ?", (track_id,))
        self._conn.execute(
            "INSERT OR REPLACE INTO disliked_tracks (track_id, created_at) VALUES (?, ?)",
            (track_id, now),
        )
        self._conn.commit()
        return str(old_file) if old_file else None

    def dislike(self, track_id: str, source: str = "unknown") -> str | None:
        """Dislike a track: adds to permanent disliked_tracks blacklist and returns old file path to purge."""
        return self.blacklist(track_id, source=source)

    def is_disliked(self, track_id: str) -> bool:
        """Check if a track is in the permanent disliked_tracks blacklist."""
        row = self._conn.execute(
            "SELECT 1 FROM disliked_tracks WHERE track_id = ?", (track_id,)
        ).fetchone()
        return row is not None

    def disliked_tracks(self) -> list[str]:
        """Return all track IDs in the disliked_tracks blacklist."""
        rows = self._conn.execute(
            "SELECT track_id FROM disliked_tracks ORDER BY created_at"
        ).fetchall()
        return [str(row["track_id"]) for row in rows]

    def pending_sync(self) -> list[str]:
        rows = self._conn.execute(
            "SELECT file_path FROM sync_queue ORDER BY queued_at"
        ).fetchall()
        return [str(row["file_path"]) for row in rows]

    def mark_synced(self, track_id: str) -> None:
        self._conn.execute("DELETE FROM sync_queue WHERE track_id = ?", (track_id,))
        self._conn.commit()
