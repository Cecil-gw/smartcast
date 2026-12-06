from __future__ import annotations

from utils.i18n import tr

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ui.icons import icon
from ui.theme import COLORS


def _intro():
    return (
    tr("SmartCast 是一款面向 Windows 的 Android 投屏与设备管理工具。") +
    tr("它把 ADB 设备连接、scrcpy 投屏、手机控制、屏幕调节、截图录屏整合在同一个界面，") +
    tr("并针对多设备场景做了完整隔离：每台设备用 ADB 序列号独立识别、独立配置、独立投屏，") +
    tr("USB 与 Wi-Fi（ADB TCP/IP）设备统一管理。")
)

def _modules():
    return [
    ("home", tr("首页"), tr("投放常用操作的工作台：设备概览、手机控制、屏幕控制、运行概况与快捷入口。")),
    ("devices", tr("设备管理"), tr("所有已连接设备的卡片列表，可开始/停止投屏、查看详情、修改设备投屏设置、断开无线设备，右上角可发起网络连接。")),
    ("monitor", tr("投屏中心"), tr("统一查看每个投屏会话的状态、实时运行时长、编码器/码率/分辨率，可单独停止或全屏。")),
    ("screen", tr("投屏设置"), tr("设置默认投屏参数（编码、分辨率、帧率、码率、音频），保存后应用到已连接设备。")),
    ("folder", tr("媒体管理"), tr("集中管理截图与录屏文件：按设备和类型筛选，打开文件或所在目录，删除记录或文件。")),
    ("export", tr("文件传输"), tr("电脑与手机双向传输文件：可视化浏览手机目录、多文件选择、文件级进度、同名文件冲突处理，并支持把手机文件直接拖到电脑。")),
    ("list", tr("日志"), tr("实时查看运行日志，支持按级别筛选、搜索、清空界面、导出与打开日志目录。")),
    ("settings", tr("设置"), tr("配置 ADB / scrcpy 工具路径、扫描间隔、默认参数、渲染后端，并检查软件更新。")),
]

def _steps_usb():
    return [
    ("01", tr("使用支持数据传输的 USB 线连接手机"), tr("部分充电线没有数据针脚，建议使用原装线或确认支持文件传输的线。")),
    ("02", tr("开启开发者选项与 USB 调试"), tr("设置 → 关于手机 → 连续点击「版本号」7 次；返回设置 → 开发者选项 → 打开「USB 调试」。")),
    ("03", tr("允许这台电脑调试"), tr("插入 USB 后手机弹出「允许 USB 调试吗？」时，勾选「始终允许」并确定。")),
    ("04", tr("等待 SmartCast 自动识别"), tr("设备管理页会自动出现设备卡片，点击「开始投屏」即可。")),
]

def _steps_wifi():
    return [
    ("01", tr("先让手机开启 ADB 网络调试"), tr("最常见方式：USB 连接一次，执行 adb tcpip 5555 后拔线；Android 11+ 也可在开发者选项中开启「无线调试」。")),
    ("02", tr("确认手机与电脑在同一 Wi-Fi"), tr("两者必须处于同一局域网网段，否则无法连接。")),
    ("03", tr("打开设备管理 → 网络连接设备"), tr("点击右上角带 Wi-Fi 图标的「网络连接设备」按钮。")),
    ("04", tr("输入地址并连接"), tr("支持两种格式：完整地址如 192.168.1.23:5555，或只填 IP 再单独填端口（默认 5555）。")),
    ("05", tr("扫描局域网（可选）"), tr("不确定手机 IP 时点「扫描局域网」，自动探测常用端口并优先直连最近连接过的设备。")),
    ("06", tr("开始投屏"), tr("Wi-Fi 设备卡片出现后，点「开始投屏」，与 USB 投屏使用完全相同的设置和编码器。")),
]

def _steps_transfer():
    return [
    ("01", tr("选择目标设备"), tr("进入侧边栏「文件传输」，在页面顶部选择当前要接收或提供文件的 USB / Wi-Fi 设备。")),
    ("02", tr("发送到手机"), tr("点「选择目录」浏览手机真实目录，默认使用 /sdcard/Download/SmartCast；可返回上一级、刷新或新建文件夹。")),
    ("03", tr("选择电脑文件"), tr("点「选择文件」可一次多选，也可以连续追加；重复文件会自动去重，列表支持单项移除和清空。")),
    ("04", tr("从手机取回"), tr("点「选择手机文件」浏览真实文件，可跨目录勾选，待选列表会保留已选文件；再选择电脑保存目录后取回。")),
    ("05", tr("处理同名文件"), tr("取回时如果电脑已有同名文件，会明确选择自动重命名、覆盖、跳过或取消，不会静默覆盖。")),
    ("06", tr("查看传输状态"), tr("底部显示当前文件名、文件数量和文件级进度。成功项自动移除，失败项保留以便重试。")),
]

