#!/bin/sh
# Installs the vlc-ui launcher for the current user:
#   ~/.local/bin/vlc-ui                         (symlink to dist/vlc-ui, if built, or to the launcher)
#   ~/.local/share/applications/vlc-ui.desktop  (application menu entry)
#   ~/.local/share/icons/hicolor/.../vlc-ui.svg (icon used by panels)
# .desktop files do not expand "~" or relative paths, so absolute paths are written here.
# Remove with: ./install-desktop.sh --uninstall
set -e

SELF=$(readlink -f "$0")
DIR=$(dirname "$SELF")
BIN_DIR="$HOME/.local/bin"
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}"
APPS_DIR="$DATA_DIR/applications"
ICON_ROOT="$DATA_DIR/icons/hicolor"
ICON="$ICON_ROOT/scalable/apps/vlc-ui.svg"
DESKTOP="$APPS_DIR/vlc-ui.desktop"

if [ "$1" = "--uninstall" ]; then
    rm -f "$BIN_DIR/vlc-ui" "$DESKTOP" "$ICON"
    command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -f -t "$ICON_ROOT" || true
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS_DIR" || true
    echo "Removed $BIN_DIR/vlc-ui, $DESKTOP and $ICON"
    exit 0
fi

chmod +x "$DIR/vlc-ui"
# Use the standalone build (dist/vlc-ui) when it exists; otherwise the launcher.
if [ -x "$DIR/dist/vlc-ui" ]; then
    TARGET="$DIR/dist/vlc-ui"
else
    TARGET="$DIR/vlc-ui"
fi
mkdir -p "$BIN_DIR" "$APPS_DIR"
ln -sf "$TARGET" "$BIN_DIR/vlc-ui"
install -Dm644 "$DIR/assets/icons/vlc_icon.svg" "$ICON"

cat > "$DESKTOP" <<DESKTOP_ENTRY
[Desktop Entry]
Type=Application
Name=VLC UI
Comment=Modern VLC interface built with PySide6/QML and libVLC
Exec="$TARGET"
TryExec=$TARGET
Icon=vlc-ui
Terminal=false
Categories=AudioVideo;Player;Video;
StartupNotify=true
StartupWMClass=vlc-ui
DESKTOP_ENTRY

command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -f -t "$ICON_ROOT" || true
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS_DIR" || true

echo "Installed $TARGET. Launch from the application menu or run: vlc-ui"
case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *) echo "Note: $BIN_DIR is not in your PATH (fish: fish_add_path $BIN_DIR)" ;;
esac
