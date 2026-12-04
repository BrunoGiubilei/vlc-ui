"""Theme state shared by Python widgets and QML.

The palettes live in themes.py. ThemeState is passed to each QQuickWidget as the
`theme` context property (a QML singleton would be created once per engine) and
exposes the current palette to Python widgets as a plain dict. Changing the
flavor updates every token and emits `changed` once, so QML bindings and the
native widgets update together.
"""
from PySide6.QtCore import Property, QObject, QSettings, Signal, Slot

from themes import FLAVORS, tokens_for

DEFAULT_FLAVOR = "default"


def _token(name, kind, notify):
    def getter(self):
        return self._tokens[name]
    return Property(kind, getter, notify=notify)


class ThemeState(QObject):
    changed = Signal()

    def __init__(self, settings=None):
        super().__init__()
        self._settings = settings or QSettings()
        flavor = self._settings.value("theme/flavor", DEFAULT_FLAVOR)
        self._flavor = flavor if flavor in FLAVORS else DEFAULT_FLAVOR
        self._tokens = tokens_for(self._flavor)

    @Property(str, notify=changed)
    def flavor(self):
        return self._flavor

    @Property("QVariantMap", notify=changed)
    def tokens(self):
        return dict(self._tokens)

    @Property("QVariantList", constant=True)
    def flavors(self):
        return [
            {
                "id": key,
                "name": palette["name"],
                "accent": palette["accent"],
                "bg": palette["bg"],
            }
            for key, palette in FLAVORS.items()
        ]

    # Color tokens
    chrome = _token("chrome", str, changed)
    bg = _token("bg", str, changed)
    canvas = _token("canvas", str, changed)
    track = _token("track", str, changed)
    played = _token("played", str, changed)
    accent = _token("accent", str, changed)
    text = _token("text", str, changed)
    title = _token("title", str, changed)

    # Font and layout tokens
    fontFamily = _token("fontFamily", str, changed)
    fontSize = _token("fontSize", int, changed)
    topBarHeight = _token("topBarHeight", int, changed)
    barHeight = _token("barHeight", int, changed)
    radius = _token("radius", int, changed)
    canvasRadius = _token("canvasRadius", int, changed)
    canvasMargin = _token("canvasMargin", int, changed)

    @Slot(str)
    def setFlavor(self, flavor):
        if flavor not in FLAVORS or flavor == self._flavor:
            return
        self._flavor = flavor
        self._tokens = tokens_for(flavor)
        self._settings.setValue("theme/flavor", flavor)
        self._settings.sync()
        self.changed.emit()