def _tips():
    return [
    (tr("悬浮控制条"), tr("投屏运行时，投屏窗口下方会出现控制条：返回/主页/音量等按键、全屏切换、截图、录屏、亮度与旋转调节，跟随窗口移动。")),
    (tr("投屏中心"), tr("侧边栏「投屏中心」查看所有会话的状态、实时运行时长和投屏参数，可单独停止或全屏。")),
    (tr("媒体管理"), tr("侧边栏「媒体管理」集中管理截图与录屏文件，支持按设备和类型筛选、打开文件或目录、删除。")),
    (tr("文件传输页"), tr("侧边栏「文件传输」支持电脑与手机双向多文件传输；手机目录和文件全部通过可视化浏览选择，不需要手动填写手机路径。")),
    (tr("拖拽手机文件"), tr("在手机文件浏览器中选中文件后，可直接拖到 Windows 桌面或资源管理器；SmartCast 会先在后台取回到临时目录，再交给系统拖放。")),
    (tr("同名文件处理"), tr("从手机取回时，SmartCast 会在开始前处理同名冲突；选择自动重命名可以完整保留电脑原文件。")),
    (tr("手机目录读取失败"), tr("Android/data、应用私有目录等系统受保护位置可能被 ROM 限制；界面会提示无权限。普通目录读取失败可先点刷新或重新连接设备。")),
    (tr("断开连接"), tr("Wi-Fi 设备卡片上的「断开」按钮只断开该设备，不影响其他设备与正在运行的投屏。")),
    (tr("无线调试端口不固定"), tr("Android 11+ 的「无线调试」端口是随机的（如 39401），扫描无法直接发现，但连接过一次后 SmartCast 会记住地址，下次秒连。")),
    (tr("设备未授权"), tr("手机弹出授权时请点允许；已拒绝可在开发者选项中「撤销 USB 调试授权」后重试。")),
    (tr("设备 offline / 掉线"), tr("网络波动后设备会显示 offline，恢复 Wi-Fi 后重新连接即可，独立投屏设置不会丢失。")),
    (tr("连接失败排查"), tr("依次检查：是否同一 Wi-Fi → 手机 ADB 网络调试是否开启 → 端口是否正确 → Windows 防火墙是否拦截（错误 10013）。")),
    (tr("ADB 报 protocol fault / 超时"), tr("通常是多个工具（Android Studio、手机助手等）自带的 adb 互相抢占服务。SmartCast 会自动关闭其它 adb 进程并重启服务，无需手动处理。")),
    (tr("投屏黑屏或花屏"), tr("在「设置」中切换渲染后端（OpenGL / Direct3D / software）后重试；也可在设备设置里更换视频编码器。")),
    (tr("亮度 / 旋转改不了"), tr("Android 12+ 可能限制 ADB shell 写入系统设置。遇到 WRITE_SETTINGS 权限错误时，可执行 appops set com.android.shell WRITE_SETTINGS allow 后再试；厂商策略仍可能阻止修改。")),
    (tr("录屏没有声音"), tr("当前录屏为无声录制，避免各厂商音频权限差异导致录制失败。")),
    (tr("窗口位置或大小异常"), tr("SmartCast 会记忆上次关闭时的窗口位置与尺寸；若显示器发生变化导致位置越界，会自动回退到默认尺寸。")),
    (tr("软件更新"), tr("设置页可手动检查 GitHub Releases；默认启动后自动检查，并每 6 小时复查一次。发现新版本时可打开下载页，不会静默替换正在运行的程序。")),
]


