"""Rebuilds the YouTube Music session from the cookies of the local browsers.

The browser keeps the YouTube Music session alive and renews its cookies on its
own, so instead of asking for fresh request headers when the cookie expires this
module reads those cookies straight from the browser's SQLite database and writes
the same `browser.json` format that `ytmusicapi browser` produces. Nothing is
shown on screen and the browser is never started or controlled.

Firefox and Firefox-based browsers (Zen, LibreWolf, Waterfox, Floorp and the
Flatpak builds) are read directly. Chromium-based browsers (Chrome, Chromium,
Brave, Edge, Opera, Vivaldi) are read with the optional `browser-cookie3`
package, when it is installed and the cookies can be decrypted.
"""
import json
import os
import shutil
import sqlite3
import tempfile
import time
from hashlib import sha1
from pathlib import Path

AUTH_PATH = Path.home() / ".config" / "vlc-ui" / "ytmusic_browser.json"
ORIGIN = "https://music.youtube.com"
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0"

# Cookies that ytmusicapi needs to authenticate; without them the browser is logged out.
REQUIRED_COOKIES = ("SID", "__Secure-3PAPISID")

# Where Firefox and Firefox-based browsers keep `cookies.sqlite` (one folder per profile).
_COOKIE_DB_GLOBS = (
    ".mozilla/firefox/*/cookies.sqlite",
    ".zen/*/cookies.sqlite",
    ".librewolf/*/cookies.sqlite",
    ".waterfox/*/cookies.sqlite",
    ".floorp/*/cookies.sqlite",
    ".config/zen/*/cookies.sqlite",
    ".var/app/app.zen_browser.zen/.zen/*/cookies.sqlite",   # Zen (Flatpak)
    ".var/app/org.mozilla.firefox/.mozilla/firefox/*/cookies.sqlite",  # Firefox (Flatpak)
    ".var/app/io.github.zen_browser.zen/.zen/*/cookies.sqlite",
)


def _firefox_profiles():
    """Cookie databases of the Firefox-family browsers, newest first."""
    found = []
    for pattern in _COOKIE_DB_GLOBS:
        for db in Path.home().glob(pattern):
            try:
                found.append((db.stat().st_mtime, db))
            except OSError:
                continue
    return [db for _, db in sorted(found, reverse=True)]


def _read_firefox_cookies(db):
    """YouTube cookies from one Firefox profile, read from a copy to avoid the write lock."""
    with tempfile.TemporaryDirectory(prefix="vlc-ui-cookies-") as tmp:
        copy = Path(tmp) / "cookies.sqlite"
        try:
            shutil.copy2(db, copy)
            for suffix in ("-wal", "-shm"):
                side = Path(str(db) + suffix)
                if side.is_file():
                    shutil.copy2(side, str(copy) + suffix)
        except OSError:
            return {}
        try:
            conn = sqlite3.connect(f"file:{copy}?mode=ro", uri=True)
            try:
                rows = conn.execute(
                    "SELECT name, value FROM moz_cookies WHERE host LIKE '%youtube.com' ORDER BY host, name"
                ).fetchall()
            finally:
                conn.close()
        except sqlite3.Error:
            return {}
    return {name: value for name, value in rows if value}


def _from_firefox():
    for db in _firefox_profiles():
        cookies = _read_firefox_cookies(db)
        if all(cookies.get(name) for name in REQUIRED_COOKIES):
            return cookies
    return None


def _from_chromium():
    try:
        import browser_cookie3
    except ImportError:
        return None
    browsers = (
        browser_cookie3.chrome,
        browser_cookie3.chromium,
        browser_cookie3.brave,
        browser_cookie3.edge,
        browser_cookie3.opera,
        browser_cookie3.vivaldi,
    )
    for browser in browsers:
        try:
            jar = browser(domain_name="youtube.com")
        except Exception:
            continue
        cookies = {c.name: c.value for c in jar if c.value}
        if all(cookies.get(name) for name in REQUIRED_COOKIES):
            return cookies
    return None


def _cookie_header(cookies):
    return "; ".join(f"{name}={value}" for name, value in sorted(cookies.items()))


def _headers(cookies):
    """Request headers in the format `ytmusicapi browser` writes (SAPISIDHASH + cookie)."""
    stamp = str(int(time.time()))
    digest = sha1(f"{stamp} {cookies['__Secure-3PAPISID']} {ORIGIN}".encode("utf-8")).hexdigest()
    return {
        "accept": "*/*",
        "authorization": f"SAPISIDHASH {stamp}_{digest}",
        "cookie": _cookie_header(cookies),
        "origin": ORIGIN,
        "user-agent": USER_AGENT,
        "x-goog-authuser": "0",
        "x-origin": ORIGIN,
    }


def _write_auth(path, headers):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as file:
        json.dump(headers, file, ensure_ascii=True, indent=4, sort_keys=True)
    os.replace(tmp, path)


def refresh_auth(path=AUTH_PATH):
    """Writes the auth file from the freshest browser cookies.

    Returns True when a browser with a logged-in YouTube session was found, even if
    the file already had those cookies; False when only the existing file can be used.
    """
    path = Path(path)
    cookies = _from_firefox() or _from_chromium()
    if not cookies:
        return False
    headers = _headers(cookies)
    try:
        with open(path, encoding="utf-8") as file:
            current = json.load(file)
    except (OSError, ValueError):
        current = {}
    if current.get("cookie") != headers["cookie"]:
        _write_auth(path, headers)
    return True


def available():
    """True when the sync can authenticate: a previous auth file or a browser session."""
    if Path(AUTH_PATH).is_file():
        return True
    return refresh_auth()
