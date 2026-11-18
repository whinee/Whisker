"""Play tracking database for WhiskerMusic (`whisker_music.db`)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from ..db import EngineManager

COUNT_THRESHOLD = 0.5
DOWNLOAD_PLAY_COUNT = 3
DEFAULT_DB_PATH = Path("whisker_music.db")


class PlayTracker:
    """Stores listens, play counts, likes, blacklist and the sync queue."""

    def __init__(self, path: str | Path = DEFAULT_DB_PATH) -> None:
        self._manager = EngineManager(path=path)

    def close(self) -> None:
        self._manager.dispose()

    def ensure_track(
        self,
        track_id: str,
        source: str = "unknown",
        title: str = "",
        artist: str = "",
        duration_s: float = 0.0,
    ) -> None:
        with self._manager.begin() as tx:
            tx.execute(
                "INSERT OR IGNORE INTO tracks (track_id, source, title, artist, duration_s)"
                " VALUES (?, ?, ?, ?, ?)",
                (track_id, source, title, artist, duration_s),
            )

    def get_track(self, track_id: str) -> dict[str, object] | None:
        with self._manager.begin() as tx:
            row = tx.execute(
                "SELECT * FROM tracks WHERE track_id = ?", (track_id,)
            ).fetchone()
        return dict(row) if row is not None else None

    def get_play_count(self, track_id: str) -> int:
        """Return the number of qualified listens (>= 50% without skip or dislike)."""
        track = self.get_track(track_id)
        return int(track["play_count"]) if track is not None else 0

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
            and not self.is_disliked(track_id)
            and duration_s > 0
            and listened_s >= COUNT_THRESHOLD * duration_s
        )
        with self._manager.begin() as tx:
            tx.execute(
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
                tx.execute(
                    "UPDATE tracks SET play_count = play_count + 1 WHERE track_id = ?",
                    (track_id,),
                )
        return counted

    def set_liked(self, track_id: str, liked: bool, source: str = "unknown") -> None:
        self.ensure_track(track_id, source)
        with self._manager.begin() as tx:
            tx.execute(
                "UPDATE tracks SET liked = ? WHERE track_id = ?", (int(liked), track_id)
            )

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
        with self._manager.begin() as tx:
            tx.execute(
                "UPDATE tracks SET file_path = ? WHERE track_id = ?", (file_path, track_id)
            )
            tx.execute(
                "INSERT OR REPLACE INTO sync_queue (track_id, file_path, queued_at)"
                " VALUES (?, ?, ?)",
                (track_id, file_path, now),
            )

    def blacklist(self, track_id: str, source: str = "unknown") -> str | None:
        """Blacklist a track, clear its like and sync entry, and record in disliked_tracks. Returns its old file path."""
        self.ensure_track(track_id, source)
        track = self.get_track(track_id)
        assert track is not None
        old_file = track["file_path"]
        now = datetime.now(UTC).isoformat()
        with self._manager.begin() as tx:
            tx.execute(
                "UPDATE tracks SET blacklisted = 1, liked = 0, file_path = NULL"
                " WHERE track_id = ?",
                (track_id,),
            )
            tx.execute("DELETE FROM sync_queue WHERE track_id = ?", (track_id,))
            tx.execute(
                "INSERT OR REPLACE INTO disliked_tracks (track_id, created_at) VALUES (?, ?)",
                (track_id, now),
            )
        return str(old_file) if old_file else None

    def dislike(self, track_id: str, source: str = "unknown") -> str | None:
        """Dislike a track: adds to permanent disliked_tracks blacklist and returns old file path to purge."""
        return self.blacklist(track_id, source=source)

    def is_disliked(self, track_id: str) -> bool:
        """Check if a track is in the permanent disliked_tracks blacklist."""
        with self._manager.begin() as tx:
            row = tx.execute(
                "SELECT 1 FROM disliked_tracks WHERE track_id = ?", (track_id,)
            ).fetchone()
        return row is not None

    def disliked_tracks(self) -> list[str]:
        """Return all track IDs in the disliked_tracks blacklist."""
        with self._manager.begin() as tx:
            rows = tx.execute(
                "SELECT track_id FROM disliked_tracks ORDER BY created_at"
            ).fetchall()
        return [str(row["track_id"]) for row in rows]

    def pending_sync(self) -> list[str]:
        with self._manager.begin() as tx:
            rows = tx.execute(
                "SELECT file_path FROM sync_queue ORDER BY queued_at"
            ).fetchall()
        return [str(row["file_path"]) for row in rows]

    def staging_list(self) -> list[dict[str, object]]:
        """Return full staging queue records for phone 205 sync."""
        with self._manager.begin() as tx:
            rows = tx.execute(
                "SELECT s.track_id, s.file_path, s.queued_at, "
                "t.source, t.title, t.artist, t.duration_s "
                "FROM sync_queue s "
                "LEFT JOIN tracks t ON s.track_id = t.track_id "
                "ORDER BY s.queued_at ASC"
            ).fetchall()
        return [dict(row) for row in rows]

    def mark_synced(self, track_id: str) -> None:
        with self._manager.begin() as tx:
            tx.execute("DELETE FROM sync_queue WHERE track_id = ?", (track_id,))
