from __future__ import annotations

import re
from pathlib import Path

import time

from PySide6.QtCore import QThread, Signal

APP_LINE_RE = re.compile(r"^\s*[-*]\s*(.+?)\s{2,}(\S+)$")

_CACHE_TTL_SECONDS = 600
_apps_cache: dict[str, tuple[float, list]] = {}


def get_cached_apps(serial: str) -> list | None:
    """返回缓存的应用列表；过期或不存在时返回 None。"""
    entry = _apps_cache.get(serial)
    if entry is None:
        return None
    cached_at, apps = entry
    if time.time() - cached_at > _CACHE_TTL_SECONDS:
        return None
    return apps


def cache_apps(serial: str, apps: list) -> None:
    _apps_cache[serial] = (time.time(), apps)


class AppListThread(QThread):
    """Reads installed apps (label + package) via `scrcpy --list-apps`."""

    apps_loaded = Signal(list)  # list[tuple[str, str]]  (label, package)
    apps_failed = Signal(str)

    def __init__(self, scrcpy_path: str, serial: str, parent=None, adb_path: str = "") -> None:
        super().__init__(parent)
        self.scrcpy_path = scrcpy_path
        self.serial = serial
        self.adb_path = adb_path

    def run(self) -> None:
        import os
        import subprocess
        from pathlib import Path as _Path
        # 安装版：scrcpy 与 adb 分处不同目录，必须显式提供 ADB 环境变量，
        # 并把工作目录切到 scrcpy 所在目录，否则 scrcpy 找不到 adb 直接失败
        env = dict(os.environ)
        env.setdefault("ADB", str(_Path(self.scrcpy_path).parent / "adb.exe"))
        cwd = str(_Path(self.scrcpy_path).parent)
        try:
            result = subprocess.run(
                [self.scrcpy_path, "--list-apps", "-s", self.serial],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=120, creationflags=subprocess.CREATE_NO_WINDOW,
                env=env, cwd=cwd,
            )
        except Exception as exc:
            self.apps_failed.emit(f"获取应用列表失败：{exc}")
            return
        if result.returncode != 0:
            self.apps_failed.emit("获取应用列表失败：设备不可用或 scrcpy 异常")
            return
        apps: list[tuple[str, str]] = []
        for line in result.stdout.splitlines():
            match = APP_LINE_RE.match(line)
            if match:
                apps.append((match.group(1).strip(), match.group(2)))
        apps.sort(key=lambda item: item[0])
        if apps:
            cache_apps(self.serial, apps)
            self.apps_loaded.emit(apps)
        else:
            self.apps_failed.emit("未读取到应用列表")