class GuidePage(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        scroll = QScrollArea()
        scroll.setObjectName("SettingsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        root.addWidget(scroll)

        page = QWidget()
        scroll.setWidget(page)
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(20, 16, 20, 16)
        page_layout.setSpacing(14)

        title_column = QVBoxLayout()
        title_column.setSpacing(3)
        title = QLabel(tr("使用指南"))
        title.setObjectName("PageTitle")
        subtitle = QLabel(tr("软件简介、功能模块说明、连接方式与常见问题"))
        subtitle.setObjectName("PageSubtitle")
        title_column.addWidget(title)
        title_column.addWidget(subtitle)
        page_layout.addLayout(title_column)

        content = QWidget()
        content.setMaximumWidth(900)
        content.setMinimumWidth(560)
        content.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        layout.addWidget(self._intro_card())
        layout.addWidget(self._modules_card())
        layout.addWidget(self._section(tr("USB 有线连接"), "phone", _steps_usb()))
        layout.addWidget(self._section(tr("Wi-Fi 网络连接（ADB TCP/IP）"), "wifi", _steps_wifi()))
        layout.addWidget(self._section(tr("文件传输（电脑 ↔ 手机）"), "export", _steps_transfer()))
        layout.addWidget(self._tips_card())
        layout.addStretch(1)

        page_layout.addWidget(content)
        page_layout.addStretch(1)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "content"):
            self.content.setMaximumWidth(max(460, int(self.width() * 0.7)))

    def _intro_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("SettingsSection")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(9)
        head_icon = QLabel()
        head_icon.setPixmap(icon("bolt", COLORS["accent_hover"], 20).pixmap(20, 20))
        head.addWidget(head_icon)
        head_label = QLabel(tr("软件简介"))
        head_label.setObjectName("GuideSectionTitle")
        head.addWidget(head_label)
        head.addStretch()
        layout.addLayout(head)

        text = QLabel(_intro())
        text.setObjectName("Caption")
        text.setWordWrap(True)
        layout.addWidget(text)
        return card

    def _modules_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("SettingsSection")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(9)
        head_icon = QLabel()
        head_icon.setPixmap(icon("list", COLORS["accent_hover"], 20).pixmap(20, 20))
        head.addWidget(head_icon)
        head_label = QLabel(tr("功能模块"))
        head_label.setObjectName("GuideSectionTitle")
        head.addWidget(head_label)
        head.addStretch()
        layout.addLayout(head)

        for icon_name, name, description in _modules():
            row = QHBoxLayout()
            row.setSpacing(12)
            badge = QLabel()
            badge.setFixedSize(30, 30)
            badge.setAlignment(Qt.AlignCenter)
            badge.setPixmap(icon(icon_name, COLORS["accent_hover"], 18).pixmap(18, 18))
            row.addWidget(badge, 0, Qt.AlignTop)
            text_column = QVBoxLayout()
            text_column.setSpacing(2)
            name_label = QLabel(name)
            name_label.setObjectName("InfoValue")
            desc_label = QLabel(description)
            desc_label.setObjectName("Caption")
            desc_label.setWordWrap(True)
            text_column.addWidget(name_label)
            text_column.addWidget(desc_label)
            row.addLayout(text_column, 1)
            layout.addLayout(row)
        return card

    def _section(self, title: str, icon_name: str, steps) -> QFrame:
        card = QFrame()
        card.setObjectName("SettingsSection")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(9)
        head_icon = QLabel()
        head_icon.setPixmap(icon(icon_name, COLORS["accent_hover"], 20).pixmap(20, 20))
        head.addWidget(head_icon)
        head_label = QLabel(title)
        head_label.setObjectName("GuideSectionTitle")
        head.addWidget(head_label)
        head.addStretch()
        layout.addLayout(head)

        for number, heading, detail in steps:
            row = QHBoxLayout()
            row.setSpacing(12)
            badge = QLabel(number)
            badge.setFixedSize(26, 26)
            badge.setAlignment(Qt.AlignCenter)
            badge.setObjectName("StepBadge")
            row.addWidget(badge, 0, Qt.AlignTop)
            text_column = QVBoxLayout()
            text_column.setSpacing(2)
            heading_label = QLabel(heading)
            heading_label.setObjectName("InfoValue")
            detail_label = QLabel(detail)
            detail_label.setObjectName("Caption")
            detail_label.setWordWrap(True)
            text_column.addWidget(heading_label)
            text_column.addWidget(detail_label)
            row.addLayout(text_column, 1)
            layout.addLayout(row)
        return card

    def _tips_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("SettingsSection")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(9)
        head_icon = QLabel()
        head_icon.setPixmap(icon("help", COLORS["accent_hover"], 20).pixmap(20, 20))
        head.addWidget(head_icon)
        head_label = QLabel(tr("常见问题与技巧"))
        head_label.setObjectName("GuideSectionTitle")
        head.addWidget(head_label)
        head.addStretch()
        layout.addLayout(head)

        for heading, detail in _tips():
            row = QVBoxLayout()
            row.setSpacing(2)
            heading_label = QLabel(f"· {heading}")
            heading_label.setObjectName("InfoValue")
            detail_label = QLabel(detail)
            detail_label.setObjectName("Caption")
            detail_label.setWordWrap(True)
            row.addWidget(heading_label)
            row.addWidget(detail_label)
            layout.addLayout(row)
        return card
