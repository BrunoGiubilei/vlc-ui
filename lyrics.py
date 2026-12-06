"""Lyrics lookup through LRCLIB (https://lrclib.net), a free lyrics API that needs no key.

The lookup runs in a background thread and reports the result with a signal, the same
way nowplaying.py does for the song that is on air.
"""
import json
import re
import threading
import urllib.request
from http.client import HTTPException
from urllib.parse import urlencode

from PySide6.QtCore import QObject, Signal

AGENT = "vlc-ui (https://github.com/BrunoGiubilei/vlc-ui)"
SEARCH_URL = "https://lrclib.net/api/search"
# "[01:23.45] " at the start of a line in synchronized (LRC) lyrics
_TIMESTAMP = re.compile(r"^\s*(?:\[\d+:\d+(?:[.:]\d+)?\])+[ \t]*", re.MULTILINE)


def fetch_json(url, timeout=8):
    request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def plain_text(entry):
    """The lyrics of an LRCLIB entry as plain text; timestamps are dropped if only LRC exists."""
    text = (entry.get("plainLyrics") or "").strip()
    if not text and entry.get("syncedLyrics"):
        text = _TIMESTAMP.sub("", entry["syncedLyrics"]).strip()
    return text


def find_lyrics(artist, song):
    """Returns the lyrics of the song, or "" when LRCLIB has none.

    Raises OSError, ValueError or HTTPException when the lookup itself fails.
    """
    params = {"track_name": song}
    if artist:
        params["artist_name"] = artist
    results = fetch_json(SEARCH_URL + "?" + urlencode(params))
    if not isinstance(results, list):
        return ""
    for entry in results:
        if isinstance(entry, dict) and not entry.get("instrumental"):
            text = plain_text(entry)
            if text:
                return text
    return ""


class LyricsFetcher(QObject):
    # {"artist": ..., "song": ..., "text": lyrics or "" when not found, "failed": True if the lookup failed}
    loaded = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cache = {}  # (artist, song) -> lyrics or ""; failed lookups are not cached

    def request(self, artist, song):
        key = (artist, song)
        if key in self._cache:
            self.loaded.emit({"artist": artist, "song": song, "text": self._cache[key], "failed": False})
            return
        threading.Thread(target=self._run, args=(artist, song), daemon=True).start()

    def _run(self, artist, song):
        result = {"artist": artist, "song": song, "text": "", "failed": False}
        try:
            result["text"] = find_lyrics(artist, song)
            self._cache[(artist, song)] = result["text"]
        except (OSError, ValueError, HTTPException):
            result["failed"] = True
        try:
            self.loaded.emit(result)
        except RuntimeError:
            return  # the Qt object is gone (the app is exiting)
