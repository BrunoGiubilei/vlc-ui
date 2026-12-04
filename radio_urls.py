"""Persistent history of the radio URLs opened by the player.

The URLs are kept in the same SQLite file as the play history, in their own
table, so the settings drawer can always offer the stations used before. Each
URL is stored once; playing it again only updates the label and the last-used
time, which also moves it to the top of the list.
"""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt, Slot

from history_store import DB_PATH


class RadioUrlStore:
    def __init__(self, path=DB_PATH):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path)
        self._db.row_factory = sqlite3.Row
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS radio_urls (
                url     TEXT PRIMARY KEY,
                label   TEXT NOT NULL DEFAULT '',
                used_at TEXT NOT NULL            -- ISO 8601, UTC
            )
            """
        )
        self._db.commit()

    def close(self):
        self._db.close()

    def remember(self, url, label=""):
        """Adds the URL or moves an existing one to the top with the new label."""
        self._db.execute(
            "INSERT INTO radio_urls (url, label, used_at) VALUES (?, ?, ?) "
            "ON CONFLICT(url) DO UPDATE SET label = excluded.label, used_at = excluded.used_at",
            (url, label, datetime.now(timezone.utc).isoformat(timespec="seconds")),
        )
        self._db.commit()

    def urls(self, limit=100):
        return self._db.execute(
            "SELECT * FROM radio_urls ORDER BY used_at DESC, url LIMIT ?", (limit,)
        ).fetchall()

    def forget(self, url):
        self._db.execute("DELETE FROM radio_urls WHERE url = ?", (url,))
        self._db.commit()


class RadioUrlModel(QAbstractListModel):
    """Rows of the remembered radio URLs, exposed to SettingsPanel.qml."""

    UrlRole = Qt.UserRole + 1
    LabelRole = Qt.UserRole + 2
    TimeRole = Qt.UserRole + 3      # "21:47", "Yesterday" or "17/11/2026"

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self._store = store
        self._rows = []
        self.reload()

    def roleNames(self):
        return {
            self.UrlRole: b"url",
            self.LabelRole: b"label",
            self.TimeRole: b"time",
        }

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role):
        if not index.isValid():
            return None
        row = self._rows[index.row()]
        if role == self.UrlRole:
            return row["url"]
        if role == self.LabelRole:
            return row["label"] or row["url"]
        if role == self.TimeRole:
            return self._time_label(datetime.fromisoformat(row["used_at"]).astimezone())
        return None

    @staticmethod
    def _time_label(dt):
        days = (datetime.now().astimezone().date() - dt.date()).days
        if days == 0:
            return dt.strftime("%H:%M")
        if days == 1:
            return "Yesterday"
        return dt.strftime("%d/%m/%Y")

    @Slot(str, str)
    def remember(self, url, label=""):
        self._store.remember(url, label)
        self.reload()

    @Slot(str)
    def forget(self, url):
        self._store.forget(url)
        self.reload()

    @Slot()
    def reload(self):
        self.beginResetModel()
        self._rows = self._store.urls()
        self.endResetModel()
