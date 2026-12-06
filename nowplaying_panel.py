"""Panel inside the video frame for audio streams: cover art, song, artist and album.

A second page, in the same place, shows the lyrics of the song instead (the subtitles
button in the control bar switches between the two).

It is a plain Qt widget (not QML) on purpose: the frame is a native window that libVLC
draws into, and a plain child widget is only visible while there is no video, which is
exactly when this panel is wanted.
"""
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (QFrame, QLabel, QScrollArea, QSizePolicy, QStackedLayout,
                               QVBoxLayout, QWidget)

MAX_COVER = 380       # largest cover edge, in pixels
MIN_COVER = 100       # below this the cover is hidden and only the text remains
TEXT_BLOCK = 130      # height kept free for the text under the cover
COVER_RADIUS = 12
LYRICS_WIDTH = 640    # widest line of lyrics, in pixels

SCROLLBAR_STYLE = """
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 0; }
QScrollBar::handle:vertical { background: rgba(143, 143, 143, 90); border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: rgba(143, 143, 143, 150); }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
"""


def _rgba(color):
    return f"rgba({color.red()}, {color.green()}, {color.blue()}, {color.alphaF():.2f})"


class NowPlayingPanel(QWidget):
    def __init__(self, parent, theme):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self._cover = None
        self._cover_url = ""
        self._lyrics_on = False

        color = QColor(theme["text"])
        dim = QColor(color)
        dim.setAlphaF(0.7)

        # Page 1: cover, song, artist and album. It lets mouse events through to the frame.
        self.cover_label = QLabel()
        self.song_label = self._label(theme, 22, True, color)
        self.artist_label = self._label(theme, 16, False, color)
        self.album_label = self._label(theme, 13, False, dim)
        self.cover_label.setAlignment(Qt.AlignCenter)
        self.cover_label.setStyleSheet("background: transparent")

        self.info_page = QWidget()
        self.info_page.setAttribute(Qt.WA_TransparentForMouseEvents)
        layout = QVBoxLayout(self.info_page)
        layout.setContentsMargins(24, 12, 24, 12)
        layout.setSpacing(6)
        layout.addStretch(1)
        layout.addWidget(self.cover_label, 0, Qt.AlignHCenter)
        layout.addSpacing(10)
        for label in (self.song_label, self.artist_label, self.album_label):
            layout.addWidget(label)
        layout.addStretch(1)

        # Page 2: the lyrics, scrollable with the mouse wheel
        self.lyrics_title = self._label(theme, 18, True, color)
        self.lyrics_artist = self._label(theme, 13, False, dim)
        self.lyrics_label = self._label(theme, 17, False, color)
        self.lyrics_label.setTextFormat(Qt.PlainText)
        self.lyrics_label.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.lyrics_label.setMaximumWidth(LYRICS_WIDTH)

        body = QWidget()
        body.setStyleSheet("background: transparent")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(24, 4, 24, 24)
        body_layout.addWidget(self.lyrics_label, 0, Qt.AlignHCenter | Qt.AlignTop)
        body_layout.addStretch(1)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet(SCROLLBAR_STYLE)
        self.scroll.viewport().setStyleSheet("background: transparent")
        self.scroll.setWidget(body)

        self.lyrics_page = QWidget()
        lyrics_layout = QVBoxLayout(self.lyrics_page)
        lyrics_layout.setContentsMargins(0, 16, 0, 0)
        lyrics_layout.setSpacing(2)
        lyrics_layout.addWidget(self.lyrics_title)
        lyrics_layout.addWidget(self.lyrics_artist)
        lyrics_layout.addSpacing(10)
        lyrics_layout.addWidget(self.scroll, 1)

        self._stack = QStackedLayout(self)
        self._stack.setContentsMargins(0, 0, 0, 0)
        self._stack.addWidget(self.info_page)
        self._stack.addWidget(self.lyrics_page)
        self.hide()

    @staticmethod
    def _label(theme, pixel_size, bold, color):
        label = QLabel()
        font = QFont(theme["fontFamily"])
        font.setPixelSize(pixel_size)
        font.setBold(bold)
        label.setFont(font)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet(f"background: transparent; color: {_rgba(color)}")
        return label

    def set_info(self, info):
        """Shows the song described by `info` (see nowplaying.read_song); empty text hides the panel."""
        if not info.get("text"):
            self.clear()
            return
        url = info.get("cover", "")
        if url != self._cover_url:  # a different cover: do not keep showing the old one
            self._cover = None
            self._cover_url = url
        self.song_label.setText(info.get("song") or info["text"])
        self.artist_label.setText(info.get("artist", ""))
        self.album_label.setText(" \u00b7 ".join(p for p in (info.get("album", ""), info.get("year", "")) if p))
        for label in (self.artist_label, self.album_label):
            label.setVisible(bool(label.text()))
        self.lyrics_title.setText(self.song_label.text())
        self.lyrics_artist.setText(self.artist_label.text())
        self.lyrics_artist.setVisible(bool(self.lyrics_artist.text()))
        self._update_cover()
        self.show()

    def set_cover(self, url, data):
        """Sets the cover for `url`; ignored if the song has changed in the meantime."""
        if url != self._cover_url:
            return
        pixmap = QPixmap()
        self._cover = pixmap if data and pixmap.loadFromData(data) else None
        self._update_cover()

    def cover_pixmap(self):
        return self._cover

    def set_lyrics_mode(self, on):
        """True shows the lyrics page, False the cover page; both occupy the same area."""
        self._lyrics_on = bool(on)
        self._stack.setCurrentWidget(self.lyrics_page if self._lyrics_on else self.info_page)
        # The panel starts transparent so the cover page never steals the pointer from the
        # video frame. WA_TransparentForMouseEvents also blocks the children, so it has to
        # be lifted while the lyrics are shown or the scroll area never gets the wheel.
        self.setAttribute(Qt.WA_TransparentForMouseEvents, not self._lyrics_on)

    def set_lyrics(self, text):
        """Sets the text of the lyrics page (also used for messages such as "Loading...")."""
        self.lyrics_label.setText(text)
        self.scroll.verticalScrollBar().setValue(0)

    def clear(self):
        self._cover = None
        self._cover_url = ""
        self.lyrics_label.setText("")
        self.hide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_cover()

    def _update_cover(self):
        size = int(min(self.width() * 0.6, self.height() - TEXT_BLOCK, MAX_COVER))
        if self._cover is None or size < MIN_COVER:
            self.cover_label.hide()
            return
        ratio = self.devicePixelRatioF()
        edge = int(size * ratio)
        scaled = self._cover.scaled(edge, edge, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        rounded = QPixmap(edge, edge)
        rounded.fill(Qt.transparent)
        painter = QPainter(rounded)
        painter.setRenderHint(QPainter.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0, 0, edge, edge), COVER_RADIUS * ratio, COVER_RADIUS * ratio)
        painter.setClipPath(clip)
        painter.drawPixmap(0, 0, scaled)
        painter.end()
        rounded.setDevicePixelRatio(ratio)
        self.cover_label.setPixmap(rounded)
        self.cover_label.setFixedSize(size, size)
        self.cover_label.show()
