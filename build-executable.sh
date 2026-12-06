#!/bin/sh
# Builds the standalone vlc-ui executable with PyInstaller.
#
# Usage:
#   ./build-executable.sh
#
# The executable is written to dist/vlc-ui. It still needs VLC (libVLC) installed
# on the system, because the playback engine is VLC itself.
set -e

SELF=$(readlink -f "$0")
DIR=$(dirname "$SELF")
PY="$DIR/.venv/bin/python"

if [ ! -x "$PY" ]; then
    PY=$(command -v python3 || true)
fi

if [ -z "$PY" ]; then
    echo "vlc-ui: python3 not found. Install Python 3.10+ first." >&2
    exit 1
fi

if ! "$PY" -c "import PyInstaller" >/dev/null 2>&1; then
    echo "vlc-ui: PyInstaller is not installed in $PY." >&2
    echo "Install it with: $PY -m pip install pyinstaller" >&2
    exit 1
fi

cd "$DIR"
"$PY" -m PyInstaller --noconfirm --clean vlc-ui.spec

BIN="$DIR/dist/vlc-ui"
if [ -x "$BIN" ]; then
    echo
    echo "Built: $BIN ($(du -h "$BIN" | cut -f1))"
    echo "Run it with: $BIN"
else
    echo "vlc-ui: build finished but $BIN was not created." >&2
    exit 1
fi
