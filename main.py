import os
import sys
from pathlib import Path

# Garante um runtime JS (Node 20+ ou Deno) no PATH para o yt-dlp resolver o YouTube.
# Só adiciona os diretórios que realmente existem.
for _js_dir in (Path.home() / ".local" / "node" / "bin",
                Path.home() / ".deno" / "bin",
                Path("/tmp/node/bin")):
    if _js_dir.is_dir():
        os.environ["PATH"] = f"{_js_dir}:{os.environ.get('PATH', '')}"

import vlc
from PySide6.QtCore import (QObject, Property, Signal, Slot, QTimer, QUrl, Qt, QRectF,
                            QVariantAnimation, QEasingCurve)
from PySide6.QtGui import QColor, QIcon, QKeySequence, QPainterPath, QRegion, QShortcut
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QFrame,
                               QFileDialog, QInputDialog, QLineEdit, QMenu,
                               QMessageBox, QSystemTrayIcon)

from history_model import HistoryModel
from history_store import HistoryStore
from nowplaying import NowPlayingSource, find_source, load_sources
from radio_urls import RadioUrlModel, RadioUrlStore
from ytmusic_sync import YtMusicSync
from mpris import EMPTY_STATE, MprisService, cache_cover
from nowplaying_panel import NowPlayingPanel
from lyrics import LyricsFetcher
from theme import ThemeState

# PyInstaller extracts the bundled files (QML, icons and nowplaying.json) to a
# temporary folder and exposes its path as sys._MEIPASS. Running from source, the
# files stay next to this one.
HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))

STREAM_SCHEMES = {"http", "https", "rtsp", "rtmp", "mms", "mmsh", "udp", "rtp", "ftp"}


def normalize_stream_url(text):
    """Returns a playable stream URL, or None if the text is not a valid one.

    Text without a scheme is treated as http, for example "radio.example.com/live".
    """
    text = text.strip()
    if not text or any(c.isspace() for c in text):
        return None
    if "://" not in text:
        text = "http://" + text
    url = QUrl(text)
    if not url.isValid() or url.scheme().lower() not in STREAM_SCHEMES or not url.host():
        return None
    return text


class PlayerController(QObject):
    tick = Signal()
    historyRequested = Signal()

    def __init__(self, mp, window):
        super().__init__()
        self.mp = mp
        self.window = window
        self._stream = False
        self._media = None
        self._now_text = ""
        t = QTimer(self)
        t.timeout.connect(self.tick)
        t.start(200)

    def set_stream(self, stream, media=None):
        # True for a network stream, False for a local file. The media is kept so the
        # stream metadata can be read without asking libVLC for it on every tick.
        self._stream = stream
        self._media = media
        self._now_text = ""

    def set_now_playing(self, text):
        # Song reported by a station's own API (see nowplaying.py); it wins over ICY metadata
        self._now_text = text

    @Property(float, notify=tick)
    def position(self):
        return max(0.0, self.mp.get_position())

    @Property(int, notify=tick)
    def timeMs(self):
        return max(0, self.mp.get_time())

    @Property(int, notify=tick)
    def lengthMs(self):
        return max(0, self.mp.get_length())

    @Property(bool, notify=tick)
    def playing(self):
        return bool(self.mp.is_playing())

    @Property(int, notify=tick)
    def volume(self):
        return max(0, self.mp.audio_get_volume())

    @Property(bool, notify=tick)
    def live(self):
        # A stream is live once it plays but has no known length or cannot seek
        if not self._stream:
            return False
        if self.mp.get_state() not in (vlc.State.Playing, vlc.State.Paused):
            return False
        return self.mp.get_length() <= 0 or not self.mp.is_seekable()

    @Property(str, notify=tick)
    def statusText(self):
        # Connection status of a stream; empty for local files and while playing normally
        if not self._stream:
            return ""
        state = self.mp.get_state()
        if state == vlc.State.Opening:
            return "Connecting..."
        if state == vlc.State.Buffering:
            return "Buffering..."
        if state == vlc.State.Error:
            return "Could not play this stream"
        if state == vlc.State.Ended:
            return "Stream ended"
        return ""

    @Property(str, notify=tick)
    def title(self):
        # Station name and now-playing text of a stream (ICY metadata), when available
        if not self._stream:
            return ""
        if self._now_text:
            return self._now_text
        media = self._media
        if media is None:
            return ""
        station = media.get_meta(vlc.Meta.Title) or ""
        now = media.get_meta(vlc.Meta.NowPlaying) or ""
        if station and now and station != now:
            return f"{station} \u2014 {now}"
        return now or station

    @Slot()
    def togglePlay(self):
        self.mp.pause()

    @Slot()
    def next(self):
        self.window.play_queue_next()

    @Slot()
    def previous(self):
        self.window.play_queue_prev()

    @Slot(float)
    def seek(self, pos):
        self.mp.set_position(pos)

    @Slot(int)
    def setVolume(self, v):
        self.mp.audio_set_volume(v)

    @Slot()
    def toggleHistory(self):
        # The history drawer lives in the main window; it listens to this signal
        self.historyRequested.emit()

    @Slot()
    def toggleLyrics(self):
        self.window.toggle_lyrics()


