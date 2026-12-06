"""Syncs the play history to private YouTube Music playlists (one per station).

Only playlist entries are created: nothing is downloaded. The session comes from
the cookies of the local browser (see `ytmusic_auth.py`), so the user does not need
to renew the credentials by hand when they expire.
"""
import re
import sys
import time
import traceback
import unicodedata
from difflib import SequenceMatcher

from PySide6.QtCore import Property, QObject, QRunnable, QThreadPool, QTimer, Signal

import ytmusic_auth
from history_store import HistoryStore

SEARCH_DELAY = 1.0        # seconds between requests, to stay gentle with the API
MAX_FAILURES = 3          # consecutive add failures before giving up this round


def _norm(text):
    """Lowercase, no accents, no '(Ao Vivo)', 'feat. ...', '- Remastered' or punctuation."""
    raw = (text or "").lower()
    text = re.sub(r"\s[-\u2013\u2014]\s.*$", " ", raw)   # " - Remastered 2011", " - Radio Edit"
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"\(.*?\)|\[.*?\]", " ", text)
    text = re.sub(r"\b(feat|ft|featuring)\b.*", " ", text)
    text = re.sub(r"[^a-z0-9 ]", " ", text)
    return re.sub(r"\s+", " ", text).strip() or raw.strip()


def pick_match(artist, title, results):
    """Returns the videoId of the first search result that really is this song, or None."""
    want_title, want_artist = _norm(title), _norm(artist)
    for r in results:
        if not r.get("videoId"):
            continue
        if SequenceMatcher(None, want_title, _norm(r.get("title", ""))).ratio() < 0.8:
            continue
        names = [_norm(a.get("name", "")) for a in (r.get("artists") or [])]
        names = [n for n in names if n]
        if not want_artist or not names:
            return r["videoId"]
        for n in names:
            if want_artist in n or n in want_artist or SequenceMatcher(None, want_artist, n).ratio() >= 0.6:
                return r["videoId"]
    return None


def _is_unauthorized(exc):
    text = str(exc).lower()
    return "401" in text or "unauthorized" in text or "not authorized" in text


class _SyncJob(QRunnable):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.yt = None

    def _renew(self):
        """Reloads the cookies from the browser and rebuilds the API client."""
        if not ytmusic_auth.refresh_auth():
            return False
        from ytmusicapi import YTMusic

        self.yt = YTMusic(str(ytmusic_auth.AUTH_PATH))
        print("[ytmusic] session renewed from the browser cookies", file=sys.stderr)
        return True

    def _call(self, request):
        """Runs a request that needs the account; on 401 renews the session and retries."""
        try:
            return request()
        except Exception as exc:
            if not _is_unauthorized(exc) or not self._renew():
                raise
            return request()

    def _create_playlist(self, store, station):
        playlist_id = self._call(
            lambda: self.yt.create_playlist(
                f"{station} - history (vlc-ui)",
                f"Songs played on {station}, saved automatically by vlc-ui.",
                privacy_status="PRIVATE",
            )
        )
        if not isinstance(playlist_id, str):
            raise RuntimeError(f"could not create the playlist: {playlist_id}")
        store.set_playlist(station, playlist_id)
        return playlist_id

    def _add(self, store, station, video_id):
        playlist_id = store.playlist_for(station) or self._create_playlist(store, station)
        try:
            return self._call(
                lambda: self.yt.add_playlist_items(playlist_id, [video_id], duplicates=True)
            )
        except Exception as exc:
            if not _is_unauthorized(exc):
                raise
            # The browser may now be signed in to another account: the old playlist is
            # not editable anymore, so this station gets a fresh one.
            playlist_id = self._create_playlist(store, station)
            return self.yt.add_playlist_items(playlist_id, [video_id], duplicates=True)

    def run(self):
        owner = self.owner
        store = None
        status = ""
        try:
            from ytmusicapi import YTMusic

            ytmusic_auth.refresh_auth()   # keep the session in sync with the browser first
            self.yt = YTMusic(str(ytmusic_auth.AUTH_PATH))
            store = HistoryStore()  # own connection: this runs outside the Qt main thread
            failures = 0
            for row in store.pending():
                if owner.stopping:
                    break
                artist, title, station = row["artist"], row["title"], row["station"]

                searched, video_id = store.match_for(artist, title)
                if not searched:
                    results = self.yt.search(f"{artist} {title}".strip(), filter="songs", limit=5)
                    video_id = pick_match(artist, title, results)
                    store.set_match(artist, title, video_id)
                    time.sleep(SEARCH_DELAY)
                if not video_id:
                    store.mark(row["id"], 2)
                    print(f"[ytmusic] not found: {artist} - {title}", file=sys.stderr)
                    continue

                if store.in_playlist(station, video_id):   # already there, avoid duplicates
                    store.mark(row["id"], 1, video_id)
                    continue

                resp = self._add(store, station, video_id)
                ok = isinstance(resp, dict) and ("SUCCEEDED" in str(resp.get("status", "")) or "playlistEditResults" in resp)
                if ok:
                    store.mark(row["id"], 1, video_id)
                    failures = 0
                    owner.report(f"YT Music: syncing... ({store.sync_counts()[0]} added)")
                else:
                    failures += 1
                    print(f"[ytmusic] could not add {artist} - {title}: {resp}", file=sys.stderr)
                    if failures >= MAX_FAILURES:
                        status = "YT Music: failed to add (see terminal)"
                        break
                time.sleep(SEARCH_DELAY)

            if not status:
                synced, pending, missing = store.sync_counts()
                status = f"YT Music: {synced} synced"
                if missing:
                    status += f" \u00b7 {missing} not found"
                if pending:
                    status += f" \u00b7 {pending} pending"
        except Exception:
            traceback.print_exc()
            status = "YT Music: error (see terminal)"
        finally:
            if store is not None:
                store.close()
        owner.finish(status)


class YtMusicSync(QObject):
    statusChanged = Signal()
    _progress = Signal(str)   # emitted from the worker thread, handled in the main thread
    _finished = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._status = ""
        self._running = False
        self._again = False
        self.stopping = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._start)
        self._progress.connect(self._set_status)
        self._finished.connect(self._on_finished)
        self._set_status("" if self.available() else "YT Music: not set up")

    @staticmethod
    def available():
        return ytmusic_auth.available()

    @Property(str, notify=statusChanged)
    def status(self):
        return self._status

    def _set_status(self, text):
        if text != self._status:
            self._status = text
            self.statusChanged.emit()

    # called from the worker thread
    def report(self, text):
        self._progress.emit(text)

    def finish(self, text):
        self._finished.emit(text)

    def schedule(self, delay_ms=20000):
        """Debounced: many songs in a row end up in a single sync run."""
        if self.available() and not self.stopping:
            self._timer.start(delay_ms)

    def _start(self):
        if self._running:
            self._again = True
            return
        self._running = True
        self._set_status("YT Music: syncing...")
        QThreadPool.globalInstance().start(_SyncJob(self))

    def _on_finished(self, text):
        self._running = False
        self._set_status(text)
        if self._again:
            self._again = False
            self.schedule()

    def stop(self):
        """Call on quit: lets the running job finish its current song and exit."""
        self.stopping = True
        self._timer.stop()
        QThreadPool.globalInstance().waitForDone(5000)
