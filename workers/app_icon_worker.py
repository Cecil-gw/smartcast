"""按需提取单个应用的真实图标：pm path -> pull APK -> 解析图标资源。"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from PySide6.QtCore import QRect, QThread, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap

_ICON_NAME_HINTS = ("launcher", "icon", "logo")
_MAX_ICON_CANDIDATES = 8


def icon_cache_dir(serial: str) -> Path:
    """图标缓存目录：安装版写入 %LOCALAPPDATA%（Program Files 只读）。"""
    if getattr(sys, "frozen", False):
        base = Path(os.environ.get("LOCALAPPDATA") or Path(sys.executable).resolve().parent)
    else:
        base = Path(__file__).resolve().parent.parent
    path = base / "cache" / "app_icons" / "".join(c for c in serial if c.isalnum() or c in "-_.")
    path.mkdir(parents=True, exist_ok=True)
    return path


def cached_icon_path(serial: str, package: str) -> Path | None:
    path = icon_cache_dir(serial) / f"{package}.png"
    return path if path.is_file() and path.stat().st_size > 0 else None


class AppIconThread(QThread):
    """Fetches and extracts one app's launcher icon in the background."""

    icon_ready = Signal(str, QIcon)      # package, icon
    icon_progress = Signal(str, str)     # package, message
    icon_failed = Signal(str, str)       # package, message

    def __init__(self, adb_path: str, serial: str, package: str, parent=None) -> None:
        super().__init__(parent)
        self.adb_path = adb_path
        self.serial = serial
        self.package = package

    def _adb(self, *args: str, timeout: float = 30.0) -> subprocess.CompletedProcess:
        return subprocess.run(
            [self.adb_path, "-s", self.serial, *args],
            capture_output=True, text=True, errors="replace",
            timeout=timeout, creationflags=subprocess.CREATE_NO_WINDOW,
        )

    def run(self) -> None:
        try:
            self._run()
        except Exception as exc:  # keep dialog responsive on any failure
            self.icon_failed.emit(self.package, f"图标获取失败：{exc}")

    def _run(self) -> None:
        cache = cached_icon_path(self.serial, self.package)
        if cache is not None:
            self.icon_ready.emit(self.package, QIcon(str(cache)))
            return

        self.icon_progress.emit(self.package, "查询 APK 路径…")
        proc = self._adb("shell", "pm", "path", self.package)
        match = re.search(r"package:(\S+\.apk)", proc.stdout)
        if not match:
            self.icon_failed.emit(self.package, "未找到应用的 APK 路径")
            return
        apk_remote = match.group(1)

        cache_dir = icon_cache_dir(self.serial)
        apk_local = cache_dir / f"{self.package}.tmp.apk"
        self.icon_progress.emit(self.package, "正在从手机拉取 APK（几十 MB，约 5–20 秒）…")
        pull = self._adb("pull", apk_remote, str(apk_local), timeout=120.0)
        if pull.returncode != 0 or not apk_local.is_file():
            self.icon_failed.emit(self.package, "APK 拉取失败")
            if apk_local.exists():
                apk_local.unlink()
            return

        try:
            icon_bytes = self._extract_icon_bytes(apk_local)
        finally:
            apk_local.unlink(missing_ok=True)
        if icon_bytes is None:
            self.icon_failed.emit(self.package, "APK 内未找到可识别的图标资源")
            return

        image = QImage.fromData(icon_bytes)
        if image.isNull():
            self.icon_failed.emit(self.package, "图标资源解码失败")
            return
        image = normalize_adaptive_icon(image)
        target = cache_dir / f"{self.package}.png"
        image.save(str(target), "PNG")
        self.icon_ready.emit(self.package, QIcon(str(target)))

    def _extract_icon_bytes(self, apk: Path) -> bytes | None:
        # 首选：pyaxmlparser 解析 resources.arsc 得到真实启动图标（兼容资源路径混淆的应用）
        try:
            from pyaxmlparser import APK as ApkInfo
            info = ApkInfo(str(apk))
            data = info.icon_data
            if data:
                return data
        except Exception:
            pass
        # 兜底：启发式，找 mipmap/drawable 下名字像启动图标且最大的 PNG/WebP
        scored: list[tuple[int, str]] = []
        with zipfile.ZipFile(apk) as zf:
            for name in zf.namelist():
                lower = name.lower()
                if not lower.startswith(("res/mipmap", "res/drawable")):
                    continue
                if not lower.endswith((".png", ".webp")):
                    continue
                base = Path(lower).name
                score = 0
                for i, hint in enumerate(_ICON_NAME_HINTS):
                    if hint in base:
                        score = len(_ICON_NAME_HINTS) - i
                        break
                if score:
                    scored.append((-score, name))
        scored.sort()
        best_image, best_area = None, 0
        with zipfile.ZipFile(apk) as zf:
            for _, name in scored[:_MAX_ICON_CANDIDATES]:
                try:
                    data = zf.read(name)
                except (KeyError, RuntimeError, zipfile.BadZipFile):
                    continue
                image = QImage.fromData(data)
                if image.isNull():
                    continue
                area = image.width() * image.height()
                if area > best_area:
                    best_image, best_area = data, area
        return best_image


def transparent_ratio(image: QImage) -> float:
    """采样统计全透明像素占比，用于识别自适应图标的前景层。"""
    w, h = image.width(), image.height()
    step_x, step_y = max(1, w // 48), max(1, h // 48)
    total = transparent = 0
    for y in range(0, h, step_y):
        for x in range(0, w, step_x):
            total += 1
            if image.pixelColor(x, y).alpha() < 10:
                transparent += 1
    return transparent / max(1, total)


def normalize_adaptive_icon(image: QImage) -> QImage:
    """前景层（大面积透明）合成到白色圆角底板，还原桌面显示效果。"""
    if transparent_ratio(image) <= 0.10:
        return image
    size = 192
    canvas = QPixmap(size, size)
    canvas.fill(Qt.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QColor("#FFFFFF"))
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(QRect(0, 0, size, size), 36, 36)
    inner = int(size * 0.62)
    foreground = image.scaled(inner, inner, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    painter.drawPixmap((size - inner) // 2, (size - inner) // 2, QPixmap.fromImage(foreground))
    painter.end()
    return canvas.toImage().convertToFormat(QImage.Format_ARGB32)