class WindowController(QObject):
    folderChanged = Signal()
    settingsRequested = Signal()

    def __init__(self, window):
        super().__init__()
        self.window = window
        self._folder = ""

    @Property(str, notify=folderChanged)
    def folder(self):
        return self._folder

    def set_folder(self, name):
        self._folder = name
        self.folderChanged.emit()

    @Slot()
    def startMove(self):
        handle = self.window.windowHandle()
        if handle:
            handle.startSystemMove()

    @Slot()
    def minimize(self):
        self.window.showMinimized()

    @Slot()
    def toggleMaximize(self):
        if self.window.isMaximized():
            self.window.showNormal()
        else:
            self.window.showMaximized()

    @Slot()
    def toggleFullscreen(self):
        if self.window.isFullScreen():
            self.window.showNormal()
        else:
            self.window.showFullScreen()

    @Slot()
    def closeWindow(self):
        self.window.close()

    @Slot()
    def openMedia(self):
        self.window.open_media()

    @Slot()
    def openUrl(self):
        self.window.open_url_dialog()

    @Slot()
    def toggleSettings(self):
        # The settings drawer lives in the main window; it listens to this signal
        self.settingsRequested.emit()

    @Slot(str, result=bool)
    def playStream(self, text):
        # Used by the settings drawer: no modal warning, the QML shows the error
        return self.window.open_url(text, quiet=True)


class RoundedFrame(QFrame):
    def __init__(self, radius=8):
        super().__init__()
        self.radius = radius

    def resizeEvent(self, e):
        super().resizeEvent(e)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), self.radius, self.radius)
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))


class TrayIcon(QSystemTrayIcon):
    """System tray icon: lets the player keep running with its window hidden."""

    def __init__(self, window, icon_path):
        super().__init__(QIcon(str(icon_path)), window)
        self.window = window
        self.setToolTip("VLC UI")

        menu = QMenu(window)
        self.toggle_action = menu.addAction("Hide", window.toggle_visible)
        self.play_action = menu.addAction("Play", window.player_ctrl.togglePlay)
        menu.addAction("Open network stream...", self.open_url)
        menu.addSeparator()
        menu.addAction("Quit", window.quit_app)
        menu.aboutToShow.connect(self.refresh_menu)
        self.setContextMenu(menu)
        self.activated.connect(self.on_activated)

    def refresh_menu(self):
        # The labels follow the current state each time the menu opens
        self.toggle_action.setText("Hide" if self.window.isVisible() else "Show")
        self.play_action.setText("Pause" if self.window.player_ctrl.playing else "Play")
        self.play_action.setEnabled(self.window.mp.get_media() is not None)

    def open_url(self):
        self.window.show_window()
        self.window.open_url_dialog()

    def on_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.window.toggle_visible()
        elif reason == QSystemTrayIcon.MiddleClick:
            self.window.player_ctrl.togglePlay()


def set_contexts(widget, contexts):
    for name, obj in contexts.items():
        widget.rootContext().setContextProperty(name, obj)


