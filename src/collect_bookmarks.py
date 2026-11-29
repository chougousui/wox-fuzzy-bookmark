"""多浏览器默认书签读取与文件指纹采集模块.

读取 Brave, Chrome, Edge, Firefox 的默认书签:
- Chromium 系直接定位 Default/Bookmarks JSON 文件, 明确忽略 AccountBookmarks.
- Firefox 通过 profiles.ini 定位 places.sqlite 并以 mode=ro&immutable=1 只读查询.
- 网址相同的书签只保留先读到的一条.
- 单浏览器读取失败时跳过并返回错误信息, 不影响其他浏览器.
"""

import configparser
import contextlib
import hashlib
import json
import os
import sqlite3
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from operator import attrgetter
from pathlib import Path
from typing import Any

from unique_everseen import unique_everseen


@dataclass(frozen=True, slots=True)
class Bookmark:
    """单条书签数据结构."""

    title: str
    url: str


@dataclass(frozen=True, slots=True)
class BrowserLoadError:
    """单浏览器读取失败记录."""

    browser: str
    message: str


def get_bookmarks_fingerprint(browsers: list[str]) -> str:
    """根据待搜索的浏览器列表, 汇总压缩为单个定长状态摘要."""
    hasher = hashlib.blake2b(digest_size=16)

    for browser in browsers:
        fingerprint = _get_firefox_fingerprint() if browser == "firefox" else _get_chromium_fingerprint(browser)
        if fingerprint is None:
            continue
        hasher.update(f"{browser}:{fingerprint}\n".encode())

    return hasher.hexdigest()


def load_bookmarks(browsers: list[str]) -> tuple[list[Bookmark], list[BrowserLoadError]]:
    """根据待搜索的浏览器列表, 加载默认书签并按 URL 去重."""
    all_bookmarks: list[Bookmark] = []
    errors: list[BrowserLoadError] = []

    for browser in browsers:
        try:
            browser_bookmarks = _load_firefox_bookmarks() if browser == "firefox" else _load_chromium_bookmarks(browser)
        except Exception as exc:
            errors.append(BrowserLoadError(browser=browser, message=str(exc) or type(exc).__name__))
            continue
        all_bookmarks.extend(browser_bookmarks)

    bookmarks = list(unique_everseen(all_bookmarks, key=attrgetter("url")))
    return bookmarks, errors


def _get_chromium_fingerprint(browser: str) -> str | None:
    """采集单个 Chromium 系浏览器 Default/Bookmarks 的压缩状态摘要."""
    bookmark_file = _find_chromium_bookmark_file(browser)
    if bookmark_file is None:
        return None

    try:
        stat_result = bookmark_file.stat()
    except OSError:
        return None

    payload = f"{bookmark_file}\0{stat_result.st_mtime_ns}\0{stat_result.st_size}"
    return hashlib.blake2b(payload.encode(), digest_size=16).hexdigest()


def _get_firefox_fingerprint() -> str | None:
    """采集 Firefox places.sqlite 的压缩状态摘要."""
    places_db_path = _find_firefox_bookmark_file()
    if places_db_path is None:
        return None

    try:
        stat_result = places_db_path.stat()
    except OSError:
        return None

    payload = f"{places_db_path}\0{stat_result.st_mtime_ns}\0{stat_result.st_size}"
    return hashlib.blake2b(payload.encode(), digest_size=16).hexdigest()


def _load_chromium_bookmarks(browser: str) -> list[Bookmark]:
    """加载单个 Chromium 系浏览器 Default/Bookmarks 书签, 明确忽略 AccountBookmarks."""
    bookmark_file = _find_chromium_bookmark_file(browser)
    if bookmark_file is None:
        return []

    bookmarks_data = json.loads(bookmark_file.read_text(encoding="utf-8"))
    if not isinstance(bookmarks_data, dict):
        return []

    top_level_folders = bookmarks_data.get("roots")
    if not isinstance(top_level_folders, dict):
        return []

    def iter_nodes(node: Any) -> Iterator[Bookmark]:
        if not isinstance(node, dict):
            return
        if node.get("type") == "url":
            url = node.get("url")
            if not isinstance(url, str) or not url:
                return
            raw_title = node.get("name")
            title = raw_title if isinstance(raw_title, str) else ""
            yield Bookmark(title=title, url=url)
            return

        children = node.get("children")
        if not isinstance(children, list):
            return
        for child in children:
            yield from iter_nodes(child)

    bookmarks: list[Bookmark] = []
    for folder in top_level_folders.values():
        bookmarks.extend(iter_nodes(folder))
    return bookmarks


