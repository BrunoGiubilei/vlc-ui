"""Theme palettes for vlc-ui: the original design plus the four Catppuccin flavors.

The token names describe their role, not the palette color, so the same names work
for every flavor (see STYLE_GUIDE.md). Colors are plain "#rrggbb" strings; QML
accepts them directly as `color` and Python widgets convert them with QColor.
"""
from PySide6.QtGui import QColor

# Font and layout values shared by every palette.
METRICS = {
    "fontFamily": "Inter",
    "fontSize": 14,
    "topBarHeight": 40,
    "barHeight": 54,
    "radius": 6,
    "canvasRadius": 9,
    "canvasMargin": 10,
}


def mix(foreground, background, amount):
    """Returns a hex color with `amount` of `foreground` mixed into `background`."""
    fg, bg = QColor(foreground), QColor(background)
    return QColor(
        round(fg.red() * amount + bg.red() * (1 - amount)),
        round(fg.green() * amount + bg.green() * (1 - amount)),
        round(fg.blue() * amount + bg.blue() * (1 - amount)),
    ).name()


DEFAULT = {
    "name": "Default",
    "chrome": "#1b1b1b",
    "bg": "#1b1b1b",
    "canvas": "#2d2b29",
    "track": "#090909",
    "played": "#371f06",
    "accent": "#d37918",
    "text": "#8f8f8f",
    "title": "#8f8f8f",
}

# Catppuccin Latte (light). Track uses Surface1 so the seek bar stays visible on
# the light Base background; dark flavors use Crust, as the original design does.
LATTE = {
    "name": "Catppuccin Latte",
    "chrome": "#e6e9ef",   # Mantle
    "bg": "#eff1f5",       # Base
    "canvas": "#ccd0da",   # Surface0
    "track": "#bcc0cc",    # Surface1
    "played": mix("#fe640b", "#bcc0cc", 0.30),
    "accent": "#fe640b",   # Peach
    "text": "#6c6f85",     # Subtext0
    "title": "#4c4f69",    # Text
}

FRAPPE = {
    "name": "Catppuccin Frappé",
    "chrome": "#292c3c",   # Mantle
    "bg": "#303446",       # Base
    "canvas": "#414559",   # Surface0
    "track": "#232634",    # Crust
    "played": mix("#ef9f76", "#232634", 0.30),
    "accent": "#ef9f76",   # Peach
    "text": "#a5adce",     # Subtext0
    "title": "#c6d0f5",    # Text
}

MACCHIATO = {
    "name": "Catppuccin Macchiato",
    "chrome": "#1e2030",   # Mantle
    "bg": "#24273a",       # Base
    "canvas": "#363a4f",   # Surface0
    "track": "#181926",    # Crust
    "played": mix("#f5a97f", "#181926", 0.30),
    "accent": "#f5a97f",   # Peach
    "text": "#a5adcb",     # Subtext0
    "title": "#cad3f5",    # Text
}

MOCHA = {
    "name": "Catppuccin Mocha",
    "chrome": "#181825",   # Mantle
    "bg": "#1e1e2e",       # Base
    "canvas": "#313244",   # Surface0
    "track": "#11111b",    # Crust
    "played": mix("#fab387", "#11111b", 0.30),
    "accent": "#fab387",   # Peach
    "text": "#a6adc8",     # Subtext0
    "title": "#cdd6f4",    # Text
}

FLAVORS = {
    "default": DEFAULT,
    "latte": LATTE,
    "frappe": FRAPPE,
    "macchiato": MACCHIATO,
    "mocha": MOCHA,
}


def tokens_for(flavor):
    """Returns the full token dict (metrics + colors) for a flavor id."""
    tokens = dict(METRICS)
    tokens.update(FLAVORS[flavor])
    return tokens
