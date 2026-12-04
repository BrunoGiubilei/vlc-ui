"""List model that exposes the play history (and the station filter) to QML."""
from datetime import datetime

from PySide6.QtCore import QAbstractListModel, QModelIndex, Property, Qt, Signal, Slot


class HistoryModel(QAbstractListModel):
    IdRole = Qt.UserRole + 1
    TitleRole = Qt.UserRole + 2
    ArtistRole = Qt.UserRole + 3
    AlbumRole = Qt.UserRole + 4
    CoverRole = Qt.UserRole + 5
    TimeRole = Qt.UserRole + 6      # "14:32"
    DayRole = Qt.UserRole + 7       # "Today", "Yesterday" or "17/11/2026"
    StationRole = Qt.UserRole + 8
    YtStatusRole = Qt.UserRole + 9      # 0 = pending, 1 = synced, 2 = not found
    YtVideoIdRole = Qt.UserRole + 10    # YouTube video ID if available

    stationChanged = Signal()
    stationsChanged = Signal()
    currentIdChanged = Signal()
    filterTextChanged = Signal()
    playYoutubeRequested = Signal(str, str) # video_id, station

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self._store = store
        self._station = ""      # "" means all stations
        self._filter_text = ""  # search query
        self._current_id = -1   # row of the song playing right now
        self._rows = []
        self.reload()

    def roleNames(self):
        return {
            self.IdRole: b"playId",
            self.TitleRole: b"title",
            self.ArtistRole: b"artist",
            self.AlbumRole: b"album",
            self.CoverRole: b"coverUrl",
            self.TimeRole: b"time",
            self.DayRole: b"day",
            self.StationRole: b"station",
            self.YtStatusRole: b"ytStatus",
            self.YtVideoIdRole: b"ytVideoId",
        }

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role):
        if not index.isValid():
            return None
        row = self._rows[index.row()]
        if role == self.IdRole:
            return row["id"]
        if role == self.TitleRole:
            return row["title"]
        if role == self.ArtistRole:
            return row["artist"]
        if role == self.AlbumRole:
            return row["album"]
        if role == self.CoverRole:
            return row["cover_url"]
        if role == self.StationRole:
            return row["station"]
        if role == self.YtStatusRole:
            return row["yt_status"]
        if role == self.YtVideoIdRole:
            return row["yt_video_id"] or ""
        dt = datetime.fromisoformat(row["played_at"]).astimezone()  # to local time
        if role == self.TimeRole:
            return dt.strftime("%H:%M")
        if role == self.DayRole:
            return self._day_label(dt)
        return None

    @staticmethod
    def _day_label(dt):
        days = (datetime.now().date() - dt.date()).days
        if days == 0:
            return "Today"
        if days == 1:
            return "Yesterday"
        return dt.strftime("%d/%m/%Y")

    @Property(str, notify=filterTextChanged)
    def filterText(self):
        return self._filter_text

    @Slot(str)
    def setFilterText(self, text):
        if text != self._filter_text:
            self._filter_text = text
            self.filterTextChanged.emit()
            self.reload()

    @Slot(str, str)
    def playYoutube(self, video_id, station):
        if video_id:
            self.playYoutubeRequested.emit(video_id, station)

    @Property(list, notify=stationsChanged)
    def stations(self):
        return self._store.stations()

    @Property(int, notify=currentIdChanged)
    def currentId(self):
        return self._current_id

    def set_current(self, row_id):
        row_id = -1 if row_id is None else row_id
        if row_id != self._current_id:
            self._current_id = row_id
            self.currentIdChanged.emit()

    @Slot(str)
    def setStation(self, name):
        if name != self._station:
            self._station = name
            self.stationChanged.emit()
            self.reload()

    @Slot()
    def reload(self):
        self.beginResetModel()
        all_rows = self._store.recent(self._station or None, limit=1000)
        q = self._filter_text.strip().lower()
        if q:
            self._rows = [
                r for r in all_rows
                if q in r["title"].lower() or q in r["artist"].lower() or q in r["album"].lower() or q in r["station"].lower()
            ]
        else:
            self._rows = all_rows
        self.endResetModel()
        self.stationsChanged.emit()
