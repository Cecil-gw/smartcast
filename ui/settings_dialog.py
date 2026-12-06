from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core.device_info import DeviceInfo
from utils.i18n import tr
from core.parameter_optimizer import recommend_bitrate
from ui.components.toggle import ToggleSwitch
from utils.config_manager import ConfigManager


class SettingsDialog(QDialog):
    """Compatibility dialog; the full settings experience lives in SettingsPage."""

    def __init__(self, config: ConfigManager, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("SmartCast 设置"))
        self.resize(620, 420)
        self.config = config
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)
        title = QLabel(tr("SmartCast 设置"))
        title.setObjectName("PageTitle")
        subtitle = QLabel(tr("完整的分类设置请在主窗口右上角打开设置页。"))
        subtitle.setObjectName("PageSubtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)
        card = QFrame()
        card.setObjectName("Card")
        form = QFormLayout(card)
        form.setContentsMargins(18, 16, 18, 16)
        form.setSpacing(10)
        self.interval = QSpinBox()
        self.interval.setRange(1, 60)
        self.interval.setValue(int(config.settings.get("scan_interval", 2)))
        self.casting_interval = QSpinBox()
        self.casting_interval.setRange(5, 120)
        self.casting_interval.setValue(int(config.settings.get("casting_scan_interval", 15)))
        self.auto_scan = ToggleSwitch(bool(config.settings.get("auto_scan", True)))
        self.adb_edit.setPlaceholderText(tr("留空则使用内置 resources/adb/adb.exe"))
        self.scrcpy_edit.setPlaceholderText(tr("留空则使用内置 resources/scrcpy/scrcpy.exe"))
        form.addRow(tr("ADB 路径"), self.adb_edit)
        form.addRow(tr("scrcpy 路径"), self.scrcpy_edit)
        form.addRow(tr("空闲扫描间隔（秒）"), self.interval)
        form.addRow(tr("投屏扫描间隔（秒）"), self.casting_interval)
        form.addRow(tr("自动扫描"), self.auto_scan)
        layout.addWidget(card)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText(tr("保存"))
        buttons.button(QDialogButtonBox.Cancel).setText(tr("取消"))
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def save(self) -> None:
        self.config.settings.update({
            "adb_path": self.adb_edit.text().strip(),
            "scrcpy_path": self.scrcpy_edit.text().strip(),
            "scan_interval": self.interval.value(),
            "casting_scan_interval": self.casting_interval.value(),
            "auto_scan": self.auto_scan.isChecked(),
        })
        self.config.save()
        self.accept()


class DeviceSettingsDialog(QDialog):
    def __init__(self, parameters: dict, codecs=None, parent=None, *, device: DeviceInfo | None = None, scrcpy_path: str = "", adb_path: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("设备投屏设置"))
        self.resize(560, 520)
        self._codecs = codecs or []
        self._device = device
        self._recommended_mbps: int | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)
        title = QLabel(tr("设备投屏设置"))
        title.setObjectName("PageTitle")
        subtitle = QLabel(tr("参数只对本次选择的设备生效，保存后下次投屏使用。"))
        subtitle.setObjectName("PageSubtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)
        card = QFrame()
        card.setObjectName("Card")
        form = QFormLayout(card)
        form.setContentsMargins(18, 16, 18, 16)
        form.setSpacing(10)
        available = {item.codec for item in (codecs or [])}
        codec_options = ["auto"]
        codec_options += [codec for codec in ("H.265", "H.264") if not available or codec in available]
        if len(codec_options) == 1:
            codec_options += ["H.264"]
        self.codec = QComboBox()
        self.codec.addItems(codec_options)
        current_codec = str(parameters.get("video_codec", "auto"))
        self.codec.setCurrentText(current_codec if current_codec in codec_options else "auto")
        self.resolution = QComboBox()
        self.resolution.addItems(["auto", "original", "720", "1080", "1440", "2560"])
        current_resolution = str(parameters.get("resolution", "original")).lower().replace("p", "")
        if current_resolution not in {"auto", "original", "720", "1080", "1440", "2560"}:
            current_resolution = "original"
        self.resolution.setCurrentText(current_resolution)
        self.fps = QComboBox()
        self.fps.addItems(["0", "30", "60", "90", "120"])
        self.fps.setCurrentText(str(parameters.get("fps", 0)))
        if self.fps.currentIndex() < 0:
            self.fps.setCurrentIndex(0)
        self.bitrate = QSpinBox()
        self.bitrate.setRange(1, 128)
        self.bitrate.setSuffix(" Mbps")
        self.bitrate.setValue(int(parameters.get("bitrate_mbps", 8)))
        self.audio = ToggleSwitch(bool(parameters.get("audio", True)))
        # 超清增强：虚拟显示器按目标分辨率重新渲染，放大窗口依然锐利
        self.vd_enable = ToggleSwitch(bool(parameters.get("virtual_display", "")))
        self.vd_resolution = QComboBox()
        self.vd_resolution.addItems(["1920x1080", "2560x1440", "3840x2160"])
        saved_vd = str(parameters.get("virtual_display", "")).split("/")[0].lower()
        if saved_vd in {"1920x1080", "2560x1440", "3840x2160"}:
            self.vd_resolution.setCurrentText(saved_vd)
        self.vd_dpi = QSpinBox()
        self.vd_dpi.setRange(0, 640)
        self.vd_dpi.setSuffix(" dpi")
        self.vd_dpi.setValue(420)
        self.vd_app = QLineEdit(str(parameters.get("virtual_display_app", "") or ""))
        self.vd_app.setPlaceholderText(tr("留空=自动启动系统设置；可点右侧按钮选择应用"))
        self.vd_pick = QPushButton(tr("选择应用…"))
        self.vd_pick.setObjectName("LinkButton")
        self.vd_pick.clicked.connect(self._pick_app)
        self._scrcpy_path = scrcpy_path or ""
        self._adb_path = adb_path or ""
        self._app_list_thread: AppListThread | None = None
        vd_widget = QWidget()
        vd_layout = QHBoxLayout(vd_widget)
        vd_layout.setContentsMargins(0, 0, 0, 0)
        vd_layout.setSpacing(8)
        vd_layout.addWidget(self.vd_enable, 0)
        vd_layout.addWidget(self.vd_resolution, 0)
        vd_layout.addWidget(QLabel(tr("密度")), 0)
        vd_layout.addWidget(self.vd_dpi, 0)
        vd_layout.addStretch(1)
        self._sync_vd_enabled()
        self.vd_enable.toggled.connect(self._sync_vd_enabled)
        self.vd_app.textChanged.connect(
            lambda value: self.vd_enable.setChecked(bool(value.strip()))
        )
        form.addRow(tr("视频编码"), self.codec)
        form.addRow(tr("分辨率上限（长边）"), self.resolution)
        form.addRow(tr("帧率（0 为不限，推荐）"), self.fps)
        form.addRow(tr("视频码率"), self.bitrate)
        recommend_widget = QWidget()
        recommend_layout = QHBoxLayout(recommend_widget)
        recommend_layout.setContentsMargins(0, 0, 0, 0)
        recommend_layout.setSpacing(8)
        self.recommendation_label = QLabel(tr("连接设备后显示推荐码率"))
        self.recommendation_label.setObjectName("Caption")
        self.recommendation_label.setWordWrap(True)
        self.recommend_button = QPushButton(tr("使用推荐"))
        self.recommend_button.setObjectName("LinkButton")
        self.recommend_button.setEnabled(False)
        self.recommend_button.clicked.connect(self._use_recommended_bitrate)
        recommend_layout.addWidget(self.recommendation_label, 1)
        recommend_layout.addWidget(self.recommend_button, 0)
        form.addRow(tr("推荐码率"), recommend_widget)
        form.addRow(tr("音频转发"), self.audio)
        vd_app_row = QHBoxLayout()
        vd_app_row.setContentsMargins(0, 0, 0, 0)
        vd_app_row.setSpacing(8)
        vd_app_row.addWidget(self.vd_app, 1)
        vd_app_row.addWidget(self.vd_pick, 0)
        form.addRow(tr("启动应用包名"), vd_app_row)
        form.addRow(tr("超清虚拟显示器"), vd_widget)
        vd_hint = QLabel(tr("放大窗口发糊时开启：设备按所选分辨率重新渲染画面（Android 10+）。若投屏黑屏（ColorOS/realme UI 桌面不支持副屏），在右侧填入任意应用包名即可，如 com.android.settings。"))
        vd_hint.setObjectName("Caption")
        vd_hint.setWordWrap(True)
        form.addRow(vd_hint)
        hint = QLabel(tr("编码器选项来自当前设备的实际检测结果。帧率 0 为不限，过高会掉帧。"))
        hint.setObjectName("Caption")
        form.addRow(hint)
        layout.addWidget(card)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText(tr("保存"))
        buttons.button(QDialogButtonBox.Cancel).setText(tr("取消"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.codec.currentIndexChanged.connect(self._refresh_recommendation)
        self.resolution.currentIndexChanged.connect(self._refresh_recommendation)
        self.bitrate.valueChanged.connect(self._refresh_recommendation)
        self._refresh_recommendation()

    def _refresh_recommendation(self) -> None:
        if self._device is None:
            self.recommendation_label.setText(tr("连接设备后显示推荐码率"))
            self.recommend_button.setEnabled(False)
            return
        recommendation = recommend_bitrate(
            self._device,
            self._codecs,
            self.codec.currentText(),
            self.resolution.currentText(),
        )
        if recommendation is None:
            self._recommended_mbps = None
            self.recommendation_label.setText(tr("当前编码/分辨率在该设备上不可用"))
            self.recommend_button.setEnabled(False)
            return
        self._recommended_mbps = recommendation.mbps
        text = f"{recommendation.summary}：{recommendation.detail}"
        if self.bitrate.value() < recommendation.mbps:
            text += tr("。当前码率偏低，动态画面可能模糊。")
        else:
            text += tr("。当前码率已满足推荐。")
        self.recommendation_label.setText(text)
        self.recommend_button.setText(tr("使用推荐（{} Mbps）").format(recommendation.mbps))
        self.recommend_button.setEnabled(self.bitrate.value() != recommendation.mbps)

    def _use_recommended_bitrate(self) -> None:
        if self._recommended_mbps is not None:
            self.bitrate.setValue(self._recommended_mbps)

    def _sync_vd_enabled(self) -> None:
        enabled = self.vd_enable.isChecked()
        self.vd_resolution.setEnabled(enabled)
        self.vd_dpi.setEnabled(enabled)
        # 包名随时可填，填入内容时自动打开开关
        self.vd_pick.setEnabled(enabled and bool(self._scrcpy_path))

    def _pick_app(self) -> None:
        if not self._device or not self._scrcpy_path:
            return
        dialog = AppPickerDialog(self._scrcpy_path, self._device.serial, self, adb_path=self._adb_path)
        if dialog.exec() and dialog.selected_package:
            self.vd_app.setText(dialog.selected_package)

    def parameters(self) -> dict:
        return {
            "video_codec": self.codec.currentText(),
            "resolution": self.resolution.currentText(),
            "fps": int(self.fps.currentText()),
            "bitrate_mbps": self.bitrate.value(),
            "audio": self.audio.isChecked(),
            "virtual_display": (
                f"{self.vd_resolution.currentText()}/{self.vd_dpi.value()}"
                if self.vd_enable.isChecked() else ""
            ),
            "virtual_display_app": (
                self.vd_app.text().strip() if self.vd_enable.isChecked() else ""
            ),
        }


import time

from PySide6.QtCore import QAbstractListModel, QModelIndex, QRect, QSize, Qt, QTimer
from PySide6.QtWidgets import QStyle, QStyledItemDelegate
from workers.app_icon_worker import cached_icon_path
from workers.app_list_worker import AppListThread, cache_apps, get_cached_apps


def builtin_icon_path(package: str) -> Path | None:
    tr("随包内置的常见应用图标（resources/app_icons/<package>.png）。")
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    path = base / "resources" / "app_icons" / f"{package}.png"
    return path if path.is_file() else None


class _AppModel(QAbstractListModel):
    tr("应用网格数据模型：应用名 / 包名 / 徽章图标。")

    LabelRole = Qt.UserRole + 1
    PackageRole = Qt.UserRole + 2
    BadgeRole = Qt.UserRole + 3

    _PALETTE = ("#4C8BF5", "#34A853", "#F4B400", "#EA4335", "#9C6ADE",
                "#00ACC1", "#EF6C00", "#5C6BC0", "#D81B60", "#43A047")

    # 系统应用通用图标（不单独提取，按包名前缀匹配内置线条图标）
    _SYSTEM_ICONS = (
        ("com.android.settings", "settings"),
        ("com.coloros.filemanager", "folder"),
        ("com.google.android.documentsui", "folder"),
        ("com.oplus.camera", "camera"),
        ("com.coloros.gallery3d", "image"),
        ("com.android.mms", "list"),
        ("com.android.contacts", "phone"),
        ("com.coloros.calculator", "list"),
        ("com.coloros.note", "list"),
        ("com.coloros.soundrecorder", "play"),
        ("com.coloros.alarmclock", "sun"),
        ("com.coloros.weather2", "sun"),
        ("com.coloros.compass2", "refresh"),
        ("com.android.vending", "export"),
        ("com.heytap.market", "export"),
        ("com.heytap.browser", "link"),
        ("com.google.android.googlequicksearchbox", "link"),
        ("com.coloros.phonemanager", "check"),
    )

    def __init__(self, apps: list, parent=None) -> None:
        super().__init__(parent)
        self._apps = apps
        self._real_icons: dict[str, QIcon] = {}

    def set_real_icon(self, package: str, icon: QIcon) -> None:
        tr("用提取到的真图标替换徽章，并刷新对应行。")
        self._real_icons[package] = icon
        for row, (label, pkg) in enumerate(self._apps):
            if pkg == package:
                self.dataChanged.emit(self.index(row), self.index(row))
                return

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._apps)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):
        label, package = self._apps[index.row()]
        if role == Qt.DisplayRole:
            return label
        if role == Qt.ToolTipRole:
            return package
        if role == self.LabelRole:
            return label
        if role == self.PackageRole:
            return package
        if role == Qt.DecorationRole:
            return self._real_icons.get(package) or self._badge(label, package)
        if role == self.BadgeRole:
            return self._real_icons.get(package) or self._badge(label, package)
        return None

    def _badge(self, label: str, package: str) -> QIcon:
        from ui.icons import icon
        sys_icon = None
        for prefix, name in self._SYSTEM_ICONS:
            if package.startswith(prefix):
                sys_icon = name
                break
        pixmap = QPixmap(96, 96)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        if sys_icon:
            # 系统应用：中性底 + 线条图标
            painter.setBrush(QColor("#F1F3F6"))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(QRect(4, 4, 88, 88), 22, 22)
            icon(sys_icon, "#5B6B7A", 40).paint(painter, QRect(28, 28, 40, 40))
        else:
            color = QColor(self._PALETTE[sum(package.encode()) % len(self._PALETTE)])
            painter.setBrush(color)
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(QRect(4, 4, 88, 88), 22, 22)
            painter.setPen(QColor("#FFFFFF"))
            painter.setFont(QFont("Microsoft YaHei UI", 30, QFont.Weight.Bold))
            painter.drawText(pixmap.rect(), Qt.AlignCenter, (label or "?")[0].upper())
        painter.end()
        return QIcon(pixmap)


class _AppDelegate(QStyledItemDelegate):
    tr("图标在上，应用名居中，包名灰色小字在下。")

    def sizeHint(self, option, index) -> "QSize":  # noqa: N802
        from PySide6.QtCore import QSize
        return QSize(112, 132)

    def paint(self, painter: QPainter, option, index) -> None:
        selected = bool(option.state & QStyle.State_Selected)
        rect = option.rect
        painter.save()
        if selected:
            painter.setBrush(QColor(0, 0, 0, 24))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(rect.adjusted(2, 2, -2, -2), 10, 10)
        icon = index.data(_AppModel.BadgeRole)
        icon.paint(painter, QRect(rect.x() + (rect.width() - 52) // 2, rect.y() + 8, 52, 52))
        label_rect = QRect(rect.x() + 2, rect.y() + 64, rect.width() - 4, 34)
        painter.setPen(QColor("#1F1F1F") if not selected else QColor("#0D47A1"))
        painter.setFont(QFont("Microsoft YaHei UI", 9))
        painter.drawText(label_rect, Qt.AlignHCenter | Qt.TextWordWrap, index.data(_AppModel.LabelRole))
        package_rect = QRect(rect.x() + 2, rect.bottom() - 24, rect.width() - 4, 20)
        painter.setPen(QColor("#8A8A8A"))
        font = QFont("Consolas", 7)
        painter.setFont(font)
        painter.drawText(package_rect, Qt.AlignHCenter, index.data(_AppModel.PackageRole))
        painter.restore()


class AppPickerDialog(QDialog):
    """Searchable grid of installed apps on the target device."""

    _SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

    def __init__(self, scrcpy_path: str, serial: str, parent=None, *, adb_path: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("选择要投屏的应用"))
        self.resize(560, 620)
        self.selected_package = ""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("搜索应用名或包名…"))
        self.search.textChanged.connect(self._filter)
        layout.addWidget(self.search)
        self.view = QListView()
        self.view.setViewMode(QListView.IconMode)
        self.view.setResizeMode(QListView.Adjust)
        self.view.setUniformItemSizes(True)
        self.view.setSpacing(6)
        self.view.setWordWrap(True)
        self.view.setIconSize(QSize(52, 52))
        self.view.setGridSize(QSize(116, 136))
        self.view.setItemDelegate(_AppDelegate(self.view))
        self.view.doubleClicked.connect(self._accept_index)
        layout.addWidget(self.view, 1)
        self.status = QLabel()
        self.status.setObjectName("Caption")
        refresh_row = QHBoxLayout()
        refresh_row.addWidget(self.status, 1)
        self.refresh_button = QPushButton(tr("重新读取"))
        self.refresh_button.setObjectName("LinkButton")
        self.refresh_button.clicked.connect(self._reload)
        refresh_row.addWidget(self.refresh_button)
        layout.addLayout(refresh_row)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText(tr("选择"))
        buttons.button(QDialogButtonBox.Cancel).setText(tr("取消"))
        buttons.accepted.connect(self._accept_current)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._scrcpy_path = scrcpy_path
        self._serial = serial
        self._adb_path = adb_path
        self._thread: AppListThread | None = None
        self._spinner_timer = QTimer(self)
        self._spinner_timer.setInterval(120)
        self._spinner_timer.timeout.connect(self._tick_spinner)
        self._spinner_pos = 0
        self._started = time.time()
        cached = get_cached_apps(serial)
        if cached:
            self._populate(list(cached), from_cache=True)
        else:
            self._reload()

    def _reload(self) -> None:
        self._started = time.time()
        self.refresh_button.setEnabled(False)
        self._spinner_timer.start()
        self._tick_spinner()
        self._thread = AppListThread(self._scrcpy_path, self._serial, self, adb_path=self._adb_path)
        self._thread.apps_loaded.connect(self._on_loaded)
        self._thread.apps_failed.connect(self._on_failed)
        self._thread.start()

    def _tick_spinner(self) -> None:
        frame = self._SPINNER[self._spinner_pos % len(self._SPINNER)]
        self._spinner_pos += 1
        elapsed = int(time.time() - self._started)
        self.status.setText(tr("{} 正在读取设备应用列表… 已等待 {} 秒（首次约 20–40 秒，请勿关闭）").format(frame, elapsed))

    def _stop_spinner(self) -> None:
        self._spinner_timer.stop()
        self.refresh_button.setEnabled(True)
        self._thread = None

    def _on_loaded(self, apps: list) -> None:
        self._stop_spinner()
        self._populate(apps)

    def _on_failed(self, message: str) -> None:
        self._stop_spinner()
        self.status.setText(f"❌ {message}")

    def _populate(self, apps: list, from_cache: bool = False) -> None:
        model = _AppModel(apps, self.view)
        for label, package in apps:
            cached = cached_icon_path(self._serial, package)
            if cached is not None:
                model.set_real_icon(package, QIcon(str(cached)))
                continue
            builtin = builtin_icon_path(package)
            if builtin is not None:
                model.set_real_icon(package, QIcon(str(builtin)))
        self.view.setModel(model)
        if from_cache:
            self.status.setText(tr("已使用缓存（{} 个应用，10 分钟内有效），可点「重新读取」刷新").format(len(apps)))
        else:
            self.status.setText(tr("共 {} 个应用，双击图标或选中后点「选择」").format(len(apps)))

    def _filter(self, keyword: str) -> None:
        keyword = keyword.strip().lower()
        model = self.view.model()
        if model is None:
            return
        for row in range(model.rowCount()):
            index = model.index(row)
            text = (index.data(_AppModel.LabelRole) + " " + index.data(_AppModel.PackageRole)).lower()
            self.view.setRowHidden(row, keyword not in text)


    def _accept_current(self) -> None:
        index = self.view.currentIndex()
        if index.isValid():
            self._accept_index(index)

    def _accept_index(self, index) -> None:
        self.selected_package = str(index.data(_AppModel.PackageRole))
        self.accept()
