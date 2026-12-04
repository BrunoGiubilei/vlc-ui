"""SQLite storage for the songs played on radio streams."""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path.home() / ".local" / "share" / "vlc-ui" / "history.db"


class HistoryStore:
    def __init__(self, path=DB_PATH):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path)
        self._db.row_factory = sqlite3.Row
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS plays (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                station   TEXT NOT NULL,
                artist    TEXT NOT NULL DEFAULT '',
                title     TEXT NOT NULL,
                album     TEXT NOT NULL DEFAULT '',
                year      TEXT NOT NULL DEFAULT '',
                cover_url TEXT NOT NULL DEFAULT '',
                played_at TEXT NOT NULL            -- ISO 8601, UTC
            )
            """
        )
        self._db.execute("CREATE INDEX IF NOT EXISTS idx_plays_station ON plays(station, id DESC)")
        self._migrate()
        self._db.commit()

    def _migrate(self):
        """Columns/tables for the YouTube Music sync (also upgrades databases created before it)."""
        cols = {r["name"] for r in self._db.execute("PRAGMA table_info(plays)")}
        if "yt_video_id" not in cols:
            self._db.execute("ALTER TABLE plays ADD COLUMN yt_video_id TEXT")
        if "yt_status" not in cols:   # 0 = pending, 1 = in the playlist, 2 = not found on YT Music
            self._db.execute("ALTER TABLE plays ADD COLUMN yt_status INTEGER NOT NULL DEFAULT 0")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS yt_playlists (station TEXT PRIMARY KEY, playlist_id TEXT NOT NULL)"
        )
        # artist+title -> videoId found by the search (NULL = searched, nothing matched)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS yt_matches ("
            "artist TEXT NOT NULL, title TEXT NOT NULL, video_id TEXT, PRIMARY KEY (artist, title))"
        )

    def close(self):
        self._db.close()

    def last(self, station):
        return self._db.execute(
            "SELECT * FROM plays WHERE station = ? ORDER BY id DESC LIMIT 1", (station,)
        ).fetchone()

    def record(self, station, artist, title, album="", year="", cover_url=""):
        """Saves the song unless it is the same as the last one of this station.

        The station API is polled, so the same song is reported many times.
        Returns (row_id, created): the id of the current song and whether a new row was added.
        """
        prev = self.last(station)
        if prev and prev["artist"] == artist and prev["title"] == title:
            return prev["id"], False
        cur = self._db.execute(
            "INSERT INTO plays (station, artist, title, album, year, cover_url, played_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (station, artist, title, album, year, cover_url,
             datetime.now(timezone.utc).isoformat(timespec="seconds")),
        )
        self._db.commit()
        return cur.lastrowid, True

    def recent(self, station=None, limit=300):
        if station:
            return self._db.execute(
                "SELECT * FROM plays WHERE station = ? ORDER BY id DESC LIMIT ?",
                (station, limit),
            ).fetchall()
        return self._db.execute(
            "SELECT * FROM plays ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()

    def stations(self):
        rows = self._db.execute(
            "SELECT station FROM plays GROUP BY station ORDER BY MAX(id) DESC"
        ).fetchall()
        return [r["station"] for r in rows]

    # ---- YouTube Music sync ----

    def pending(self, limit=500):
        """Songs not synced yet, oldest first, so the playlist keeps the play order."""
        return self._db.execute(
            "SELECT * FROM plays WHERE yt_status = 0 ORDER BY id ASC LIMIT ?", (limit,)
        ).fetchall()

    def playlist_for(self, station):
        row = self._db.execute(
            "SELECT playlist_id FROM yt_playlists WHERE station = ?", (station,)
        ).fetchone()
        return row["playlist_id"] if row else None

    def set_playlist(self, station, playlist_id):
        self._db.execute(
            "INSERT OR REPLACE INTO yt_playlists (station, playlist_id) VALUES (?, ?)",
            (station, playlist_id),
        )
        self._db.commit()

    def match_for(self, artist, title):
        """Returns (searched_before, video_id)."""
        row = self._db.execute(
            "SELECT video_id FROM yt_matches WHERE artist = ? AND title = ?", (artist, title)
        ).fetchone()
        return (True, row["video_id"]) if row else (False, None)

    def set_match(self, artist, title, video_id):
        self._db.execute(
            "INSERT OR REPLACE INTO yt_matches (artist, title, video_id) VALUES (?, ?, ?)",
            (artist, title, video_id),
        )
        self._db.commit()

    def in_playlist(self, station, video_id):
        """True if this video was already added to the station's playlist."""
        row = self._db.execute(
            "SELECT 1 FROM plays WHERE station = ? AND yt_video_id = ? AND yt_status = 1 LIMIT 1",
            (station, video_id),
        ).fetchone()
        return row is not None

    def mark(self, row_id, status, video_id=None):
        self._db.execute(
            "UPDATE plays SET yt_status = ?, yt_video_id = ? WHERE id = ?",
            (status, video_id, row_id),
        )
        self._db.commit()

    def sync_counts(self):
        """(synced, pending, not_found)"""
        rows = dict(self._db.execute("SELECT yt_status, COUNT(*) FROM plays GROUP BY yt_status").fetchall())
        return rows.get(1, 0), rows.get(0, 0), rows.get(2, 0)