def make_quick(contexts, qml, height):
    w = QQuickWidget()
    w.setResizeMode(QQuickWidget.SizeRootObjectToView)
    set_contexts(w, contexts)
    w.setSource(QUrl.fromLocalFile(str(HERE / qml)))
    w.setFixedHeight(height)
    return w


class SideDrawer(QQuickWidget):
    """Side drawer that sits next to the video (not over it), because the libVLC
    video is a native X11 window and cannot be overlapped safely."""

    WIDTH = 340

    def __init__(self, qml, contexts, theme_state):
        super().__init__()
        self.setResizeMode(QQuickWidget.SizeRootObjectToView)
        # The corners around the rounded panel show the window color
        self.setClearColor(QColor(theme_state.tokens["chrome"]))
        set_contexts(self, contexts)
        self.setSource(QUrl.fromLocalFile(str(HERE / qml)))
        if self.status() != QQuickWidget.Ready:
            for err in self.errors():
                print(f"{qml}:", err.toString(), file=sys.stderr)
        self.setFixedWidth(0)
        self.setVisible(False)
        self._open = False
        # Animates a fixed width: changing only maximumWidth does not make the layout
        # recalculate, and the drawer would stay at width 0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(lambda v: self.setFixedWidth(int(v)))
        self._anim.finished.connect(self._on_finished)

    def toggle(self):
        self._open = not self._open
        if self._open:
            self.setVisible(True)
        self._anim.stop()
        self._anim.setStartValue(self.width() if self.isVisible() else 0)
        self._anim.setEndValue(self.WIDTH if self._open else 0)
        self._anim.start()

    def _on_finished(self):
        if not self._open:
            self.setVisible(False)

    def set_theme(self, tokens):
        self.setClearColor(QColor(tokens["chrome"]))


class HistoryDrawer(SideDrawer):
    """Play history drawer, opened from the list icon in the control bar."""

    def __init__(self, history_model, yt_sync, theme_state):
        super().__init__("HistoryPanel.qml", {
            "historyModel": history_model,
            "ytSync": yt_sync,
            "theme": theme_state,
        }, theme_state)