def _load_firefox_bookmarks() -> list[Bookmark]:
    """以只读不可变模式直接查询 Firefox 默认 Profile 的 places.sqlite 书签."""
    places_db_path = _find_firefox_bookmark_file()
    if places_db_path is None:
        return []

    # moz_bookmarks.type: 1=书签, 2=文件夹, 3=分隔符
    sql = """
        SELECT COALESCE(b.title, ''), p.url
        FROM moz_bookmarks b
        JOIN moz_places p ON b.fk = p.id
        WHERE b.type = 1
          AND p.url IS NOT NULL
          AND p.url != ''
          AND p.url NOT LIKE 'place:%'
        ORDER BY b.id
    """
    uri = f"file:{places_db_path.as_posix()}?mode=ro&immutable=1"
    with contextlib.closing(sqlite3.connect(uri, uri=True)) as connection:
        rows = connection.execute(sql).fetchall()
    return [Bookmark(title=str(title), url=str(url)) for title, url in rows]


def _find_chromium_bookmark_file(browser: str) -> Path | None:
    """定位单个 Chromium 系浏览器实际存在的 Default/Bookmarks 文件路径."""
    home = Path.home()
    platform = sys.platform

    if platform == "win32":
        local_app_data = Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
        files = {
            "brave": local_app_data / "BraveSoftware" / "Brave-Browser" / "User Data" / "Default" / "Bookmarks",
            "chrome": local_app_data / "Google" / "Chrome" / "User Data" / "Default" / "Bookmarks",
            "edge": local_app_data / "Microsoft" / "Edge" / "User Data" / "Default" / "Bookmarks",
        }
    elif platform == "darwin":
        app_support = home / "Library" / "Application Support"
        files = {
            "brave": app_support / "BraveSoftware" / "Brave-Browser" / "Default" / "Bookmarks",
            "chrome": app_support / "Google" / "Chrome" / "Default" / "Bookmarks",
            "edge": app_support / "Microsoft Edge" / "Default" / "Bookmarks",
        }
    else:
        config_home = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
        files = {
            "brave": config_home / "BraveSoftware" / "Brave-Browser" / "Default" / "Bookmarks",
            "chrome": config_home / "google-chrome" / "Default" / "Bookmarks",
            "edge": config_home / "microsoft-edge" / "Default" / "Bookmarks",
        }

    bookmark_file = files.get(browser)
    if bookmark_file is None or not bookmark_file.is_file():
        return None
    return bookmark_file


def _find_firefox_bookmark_file() -> Path | None:
    """从 Firefox 配置目录的 profiles.ini 定位实际存在的 places.sqlite 文件路径."""
    home = Path.home()
    platform = sys.platform

    if platform == "win32":
        app_data = Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming")
        firefox_dir = app_data / "Mozilla" / "Firefox"
    elif platform == "darwin":
        firefox_dir = home / "Library" / "Application Support" / "Firefox"
    else:
        firefox_dir = home / ".mozilla" / "firefox"

    profiles_ini = firefox_dir / "profiles.ini"
    if not profiles_ini.is_file():
        return None

    parser = configparser.RawConfigParser()
    parser.read(profiles_ini, encoding="utf-8")

    for section in parser.sections():
        if not section.startswith("Install"):
            continue
        profile_name = parser.get(section, "Default", fallback="").strip()
        places_db_path = firefox_dir / profile_name / "places.sqlite"
        if places_db_path.is_file():
            return places_db_path
    return None
