# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build file for vlc-ui.

Build with:
    ./build-executable.sh

The result is a single executable at dist/vlc-ui that bundles Python, PySide6
and the QML/assets files. libVLC itself is still loaded from the installed VLC
(player), as the README explains.
"""

import importlib.util
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

ROOT = Path(SPECPATH)

# Files that main.py loads at runtime through the HERE constant.
datas = [
    (str(ROOT / "TopBar.qml"), "."),
    (str(ROOT / "ControlBar.qml"), "."),
    (str(ROOT / "HistoryPanel.qml"), "."),
    (str(ROOT / "SettingsPanel.qml"), "."),
    (str(ROOT / "nowplaying.json"), "."),
    (str(ROOT / "assets" / "icons"), "assets/icons"),
]

hiddenimports = [
    # QML modules used by the interface, not imported directly from Python.
    "PySide6.QtQuickControls2",
    # SVG icons in assets/icons.
    "PySide6.QtSvg",
]

# Optional features are bundled when their packages are installed in the build
# environment. They are imported lazily by the app, so PyInstaller cannot find
# them on its own.
for module in ("dbus_fast", "ytmusicapi", "browser_cookie3", "yt_dlp"):
    if importlib.util.find_spec(module) is not None:
        hiddenimports.append(module)

# ytmusicapi loads its gettext catalogs at runtime; they are data files, not
# Python modules, so PyInstaller does not include them automatically.
if importlib.util.find_spec("ytmusicapi") is not None:
    datas += collect_data_files("ytmusicapi", includes=["locales/**/*.mo"])

analysis = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

# python-vlc loads libVLC through ctypes, so PyInstaller copies libvlc.so and
# libvlccore.so into the bundle. VLC then looks for its plugins relative to the
# bundled library (e.g. _MEIPASS/vlc/plugins) instead of the system install and
# fails to start. Keep the system library, which is the documented requirement.
_VLC_LIBS = ("libvlc.so", "libvlccore.so")
analysis.binaries = [
    entry for entry in analysis.binaries
    if not any(Path(entry[0]).name.startswith(lib) for lib in _VLC_LIBS)
]

pyz = PYZ(analysis.pure)

exe = EXE(
    pyz,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    [],
    name="vlc-ui",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