class SettingsDrawer(SideDrawer):
    """Theme selector and radio URL history, opened from the three-dot icon."""

    def __init__(self, radio_model, win_ctrl, theme_state):
        super().__init__("SettingsPanel.qml", {
            "radioUrls": radio_model,
            "win": win_ctrl,
            "theme": theme_state,
        }, theme_state)


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self.setObjectName("root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet("#root { background: %s; }" % THEME["chrome"])

        self.instance = vlc.Instance()
        self.mp = self.instance.media_player_new()
        # The embedded video must not handle the pointer itself: libVLC's X11 child
        # window would cover the Qt frame, Qt would never get Enter/Leave there and the
        # cursor of the last widget hovered (e.g. the hand over the drawer) stays stuck
        self.mp.video_set_mouse_input(False)
        self.mp.video_set_key_input(False)

        self.video = RoundedFrame(THEME["canvasRadius"])
        self.video.setStyleSheet("background:" + THEME["canvas"])
        # Explicit cursor on the native video window; libVLC's child window inherits it
        self.video.setCursor(Qt.ArrowCursor)

        # Cover, song and album over the empty video area (audio streams only)
        self.panel = NowPlayingPanel(self.video, THEME)
        self.lyrics_fetcher = LyricsFetcher(self)
        self.lyrics_fetcher.loaded.connect(self.on_lyrics_loaded)
        self._lyrics_mode = False
        fl = QVBoxLayout(self.video)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.addWidget(self.panel)

        self.player_ctrl = PlayerController(self.mp, self)
        self.win_ctrl = WindowController(self)

        self.top = make_quick(
            {"win": self.win_ctrl, "theme": THEME_STATE},
            "TopBar.qml",
            THEME["topBarHeight"],
        )
        self.bar = make_quick(
            {"player": self.player_ctrl, "theme": THEME_STATE},
            "ControlBar.qml",
            THEME["barHeight"],
        )

        # Play history (SQLite) in a side drawer, opened from the control bar
        self.history = HistoryStore()
        self.history_model = HistoryModel(self.history, self)
        self.history_model.playYoutubeRequested.connect(self.on_play_youtube)
        self.yt_sync = YtMusicSync(self)
        self._current_queue = []
        self._queue_index = -1
        self.drawer = HistoryDrawer(self.history_model, self.yt_sync, THEME_STATE)
        self.yt_sync.schedule(5000)  # sends songs left pending from previous runs
        self.player_ctrl.historyRequested.connect(self.drawer.toggle)

        # Theme selector and remembered radio URLs in a drawer on the left
        self.radio_store = RadioUrlStore()
        self.radio_model = RadioUrlModel(self.radio_store, self)
        self.settings_drawer = SettingsDrawer(self.radio_model, self.win_ctrl, THEME_STATE)
        self.win_ctrl.settingsRequested.connect(self.settings_drawer.toggle)
        THEME_STATE.changed.connect(self.apply_theme)

        # Canvas area: 10px side margins and 1px gap below the top bar (from the design)
        canvas = QWidget()
        cl = QHBoxLayout(canvas)
        cl.setContentsMargins(THEME["canvasMargin"], 1, THEME["canvasMargin"], 0)
        cl.setSpacing(0)  # the gaps to the drawers are drawn inside the QML panels
        cl.addWidget(self.settings_drawer)
        cl.addWidget(self.video, 1)
        cl.addWidget(self.drawer)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.top)
        lay.addWidget(canvas, 1)
        lay.addWidget(self.bar)
        self.resize(1100, 640)

        # Same shortcut as VLC's "Open Network Stream"
        QShortcut(QKeySequence("Ctrl+N"), self).activated.connect(self.open_url_dialog)

        # Closing the window sends the player to the system tray; "Quit" in the tray menu exits
        self._quitting = False
        self.sources = load_sources(HERE / "nowplaying.json")
        self._now_source = None
        self._station = ""  # station name used to group the play history
        self._tray_notified = False
        self._song_info = None
        self._tray_tip = "VLC UI"
        self.tray = TrayIcon(self, HERE / "assets" / "icons" / "vlc_icon.svg")
        self.tray.show()
        self.player_ctrl.tick.connect(self.on_tick)

        # MPRIS: what is playing shows in status bars / playerctl, and media keys work
        self._media_name = ""      # name and address of what is playing, for MPRIS
        self._media_uri = ""
        self._art_url = ""         # file:// URL of the current cover, for MPRIS
        self._track = 0
        self._track_key = None
        self._mpris_key = None
        self.mpris = MprisService()
        self.mpris.command.connect(self._on_mpris_command)
        self.mpris.start()

    def closeEvent(self, e):
        self.quit_app()
        e.accept()

    def show_window(self):
        # Also restores a minimized window, keeping it maximized if it was
        self.setWindowState((self.windowState() & ~Qt.WindowMinimized) | Qt.WindowActive)
        self.show()
        self.raise_()
        self.activateWindow()

    def toggle_visible(self):
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            self.show_window()

    def quit_app(self):
        self._quitting = True
        self.mpris.stop()
        self._stop_now_playing()
        self.mp.stop()
        self.yt_sync.stop()
        self.history.close()
        self.radio_store.close()
        QApplication.quit()

    def apply_theme(self):
        tokens = THEME_STATE.tokens
        self.setStyleSheet("#root { background: %s; }" % tokens["chrome"])
        self.video.setStyleSheet("background:" + tokens["canvas"])
        self.panel.set_theme(tokens)
        self.drawer.set_theme(tokens)
        self.settings_drawer.set_theme(tokens)

    def open_media(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open media",
            str(Path.home()),
            "Media (*.mp4 *.mkv *.avi *.mov *.webm *.flv *.wmv *.m4v *.mpg *.mpeg "
            "*.mp3 *.flac *.ogg *.opus *.wav *.m4a);;All files (*)",
        )
        if not path:
            return
        self.play_path(path)

    def play_path(self, path):
        self.win_ctrl.set_folder(Path(path).parent.name)
        self._play(self.instance.media_new(path), stream=False, name=Path(path).stem, uri=Path(path).resolve().as_uri())

    def open_url_dialog(self):
        # Pre-fill with the clipboard when it holds a URL
        clip = QApplication.clipboard().text().strip()
        default = clip if "://" in clip and normalize_stream_url(clip) else ""
        text, ok = QInputDialog.getText(
            self,
            "Open network stream",
            "Stream URL (for example an online radio):",
            QLineEdit.Normal,
            default,
        )
        if ok:
            self.open_url(text)

    def open_url(self, text, quiet=False):
        url = normalize_stream_url(text)
        if url is None:
            if not quiet:
                QMessageBox.warning(
                    self,
                    "Open network stream",
                    "Enter a valid stream URL, for example https://example.com/radio.mp3",
                )
            return False
        self.win_ctrl.set_folder(QUrl(url).host())
        self.radio_model.remember(url, self._stream_label(url))
        self._play(self.instance.media_new(url), stream=True, url=url, uri=url)
        return True

    def _stream_label(self, url):
        # Friendly station name from nowplaying.json, or the stream host
        config = find_source(url, getattr(self, "sources", []))
        return self._station_name(config, url) if config else QUrl(url).host()

    def open_argument(self, arg):
        # A URL or a file path given on the command line
        if "://" in arg:
            self.open_url(arg)
        elif Path(arg).is_file():
            self.play_path(str(Path(arg).resolve()))

    def _play(self, media, stream, url=None, name="", uri=""):
        self._stop_now_playing()
        self._media_name = name
        self._media_uri = uri
        self.player_ctrl.set_stream(stream, media)
        self.mp.set_media(media)
        # Embeds libVLC video into the native frame; needs X11 (run with QT_QPA_PLATFORM=xcb on Wayland)
        self.mp.set_xwindow(int(self.video.winId()))
        self.mp.play()
        if stream and url:
            self._start_now_playing(url)

    def _start_now_playing(self, url):
        config = find_source(url, self.sources)
        if config is None:
            return
        self._station = self._station_name(config, url)
        source = NowPlayingSource(config)
        source.updated.connect(lambda info, s=source: self._on_now_playing(s, info))
        source.cover_loaded.connect(lambda result, s=source: self._on_cover(s, result))
        self._now_source = source
        source.start()

    @staticmethod
    def _station_name(config, url):
        # Friendly name from nowplaying.json ("name"), or the host of the stream URL
        name = config.get("name") if isinstance(config, dict) else getattr(config, "name", "")
        return name or QUrl(url).host()

    def _record_song(self, info):
        # Saves the song in the history (a repeated report of the same song is ignored)
        title = info.get("song") or info.get("text") or ""
        if not title or not self._station:
            return
        row_id, created = self.history.record(
            station=self._station,
            artist=info.get("artist", ""),
            title=title,
            album=info.get("album", ""),
            year=info.get("year", ""),
            cover_url=info.get("cover", "") or "",
        )
        self.history_model.set_current(row_id)
        if created:
            self.history_model.reload()
            self.yt_sync.schedule()

    def _stop_now_playing(self):
        if self._now_source is not None:
            self._now_source.stop()
            self._now_source = None
        self._station = ""
        self.history_model.set_current(None)
        self._song_info = None
        self._art_url = ""
        self.panel.clear()

    def _on_now_playing(self, source, info):
        # Ignore late answers from a source that has been replaced
        if source is not self._now_source:
            return
        if info.get("cover") != (self._song_info or {}).get("cover"):
            self._art_url = ""  # the previous cover no longer applies
        self._song_info = info
        self.player_ctrl.set_now_playing(info["text"])
        self.panel.set_info(info)
        self._record_song(info)

        # Request lyrics
        artist = info.get("artist", "")
        song = info.get("song") or info.get("text", "")
        if song:
            self.panel.set_lyrics("Carregando...")
            self.lyrics_fetcher.request(artist, song)

    def toggle_lyrics(self):
        self._lyrics_mode = not self._lyrics_mode
        self.panel.set_lyrics_mode(self._lyrics_mode)

    def on_lyrics_loaded(self, result):
        if not self._song_info:
            return
        current_song = self._song_info.get("song") or self._song_info.get("text", "")
        if result.get("song") == current_song:
            if result.get("failed"):
                self.panel.set_lyrics("Não foi possível carregar as letras.")
            else:
                text = result.get("text", "")
                self.panel.set_lyrics(text if text else "Nenhuma letra encontrada.")

    def _on_cover(self, source, result):
        if source is not self._now_source:
            return
        self.panel.set_cover(result["url"], result["data"])
        if result["data"] and result["url"] == (self._song_info or {}).get("cover"):
            self._art_url = cache_cover(result["data"], result["url"])
        self.notify_song()

    def on_play_youtube(self, video_id, station):
        # Set queue as all current items in the history model (or filtered by station)
        self._current_queue = [
            (row["yt_video_id"], row["station"])
            for row in self.history_model._rows
            if row["yt_video_id"] and row["yt_status"] == 1
        ]
        try:
            self._queue_index = self._current_queue.index((video_id, station))
        except ValueError:
            self._queue_index = 0
        self._play_queue_item()

    def _play_queue_item(self):
        if not self._current_queue or self._queue_index < 0 or self._queue_index >= len(self._current_queue):
            return
        video_id, station = self._current_queue[self._queue_index]

        # Find the row info from history model to update song info, title and cover
        row_data = None
        for r in self.history_model._rows:
            if r["yt_video_id"] == video_id and r["station"] == station:
                row_data = r
                break

        print(f"[vlc-ui debug] playing queue index {self._queue_index}/{len(self._current_queue)-1}: video_id={video_id}", file=sys.stderr)
        try:
            from yt_dlp import YoutubeDL
            from pathlib import Path
            import tempfile, json

            ydl_opts = {
                'format': 'ba',
                'noplaylist': True,
                'quiet': False,
                'js_runtimes': {'deno': {}, 'node': {}},
            }

            print(f"[vlc-ui debug] starting yt-dlp extraction for https://www.youtube.com/watch?v={video_id}", file=sys.stderr)
            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
                audio_url = info.get('url') if info else None
                if audio_url:
                    self._play(self.instance.media_new(audio_url), stream=True, url=audio_url, name="", uri=audio_url)

                    if row_data:
                        song_info = {
                            "artist": row_data["artist"],
                            "song": row_data["title"],
                            "album": row_data["album"],
                            "year": row_data["year"],
                            "cover": row_data["cover_url"],
                            "text": f"{row_data['artist']} — {row_data['title']}" if row_data["artist"] else row_data["title"]
                        }
                        self._song_info = song_info
                        self.player_ctrl.set_now_playing(song_info["text"])
                        self.panel.set_info(song_info)
                        self.history_model.set_current(row_data["id"])

                        # Download and cache cover art if available
                        cover_url = row_data["cover_url"]
                        if cover_url:
                            from nowplaying import fetch_cover
                            cover_bytes = fetch_cover(cover_url)
                            if cover_bytes:
                                self.panel.set_cover(cover_url, cover_bytes)
                                self._art_url = cache_cover(cover_bytes, cover_url)

                        # Request lyrics
                        artist = row_data["artist"] or ""
                        song = row_data["title"] or ""
                        if song:
                            self.panel.set_lyrics("Carregando...")
                            self.lyrics_fetcher.request(artist, song)
                    return
        except Exception as e:
            print(f"[vlc-ui] could not extract YouTube stream for {video_id}: {e}", file=sys.stderr)
            import traceback
            traceback.print_exc()

        QMessageBox.warning(
            self,
            "YouTube Playback",
            "Could not extract playable stream from YouTube Music.",
        )

    def play_queue_next(self):
        if not self._current_queue:
            return
        self._queue_index = (self._queue_index + 1) % len(self._current_queue)
        self._play_queue_item()

    def play_queue_prev(self):
        if not self._current_queue:
            return
        self._queue_index = (self._queue_index - 1) % len(self._current_queue)
        self._play_queue_item()
        title = self.player_ctrl.title
        self.sync_tray_tooltip(title)

    def sync_tray_tooltip(self, title):
        # The tray tooltip shows what is playing (updated only when it changes)
        tip = f"{title}\nVLC UI" if title else "VLC UI"
        if tip != self._tray_tip:
            self._tray_tip = tip
            self.tray.setToolTip(tip)

    def mpris_state(self, title):
        pc = self.player_ctrl
        state = dict(EMPTY_STATE)
        has_media = bool(self._media_name or self._media_uri)
        vlc_state = self.mp.get_state()
        if not has_media:
            status = "Stopped"
        elif vlc_state in (vlc.State.Playing, vlc.State.Opening, vlc.State.Buffering):
            status = "Playing"
        elif vlc_state == vlc.State.Paused:
            status = "Paused"
        else:
            status = "Stopped"
        info = self._song_info or {}
        stream = bool(self._media_uri) and not self._media_name
        name = info.get("song") or (title if stream else self._media_name)
        length = 0 if pc.live else pc.lengthMs * 1000
        state.update(
            status=status,
            has_media=has_media,
            title=name or self._media_uri,
            artist=info.get("artist", ""),
            album=info.get("album", ""),
            art_url=self._art_url,
            uri=self._media_uri,
            length_us=length,
            position_us=0 if pc.live else pc.timeMs * 1000,
            volume=pc.volume / 100,
            can_seek=has_media and not pc.live and length > 0,
        )
        return state

    def on_tick(self):
        title = self.player_ctrl.title
        self.sync_tray_tooltip(title)
        state = self.mpris_state(title)
        track_key = (state["uri"], state["title"], state["artist"], state["album"])
        if track_key != self._track_key:
            self._track_key = track_key
            self._track += 1
        state["track"] = self._track
        # The position changes all the time and is read on demand, so it is not part of the comparison
        key = {k: v for k, v in state.items() if k != "position_us"}
        if key == self._mpris_key:
            self.mpris.state["position_us"] = state["position_us"]
            return
        self._mpris_key = key
        self.mpris.update(state)

    def _on_mpris_command(self, name, argument):
        # Runs in the Qt thread: what the desktop (or a media key) asked for
        mp, pc = self.mp, self.player_ctrl
        state = mp.get_state()
        has_media = bool(self._media_name or self._media_uri)
        if name == "Raise":
            self.show_window()
        elif name == "Quit":
            self.quit_app()
        elif name == "OpenUri":
            self.open_uri(argument)
        elif name == "SetVolume":
            mp.audio_set_volume(int(max(0.0, min(argument, 2.0)) * 100))
        elif not has_media:
            return
        elif name == "PlayPause":
            if state in (vlc.State.Playing, vlc.State.Opening, vlc.State.Buffering, vlc.State.Paused):
                pc.togglePlay()
            else:
                mp.play()
        elif name == "Play":
            if state == vlc.State.Paused:
                mp.set_pause(0)
            elif state not in (vlc.State.Playing, vlc.State.Opening, vlc.State.Buffering):
                mp.play()
        elif name == "Pause":
            if state in (vlc.State.Playing, vlc.State.Buffering):
                mp.set_pause(1)
        elif name == "Stop":
            mp.stop()
        elif name in ("Seek", "SetPosition") and not pc.live and pc.lengthMs > 0:
            target_ms = pc.timeMs + argument / 1000 if name == "Seek" else argument / 1000
            pc.seek(max(0.0, min(target_ms / pc.lengthMs, 1.0)))

    def open_uri(self, uri):
        # A file:// or http(s):// address, for example from `playerctl open`
        url = QUrl(uri)
        if url.isLocalFile():
            self.play_path(url.toLocalFile())
        else:
            self.open_url(uri)


# libVLC embeds the video through an X11 window id, so on Linux the app must run
# through XWayland. Set it before QApplication is created; an existing value wins.
if sys.platform.startswith("linux"):
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")

app = QApplication(sys.argv)
app.setApplicationName("vlc-ui")
app.setApplicationDisplayName("VLC UI")
app.setOrganizationName("vlc-ui")
app.setDesktopFileName("vlc-ui")
# The window can be hidden in the tray; dialogs closing must not quit the app
app.setQuitOnLastWindowClosed(False)

THEME_STATE = ThemeState()
THEME = THEME_STATE.tokens

w = Window()
w.show()
args = app.arguments()[1:]
if args:
    QTimer.singleShot(0, lambda: w.open_argument(args[0]))
sys.exit(app.exec())