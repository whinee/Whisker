"""Play tracking database for WhiskerMusic (`whisker_music.db`).

Every ``a_*`` method is a coroutine. The public methods without the prefix return a
coroutine when awaited and run synchronously otherwise, so sync callers keep working.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..db import EngineManager, run_sync
from ..db.engine import is_caller_awaiting

COUNT_THRESHOLD = 0.5
DOWNLOAD_PLAY_COUNT = 3
DEFAULT_DB_PATH = Path("whisker_music.db")


class PlayTracker:
    """Stores listens, play counts, likes, blacklist and the sync queue."""

    def __init__(self, path: str | Path = DEFAULT_DB_PATH) -> None:
        self._manager = EngineManager(path=path)

    async def aclose(self) -> None:
        await self._manager.dispose()

    def close(self) -> None:
        self._manager.close()

    async def a_ensure_track(
        self,
        track_id: str,
        source: str = "unknown",
        title: str = "",
        artist: str = "",
        duration_s: float = 0.0,
    ) -> None:
        clean_duration = (
            float(duration_s) if math.isfinite(duration_s) and duration_s >= 0 else 0.0
        )
        async with self._manager.begin() as tx:
            await tx.execute(
                "INSERT INTO tracks (track_id, source, title, artist, duration_s)"
                " VALUES (?, ?, ?, ?, ?)"
                " ON CONFLICT (track_id) DO NOTHING",
                (track_id, source, title, artist, clean_duration),
            )

    def ensure_track(
        self,
        track_id: str,
        source: str = "unknown",
        title: str = "",
        artist: str = "",
        duration_s: float = 0.0,
    ) -> Any:
        coro = self.a_ensure_track(track_id, source, title, artist, duration_s)
        return coro if is_caller_awaiting() else run_sync(coro)

    async def a_get_track(self, track_id: str) -> dict[str, object] | None:
        async with self._manager.begin() as tx:
            row = (
                await tx.execute("SELECT * FROM tracks WHERE track_id = ?", (track_id,))
            ).fetchone()
        return dict(row) if row is not None else None

    def get_track(self, track_id: str) -> Any:
        coro = self.a_get_track(track_id)
        return coro if is_caller_awaiting() else run_sync(coro)

    async def a_get_play_count(self, track_id: str) -> int:
        """Return the number of qualified listens (>= 50% without skip or dislike)."""
        track = await self.a_get_track(track_id)
        return int(track["play_count"]) if track is not None else 0  # type: ignore[call-overload]

    def get_play_count(self, track_id: str) -> Any:
        coro = self.a_get_play_count(track_id)
        return coro if is_caller_awaiting() else run_sync(coro)

    async def a_get_play_timestamps(self, track_id: str) -> list[str]:
        """Return all play timestamps (ISO format) for a given track."""
        async with self._manager.begin() as tx:
            rows = (
                await tx.execute(
                    "SELECT created_at FROM listens WHERE track_id = ? AND counted = 1 ORDER BY created_at ASC",
                    (track_id,),
                )
            ).fetchall()
        return [str(row["created_at"]) for row in rows]

    def get_play_timestamps(self, track_id: str) -> Any:
        coro = self.a_get_play_timestamps(track_id)
        return coro if is_caller_awaiting() else run_sync(coro)

    async def a_get_play_history(self, track_id: str) -> list[dict[str, object]]:
        """Return the listen records for a given track."""
        async with self._manager.begin() as tx:
            rows = (
                await tx.execute(
                    "SELECT track_id, listened_s, duration_s, skipped, thumbs_down, counted, created_at FROM listens WHERE track_id = ? ORDER BY created_at ASC",
                    (track_id,),
                )
            ).fetchall()
        return [dict(row) for row in rows]

    def get_play_history(self, track_id: str) -> Any:
        coro = self.a_get_play_history(track_id)
        return coro if is_caller_awaiting() else run_sync(coro)

    async def a_record_listen(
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
        clean_duration = (
            float(duration_s) if math.isfinite(duration_s) and duration_s >= 0 else 0.0
        )
        clean_listened = (
            float(listened_s) if math.isfinite(listened_s) and listened_s >= 0 else 0.0
        )

        await self.a_ensure_track(track_id, source, title, artist, clean_duration)
        track = await self.a_get_track(track_id)
        assert track is not None
        counted = (
            not skipped
            and not thumbs_down
            and not track["blacklisted"]
            and not await self.a_is_disliked(track_id)
            and clean_duration > 0
            and clean_listened >= COUNT_THRESHOLD * clean_duration
        )
        async with self._manager.begin() as tx:
            await tx.execute(
                "INSERT INTO listens (track_id, listened_s, duration_s, skipped,"
                " thumbs_down, counted, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    track_id,
                    clean_listened,
                    clean_duration,
                    int(skipped),
                    int(thumbs_down),
                    int(counted),
                    datetime.now(UTC).isoformat(),
                ),
            )
            if counted:
                await tx.execute(
                    "UPDATE tracks SET play_count = play_count + 1 WHERE track_id = ?",
                    (track_id,),
                )
        return counted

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
    ) -> Any:
        coro = self.a_record_listen(
            track_id,
            source,
            duration_s,
            listened_s,
            skipped=skipped,
            thumbs_down=thumbs_down,
            title=title,
            artist=artist,
        )
        return coro if is_caller_awaiting() else run_sync(coro)

    async def a_set_liked(
        self, track_id: str, liked: bool, source: str = "unknown"
    ) -> None:
        await self.a_ensure_track(track_id, source)
        async with self._manager.begin() as tx:
            await tx.execute(
                "UPDATE tracks SET liked = ? WHERE track_id = ?", (int(liked), track_id)
            )

    def set_liked(self, track_id: str, liked: bool, source: str = "unknown") -> Any:
        coro = self.a_set_liked(track_id, liked, source=source)
        return coro if is_caller_awaiting() else run_sync(coro)

    async def a_should_download(self, track_id: str) -> bool:
        track = await self.a_get_track(track_id)
        if track is None or track["blacklisted"] or track["file_path"]:
            return False
        return bool(track["liked"]) or int(track["play_count"]) >= DOWNLOAD_PLAY_COUNT  # type: ignore[call-overload]

    def should_download(self, track_id: str) -> Any:
        coro = self.a_should_download(track_id)
        return coro if is_caller_awaiting() else run_sync(coro)

    async def a_mark_downloaded(
        self, track_id: str, file_path: str, source: str = "unknown"
    ) -> None:
        await self.a_ensure_track(track_id, source)
        now = datetime.now(UTC).isoformat()
        async with self._manager.begin() as tx:
            await tx.execute(
                "UPDATE tracks SET file_path = ? WHERE track_id = ?",
                (file_path, track_id),
            )
            await tx.execute(
                "INSERT INTO sync_queue (track_id, file_path, queued_at)"
                " VALUES (?, ?, ?)"
                " ON CONFLICT (track_id) DO UPDATE SET file_path = excluded.file_path, queued_at = excluded.queued_at",
                (track_id, file_path, now),
            )

    def mark_downloaded(
        self, track_id: str, file_path: str, source: str = "unknown"
    ) -> Any:
        coro = self.a_mark_downloaded(track_id, file_path, source=source)
        return coro if is_caller_awaiting() else run_sync(coro)

    async def a_blacklist(self, track_id: str, source: str = "unknown") -> str | None:
        """Blacklist a track, clear its like and sync entry, and record in disliked_tracks. Returns its old file path."""
        await self.a_ensure_track(track_id, source)
        track = await self.a_get_track(track_id)
        assert track is not None
        old_file = track["file_path"]
        now = datetime.now(UTC).isoformat()
        async with self._manager.begin() as tx:
            await tx.execute(
                "UPDATE tracks SET blacklisted = 1, liked = 0, file_path = NULL"
                " WHERE track_id = ?",
                (track_id,),
            )
            await tx.execute("DELETE FROM sync_queue WHERE track_id = ?", (track_id,))
            await tx.execute(
                "INSERT INTO disliked_tracks (track_id, created_at) VALUES (?, ?)"
                " ON CONFLICT (track_id) DO UPDATE SET created_at = excluded.created_at",
                (track_id, now),
            )
        return str(old_file) if old_file else None

    def blacklist(self, track_id: str, source: str = "unknown") -> Any:
        coro = self.a_blacklist(track_id, source=source)
        return coro if is_caller_awaiting() else run_sync(coro)

    async def a_dislike(self, track_id: str, source: str = "unknown") -> str | None:
        """Dislike a track: adds to permanent disliked_tracks blacklist and returns old file path to purge."""
        return await self.a_blacklist(track_id, source=source)

    def dislike(self, track_id: str, source: str = "unknown") -> Any:
        coro = self.a_dislike(track_id, source=source)
        return coro if is_caller_awaiting() else run_sync(coro)

    async def a_is_disliked(self, track_id: str) -> bool:
        """Check if a track is in the permanent disliked_tracks blacklist."""
        async with self._manager.begin() as tx:
            row = (
                await tx.execute(
                    "SELECT 1 FROM disliked_tracks WHERE track_id = ?", (track_id,)
                )
            ).fetchone()
        return row is not None

    def is_disliked(self, track_id: str) -> Any:
        coro = self.a_is_disliked(track_id)
        return coro if is_caller_awaiting() else run_sync(coro)

    async def a_disliked_tracks(self) -> list[str]:
        """Return all track IDs in the disliked_tracks blacklist."""
        async with self._manager.begin() as tx:
            rows = (
                await tx.execute(
                    "SELECT track_id FROM disliked_tracks ORDER BY created_at"
                )
            ).fetchall()
        return [str(row["track_id"]) for row in rows]

    def disliked_tracks(self) -> Any:
        coro = self.a_disliked_tracks()
        return coro if is_caller_awaiting() else run_sync(coro)

    async def a_pending_sync(self) -> list[str]:
        async with self._manager.begin() as tx:
            rows = (
                await tx.execute("SELECT file_path FROM sync_queue ORDER BY queued_at")
            ).fetchall()
        return [str(row["file_path"]) for row in rows]

    def pending_sync(self) -> Any:
        coro = self.a_pending_sync()
        return coro if is_caller_awaiting() else run_sync(coro)

    async def a_staging_list(self) -> list[dict[str, object]]:
        """Return full staging queue records for phone 205 sync."""
        async with self._manager.begin() as tx:
            rows = (
                await tx.execute(
                    "SELECT s.track_id, s.file_path, s.queued_at, "
                    "t.source, t.title, t.artist, t.duration_s "
                    "FROM sync_queue s "
                    "LEFT JOIN tracks t ON s.track_id = t.track_id "
                    "ORDER BY s.queued_at ASC"
                )
            ).fetchall()
        return [dict(row) for row in rows]

    def staging_list(self) -> Any:
        coro = self.a_staging_list()
        return coro if is_caller_awaiting() else run_sync(coro)

    async def a_mark_synced(self, track_id: str) -> None:
        async with self._manager.begin() as tx:
            await tx.execute("DELETE FROM sync_queue WHERE track_id = ?", (track_id,))

    def mark_synced(self, track_id: str) -> Any:
        coro = self.a_mark_synced(track_id)
        return coro if is_caller_awaiting() else run_sync(coro)
