from __future__ import annotations

from utils.i18n import tr

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

from ui.components.common import repolish
from ui.icons import icon
from ui.theme import COLORS


class Sidebar(QWidget):
    navigation_requested = Signal(str)

    @staticmethod
    def _nav_items():
        return (
            ("home", tr("首页"), "bolt"),
            ("devices", tr("设备管理"), "phone"),
            ("sessions", tr("投屏中心"), "monitor"),
            ("cast", tr("投屏设置"), "screen"),
            ("guide", tr("使用指南"), "help"),
            ("media", tr("媒体管理"), "folder"),
            ("transfer", tr("文件传输"), "export"),
            ("logs", tr("日志"), "list"),
            ("settings", tr("设置"), "settings"),
        )

    def __init__(self, status_bar: QWidget, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(200)
        layout = QVBoxLayout(self)
        # Top padding equals the custom title-bar height (40px) so the
        # navigation starts level with the content on the right.
        # 顶部与右侧内容区对齐（标题栏高度 40px，内容顶部无额外留白）
        layout.setContentsMargins(14, 40, 14, 12)
        layout.setSpacing(6)


        self.buttons: dict[str, QPushButton] = {}
        for key, text, icon_name in self._nav_items():
            button = QPushButton(text)
            button.setObjectName("NavButton")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setIcon(icon(icon_name, COLORS["muted"], 17))
            button.setIconSize(QSize(17, 17))
            button.clicked.connect(lambda checked=False, nav_key=key: self._activate(nav_key))
            layout.addWidget(button)
            self.buttons[key] = button

        layout.addStretch(1)
        layout.addWidget(status_bar)
        self.set_active("home")

    def _activate(self, key: str) -> None:
        self.set_active(key)
        self.navigation_requested.emit(key)

    def set_active(self, key: str) -> None:
        for nav_key, button in self.buttons.items():
            active = nav_key == key
            button.setChecked(active)
            button.setProperty("active", active)
            self._refresh_button_icon(nav_key, button, active)
            repolish(button)

    def _refresh_button_icon(self, nav_key: str, button: QPushButton, active: bool) -> None:
        color = "#3F6555" if active else COLORS["muted"]
        icon_name = dict((k, i) for k, _, i in self._nav_items())[nav_key]
        button.setIcon(icon(icon_name, color, 17))
