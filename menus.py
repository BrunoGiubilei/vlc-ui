"""Native menu for the theme selector.

QMenu is used instead of a QML Popup because the bars are QQuickWidgets with a
fixed height (40 px and 54 px); a QML popup would be clipped by the widget. The
menu is styled with the current theme tokens so it still matches the interface.
"""
from PySide6.QtCore import QObject, Slot
from PySide6.QtGui import QActionGroup, QColor, QCursor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu


def _menu_style(tokens):
    return f"""
    QMenu {{
        background-color: {tokens['bg']};
        color: {tokens['text']};
        border: 1px solid {tokens['track']};
        padding: 4px;
    }}
    QMenu::item {{
        padding: 6px 24px 6px 28px;
        border-radius: 4px;
    }}
    QMenu::item:selected {{
        background-color: {tokens['canvas']};
        color: {tokens['title']};
    }}
    QMenu::separator {{
        height: 1px;
        background: {tokens['track']};
        margin: 4px 8px;
    }}
    """


def _swatch(palette):
    pixmap = QPixmap(16, 16)
    pixmap.fill(QColor(palette["bg"]))
    painter = QPainter(pixmap)
    painter.fillRect(0, 8, 16, 8, QColor(palette["accent"]))
    painter.end()
    return QIcon(pixmap)


class MenuController(QObject):
    def __init__(self, window, theme):
        super().__init__()
        self.window = window
        self.theme = theme

        self._theme_menu = QMenu(window)
        self._theme_group = QActionGroup(self._theme_menu)
        self._theme_group.setExclusive(True)
        self._theme_menu.aboutToShow.connect(self._fill_theme_menu)

    @Slot()
    def showThemeMenu(self):
        self._theme_menu.popup(QCursor.pos())

    def _fill_theme_menu(self):
        menu = self._theme_menu
        menu.clear()
        menu.setStyleSheet(_menu_style(self.theme.tokens))
        for item in self.theme.flavors:
            action = menu.addAction(_swatch(item), item["name"])
            action.setCheckable(True)
            action.setChecked(item["id"] == self.theme.flavor)
            action.triggered.connect(
                lambda checked=False, flavor=item["id"]: self.theme.setFlavor(flavor)
            )
            self._theme_group.addAction(action)
