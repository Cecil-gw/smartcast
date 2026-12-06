from __future__ import annotations

from utils.i18n import tr

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.file_transfer import DEFAULT_REMOTE_DIR, TransferResult
from ui.components.transfer_file_list import TransferFileList
from ui.icons import icon
from ui.theme import COLORS


FORM_LABEL_WIDTH = 96


class TransferPage(QWidget):
    tr("文件传输页：可视化选择、真实多文件传输与文件级进度。")

    send_requested = Signal(str, list, str)
    pull_requested = Signal(str, list, str)
    browse_remote_dir_requested = Signal(str)
    browse_remote_files_requested = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._busy = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)
        scroll.setWidget(content)
        outer.addWidget(scroll)

        title = QLabel(tr("文件传输"))
        title.setObjectName("PageTitle")
        root.addWidget(title)
        subtitle = QLabel(tr("电脑与手机之间双向传输文件，手机端路径全部通过可视化目录浏览选择"))
        subtitle.setObjectName("PageSubtitle")
        subtitle.setWordWrap(True)
        root.addWidget(subtitle)

        root.addWidget(self._build_device_card())
        root.addWidget(self._build_send_card())
        root.addWidget(self._build_pull_card())
        root.addWidget(self._build_progress_card())
        root.addStretch(1)

        self._set_serial(None)
        self._refresh_actions()

    # ------------------------------------------------------------------
    def _build_device_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("SettingsSection")
        layout = QGridLayout(card)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setHorizontalSpacing(12)
        layout.setVerticalSpacing(7)

        label = QLabel(tr("目标设备"))
        label.setObjectName("FormLabel")
        label.setFixedWidth(FORM_LABEL_WIDTH)
        layout.addWidget(label, 0, 0)

        self.device_combo = QComboBox()
        self.device_combo.setMinimumHeight(32)
        self.device_combo.currentIndexChanged.connect(self._on_device_changed)
        layout.addWidget(self.device_combo, 0, 1)

        self.device_hint = QLabel("")
        self.device_hint.setObjectName("Caption")
        self.device_hint.setWordWrap(True)
        layout.addWidget(self.device_hint, 1, 1)
        layout.setColumnStretch(1, 1)
        return card

    def _build_send_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("SettingsSection")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(9)

        title = QLabel(tr("发送到手机"))
        title.setObjectName("GuideSectionTitle")
        layout.addWidget(title)

        dir_row = QHBoxLayout()
        dir_row.setSpacing(8)
        dir_row.addWidget(self._form_label(tr("目标目录")))
        self.remote_edit = QLineEdit(DEFAULT_REMOTE_DIR)
        self.remote_edit.setReadOnly(True)
        self.remote_edit.setMinimumHeight(32)
        dir_row.addWidget(self.remote_edit, 1)
        self.pick_dir_btn = QPushButton(tr("选择目录…"))
        self.pick_dir_btn.setObjectName("GhostButton")
        self.pick_dir_btn.setIcon(icon("folder", COLORS["muted"], 14))
        self.pick_dir_btn.setIconSize(QSize(14, 14))
        self.pick_dir_btn.clicked.connect(self._pick_remote_dir)
        dir_row.addWidget(self.pick_dir_btn)
        layout.addLayout(dir_row)

        file_row = QHBoxLayout()
        file_row.setSpacing(8)
        file_row.addWidget(self._form_label(tr("电脑文件")))
        choose_btn = QPushButton(tr("选择文件…"))
        choose_btn.setObjectName("GhostButton")
        choose_btn.setIcon(icon("copy", COLORS["muted"], 14))
        choose_btn.setIconSize(QSize(14, 14))
        choose_btn.clicked.connect(self._choose_files)
        file_row.addWidget(choose_btn)
        self.clear_send_btn = QPushButton(tr("清空列表"))
        self.clear_send_btn.setObjectName("GhostButton")
        self.clear_send_btn.clicked.connect(self._clear_send_files)
        file_row.addWidget(self.clear_send_btn)
        file_row.addStretch(1)
        layout.addLayout(file_row)

        self.send_list = TransferFileList(tr("尚未选择要发送的电脑文件"))
        self.send_list.changed.connect(self._refresh_actions)
        layout.addWidget(self.send_list)

        send_row = QHBoxLayout()
        send_row.addStretch(1)
        self.send_btn = QPushButton(tr("发送到手机"))
        self.send_btn.setObjectName("PrimaryButton")
        self.send_btn.setIcon(icon("export", "#FFFFFF", 14))
        self.send_btn.setIconSize(QSize(14, 14))
        self.send_btn.setMinimumHeight(32)
        self.send_btn.clicked.connect(self._do_send)
        send_row.addWidget(self.send_btn)
        layout.addLayout(send_row)
        return card

    def _build_pull_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("SettingsSection")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(9)

        title = QLabel(tr("从手机取回"))
        title.setObjectName("GuideSectionTitle")
        layout.addWidget(title)

        choose_row = QHBoxLayout()
        choose_row.setSpacing(8)
        choose_row.addWidget(self._form_label(tr("手机文件")))
        choose_btn = QPushButton(tr("选择手机文件…"))
        choose_btn.setObjectName("GhostButton")
        choose_btn.setIcon(icon("phone", COLORS["muted"], 14))
        choose_btn.setIconSize(QSize(14, 14))
        choose_btn.clicked.connect(self._browse_remote_files)
        choose_row.addWidget(choose_btn)
        self.clear_pull_btn = QPushButton(tr("清空列表"))
        self.clear_pull_btn.setObjectName("GhostButton")
        self.clear_pull_btn.clicked.connect(self._clear_pull_files)
        choose_row.addWidget(self.clear_pull_btn)
        choose_row.addStretch(1)
        layout.addLayout(choose_row)

        self.pull_list = TransferFileList(tr("尚未选择要取回的手机文件"))
        self.pull_list.changed.connect(self._refresh_actions)
        layout.addWidget(self.pull_list)

        local_row = QHBoxLayout()
        local_row.setSpacing(8)
        local_row.addWidget(self._form_label(tr("保存到电脑")))
        self.local_edit = QLineEdit(str(Path.home() / "Downloads" / "SmartCast"))
        self.local_edit.setReadOnly(True)
        self.local_edit.setMinimumHeight(32)
        local_row.addWidget(self.local_edit, 1)
        local_btn = QPushButton(tr("选择文件夹…"))
        local_btn.setObjectName("GhostButton")
        local_btn.setIcon(icon("folder", COLORS["muted"], 14))
        local_btn.setIconSize(QSize(14, 14))
        local_btn.clicked.connect(self._choose_local_dir)
        local_row.addWidget(local_btn)
        layout.addLayout(local_row)

        pull_row = QHBoxLayout()
        pull_row.addStretch(1)
        self.pull_btn = QPushButton(tr("取回到电脑"))
        self.pull_btn.setObjectName("PrimaryButton")
        self.pull_btn.setIcon(icon("folder", "#FFFFFF", 14))
        self.pull_btn.setIconSize(QSize(14, 14))
        self.pull_btn.setMinimumHeight(32)
        self.pull_btn.clicked.connect(self._do_pull)
        pull_row.addWidget(self.pull_btn)
        layout.addLayout(pull_row)
        return card

    def _build_progress_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("SettingsSection")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 12, 18, 12)
        layout.setSpacing(5)

        header = QHBoxLayout()
        title = QLabel(tr("传输状态"))
        title.setObjectName("SectionTitle")
        header.addWidget(title)
        header.addStretch(1)
        self.progress_label = QLabel(tr("空闲"))
        self.progress_label.setObjectName("InfoLabel")
        header.addWidget(self.progress_label)
        layout.addLayout(header)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setMaximumHeight(8)
        layout.addWidget(self.progress_bar)

        self.speed_label = QLabel("")
        self.speed_label.setObjectName("Caption")
        layout.addWidget(self.speed_label)
        return card

    @staticmethod
    def _form_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("FormLabel")
        label.setFixedWidth(FORM_LABEL_WIDTH)
        return label

    # ------------------------------------------------------------------
    def _on_device_changed(self) -> None:
        self._set_serial(self.device_combo.currentData())

    def _set_serial(self, serial: str | None) -> None:
        has = bool(serial)
        self.remote_edit.setEnabled(has)
        self.local_edit.setEnabled(has)
        self.pick_dir_btn.setEnabled(has and not self._busy)
        self.device_hint.setText(f"serial：{serial}" if serial else tr("没有在线设备"))
        self._refresh_actions()

    def set_devices(self, devices: list) -> None:
        current = self.device_combo.currentData()
        self.device_combo.blockSignals(True)
        self.device_combo.clear()
        online = [device for device in devices if getattr(device, "state", "") == "device"]
        for device in online:
            name = f"{device.manufacturer} {device.model}".strip()
            kind = "Wi-Fi" if getattr(device, "connection_type", "") in {"wifi", "Wi-Fi"} else "USB"
            self.device_combo.addItem(f"{name} · {kind} · {device.serial}", device.serial)
        if not online:
            self.device_combo.addItem(tr("没有在线设备"), None)
        elif current:
            index = self.device_combo.findData(current)
            if index >= 0:
                self.device_combo.setCurrentIndex(index)
        self.device_combo.blockSignals(False)
        self._set_serial(self.device_combo.currentData())

    def set_serial(self, serial: str | None) -> None:
        index = self.device_combo.findData(serial) if serial else -1
        if index >= 0:
            self.device_combo.setCurrentIndex(index)
        else:
            self._set_serial(self.device_combo.currentData())

    def current_serial(self) -> str | None:
        return self.device_combo.currentData()

    def set_remote_dir(self, remote_dir: str) -> None:
        if remote_dir:
            self.remote_edit.setText(remote_dir)

    def add_remote_files(self, files: list[dict]) -> None:
        items = []
        for entry in files:
            path = str(entry.get("remote_path") or "")
            if not path:
                continue
            items.append({
                "key": path,
                "name": entry.get("name") or Path(path).name,
                "size": int(entry.get("size") or 0),
                "payload": {"remote_path": path},
            })
        added = self.pull_list.add_items(items)
        if added:
            total = self.pull_list.count()
            self.set_idle(tr("已选择 {} 个手机文件，等待取回").format(len(self.pull_items)))
        self._refresh_actions()

    # ------------------------------------------------------------------
    def _choose_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, tr("选择要发送到手机的文件"))
        if not files:
            return
        items = []
        for file_path in files:
            path = Path(file_path).resolve()
            if not path.is_file():
                continue
            items.append({
                "key": str(path),
                "name": path.name,
                "size": path.stat().st_size,
                "payload": {"path": str(path)},
            })
        added = self.send_list.add_items(items)
        if added:
            self.set_idle(tr("已选择 {} 个电脑文件，等待发送").format(len(self.send_items)))
        self._refresh_actions()

    def _clear_send_files(self) -> None:
        self.send_list.clear()
        self.set_idle(tr("发送列表已清空"))

    def _clear_pull_files(self) -> None:
        self.pull_list.clear()
        self.set_idle(tr("取回列表已清空"))

    def _pick_remote_dir(self) -> None:
        serial = self.current_serial()
        if serial and not self._busy:
            self.browse_remote_dir_requested.emit(serial)

    def _browse_remote_files(self) -> None:
        serial = self.current_serial()
        if serial and not self._busy:
            self.browse_remote_files_requested.emit(serial)

    def _choose_local_dir(self) -> None:
        target = QFileDialog.getExistingDirectory(
            self, tr("选择保存到电脑的目录"), self.local_edit.text()
        )
        if target:
            self.local_edit.setText(target)

    def _do_send(self) -> None:
        serial = self.current_serial()
        files = [
            str(item["payload"].get("path") or item["key"])
            for item in self.send_list.payloads()
        ]
        remote_dir = self.remote_edit.text().strip() or DEFAULT_REMOTE_DIR
        if not serial or not files or self._busy:
            return
        self.set_busy(True, "sending", len(files))
        self.send_requested.emit(serial, files, remote_dir)

    def _do_pull(self) -> None:
        serial = self.current_serial()
        remote = [
            str(item["payload"].get("remote_path") or item["key"])
            for item in self.pull_list.payloads()
        ]
        local = self.local_edit.text().strip()
        if not serial or not remote or not local or self._busy:
            return
        self.set_busy(True, "receiving", len(remote))
        self.pull_requested.emit(serial, remote, local)

    def _refresh_actions(self) -> None:
        serial = self.current_serial()
        has_device = bool(serial)
        self.send_btn.setEnabled(
            has_device and self.send_list.count() > 0 and not self._busy
        )
        self.pull_btn.setEnabled(
            has_device and self.pull_list.count() > 0 and not self._busy
        )
        self.clear_send_btn.setEnabled(self.send_list.count() > 0 and not self._busy)
        self.clear_pull_btn.setEnabled(self.pull_list.count() > 0 and not self._busy)
        self.pick_dir_btn.setEnabled(has_device and not self._busy)

    # ------------------------------------------------------------------
    def set_busy(self, busy: bool, phase: str = "", total: int = 0) -> None:
        self._busy = busy
        self.device_combo.setEnabled(not busy)
        if busy:
            verb = tr("发送") if phase == "sending" else tr("取回")
            self.progress_bar.setValue(0)
            self.progress_label.setText(tr("{}准备中…").format(verb))
            self.speed_label.setText(tr("共 {} 个文件，使用现有 ADB 传输流程").format(total))
        self._refresh_actions()

    def update_progress(self, payload: dict) -> None:
        total = int(payload.get("total") or 0)
        current = int(payload.get("current") or 0)
        if total <= 0:
            return
        percent = max(0, min(100, int((current - 1) * 100 / total)))
        self.progress_bar.setValue(percent)
        phase = payload.get("phase", "")
        verb = tr("正在发送") if phase == "sending" else tr("正在取回")
        name = payload.get("name") or tr("文件")
        self.progress_label.setText(f"{verb}：{name}")
        self.speed_label.setText(tr("文件 {}/{} · 文件级进度").format(current, total))

    def finish_transfer(self, phase: str, result: TransferResult) -> None:
        if phase == "sending":
            for source in result.succeeded_sources:
                self.send_list.remove_key(source)
        else:
            for source in result.succeeded_sources:
                self.pull_list.remove_key(source)

        self._busy = False
        self.device_combo.setEnabled(True)
        self.progress_bar.setValue(100 if result.succeeded else 0)
        if result.succeeded > 0:
            skipped = tr("，跳过 {} 个").format(result.skipped) if result.skipped else ""
            verb = tr("发送") if phase == "sending" else tr("取回")
            if result.failed:
                self.progress_label.setText(
                    tr("{}部分完成：成功 {} 个，失败 {} 个{}").format(verb, result.succeeded, result.failed, skipped)
                )
                self.speed_label.setText(tr("失败项目已保留，可修正后重试"))
            else:
                self.progress_label.setText(
                    tr("✓ {}完成：成功 {} 个{}").format(verb, result.succeeded, skipped)
                )
                self.speed_label.setText("")
        elif result.skipped and not result.failed:
            verb = tr("发送") if phase == "sending" else tr("取回")
            self.progress_label.setText(tr("{}未执行：跳过了 {} 个同名文件").format(verb, result.skipped))
            self.speed_label.setText("")
        else:
            detail = "；".join(result.messages[:2]) or tr("没有文件完成传输")
            self.progress_label.setText(tr("传输失败：{}").format(detail))
            self.speed_label.setText(
                tr("成功 {} 个，失败 {} 个").format(result.succeeded, result.failed)
            )
        self._refresh_actions()

    def set_idle(self, message: str) -> None:
        self.progress_label.setText(message)
        self.speed_label.setText("")
        if message.startswith(("✓", tr("已"))) and tr("等待") not in message:
            self.progress_bar.setValue(100)
        elif tr("等待") in message:
            self.progress_bar.setValue(0)
