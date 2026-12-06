from __future__ import annotations

from utils.i18n import tr

from PySide6.QtCore import QSize
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QTextEdit, QVBoxLayout

from core.device_info import DeviceInfo
from ui.icons import icon


class DeviceDetailDialog(QDialog):
    """Compatibility dialog. The full detail experience is DetailPage."""

    def __init__(self, device: DeviceInfo, codecs, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("设备详情"))
        self.resize(640, 560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)
        title = QLabel(f"{device.manufacturer} {device.model}")
        title.setObjectName("PageTitle")
        subtitle = QLabel(f"{device.brand} · {device.serial}")
        subtitle.setObjectName("SerialLabel")
        layout.addWidget(title)
        layout.addWidget(subtitle)
        text = QTextEdit()
        text.setObjectName("LogView")
        text.setReadOnly(True)
        hardware = [item for item in codecs if item.hardware]
        software = [item for item in codecs if not item.hardware]
        hardware_lines = "\n".join(f"  {item.codec} · {item.encoder}" for item in hardware) or tr("  暂无")
        software_lines = "\n".join(f"  {item.codec} · {item.encoder}" for item in software) or tr("  暂无")
        text.setPlainText(
            tr("厂商：{}\n品牌：{}\n型号：{}\nAndroid：{} (SDK {})\n序列号：{}\n状态：{}\n分辨率：{}\n密度：{}\n\n硬件编码器：\n{}\n\n软件编码器：\n{}").format(
                device.manufacturer, device.brand, device.model,
                device.android_version, device.sdk, device.serial,
                device.state, device.resolution, device.density,
                hardware_lines, software_lines,
            )
        )
        layout.addWidget(text, 1)
        actions = QHBoxLayout()
        actions.addStretch()
        close = QPushButton(tr("关闭"))
        close.setObjectName("PrimaryButton")
        close.setIcon(icon("check", "#FFFFFF", 14))
        close.setIconSize(QSize(14, 14))
        close.clicked.connect(self.accept)
        actions.addWidget(close)
        layout.addLayout(actions)
