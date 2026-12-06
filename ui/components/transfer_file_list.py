from __future__ import annotations

from utils.i18n import tr

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ui.components.common import ElidedLabel
from ui.icons import icon
from ui.theme import COLORS


def format_size(size: int) -> str:
    if size >= 1024 * 1024 * 1024:
        return f"{size / 1024 / 1024 / 1024:.2f} GB"
    if size >= 1024 * 1024:
        return f"{size / 1024 / 1024:.1f} MB"
    if size >= 1024:
        return f"{size / 1024:.0f} KB"
    return f"{max(0, size)} B"


def file_icon_name(name: str) -> str:
    suffix = Path(name).suffix.lower()
    if suffix in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".heic"}:
        return "screen"
    if suffix in {".mp4", ".mkv", ".mov", ".avi", ".webm", ".3gp"}:
        return "play"
    if suffix in {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".aac"}:
        return "bolt"
    if suffix == ".apk":
        return "phone"
    if suffix in {".zip", ".7z", ".rar", ".tar", ".gz"}:
        return "folder"
    return "copy"


class TransferFileRow(QFrame):
    remove_requested = Signal(str)

    def __init__(self, key: str, name: str, size: int, icon_name: str = "copy",
                 parent=None) -> None:
        super().__init__(parent)
        self.key = key
        self.setObjectName("TransferFileRow")
        row = QHBoxLayout(self)
        row.setContentsMargins(9, 5, 7, 5)
        row.setSpacing(8)

        icon_label = QLabel()
        icon_label.setPixmap(icon(icon_name, COLORS["muted"], 16).pixmap(16, 16))
        icon_label.setFixedSize(18, 18)
        icon_label.setAlignment(Qt.AlignCenter)
        row.addWidget(icon_label)

        self.name_label = ElidedLabel(name)
        self.name_label.setObjectName("InfoValue")
        self.name_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        row.addWidget(self.name_label, 1)

        size_label = QLabel(format_size(size))
        size_label.setObjectName("Caption")
        size_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        size_label.setMinimumWidth(72)
        row.addWidget(size_label)

        remove = QPushButton()
        remove.setObjectName("IconButton")
        remove.setIcon(icon("close", COLORS["muted"], 13))
        remove.setIconSize(QSize(13, 13))
        remove.setToolTip(tr("移除"))
        remove.setCursor(Qt.PointingHandCursor)
        remove.clicked.connect(lambda: self.remove_requested.emit(self.key))
        row.addWidget(remove)


class TransferFileList(QWidget):
    tr("发送与取回共用的多文件列表，保留各项真实源路径。")

    changed = Signal()

    def __init__(self, empty_text: str = tr("尚未选择文件"), parent=None) -> None:
        super().__init__(parent)
        self._empty_text = empty_text
        self._items: dict[str, dict] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(5)

        self.summary_label = QLabel("")
        self.summary_label.setObjectName("Caption")
        root.addWidget(self.summary_label)

        self.empty_label = QLabel(empty_text)
        self.empty_label.setObjectName("Caption")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setMinimumHeight(58)
        root.addWidget(self.empty_label)

        self.list_widget = QListWidget()
        self.list_widget.setObjectName("TransferFileList")
        self.list_widget.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.list_widget.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.list_widget.setMinimumHeight(116)
        self.list_widget.setMaximumHeight(190)
        self.list_widget.setVisible(False)
        root.addWidget(self.list_widget)

    def add_item(self, key: str, name: str, size: int,
                 icon_name: str | None = None, payload=None) -> bool:
        if not key or key in self._items:
            return False
        item = QListWidgetItem()
        item.setData(Qt.UserRole, key)
        item.setSizeHint(QSize(0, 42))
        self.list_widget.addItem(item)
        row = TransferFileRow(
            key, name, size, icon_name or file_icon_name(name), self.list_widget
        )
        row.remove_requested.connect(self.remove_key)
        self.list_widget.setItemWidget(item, row)
        self._items[key] = {
            "key": key,
            "name": name,
            "size": int(size or 0),
            "payload": payload,
        }
        self._refresh_state()
        self.changed.emit()
        return True

    def add_items(self, items: list[dict]) -> int:
        added = 0
        for item in items:
            key = str(item.get("key") or item.get("path") or "")
            name = str(item.get("name") or Path(key).name)
            if self.add_item(
                key,
                name,
                int(item.get("size") or 0),
                item.get("icon_name"),
                item.get("payload", item),
            ):
                added += 1
        return added

    def remove_key(self, key: str) -> None:
        if key not in self._items:
            return
        for index in range(self.list_widget.count()):
            item = self.list_widget.item(index)
            if item and item.data(Qt.UserRole) == key:
                self.list_widget.takeItem(index)
                break
        self._items.pop(key, None)
        self._refresh_state()
        self.changed.emit()

    def clear(self) -> None:
        if not self._items:
            return
        self.list_widget.clear()
        self._items.clear()
        self._refresh_state()
        self.changed.emit()

    def keys(self) -> list[str]:
        return list(self._items)

    def payloads(self) -> list[dict]:
        return [dict(item) for item in self._items.values()]

    def count(self) -> int:
        return len(self._items)

    def total_size(self) -> int:
        return sum(item["size"] for item in self._items.values())

    def _refresh_state(self) -> None:
        count = self.count()
        visible = count > 0
        self.empty_label.setVisible(not visible)
        self.list_widget.setVisible(visible)
        if visible:
            self.summary_label.setText(
                tr("已选择 {} 个文件，共 {}").format(self.total_count(), format_size(self.total_size()))
            )
        else:
            self.summary_label.setText(self._empty_text)
