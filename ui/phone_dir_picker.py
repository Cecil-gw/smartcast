from __future__ import annotations

from utils.i18n import tr

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from core.file_transfer import DEFAULT_REMOTE_DIR, FileTransferManager
from ui.icons import icon
from ui.theme import COLORS
from workers.file_transfer_worker import DirectoryCreateThread, DirectoryListThread


def join_remote(base: str, name: str) -> str:
    return base.rstrip("/") + "/" + name if base != "/" else "/" + name


class PhoneDirPickerDialog(QDialog):
    tr("通过真实 ADB 目录浏览选择手机目标目录。")

    def __init__(self, manager: FileTransferManager, serial: str,
                 initial_dir: str = DEFAULT_REMOTE_DIR, parent=None) -> None:
        super().__init__(parent)
        self.manager = manager
        self.serial = serial
        self.current_dir = initial_dir or DEFAULT_REMOTE_DIR
        self.selected_dir: str | None = None
        self._thread = None
        self._close_after_work = False

        self.setWindowTitle(tr("选择手机目录"))
        self.setMinimumSize(600, 500)
        self.resize(680, 540)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(10)

        title = QLabel(tr("选择手机目标目录"))
        title.setObjectName("PageTitle")
        root.addWidget(title)
        subtitle = QLabel(tr("浏览手机中的真实目录；发送的文件会保存到当前选择的目录"))
        subtitle.setObjectName("PageSubtitle")
        root.addWidget(subtitle)

        nav = QHBoxLayout()
        nav.setSpacing(7)
        self.up_btn = QPushButton(tr("上一级"))
        self.up_btn.setObjectName("GhostButton")
        self.up_btn.setIcon(icon("back", COLORS["muted"], 14))
        self.up_btn.setIconSize(QSize(14, 14))
        self.up_btn.clicked.connect(self._go_up)
        nav.addWidget(self.up_btn)

        self.refresh_btn = QPushButton(tr("刷新"))
        self.refresh_btn.setObjectName("GhostButton")
        self.refresh_btn.setIcon(icon("refresh", COLORS["muted"], 14))
        self.refresh_btn.setIconSize(QSize(14, 14))
        self.refresh_btn.clicked.connect(lambda: self.load_dir(self.current_dir))
        nav.addWidget(self.refresh_btn)

        self.mkdir_btn = QPushButton(tr("新建文件夹"))
        self.mkdir_btn.setObjectName("GhostButton")
        self.mkdir_btn.setIcon(icon("folder", COLORS["muted"], 14))
        self.mkdir_btn.setIconSize(QSize(14, 14))
        self.mkdir_btn.clicked.connect(self._create_folder)
        nav.addWidget(self.mkdir_btn)
        root.addLayout(nav)

        self.path_label = QLabel(self.current_dir)
        self.path_label.setObjectName("MonoLabel")
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        root.addWidget(self.path_label)

        self.list_widget = QListWidget()
        self.list_widget.setObjectName("PhoneBrowserList")
        self.list_widget.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.list_widget.itemDoubleClicked.connect(self._enter_item)
        root.addWidget(self.list_widget, 1)

        self.status_label = QLabel("")
        self.status_label.setObjectName("Caption")
        self.status_label.setWordWrap(True)
        root.addWidget(self.status_label)

        actions = QHBoxLayout()
        actions.addStretch(1)
        cancel = QPushButton(tr("取消"))
        cancel.clicked.connect(self.reject)
        actions.addWidget(cancel)
        self.use_btn = QPushButton(tr("使用此目录"))
        self.use_btn.setObjectName("PrimaryButton")
        self.use_btn.setIcon(icon("check", "#FFFFFF", 14))
        self.use_btn.setIconSize(QSize(14, 14))
        self.use_btn.clicked.connect(self._accept_current)
        actions.addWidget(self.use_btn)
        root.addLayout(actions)

        self.load_dir(self.current_dir)

    # ------------------------------------------------------------------
    def load_dir(self, remote_dir: str) -> None:
        if self._thread is not None and self._thread.isRunning():
            return
        self.current_dir = remote_dir.rstrip("/") or "/"
        self.path_label.setText(self.current_dir)
        self.status_label.setText(tr("正在读取手机目录…"))
        self._set_busy(True)

        thread = DirectoryListThread(self.manager, self.serial, self.current_dir, self)
        thread.loaded.connect(self._on_loaded)
        thread.failed.connect(self._on_failed)
        thread.finished.connect(self._on_thread_finished)
        self._thread = thread
        thread.start()

    def _on_loaded(self, remote_dir: str, entries: list) -> None:
        if remote_dir != self.current_dir:
            return
        self.list_widget.clear()
        for entry in entries:
            if not entry.get("is_dir"):
                continue
            item = QListWidgetItem(entry["name"] + "/")
            item.setData(Qt.UserRole, entry)
            item.setIcon(icon("folder", COLORS["accent_hover"], 18))
            self.list_widget.addItem(item)
        if not self.list_widget.count():
            empty = QListWidgetItem(tr("当前目录没有子文件夹"))
            empty.setFlags(Qt.NoItemFlags)
            self.list_widget.addItem(empty)
        self.status_label.setText(tr("共 {} 个文件夹").format(self.list_widget.count()))

    def _on_failed(self, remote_dir: str, message: str) -> None:
        if remote_dir != self.current_dir:
            return
        self.list_widget.clear()
        self.status_label.setText(tr("读取失败：{}").format(message))

    def _on_thread_finished(self) -> None:
        if self._thread is not None:
            self._thread.deleteLater()
        self._thread = None
        self._set_busy(False)
        if self._close_after_work:
            self._close_after_work = False
            super().reject()

    def _set_busy(self, busy: bool) -> None:
        self.up_btn.setEnabled(not busy and self.current_dir != "/")
        self.refresh_btn.setEnabled(not busy)
        self.mkdir_btn.setEnabled(not busy)
        self.use_btn.setEnabled(not busy)
        self.list_widget.setEnabled(not busy)

    def _enter_item(self, item: QListWidgetItem) -> None:
        entry = item.data(Qt.UserRole)
        if entry and entry.get("is_dir"):
            self.load_dir(join_remote(self.current_dir, entry["name"]))

    def _go_up(self) -> None:
        if self.current_dir == "/":
            return
        parent = self.current_dir.rsplit("/", 1)[0] or "/"
        self.load_dir(parent)

    def _create_folder(self) -> None:
        name, ok = QInputDialog.getText(self, tr("新建文件夹"), tr("文件夹名称："))
        name = name.strip()
        if not ok or not name:
            return
        if "/" in name or name in {".", ".."}:
            self.status_label.setText(tr("文件夹名称不能包含 /"))
            return

        target = join_remote(self.current_dir, name)
        self.status_label.setText(tr("正在创建文件夹…"))
        self._set_busy(True)
        thread = DirectoryCreateThread(self.manager, self.serial, target, self)
        thread.finished_with_result.connect(
            lambda path, success, error: self._on_folder_created(path, name, success, error)
        )
        thread.finished.connect(self._on_create_finished)
        self._thread = thread
        thread.start()

    def _on_folder_created(self, path: str, name: str,
                           success: bool, error: str) -> None:
        if success:
            self.status_label.setText(tr("已创建：{}").format(name))
        else:
            self.status_label.setText(tr("创建失败：{}").format(error or tr('没有创建目录的权限')))

    def _on_create_finished(self) -> None:
        if self._thread is not None:
            self._thread.deleteLater()
        self._thread = None
        self._set_busy(False)
        if self._close_after_work:
            self._close_after_work = False
            super().reject()
            return
        self.load_dir(self.current_dir)

    def _accept_current(self) -> None:
        self.selected_dir = self.current_dir
        self.accept()

    def reject(self) -> None:
        if self._thread is not None and self._thread.isRunning():
            self._close_after_work = True
            self.status_label.setText(tr("正在结束当前 ADB 操作，请稍候…"))
            return
        super().reject()

    def closeEvent(self, event) -> None:
        if self._thread is not None and self._thread.isRunning():
            self._close_after_work = True
            self.status_label.setText(tr("正在结束当前 ADB 操作，请稍候…"))
            event.ignore()
            return
        super().closeEvent(event)
