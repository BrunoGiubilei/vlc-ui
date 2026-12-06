# Current status

> This file is updated after every change to the project. Newest entries go at the top of the [changelog](#changelog).

**Last updated:** 2026-12-03 (themes, history drawer, YouTube Music sync and desktop icon)
**Stage:** work in progress. Playback of local files and streams works, and the theme selector, the play-history drawer and the optional YouTube Music sync are implemented. Playlist, sidebar and the remaining menus do not exist yet.
**Test environment:** Ubuntu, Wayland, run through XWayland (`QT_QPA_PLATFORM=xcb`), fish shell.

## Working

- Frameless window with custom top bar: drag to move, double-click to maximize, minimize, maximize, fullscreen and close buttons
- Open a local media file from the folder button or the folder label in the top bar (`QFileDialog`)
- Open a network stream (online radio and similar) with `Ctrl+N`, or a URL / file passed on the command line. The control bar shows connection status, station and now-playing text, and `LIVE` instead of the total time
- Song title from a station's own API (`nowplaying.py` + `nowplaying.json`), used for Antena 1 whose stream only carries filler; other streams keep using the ICY metadata
- MPRIS (Linux, needs `dbus-fast`): title, artist, album, cover, status, volume and length are published on the session bus as `vlc_ui`; play, pause, play-pause, stop, seek, volume, open address, raise and quit work from `playerctl`, bars and media keys
- Cover art, song, artist and "Album · year" in the empty video area for stations with a source in `nowplaying.json`; a desktop notification (with the cover) for each new song while the window is hidden; the tray tooltip shows what is playing
- System tray: closing the window hides it and playback continues; tray icon with Show/Hide, Play/Pause, Open network stream and Quit; left click shows/hides, middle click plays/pauses. Without a tray, closing quits as before
- Run without activating the venv: `vlc-ui` launcher, `install-desktop.sh` and the default `QT_QPA_PLATFORM=xcb` in `main.py`
- Theme selector in the top bar (three-dot icon): original design plus Catppuccin Latte, Frappé, Macchiato and Mocha; applies instantly and is saved with `QSettings`
- Play-history drawer opened from the list icon in the control bar: radio songs grouped by day, covers, a station filter and the current song highlighted. Stored in SQLite at `~/.local/share/vlc-ui/history.db` (a repeated report of the same song is ignored)
- Optional YouTube Music sync (`ytmusicapi` + a logged-in browser or `~/.config/vlc-ui/ytmusic_browser.json`): the session is renewed from the browser cookies automatically, pending songs go to private per-station playlists in a background thread, and the drawer header shows the sync state
- Desktop integration: the `.desktop` entry sets `StartupWMClass=vlc-ui` and installs the icon in the hicolor theme, so Cinnamon's `grouped-window-list` shows the VLC icon instead of a generic one
- libVLC playback embedded in the rounded video frame (X11 `set_xwindow`)
- Play / pause
- Seek bar with played fill and handle; click or drag to seek
- Current time and total time (`HH:MM:SS`)
- Volume wedge from the design; click or drag to set the volume
- Layout adapts to narrower windows (right side of the control bar anchored to the window edge)

## Drawn but not wired

These elements exist in the QML (they match the design) but do nothing yet.

| Element | File | Needs |
|---------|------|-------|
| Previous / next buttons | `ControlBar.qml` | Playlist |
| Volume icon (mute) | `ControlBar.qml` | A `mute` slot in `PlayerController` |
| Equalizer, subtitles and media settings icons | `ControlBar.qml` | Their menus |
| VLC icon and left sidebar button | `TopBar.qml` | Menu and sidebar |

## Priority queue

Both items the owner put first are now implemented. Item 1 was tested here only with a stubbed libVLC (logic and rendering), so it still needs a test with a real stream on the owner's machine.

### 1. URL streaming: implemented, needs a real-stream test

How it works: see `ARCHITECTURE.md`, section 4.4.
- Entry points: `Ctrl+N` (URL dialog, pre-filled from the clipboard), `win.openUrl()` for a future QML button, and a URL on the command line (`vlc-ui https://...`). A file path on the command line also works now.
- Accepted schemes: http, https, rtsp, rtmp, mms, mmsh, udp, rtp, ftp. Text without a scheme is treated as `http://`.
- `PlayerController` has `live`, `statusText` and `title`. In `ControlBar.qml` a live stream hides the progress, shows status or station / now playing in the seek bar, shows `LIVE` as the total time and disables seeking.
- The top bar label shows the stream host.

To verify on a real stream (not possible in the sandbox):
- A direct stream URL (for example an Icecast/Shoutcast `.mp3` or `.aac` URL) plays and shows `LIVE`.
- The station and now-playing text appear and update (ICY metadata, read with `get_meta`; best effort). If they do not, run `python tools/icy_probe.py URL --vlc`: it shows whether the station sends a title at all and what libVLC reports, which tells a station limitation from an app bug.
- "Connecting..." / "Buffering..." show up and a dead URL ends in "Could not play this stream".
- A video stream still shows the picture inside the frame.

Not done:
- Playlist URLs (`.m3u`, `.pls`): the player uses a plain `MediaPlayer`, which does not expand playlists. Many radios publish these, so it is the likely next fix (parse the playlist and play the first entry, or use a media list player).
- Song title for Antena 1 (`https://antenaone.crossradio.com.br/stream`): implemented and confirmed working by the owner on the real stream (2026-11-06). The stream's ICY metadata only carries filler (`'ANTENA 1 - ANTENA 1'`), so the player polls the station's own endpoint (`https://www.antena1.com.br/api/v1/aovivo/getCurrentSongInfo/antena_1`) every 10 s, as configured in `nowplaying.json`. Verified here against a fake server with the real response shape (cache-buster parameter, fallback to the exact URL, change detection, failures, replacing and stopping sources); the real endpoint was not reachable from the sandbox. To check on the owner's machine: the bar shows "Artist - Song" and it changes with the song; if it stays on filler, the `FYC` parameter may be required to keep its original value (the code already falls back to the exact URL) or the endpoint changed. Endpoints like this are not public APIs and can change without notice.
- The API answer also has more than is used today: `album`, `year`, `cover` (image URL, 1000x1000), `lyrics` and `lyricsTranslation` (HTML), `artistShortBio` (HTML, truncated), `itunes` (link), `time` (when the song started) and `songId` / slugs. Only artist and song are used. Ideas, in the order they seem worth doing:
  1. ~~Song change notification and tray tooltip~~ done (2026-11-06).
  2. ~~Cover art and "Album, year" in the canvas for audio streams~~ done (2026-11-06).
  3. ~~MPRIS (D-Bus): song, artist and cover in the desktop's media widget and lock screen, and the keyboard media keys~~ implemented (2026-11-07), needs a test on Niri.
  4. Lyrics (with the Portuguese translation) in a panel. Needs a place in the interface; fits the planned sidebar. The text is HTML with `<br>` and is third-party content served by the station's site.
  5. ~~History of songs played in this session~~ done (2026-12-03): the history drawer shows the radio songs from SQLite, with day groups and a station filter; an optional sync mirrors them to private YouTube Music playlists. A button to open the song in iTunes is still open.
- Other stations need their own entry in `nowplaying.json` (see the README).
- There is no visible button for "Open network stream" yet; the design has no icon for it. Decide whether it goes in the "more options" menu.
- Radio has no video: the canvas stays empty, as it does for audio files.
- Reconnect after the stream drops.

### 2. Run as a standalone program: implemented (first step)

Tested by the owner. `main.py` sets `QT_QPA_PLATFORM=xcb` by default on Linux (an existing value wins); `vlc-ui` is the launcher; `install-desktop.sh` installs the `~/.local/bin/vlc-ui` symlink, the `.desktop` entry and the hicolor icon (`--uninstall` removes all three).

The compiled executable is implemented with PyInstaller: `vlc-ui.spec` and `build-executable.sh` produce a single file at `dist/vlc-ui`, bundling Python, PySide6, the QML files, `assets/icons/` and `nowplaying.json`. `install-desktop.sh` prefers it over the launcher when it exists. libVLC and its plugins still come from the system VLC install. Tested here by launching the frozen build on X11; the optional packages (`dbus-fast`, `ytmusicapi`, `browser-cookie3`, `yt-dlp`) are bundled only when present in the build environment.

Not done:
- AppImage/Flatpak and Windows/macOS builds.

## MPRIS: implemented, needs a test on Niri

Built with `dbus-fast` (pure Python, installed with `pip install dbus-fast`) in a background thread. Tested here against a private session bus with `playerctl`, `busctl` and `gdbus`: the player is listed, status, metadata (title, artist, album, cover as a cached file, url, length), property types (`Position` is `x`, `Volume` is `d`, `Metadata` is `a{sv}`), `PropertiesChanged` on a song change, play-pause, play, pause, stop, volume, open (file and http), position set and relative, Raise, Quit, a second instance getting the `.instance<pid>` name, and no crash without a session bus. To check on the owner's setup (Niri):
- `playerctl -l` lists `vlc_ui` while the player runs.
- The bar or shell shows the song, artist and cover (depends on which bar; waybar's `mpris` module and quickshell-based shells read MPRIS).
- Media keys bound in Niri's `config.kdl` to `playerctl` (example in the README) play and pause the radio.
- Quitting from the tray removes the player from the bar.

Not done:
- Next and Previous do nothing (there is no playlist), `CanGoNext` and `CanGoPrevious` are false.
- No `LoopStatus`, `Shuffle`, `TrackList`, fullscreen control or `Seeked` signal.
- Local files have no cover (the file name is the title).
- The desktop may keep showing the player after the window is hidden in the tray; that is intended, so the bar keeps its controls.

## Cover, notification and tooltip: implemented, confirmed working by the owner (2026-11-06)

Tested here against a fake station API with real-shaped data and generated cover images (download once per album, missing cover, a new album replacing the old cover, notification only while hidden, tooltip, small and narrow windows), then confirmed by the owner on Antena 1. What was checked:
- The cover, song, artist and "Album · year" appear in the video area and change with the song.
- Hide the window in the tray and wait for the next song: a notification with the cover should appear (how it looks depends on the desktop; some ignore the icon).
- The tray tooltip shows the song.
- Shrinking the window hides the cover first and keeps the text.

Not done:
- ICY-only stations get the tooltip but no panel and no notification (there is no cover for them).
- Notifications are not configurable (always on while hidden).
- The cover is not shown while a real video plays (libVLC's window covers the frame).

## System tray: implemented, needs a test on the owner's desktop

Logic tested here with a stubbed libVLC and a patched tray (hide on close, show/hide toggle, restore from minimized keeping the maximized state, menu labels, one-time message, quit, close without a tray). A real tray was not available in the sandbox, so please check:
- The tray icon appears on your desktop (GNOME needs the AppIndicator extension; KDE, XFCE and Cinnamon show it by default).
- Closing the window keeps a radio stream playing, and Show brings the window back.
- A **video** keeps playing after hide and show. libVLC draws into the window's X11 id; if the picture does not come back after showing, the fix is to pause the video output while hidden or re-attach with `set_xwindow` on show.
- Quit really ends the process (check with `pgrep -f main.py`).

Not done:
- Single instance: running `vlc-ui` again opens a second player instead of showing the one in the tray.
- Minimize still minimizes normally (it does not go to the tray). Easy to change if wanted.
- Option to start hidden in the tray.
- The tooltip is static ("VLC UI"); it could show the station or title.

## Play history and YouTube Music: implemented, needs a real-account test

The history is stored in SQLite at `~/.local/share/vlc-ui/history.db`. `HistoryStore` creates the `plays`, `yt_playlists` and `yt_matches` tables (and migrates older databases), records a song only when it differs from the last song of the same station, and exposes the rows and station list. `HistoryModel` turns them into a `QAbstractListModel` (title, artist, album, cover URL, time, day, station, current id). The list icon in the control bar emits `PlayerController.historyRequested`; `Window` opens/closes the `HistoryDrawer` (a `QQuickWidget` next to the video, width animated from 0 to 340 px) with `HistoryPanel.qml`.

The optional `YtMusicSync` job searches each pending song with `ytmusicapi`, creates one private playlist per station and adds the songs in the background, without downloading audio. It only runs when a browser session or `~/.config/vlc-ui/ytmusic_browser.json` exists; otherwise the drawer header says `YT Music: not set up`. `ytmusic_auth.py` refreshes the session from the cookies of the local browsers before each run and, on a `401`, the job renews the credentials and retries before reporting an error.

Tested here offscreen:
- `HistoryStore`: insert, dedupe of the same song per station, recent rows, station list.
- `HistoryModel`: row count, roles and local time/day labels.
- `HistoryPanel.qml`: loads with `status() == Ready` and no errors; the drawer animates from 0 to 340 px and hides again.
- `YtMusicSync`: reports `not set up` without the auth file.

Needs a test on the owner's machine:
- A real station (Antena 1) adds one row per song change to `~/.local/share/vlc-ui/history.db`, and the drawer shows it without duplicating.
- The drawer opens next to the video with the real libVLC window, and the station chips filter the list.
- With a valid browser session (or `ytmusic_browser.json`): the private playlists appear on the test account, the same song is not added twice, and the header shows `YT Music: N synced`.

Not done:
- Local files are not recorded; the history is for radio songs (the schema is station-based).
- Covers are stored as URLs only, not cached.
- No "sync now" button, delete/export, or retry action in the drawer.

## Roadmap

- Single instance (a second `vlc-ui` shows the running window)
- Open-network-stream button / menu entry and playlist URLs (`.m3u`, `.pls`)
- Previous / next buttons and a playlist
- Left sidebar and the "more options" menu
- Equalizer, subtitles and media settings menus
- Window resizing from the edges (frameless window)
- Overlay controls on top of the video (libVLC video callbacks or libmpv)
- Windows and macOS support

## Known issues and technical debt

- `main.py` starts the application at module level, with no `__main__` guard.
- Everything lives in `main.py`; controllers should be split into modules when playlist and stream controllers arrive.
- `PlayerController` reads libVLC on every property access after each 200 ms tick; fine for now, but worth reviewing if more properties are added.
- Video only embeds on X11 (`set_xwindow`); on Linux the app now forces `xcb` (XWayland) by default. Windows and macOS are untested.
- The control bar sits below the video; overlays on top of the video are blocked by the native video window.

## Project files

| File | Purpose |
|------|---------|
| `README.md` | Public description, install and run instructions, roadmap |
| `ARCHITECTURE.md` | Class diagrams and data flow |
| `STYLE_GUIDE.md` | Python and QML conventions of this project |
| `CURRENT_STATUS.md` | This file |
| `vlc-ui` | Launcher script (runs `main.py` with the project's `.venv`) |
| `mpris.py` | MPRIS D-Bus service in a background thread (`dbus-fast`): metadata, status, commands, cover cache |
| `nowplaying_panel.py` | Cover, song, artist and album widget inside the video frame |
| `theme.py` | `ThemeState`: current palette exposed to Python and QML, saves the chosen flavor with `QSettings` |
| `themes.py` | Original palette plus the four Catppuccin flavors, shared metrics and color helpers |
| `history_store.py` | `HistoryStore`: SQLite play history at `~/.local/share/vlc-ui/history.db`, deduplication, station list and YouTube Music sync columns |
| `history_model.py` | `HistoryModel`: rows and station list exposed to the history drawer |
| `ytmusic_sync.py` | `YtMusicSync`: optional background sync to private YouTube Music playlists |
| `ytmusic_auth.py` | Rebuilds the YouTube Music session from the cookies of the local browsers |
| `menus.py` | `MenuController`: native theme selector menu styled with the current tokens |
| `nowplaying.py` / `nowplaying.json` | Song titles from a station's own web API: polling thread, and the list of stations |
| `tools/icy_probe.py` | Diagnostic: shows the ICY metadata, status pages and (with `--vlc`) the libVLC metadata of a radio URL |
| `install-desktop.sh` | Installs/removes the `~/.local/bin/vlc-ui` symlink, the `.desktop` entry and the hicolor icon |

## Changelog

### 2026-12-04 (automatic YouTube Music session renewal)
- New `ytmusic_auth.py`: reads the YouTube cookies from the local browsers (Firefox and Firefox-based browsers such as Zen, directly from `cookies.sqlite`; Chromium browsers through the optional `browser-cookie3`) and rewrites `~/.config/vlc-ui/ytmusic_browser.json` in the `ytmusicapi browser` format, with a fresh `SAPISIDHASH`. Nothing is shown on screen and the browser is not started.
- `ytmusic_sync.py`: refreshes the session from the browser before each run; on `401 Unauthorized` it renews the cookies, retries once and, if the stored playlist is not editable anymore (another account), creates a new playlist for the station. `available()` now accepts a browser session, so the auth file is optional.
- The manual `ytmusicapi browser` steps became a fallback, and the README/troubleshooting explain the automatic renewal.


### 2026-12-03 (themes, history drawer, YouTube Music sync and desktop icon)
- New `themes.py` (`FLAVORS`, `METRICS`, `mix`, `tokens_for`): original palette plus Catppuccin Latte, Frappé, Macchiato and Mocha. `theme.py` is now `ThemeState` (current flavor, tokens, flavors, `setFlavor`, `QSettings` persistence) and is passed to every `QQuickWidget` as the `theme` context property; `Theme.qml` and `qmldir` were removed.
- New `history_store.py` (`HistoryStore`): SQLite at `~/.local/share/vlc-ui/history.db` with the `plays`, `yt_playlists` and `yt_matches` tables, migration for older databases, per-station deduplication and the sync columns.
- New `history_model.py` (`HistoryModel`): `QAbstractListModel` with title, artist, album, cover URL, local time, day label, station and current id, plus the station list.
- New `HistoryPanel.qml` and `HistoryDrawer` in `main.py`: the list icon in the control bar opens a drawer next to the video (width animated 0→340 px). It has day sections, station filter chips, covers, the current song in the accent color, an empty state and the YouTube Music status. The drawer cannot overlay the native libVLC video, so it lives in the canvas `QHBoxLayout`.
- New `ytmusic_sync.py` (`YtMusicSync`): optional background sync of pending songs to private per-station playlists with `ytmusicapi`; it opens its own SQLite connection and reports progress through signals. Without `~/.config/vlc-ui/ytmusic_browser.json` it stays idle (`YT Music: not set up`).
- New `menus.py` (`MenuController`): native `QMenu` for the theme selector (three-dot icon), styled with the current tokens. Native menus are used because QML popups would be clipped by the fixed-height `QQuickWidget`s.
- `main.py`: app metadata (`vlc-ui`, desktop file name), `THEME_STATE`/`THEME`, `set_contexts`/`make_quick(contexts, qml, height)`, `_station`/`_station_name`/`_record_song`, `HistoryStore`/`HistoryModel`/`YtMusicSync`/`HistoryDrawer`, `apply_theme`, `player.toggleHistory()`.
- `nowplaying_panel.py`: `set_theme` and shared label style helper so the panel follows the selected theme.
- `install-desktop.sh`: installs the icon under `~/.local/share/icons/hicolor/scalable/apps/vlc-ui.svg`, uses `Icon=vlc-ui`, `StartupWMClass=vlc-ui` and `StartupNotify=true`, and refreshes the icon/desktop caches. This fixes the generic icon in Cinnamon's `grouped-window-list` (the app used to run with `WM_CLASS=main.py`).
- README, `ARCHITECTURE.md`, `STYLE_GUIDE.md` and this file updated. Tested with offscreen Qt: QML loads without errors, the theme context property updates both bars, the history drawer opens/closes (340/0 px), and the store/model record and deduplicate songs. Still needs a visual check on the real desktop and a test against the real YouTube Music account.

### 2026-11-07 (MPRIS)
- New `mpris.py`: `MprisService` (`org.mpris.MediaPlayer2` and `.Player` interfaces, `command` signal, `update(state)`), `build_metadata`, `cache_cover`. Optional dependency `dbus-fast`; Linux only; a second instance uses the `.instance<pid>` name.
- `main.py`: `on_tick` (tooltip and MPRIS), `mpris_state`, `sync_mpris`, `_on_mpris_command`, `open_uri`; the cover is cached as a file for the shell; position is 0 and seeking is off for live streams; `quit_app` stops the service.
- `vlc-ui` launcher message and README (feature, requirements, new "Desktop integration (MPRIS)" section with `playerctl`, waybar and Niri key bindings, troubleshooting), `ARCHITECTURE.md` (class diagram, module table, sequence diagram), `STYLE_GUIDE.md` (optional dependencies, services on other threads) updated.
- Tested against a private D-Bus session with `playerctl`, `busctl` and `gdbus` (see the MPRIS notes above). Not yet tested on Niri.

### 2026-11-06 (cover, notification and tooltip: confirmed)
- The owner confirmed on the real station that the cover panel, the notification and the tray tooltip work. No code changes. Next candidate: MPRIS (idea 3 in the stream notes).

### 2026-11-06 (cover, notification and tooltip)
- New `nowplaying_panel.py` (`NowPlayingPanel`: cover with rounded corners, song, artist, "Album · year"; hides the cover when there is no room) and `theme.py` (`load_theme` reads `Theme.qml`).
- `nowplaying.py`: `read_song` returns a dict (text, artist, song, album, year, cover); `fetch_cover` (size limit, http/https only); `NowPlayingSource` emits `updated(dict)` and `cover_loaded(dict)`, downloading the cover once per album. `nowplaying.json`: album, year and cover fields for Antena 1.
- `main.py`: `THEME`, the panel inside the video frame, `_on_cover`, `notify_song` (only while the window is hidden or minimized, cover as icon), `sync_tray_tooltip`. Window colors, bar heights, canvas margin and radius now come from `Theme.qml`, which removes the two "Known deviations" about duplicated values.
- Fixed while testing: the panel's size requirements kept the window from shrinking below ~590 px of height; it now ignores the layout's minimum size.
- Docs updated (README, `ARCHITECTURE.md`, `STYLE_GUIDE.md`). Tested with a fake station API and stubbed libVLC; not yet tested on the real station.

### 2026-11-06 (confirmation)
- The owner confirmed that the song title from the Antena 1 API shows correctly in the player, running from the application menu. Possible uses of the other fields in the API answer were listed under the stream notes. No code changes.

### 2026-11-06 (song title from the station's API)
- Added `nowplaying.py` (`load_sources`, `find_source`, `dig`, `read_song`, `NowPlayingSource`) and `nowplaying.json` with the Antena 1 endpoint the owner found in the station's web player.
- `main.py`: `PlayerController.set_now_playing` and `title` prefers it; `Window` starts and stops a `NowPlayingSource` when a stream matching an entry is opened (`_play(..., url)`), ignores late answers from replaced sources, and stops the source on quit.
- README (new "Song titles for radios" section, project structure), `ARCHITECTURE.md` (class diagram, module table, sequence diagram) and `STYLE_GUIDE.md` (network and thread rules) updated.
- Tested against a fake station API with the real response shape: pure functions, the polling thread, and integration with `Window` (stubbed libVLC). Not yet tested against the real endpoint.

### 2026-11-06 (findings, no code changes)
- Ran `tools/icy_probe.py` on the Antena 1 stream (HTTP 200, `audio/aacp`, 96 kbps, `icy-metaint: 16384`, `icy-name: ANTENA1 | 94,7 FM`): the only title received was the station filler, not the song. See the stream notes above.

### 2026-11-03 (now-playing diagnostics)
- Added `tools/icy_probe.py` (standard library only): connects like a player asking for ICY metadata, prints the headers and every `StreamTitle`, probes the usual Shoutcast/Icecast status pages, and with `--vlc` prints what libVLC reports. Tested against local fake Shoutcast servers (`ICY 200 OK` and HTTP replies, a redirect, Latin-1 text, a stream without metadata).
- `main.py`: `PlayerController.set_stream(stream, media)` keeps the media object, and `title` reads it directly instead of calling `get_media()` on every tick.
- `README.md` troubleshooting row and the project files table updated.

### 2026-11-03 (system tray)
- `main.py`: new `TrayIcon` class (menu: Show/Hide, Play/Pause, Open network stream, Quit; left click toggles the window, middle click plays/pauses). `Window` gets `closeEvent`, `show_window`, `toggle_visible`, `quit_app`; closing hides the window when a tray is available, otherwise quits. `setQuitOnLastWindowClosed(False)`.
- `README.md`, `ARCHITECTURE.md` (class diagram, responsibilities, closing/tray sequence diagram) updated.
- Tested with a stubbed libVLC and a patched tray. Not yet tested on a real desktop tray.

### 2026-11-03
- URL streaming. `main.py`: `STREAM_SCHEMES` and `normalize_stream_url`; `PlayerController` gets `set_stream`, `live`, `statusText`, `title`; `WindowController.openUrl`; `Window` gets `play_path`, `open_url_dialog`, `open_url`, `open_argument`, `_play` and the `Ctrl+N` shortcut; a URL or file on the command line is opened at start-up.
- `ControlBar.qml`: stream state (status / station text in the seek bar, `LIVE` total time, no seeking, no progress fill).
- `README.md`: features, usage, how it works, install-as-application section and roadmap updated. `ARCHITECTURE.md`: class diagrams updated and a stream sequence diagram added; the planned `StreamController` was dropped because streaming lives in the existing classes.
- Tested with a stubbed libVLC (URL validation, controller state, QML rendering of live / connecting / file states). Not yet tested with a real stream.

### 2026-11-02 (later)
- `main.py`: added `import os` and a Linux-only default `QT_QPA_PLATFORM=xcb`, set before `QApplication` (existing value is respected).
- Added `vlc-ui` launcher script and `install-desktop.sh` (installs/removes the symlink and the `.desktop` entry).
- Priority item 2 (standalone program): first step done; not yet tested on the owner's machine. Class structure unchanged, so `ARCHITECTURE.md` needed no update.

### 2026-11-02
- Added `ARCHITECTURE.md` (class diagrams, QML structure, data flow, planned structure).
- Added `STYLE_GUIDE.md` (Python and QML conventions, checklists, known deviations).
- Added `CURRENT_STATUS.md` (this file).
- Roadmap changed: URL streaming and running as a standalone program are now the first two items, before the playlist and everything else.
- No code changes.
