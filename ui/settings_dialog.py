from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core.device_info import DeviceInfo
from core.parameter_optimizer import recommend_bitrate
from ui.components.toggle import ToggleSwitch
from utils.config_manager import ConfigManager


class SettingsDialog(QDialog):
    """Compatibility dialog; the full settings experience lives in SettingsPage."""

    def __init__(self, config: ConfigManager, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("SmartCast 设置")
        self.resize(620, 420)
        self.config = config
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)
        title = QLabel("SmartCast 设置")
        title.setObjectName("PageTitle")
        subtitle = QLabel("完整的分类设置请在主窗口右上角打开设置页。")
        subtitle.setObjectName("PageSubtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)
        card = QFrame()
        card.setObjectName("Card")
        form = QFormLayout(card)
        form.setContentsMargins(18, 16, 18, 16)
        form.setSpacing(10)
        self.adb_edit = QLineEdit(config.settings.get("adb_path", ""))
        self.scrcpy_edit = QLineEdit(config.settings.get("scrcpy_path", ""))
        self.interval = QSpinBox()
        self.interval.setRange(1, 60)
        self.interval.setValue(int(config.settings.get("scan_interval", 2)))
        self.casting_interval = QSpinBox()
        self.casting_interval.setRange(5, 120)
        self.casting_interval.setValue(int(config.settings.get("casting_scan_interval", 15)))
        self.auto_scan = ToggleSwitch(bool(config.settings.get("auto_scan", True)))
        self.adb_edit.setPlaceholderText("留空则使用内置 resources/adb/adb.exe")
        self.scrcpy_edit.setPlaceholderText("留空则使用内置 resources/scrcpy/scrcpy.exe")
        form.addRow("ADB 路径", self.adb_edit)
        form.addRow("scrcpy 路径", self.scrcpy_edit)
        form.addRow("空闲扫描间隔（秒）", self.interval)
        form.addRow("投屏扫描间隔（秒）", self.casting_interval)
        form.addRow("自动扫描", self.auto_scan)
        layout.addWidget(card)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("保存")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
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
    def __init__(self, parameters: dict, codecs=None, parent=None, *, device: DeviceInfo | None = None, scrcpy_path: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle("设备投屏设置")
        self.resize(560, 520)
        self._codecs = codecs or []
        self._device = device
        self._recommended_mbps: int | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)
        title = QLabel("设备投屏设置")
        title.setObjectName("PageTitle")
        subtitle = QLabel("参数只对本次选择的设备生效，保存后下次投屏使用。")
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
        self.vd_app.setPlaceholderText("留空=自动启动系统设置；可点右侧按钮选择应用")
        self.vd_pick = QPushButton("选择应用…")
        self.vd_pick.setObjectName("LinkButton")
        self.vd_pick.clicked.connect(self._pick_app)
        self._scrcpy_path = scrcpy_path or ""
        self._app_list_thread: AppListThread | None = None
        vd_widget = QWidget()
        vd_layout = QHBoxLayout(vd_widget)
        vd_layout.setContentsMargins(0, 0, 0, 0)
        vd_layout.setSpacing(8)
        vd_layout.addWidget(self.vd_enable, 0)
        vd_layout.addWidget(self.vd_resolution, 0)
        vd_layout.addWidget(QLabel("密度"), 0)
        vd_layout.addWidget(self.vd_dpi, 0)
        vd_layout.addStretch(1)
        self._sync_vd_enabled()
        self.vd_enable.toggled.connect(self._sync_vd_enabled)
        self.vd_app.textChanged.connect(
            lambda value: self.vd_enable.setChecked(bool(value.strip()))
        )
        form.addRow("视频编码", self.codec)
        form.addRow("分辨率上限（长边）", self.resolution)
        form.addRow("帧率（0 为不限，推荐）", self.fps)
        form.addRow("视频码率", self.bitrate)
        recommend_widget = QWidget()
        recommend_layout = QHBoxLayout(recommend_widget)
        recommend_layout.setContentsMargins(0, 0, 0, 0)
        recommend_layout.setSpacing(8)
        self.recommendation_label = QLabel("连接设备后显示推荐码率")
        self.recommendation_label.setObjectName("Caption")
        self.recommendation_label.setWordWrap(True)
        self.recommend_button = QPushButton("使用推荐")
        self.recommend_button.setObjectName("LinkButton")
        self.recommend_button.setEnabled(False)
        self.recommend_button.clicked.connect(self._use_recommended_bitrate)
        recommend_layout.addWidget(self.recommendation_label, 1)
        recommend_layout.addWidget(self.recommend_button, 0)
        form.addRow("推荐码率", recommend_widget)
        form.addRow("音频转发", self.audio)
        vd_app_row = QHBoxLayout()
        vd_app_row.setContentsMargins(0, 0, 0, 0)
        vd_app_row.setSpacing(8)
        vd_app_row.addWidget(self.vd_app, 1)
        vd_app_row.addWidget(self.vd_pick, 0)
        form.addRow("启动应用包名", vd_app_row)
        form.addRow("超清虚拟显示器", vd_widget)
        vd_hint = QLabel("放大窗口发糊时开启：设备按所选分辨率重新渲染画面（Android 10+）。若投屏黑屏（ColorOS/realme UI 桌面不支持副屏），在右侧填入任意应用包名即可，如 com.android.settings。")
        vd_hint.setObjectName("Caption")
        vd_hint.setWordWrap(True)
        form.addRow(vd_hint)
        hint = QLabel("编码器选项来自当前设备的实际检测结果。帧率 0 为不限，过高会掉帧。")
        hint.setObjectName("Caption")
        form.addRow(hint)
        layout.addWidget(card)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("保存")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.codec.currentIndexChanged.connect(self._refresh_recommendation)
        self.resolution.currentIndexChanged.connect(self._refresh_recommendation)
        self.bitrate.valueChanged.connect(self._refresh_recommendation)
        self._refresh_recommendation()

    def _refresh_recommendation(self) -> None:
        if self._device is None:
            self.recommendation_label.setText("连接设备后显示推荐码率")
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
            self.recommendation_label.setText("当前编码/分辨率在该设备上不可用")
            self.recommend_button.setEnabled(False)
            return
        self._recommended_mbps = recommendation.mbps
        text = f"{recommendation.summary}：{recommendation.detail}"
        if self.bitrate.value() < recommendation.mbps:
            text += "。当前码率偏低，动态画面可能模糊。"
        else:
            text += "。当前码率已满足推荐。"
        self.recommendation_label.setText(text)
        self.recommend_button.setText(f"使用推荐（{recommendation.mbps} Mbps）")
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
        dialog = AppPickerDialog(self._scrcpy_path, self._device.serial, self)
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


from PySide6.QtCore import Qt
from workers.app_list_worker import AppListThread, cache_apps, get_cached_apps


class AppPickerDialog(QDialog):
    """Searchable list of installed apps on the target device."""

    def __init__(self, scrcpy_path: str, serial: str, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("选择要投屏的应用")
        self.resize(420, 560)
        self.selected_package = ""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索应用名或包名…")
        self.search.textChanged.connect(self._filter)
        layout.addWidget(self.search)
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self._accept_item)
        layout.addWidget(self.list, 1)
        self.status = QLabel()
        self.status.setObjectName("Caption")
        refresh_row = QHBoxLayout()
        refresh_row.addStretch(1)
        self.refresh_button = QPushButton("重新读取")
        self.refresh_button.setObjectName("LinkButton")
        self.refresh_button.clicked.connect(self._reload)
        refresh_row.addWidget(self.refresh_button)
        layout.addLayout(refresh_row)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("选择")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self._accept_current)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._scrcpy_path = scrcpy_path
        self._serial = serial
        self._thread: AppListThread | None = None
        cached = get_cached_apps(serial)
        if cached:
            self._populate(list(cached), from_cache=True)
        else:
            self._reload()

    def _reload(self) -> None:
        self.status.setText("正在读取设备应用列表…（首次约 20–40 秒）")
        self.refresh_button.setEnabled(False)
        self._thread = AppListThread(self._scrcpy_path, self._serial, self)
        self._thread.apps_loaded.connect(self._on_loaded)
        self._thread.apps_failed.connect(self._on_failed)
        self._thread.start()

    def _on_loaded(self, apps: list) -> None:
        self.refresh_button.setEnabled(True)
        self._populate(apps)

    def _on_failed(self, message: str) -> None:
        self.refresh_button.setEnabled(True)
        self._thread = None
        self.status.setText(message)

    def _populate(self, apps: list, from_cache: bool = False) -> None:
        self.list.clear()
        for label, package in apps:
            item = QListWidgetItem(f"{label}　({package})")
            item.setData(Qt.UserRole, package)
            self.list.addItem(item)
        if from_cache:
            self.status.setText(f"已使用缓存（{len(apps)} 个应用，10 分钟内有效），可点「重新读取」刷新")
        else:
            self.status.setText(f"共 {len(apps)} 个应用，双击或选中后点「选择」")
        self._thread = None

    def _filter(self, keyword: str) -> None:
        keyword = keyword.strip().lower()
        for index in range(self.list.count()):
            item = self.list.item(index)
            item.setHidden(keyword not in item.text().lower())

    def _accept_current(self) -> None:
        item = self.list.currentItem()
        if item is not None:
            self._accept_item(item)

    def _accept_item(self, item: QListWidgetItem) -> None:
        self.selected_package = str(item.data(Qt.UserRole))
        self.accept()
