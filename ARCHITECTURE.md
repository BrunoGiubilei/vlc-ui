# Architecture

This document describes how `vlc-ui` is put together: the Python classes, the QML files, and how data moves between them. The diagrams use [Mermaid](https://mermaid.js.org/), which GitHub renders directly.

> Keep this file in sync with the code. When a class, signal, property or slot is added, renamed or removed, update the diagrams below and add a line to [CURRENT_STATUS.md](CURRENT_STATUS.md).

## 1. Overview

The app is a single Qt Widgets window that stacks three areas vertically:

1. `TopBar` (a `QQuickWidget` running `TopBar.qml`, fixed height 40 px)
2. the canvas, a `QWidget` that holds the `RoundedFrame` where libVLC draws the video
3. `ControlBar` (a `QQuickWidget` running `ControlBar.qml`, fixed height 54 px)

The video lives in a native widget and is **not** a QML item. libVLC draws into that widget's X11 window id, which is why the controls sit *below* the video and not over it (see [Constraints](#6-constraints-and-design-decisions)).

```mermaid
flowchart TB
    subgraph Window["Window (QWidget, frameless)"]
        direction TB
        TB["TopBar.qml<br/>QQuickWidget, 40 px<br/>context: win"]
        subgraph Canvas["canvas (QWidget, margins 10/1/10/0)"]
            VF["RoundedFrame<br/>native X11 window<br/>libVLC video output"]
        end
        CB["ControlBar.qml<br/>QQuickWidget, 54 px<br/>context: player"]
    end
    TB --- Canvas --- CB
```

## 2. Python classes

The player is in `main.py`; `nowplaying.py` holds the now-playing sources and `mpris.py` the MPRIS service.

```mermaid
classDiagram
    direction LR

    class QObject
    class QWidget
    class QFrame
    class QSystemTrayIcon

    class PlayerController {
        +tick : Signal
        +historyRequested : Signal
        -mp : vlc.MediaPlayer
        -_stream : bool
        +position : float
        +timeMs : int
        +lengthMs : int
        +playing : bool
        +volume : int
        +live : bool
        +statusText : str
        +title : str
        -_now_text : str
        +set_stream(stream bool, media)
        +set_now_playing(text str)
        +togglePlay()
        +seek(pos float)
        +setVolume(v int)
        +toggleHistory()
    }

    class WindowController {
        +folderChanged : Signal
        -window : Window
        -_folder : str
        +folder : str
        +set_folder(name str)
        +startMove()
        +minimize()
        +toggleMaximize()
        +toggleFullscreen()
        +closeWindow()
        +openMedia()
        +openUrl()
    }

    class ThemeState {
        +changed : Signal
        +flavor : str
        +tokens : dict
        +flavors : list
        +setFlavor(flavor str)
    }

    class HistoryStore {
        +last(station str)
        +record(station str, artist str, title str, album str, year str, cover_url str)
        +recent(station str, limit int)
        +stations()
        +pending(limit int)
        +mark(row_id int, status int, video_id str)
        +sync_counts()
        +close()
    }

    class HistoryModel {
        +playId : int
        +title : str
        +artist : str
        +album : str
        +coverUrl : str
        +time : str
        +day : str
        +station : str
        +stations : list
        +currentId : int
        +setStation(name str)
        +reload()
        +set_current(row_id)
    }

    class SideDrawer {
        +WIDTH : int
        +toggle()
        +set_theme(tokens dict)
    }

    class HistoryDrawer {
        +historyModel
        +ytSync
    }

    class SettingsDrawer {
        +radioUrls
        +win
    }

    class RadioUrlStore {
        +remember(url str, label str)
        +urls(limit int)
        +forget(url str)
        +close()
    }

    class RadioUrlModel {
        +url : str
        +label : str
        +time : str
        +remember(url str, label str)
        +forget(url str)
        +reload()
    }

    class YtMusicSync {
        +statusChanged : Signal
        +status : str
        +available()
        +schedule(delay_ms int)
        +stop()
    }

    class TrayIcon {
        +toggle_action
        +play_action
        +refresh_menu()
        +open_url()
        +on_activated(reason)
    }

    class NowPlayingSource {
        +updated : Signal
        +cover_loaded : Signal
        +interval : float
        +start()
        +stop()
    }

    class MprisService {
        +command : Signal
        +state : dict
        +bus_name : str
        +start()
        +stop()
        +update(state dict)
    }

    class NowPlayingPanel {
        +set_info(info dict)
        +set_cover(url str, data bytes)
        +cover_pixmap()
        +clear()
    }

    class RoundedFrame {
        +radius : int
        +resizeEvent(e)
    }

    class Window {
        +instance : vlc.Instance
        +mp : vlc.MediaPlayer
        +video : RoundedFrame
        +player_ctrl : PlayerController
        +win_ctrl : WindowController
        +history : HistoryStore
        +history_model : HistoryModel
        +yt_sync : YtMusicSync
        +drawer : HistoryDrawer
        +radio_store : RadioUrlStore
        +radio_model : RadioUrlModel
        +settings_drawer : SettingsDrawer
        +top : QQuickWidget
        +bar : QQuickWidget
        +open_media()
        +play_path(path str)
        +open_url_dialog()
        +open_url(text str, quiet bool)
        +open_argument(arg str)
        -_play(media, stream bool)
        +tray : TrayIcon
        +panel : NowPlayingPanel
        +mpris : MprisService
        +on_tick()
        +apply_theme()
        +mpris_state(title str)
        +sync_mpris(title str)
        -_on_mpris_command(name, argument)
        +open_uri(uri str)
        +sources : list
        -_song_info : dict
        -_now_source : NowPlayingSource
        -_station : str
        -_start_now_playing(url str)
        -_station_name(config, url)
        -_record_song(info dict)
        -_stop_now_playing()
        -_on_now_playing(source, info dict)
        -_on_cover(source, result dict)
        +notify_song()
        +sync_tray_tooltip(title str)
        +closeEvent(e)
        +show_window()
        +toggle_visible()
        +quit_app()
    }

    QSystemTrayIcon <|-- TrayIcon
    QObject <|-- NowPlayingSource
    QObject <|-- MprisService
    QObject <|-- PlayerController
    QObject <|-- WindowController
    QObject <|-- ThemeState
    QObject <|-- HistoryModel
    QObject <|-- RadioUrlModel
    QObject <|-- YtMusicSync
    QFrame <|-- RoundedFrame
    QQuickWidget <|-- SideDrawer
    SideDrawer <|-- HistoryDrawer
    SideDrawer <|-- SettingsDrawer
    QWidget <|-- Window

    Window "1" *-- "1" PlayerController : creates
    Window "1" *-- "1" WindowController : creates
    Window "1" *-- "1" HistoryStore : history
    Window "1" *-- "1" HistoryModel : history_model
    Window "1" *-- "1" YtMusicSync : yt_sync
    Window "1" *-- "1" HistoryDrawer : drawer
    Window "1" *-- "1" RadioUrlStore : radio_store
    Window "1" *-- "1" RadioUrlModel : radio_model
    Window "1" *-- "1" SettingsDrawer : settings_drawer
    Window --> ThemeState : theme_state
    HistoryModel --> HistoryStore : reads plays / stations
    HistoryDrawer --> HistoryModel : historyModel
    HistoryDrawer --> YtMusicSync : ytSync
    HistoryDrawer --> ThemeState : theme
    RadioUrlModel --> RadioUrlStore : reads / remembers URLs
    SettingsDrawer --> RadioUrlModel : radioUrls
    SettingsDrawer --> ThemeState : theme (flavor selector)
    Window ..> HistoryStore : record(song)
    Window ..> HistoryModel : reload() / set_current()
    Window ..> HistoryDrawer : toggle() on historyRequested
    Window ..> RadioUrlStore : remember(url) on open_url()
    Window ..> SettingsDrawer : toggle() on settingsRequested
    WindowController ..> Window : toggleSettings(), playStream()
    Window ..> YtMusicSync : schedule()
    Window ..> ThemeState : apply_theme() on changed
    Window "1" *-- "1" RoundedFrame : video
    Window "1" *-- "1" TrayIcon : tray
    Window "1" *-- "1" MprisService : mpris
    Window ..> MprisService : update(state) on every tick
    MprisService ..> Window : command(name, argument)
    Window "1" o-- "0..1" NowPlayingSource : _now_source
    NowPlayingSource ..> Window : updated(info), cover_loaded(result)
    Window ..> PlayerController : set_now_playing(text)
    Window "1" *-- "1" NowPlayingPanel : panel (inside the video frame)
    Window ..> TrayIcon : notification, tooltip
    TrayIcon --> Window : show, hide, quit, open URL
    TrayIcon --> PlayerController : play / pause
    WindowController --> Window : window actions, open_media()
    PlayerController --> "vlc.MediaPlayer" : polls and commands
    Window --> "vlc.MediaPlayer" : set_media, set_xwindow, play
```

Module-level pieces that are not classes:

| Name | Role |
|------|------|
| `HERE` | `Path(__file__).parent`, base path for QML files and the QML import path |
| `STREAM_SCHEMES` | URL schemes accepted for network streams |
| `normalize_stream_url(text)` | Validates user text and returns a playable URL (adds `http://` when there is no scheme), or `None` |
| `load_sources(path)`, `find_source(url, sources)`, `read_song(config)` (`nowplaying.py`) | Read `nowplaying.json`, pick the entry whose `match` is in the stream URL, and fetch "Artist - Song" from the endpoint |
| `FLAVORS`, `METRICS`, `mix()`, `tokens_for()` (`themes.py`) | Palettes (default + four Catppuccin flavors), shared font/size values and the helper that builds the full token dict |
| `ThemeState` (`theme.py`) | QObject that exposes the current palette to QML (context property `theme`) and Python widgets, and saves the chosen flavor with `QSettings` |
| `HistoryStore` (`history_store.py`) | SQLite storage of the radio songs (`~/.local/share/vlc-ui/history.db`), station list, deduplication and the YouTube Music sync columns |
| `HistoryModel` (`history_model.py`) | `QAbstractListModel` that exposes the plays and the station list to the drawer, with day and time labels in local time |
| `YtMusicSync` (`ytmusic_sync.py`) | Background sync of pending songs to private per-station YouTube Music playlists (optional, needs `ytmusicapi`), renewing the session from the browser cookies |
| `refresh_auth()`, `available()` (`ytmusic_auth.py`) | Read the YouTube cookies from the local browsers and rewrite `~/.config/vlc-ui/ytmusic_browser.json` (optional, `browser-cookie3` only for Chromium browsers) |
| `RadioUrlStore` (`radio_urls.py`) | SQLite table of the radio URLs opened before (`radio_urls`, same database), with the friendly label and the last-used time |
| `RadioUrlModel` (`radio_urls.py`) | `QAbstractListModel` with the remembered URLs, labels and relative time labels for the settings drawer |
| `cache_cover(data, key)`, `build_metadata(state)` (`mpris.py`) | Save the cover as a file for the shell to load (only the current one is kept) and build the MPRIS Metadata dictionary |
| `set_contexts(widget, contexts)`, `make_quick(contexts, qml, height)` | Expose each object in `contexts` to QML under its key, and build a `QQuickWidget` with the QML file and a fixed height |
| bottom of `main.py` | Creates `QApplication`, shows `Window`, runs the event loop |

### Responsibilities

| Class | Owns | Does not do |
|-------|------|-------------|
| `PlayerController` | Read access to playback state, including stream state (`live`, `statusText`, `title`); playback commands (play/pause, seek, volume); knows whether the media is a stream (`set_stream`) | Open files, touch widgets, know about windows |
| `WindowController` | Window actions (move, minimize, maximize, fullscreen, close), the folder name shown in the top bar, forwarding `openMedia()` | Talk to libVLC directly |
| `ThemeState` | Current palette and the list of flavors; applies a flavor and saves it in `QSettings` | Touch widgets (QML bindings and `Window.apply_theme` react to `changed`) |
| `HistoryStore` | SQLite database of the radio songs and the YouTube Music sync state; ignores a repeated report of the last song of the same station | Download anything, decide when a song starts, or touch widgets |
| `HistoryModel` | The rows shown in the drawer (newest first), the station list and the id of the song playing now | Store data or build menus |
| `HistoryDrawer` | The `HistoryPanel.qml` content inside the shared `SideDrawer` animation; sits next to the video because the native video window cannot be overlapped | Read the database or decide what to record |
| `RadioUrlStore` | The remembered radio URLs, their labels and last-used times | Play anything or touch widgets |
| `RadioUrlModel` | The URL rows shown in the settings drawer, newest first | Validate or play URLs |
| `SettingsDrawer` | The `SettingsPanel.qml` content inside the shared `SideDrawer` animation: theme selector, URL field and recent stations | Read the database directly or own the theme |
| `YtMusicSync` | The background sync job, the status text shown in the drawer header and the debounce timer | Search for songs in the main thread or block the UI |
| `TrayIcon` | System tray icon and its menu; routes tray actions to `Window` and `PlayerController` | Decide whether the app quits (that is `Window.closeEvent` / `quit_app`) |
| `NowPlayingSource` | One background thread that polls a station's JSON endpoint, emits `updated(info)` when the song changes and `cover_loaded` with the image bytes (downloaded once per album) | Touch widgets or the player (the `Window` connects it) |
| `MprisService` | Publishes the player on the session bus (`org.mpris.MediaPlayer2.vlc_ui`) from its own thread; keeps the last state it was given and answers D-Bus reads from it; announces changes with PropertiesChanged | Touch the player or widgets: commands go out as the `command` signal |
| `NowPlayingPanel` | Draws cover, song, artist and album inside the video frame; hides the cover when there is no room | Download anything or decide when to show a notification |
| `RoundedFrame` | Rounded mask of the video area | Anything about playback |
| `Window` | Layout, libVLC `Instance` and `MediaPlayer`, hiding to the tray and quitting, file and URL dialogs, the `Ctrl+N` shortcut, command-line argument, attaching the video to the frame | Expose state to QML (that goes through the controllers) |

## 3. QML files

```mermaid
flowchart LR
    subgraph QML
        TopBar["TopBar.qml"]
        ControlBar["ControlBar.qml"]
        HistoryPanel["HistoryPanel.qml"]
        SettingsPanel["SettingsPanel.qml"]
        Icons["assets/icons/*.svg"]
    end
    ThemeState["theme<br/>(ThemeState context property)"]
    TopBar --> ThemeState
    ControlBar --> ThemeState
    HistoryPanel --> ThemeState
    SettingsPanel --> ThemeState
    TopBar --> Icons
    ControlBar --> Icons
```

| File | Context property it uses | Notes |
|------|--------------------------|-------|
| `TopBar.qml` | `win` (`WindowController`), `theme` (`ThemeState`) | Window drag, double-click to maximize, folder button, window buttons, settings drawer on the three-dot icon |
| `ControlBar.qml` | `player` (`PlayerController`), `theme` (`ThemeState`) | Prev / play-pause / next, seek bar, times, volume wedge, right-hand icons, history drawer on the list icon. For streams the seek bar shows the connection status or station / now playing, the total time becomes `LIVE`, and seeking is disabled |
| `HistoryPanel.qml` | `historyModel` (`HistoryModel`), `ytSync` (`YtMusicSync`), `theme` (`ThemeState`) | History drawer: day sections, station filter chips, cover, title/artist, time, current song in the accent color, empty state and the YouTube Music status |
| `SettingsPanel.qml` | `radioUrls` (`RadioUrlModel`), `win` (`WindowController`), `theme` (`ThemeState`) | Left drawer: theme rows with swatches, a URL field with a Play button and the recent stations (click to play, `×` to forget) |

## 4. Data flow

### 4.1 State: libVLC to the screen (polling)

`PlayerController` has a `QTimer` (200 ms) wired to a single `tick` signal. Every read-only property is declared with `notify=tick`, so each tick makes QML re-read all of them.

```mermaid
sequenceDiagram
    participant T as QTimer (200 ms)
    participant PC as PlayerController
    participant QML as ControlBar.qml
    participant MP as vlc.MediaPlayer

    T->>PC: timeout
    PC->>PC: emit tick
    PC-->>QML: notify (position, timeMs, lengthMs, playing, volume)
    QML->>PC: read player.position, player.timeMs, ...
    PC->>MP: get_position(), get_time(), get_length(), is_playing(), audio_get_volume()
    MP-->>PC: values
    PC-->>QML: values
```

### 4.2 Commands: the screen to libVLC

```mermaid
sequenceDiagram
    participant U as User
    participant QML as ControlBar.qml
    participant PC as PlayerController
    participant MP as vlc.MediaPlayer

    U->>QML: click play/pause
    QML->>PC: player.togglePlay()
    PC->>MP: pause()

    U->>QML: click or drag on seek bar
    QML->>PC: player.seek(0..1)
    PC->>MP: set_position(pos)

    U->>QML: click or drag on volume wedge
    QML->>PC: player.setVolume(0..100)
    PC->>MP: audio_set_volume(v)
```

### 4.3 Opening a media file

```mermaid
sequenceDiagram
    participant U as User
    participant TB as TopBar.qml
    participant WC as WindowController
    participant W as Window
    participant MP as vlc.MediaPlayer

    U->>TB: click folder icon or folder label
    TB->>WC: win.openMedia()
    WC->>W: open_media()
    W->>U: QFileDialog.getOpenFileName
    U-->>W: path
    W->>WC: set_folder(parent folder name)
    WC-->>TB: folderChanged, win.folder updates
    W->>MP: set_media(instance.media_new(path))
    W->>MP: set_xwindow(video.winId())
    W->>MP: play()
```

### 4.4 Opening a network stream

```mermaid
sequenceDiagram
    participant U as User
    participant W as Window
    participant PC as PlayerController
    participant MP as vlc.MediaPlayer

    U->>W: Ctrl+N (or openUrl() from QML, or a URL on the command line)
    W->>U: QInputDialog (pre-filled from the clipboard if it holds a URL)
    U-->>W: text
    W->>W: normalize_stream_url(text)
    alt invalid
        W->>U: QMessageBox warning, nothing changes
    else valid
        W->>PC: set_stream(True)
        W->>MP: set_media(media_new(url)), set_xwindow, play()
        loop every tick
            PC->>MP: get_state(), get_length(), is_seekable(), media meta
            PC-->>W: live / statusText / title (read by ControlBar.qml)
        end
    end
```

`live` is true when a stream is playing or paused and has no known length or cannot seek. `statusText` is non-empty while connecting, buffering, after an error or when the stream ended, and is always empty for local files.

#### Song from a station's API

Some stations only put filler in the ICY metadata. If `nowplaying.json` has an entry whose `match` is in the stream URL, `Window._play` starts a `NowPlayingSource` for it. The source asks the endpoint every `interval_seconds` (in a thread, so the interface never waits for the network) and emits `updated(info)` only when the song changes, followed by `cover_loaded` (the image is downloaded once per album and reused for the next songs). `Window` forwards the text to `PlayerController.set_now_playing`, and `title` returns it before the ICY metadata; the info goes to `NowPlayingPanel`, and when the cover arrives `Window.notify_song` shows a desktop notification (with the cover as its icon) if the window is hidden or minimized. The tray tooltip follows `PlayerController.title` on every tick. Opening another stream or a local file stops the source; an answer from a source that was already replaced is ignored. After three failed requests in a row the text is cleared, so an outdated song is not kept on screen.

```mermaid
sequenceDiagram
    participant W as Window
    participant S as NowPlayingSource (thread)
    participant API as Station endpoint
    participant PC as PlayerController
    participant QML as ControlBar.qml

    W->>S: start() (stream URL matched a source)
    loop every interval_seconds
        S->>API: GET (cache-buster parameter)
        API-->>S: JSON
        S-->>W: updated(info) only if the song changed
        W->>PC: set_now_playing(text)
        S->>API: GET cover image (once per album)
        S-->>W: cover_loaded(bytes)
        W->>W: panel.set_cover, notify_song (if hidden)
    end
    QML->>PC: player.title (each tick)
    PC-->>QML: now-playing text, else ICY metadata
    W->>S: stop() (new media or quit)
```

#### MPRIS (desktop integration)

```mermaid
sequenceDiagram
    participant PC as PlayerController
    participant W as Window
    participant M as MprisService (thread, asyncio)
    participant D as Desktop (waybar, playerctl, media keys)

    loop every tick (200 ms)
        PC-->>W: tick
        W->>W: mpris_state(): status, title, artist, album, cover file, length, position, volume
        alt anything except the position changed
            W->>M: update(state)
            M-->>D: PropertiesChanged (PlaybackStatus, Metadata, Volume, CanSeek...)
        else only the position
            W->>M: position stored, no announcement
        end
    end
    D->>M: PlayPause / Play / Pause / Stop / Seek / SetPosition / Volume / OpenUri / Raise / Quit
    M-->>W: command(name, argument) (queued to the Qt thread)
    W->>PC: togglePlay, seek, or the libVLC player directly
    D->>M: read Position
    M-->>D: last position stored by Window
```

`Position` is read on demand by clients, so it is only stored, never announced. For a live stream it is 0 and `CanSeek` is false; for a station with a source, the title, artist, album and cover come from the now-playing source, otherwise from the stream metadata or the file name. The service claims the name `org.mpris.MediaPlayer2.vlc_ui`; if another player instance already owns it, it uses `...vlc_ui.instance<pid>`, as the MPRIS specification describes. Without `dbus-fast`, without a session bus, or outside Linux, the service does nothing and the player runs normally.

### 4.5 Closing, the system tray and quitting

```mermaid
sequenceDiagram
    participant U as User
    participant W as Window
    participant T as TrayIcon
    participant MP as vlc.MediaPlayer

    U->>W: close button (win.closeWindow()) or Alt+F4
    W->>W: closeEvent
    alt system tray available
        W->>W: ignore the event, hide()
        Note over W,MP: playback continues
        W->>T: showMessage (first time only)
    else no system tray
        W->>W: quit_app()
    end
    U->>T: left click
    T->>W: toggle_visible() / show_window()
    U->>T: middle click
    T->>MP: togglePlay()
    U->>T: menu: Quit
    T->>W: quit_app()
    W->>MP: stop()
    W->>W: QApplication.quit()
```

`main.py` calls `setQuitOnLastWindowClosed(False)`, otherwise closing a dialog while the main window is hidden would quit the app. Availability of the tray is checked at close time, so a window is never hidden when there is no icon to bring it back.

### 4.6 Window actions

```mermaid
sequenceDiagram
    participant TB as TopBar.qml
    participant WC as WindowController
    participant W as Window

    TB->>WC: win.startMove() (DragHandler)
    WC->>W: windowHandle().startSystemMove()
    TB->>WC: win.toggleMaximize() / minimize() / toggleFullscreen() / closeWindow()
    WC->>W: showMaximized / showNormal / showMinimized / showFullScreen / close
```

### 4.7 Theme switching and radio URLs

```mermaid
sequenceDiagram
    participant U as User
    participant TB as TopBar.qml
    participant WC as WindowController
    participant SD as SettingsDrawer
    participant SP as SettingsPanel.qml
    participant RM as RadioUrlModel
    participant TS as ThemeState
    participant W as Window
    participant QML as QML panels
    participant N as NowPlayingPanel

    U->>TB: click three-dot icon
    TB->>WC: win.toggleSettings()
    WC-->>SD: settingsRequested
    SD->>SD: animate width 0 -> 340
    U->>SP: click a theme row
    SP->>TS: theme.setFlavor(id)
    TS->>TS: load tokens, save QSettings
    TS-->>W: changed
    TS-->>QML: theme.* bindings update
    W->>W: apply_theme(): window, video frame
    W->>N: set_theme(tokens)
    W->>SD: set_theme(tokens)
    U->>SP: paste a URL and press Play
    SP->>WC: win.playStream(text)
    WC->>W: open_url(text, quiet=True)
    W->>RM: remember(url, label)
    RM-->>SP: model reset (URL moves to the top)
```

`ThemeState` is passed to every `QQuickWidget` as the `theme` context property. QML reads `theme.chrome`, `theme.bg`, and so on; because the properties have a notify signal, every binding updates when the flavor changes. Python widgets are updated by `Window.apply_theme`, which listens to the same `changed` signal.

`SettingsPanel.qml` is shown by `SettingsDrawer`, the left counterpart of the history drawer. Both extend `SideDrawer`, so they share the fixed-width animation and sit in the canvas `QHBoxLayout` next to the video. The URL field calls `win.playStream()`, which validates the text without a modal warning; the panel shows an inline error when the URL is invalid. `Window.open_url()` remembers every accepted URL through `RadioUrlModel.remember()`, so URLs opened from the drawer, the `Ctrl+N` dialog, the tray or the command line all appear under **Recent stations**.

### 4.8 Play history and YouTube Music

```mermaid
sequenceDiagram
    participant U as User
    participant CB as ControlBar.qml
    participant PC as PlayerController
    participant D as HistoryDrawer
    participant W as Window
    participant S as HistoryStore
    participant M as HistoryModel
    participant Y as YtMusicSync
    participant DB as history.db

    U->>CB: click list icon
    CB->>PC: player.toggleHistory()
    PC-->>D: historyRequested
    D->>D: animate width 0 -> 340
    U->>W: radio reports a new song
    W->>S: record(station, artist, title, album, year, cover)
    S->>DB: INSERT (skipped if same as the last song of the station)
    S-->>W: (row_id, created)
    W->>M: set_current(row_id)
    alt created
        W->>M: reload()
        W->>Y: schedule()
        Y->>DB: sync pending rows in the background
        Y-->>D: status text
    end
    M-->>D: rows + stations (newest first)
```

`HistoryStore` opens `~/.local/share/vlc-ui/history.db` (SQLite) and creates the `plays`, `yt_playlists` and `yt_matches` tables, migrating older databases. `record()` compares only with the last song of the same station, because the station API is polled and repeats the same song. `HistoryModel` exposes the rows (newest first, limit 300), the station list and the `currentId` of the song playing now; `HistoryPanel.qml` groups the rows by day and filters by station.

`Window._record_song` is called at the end of `_on_now_playing`, after the control bar and the cover panel were updated, so a database error cannot break the now-playing display. The station name comes from the `"name"` field in `nowplaying.json`, falling back to the stream host.

`YtMusicSync` only runs when there is a browser session or `~/.config/vlc-ui/ytmusic_browser.json` (it is optional). Before each run `ytmusic_auth.refresh_auth()` rewrites the file from the cookies of Firefox, Zen and the other Firefox-based browsers (or Chromium browsers through `browser-cookie3`), so the session follows the browser instead of expiring. On a `401` the job renews once and retries; if the playlist is not editable anymore (another account), it creates a new one for the station. It searches each pending song with `ytmusicapi`, creates one private playlist per station, avoids duplicates with the database and updates the header status (`synced`, `not found`, `pending`). It runs in a `QThreadPool` job with its own SQLite connection; no audio is downloaded.


| Area | Widget | Height | Margins |
|------|--------|--------|---------|
| Top bar | `QQuickWidget` (`TopBar.qml`) | 40 px (`theme.topBarHeight`) | none |
| Canvas | `QWidget` with a `QHBoxLayout` | stretch (1) | 10 px left/right, 1 px top, 0 bottom |
| Video | `RoundedFrame` (radius 9, `theme.canvasRadius`) | fills the canvas (stretch 1) | none |
| Settings drawer | `SettingsDrawer` (`SettingsPanel.qml`) | fills the canvas | width 0 (closed) or 340 px (open); sits left of the video |
| History drawer | `HistoryDrawer` (`HistoryPanel.qml`) | fills the canvas | width 0 (closed) or 340 px (open); sits right of the video |
| Control bar | `QQuickWidget` (`ControlBar.qml`) | 54 px (`theme.barHeight`) | none |

The window is frameless (`Qt.FramelessWindowHint`) and starts at 1100 x 640. Resizing from the edges is not implemented yet.

## 6. Constraints and design decisions

- **Video is a native widget.** libVLC draws into the X11 window id of `RoundedFrame` (`set_xwindow`). QML items cannot be drawn on top of a native window reliably, so controls are placed *below* the video, in separate `QQuickWidget`s.
- **X11 only for embedding.** On Wayland the app must run through XWayland (`QT_QPA_PLATFORM=xcb`), otherwise libVLC opens its own window.
- **Controllers are the only bridge.** QML talks to Python only through the context properties (`win`, `player`, `theme`, `historyModel`, `ytSync`, `radioUrls`). QML never reaches into libVLC, and controllers never touch QML items.
- **One signal for polled state.** `tick` drives every playback property. If a property needs its own timing, give it its own signal.
- **Design coordinates come from Figma.** `ControlBar.qml` positions the right-hand side from the window edge with `rx(d)`, based on the original 1920 px frame.
- **Theme is a shared context property.** All colors, sizes and fonts come from `ThemeState` (`theme.py` + `themes.py`), exposed to QML as `theme`. A QML singleton would be instantiated once per `QQuickWidget` engine, so the context property is the only way to keep both bars in sync.
- **Menus are native `QMenu`s.** The bars are fixed-height `QQuickWidget`s, so a QML popup would be clipped by the widget. The tray menu is the only remaining native menu; the theme selector moved into the settings drawer.
- **Both drawers sit next to the video.** The libVLC video is a native X11 window and cannot be safely overlapped, so `SettingsPanel.qml` and `HistoryPanel.qml` are `QQuickWidget`s in the same `QHBoxLayout`, not QML popups over the video.
- **Radio URLs are remembered, not just played.** Every accepted URL is upserted into the `radio_urls` table, so the recent list survives restarts and repeated URLs move to the top instead of duplicating.
- **Play history is SQLite, not JSON.** `history_store.py` uses one database per user (`~/.local/share/vlc-ui/history.db`); the UI never parses the file. The sync job opens its own connection because it runs outside the Qt main thread.

## 7. Planned structure (not implemented)

Network streaming is already implemented inside the existing classes (see 4.4), so there is no separate stream controller.

This is where the roadmap items are expected to land. It is a plan, not current code.

```mermaid
classDiagram
    class PlayerController
    class WindowController
    class PlaylistController {
        <<planned>>
        +items
        +current
        +next()
        +previous()
    }
    class Window
    Window *-- PlayerController
    Window *-- WindowController
    Window *-- PlaylistController
    PlaylistController ..> PlayerController : sets media
```

When `main.py` grows, the natural split is one module per controller (`player_controller.py`, `window_controller.py`, ...) with `main.py` reduced to application start-up.
