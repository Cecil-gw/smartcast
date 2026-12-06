from __future__ import annotations

from utils.i18n import tr

import tempfile
from pathlib import Path

from PySide6.QtCore import QEventLoop, QMimeData, QSize, Qt, QUrl
from PySide6.QtGui import QDrag
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from core.file_transfer import DEFAULT_REMOTE_DIR, FileTransferManager
from ui.components.transfer_file_list import TransferFileList, format_size
from ui.icons import icon
from ui.phone_dir_picker import join_remote
from ui.theme import COLORS
from workers.file_transfer_worker import DirectoryListThread, FilePullThread


class _PhoneFileTree(QTreeWidget):
    tr("把“取回到临时目录”放在可重入事件循环中，保留系统文件拖拽。")

    def __init__(self, owner: "PhoneFileBrowserDialog", parent=None) -> None:
        super().__init__(parent)
        self.owner = owner
        self.setDragEnabled(True)
        self.setDragDropMode(QTreeWidget.DragOnly)

    def startDrag(self, supported_actions) -> None:
        remote_paths = []
        for item in self.selectedItems():
            entry = item.data(0, Qt.UserRole)
            if entry and not entry.get("is_dir"):
                remote_paths.append(entry["remote_path"])
        if not remote_paths:
            return
        local_paths = self.owner.prepare_drag_files(remote_paths)
        if not local_paths:
            return
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path)) for path in local_paths])
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.CopyAction)


class PhoneFileBrowserDialog(QDialog):
    tr("真实浏览手机文件，跨目录勾选后返回主传输页。")

    def __init__(self, manager: FileTransferManager, serial: str,
                 device_name: str = "", parent=None,
                 initial_dir: str = DEFAULT_REMOTE_DIR) -> None:
        super().__init__(parent)
        self.manager = manager
        self.serial = serial
        self.device_name = device_name
        self.current_dir = initial_dir or DEFAULT_REMOTE_DIR
        self.selected_files: list[dict] = []
        self._thread = None
        self._close_after_work = False
        self._populating = False
        self._drag_thread = None

        self.setWindowTitle(tr("选择手机文件"))
        self.setMinimumSize(720, 590)
        self.resize(800, 640)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(10)

        title = QLabel(tr("浏览手机文件"))
        title.setObjectName("PageTitle")
        root.addWidget(title)
        subtitle = QLabel(
            tr("当前设备：{}。勾选文件后可继续进入其他目录，待选列表会保留。").format(device_name or serial)
        )
        subtitle.setObjectName("PageSubtitle")
        subtitle.setWordWrap(True)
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

        self.path_label = QLabel(self.current_dir)
        self.path_label.setObjectName("MonoLabel")
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        nav.addWidget(self.path_label, 1)
        root.addLayout(nav)

        self.tree = _PhoneFileTree(self)
        self.tree.setObjectName("PhoneBrowserList")
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels([tr("名称"), tr("大小"), tr("类型")])
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(False)
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.tree.setColumnWidth(0, 430)
        self.tree.setColumnWidth(1, 110)
        self.tree.setColumnWidth(2, 100)
        self.tree.itemDoubleClicked.connect(self._enter_item)
        self.tree.itemChanged.connect(self._on_item_changed)
        root.addWidget(self.tree, 1)

        current_actions = QHBoxLayout()
        select_all = QPushButton(tr("全选当前目录"))
        select_all.setObjectName("GhostButton")
        select_all.setIcon(icon("check", COLORS["muted"], 14))
        select_all.clicked.connect(lambda: self._set_current_checked(True))
        current_actions.addWidget(select_all)
        unselect_all = QPushButton(tr("取消当前目录"))
        unselect_all.setObjectName("GhostButton")
        unselect_all.clicked.connect(lambda: self._set_current_checked(False))
        current_actions.addWidget(unselect_all)
        current_actions.addStretch(1)
        self.status_label = QLabel("")
        self.status_label.setObjectName("Caption")
        current_actions.addWidget(self.status_label)
        root.addLayout(current_actions)

        pending_header = QHBoxLayout()
        pending_title = QLabel(tr("待取回文件"))
        pending_title.setObjectName("SectionTitle")
        pending_header.addWidget(pending_title)
        pending_header.addStretch(1)
        clear_pending = QPushButton(tr("清空待选"))
        clear_pending.setObjectName("GhostButton")
        clear_pending.clicked.connect(self._clear_pending)
        pending_header.addWidget(clear_pending)
        root.addLayout(pending_header)

        self.pending_list = TransferFileList(tr("尚未勾选手机文件"))
        self.pending_list.list_widget.setObjectName("PendingTransferList")
        self.pending_list.setMaximumHeight(190)
        root.addWidget(self.pending_list)

        actions = QHBoxLayout()
        actions.addStretch(1)
        cancel = QPushButton(tr("取消"))
        cancel.clicked.connect(self.reject)
        actions.addWidget(cancel)
        confirm = QPushButton(tr("确认选择"))
        confirm.setObjectName("PrimaryButton")
        confirm.setIcon(icon("check", "#FFFFFF", 14))
        confirm.setIconSize(QSize(14, 14))
        confirm.clicked.connect(self._confirm)
        actions.addWidget(confirm)
        root.addLayout(actions)

        self.load_dir(self.current_dir)

    def prepare_drag_files(self, remote_paths: list[str]) -> list[Path]:
        if self._thread is not None and self._thread.isRunning():
            self.status_label.setText(tr("当前目录正在读取，请稍后再拖拽"))
            return []
        temp_dir = Path(tempfile.mkdtemp(prefix="SmartCastDrag_"))
        self.status_label.setText(tr("正在准备 {} 个拖拽文件…").format(len(remote_paths)))
        self.tree.setEnabled(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        loop = QEventLoop(self)
        result_holder = {}
        thread = FilePullThread(
            self.manager,
            self.serial,
            remote_paths,
            str(temp_dir),
            self,
            conflict="overwrite",
        )
        thread.finished_with_result.connect(
            lambda serial, result: result_holder.setdefault("result", result)
        )
        thread.finished.connect(loop.quit)
        self._drag_thread = thread
        thread.start()
        loop.exec()
        self._drag_thread = None
        thread.deleteLater()
        QApplication.restoreOverrideCursor()
        self.tree.setEnabled(True)

        result = result_holder.get("result")
        if result is None or not result.succeeded_paths:
            detail = "；".join(getattr(result, "messages", ())[:1]) if result else tr("拖拽准备失败")
            self.status_label.setText(detail or tr("拖拽准备失败"))
            return []
        self.status_label.setText(tr("已准备 {} 个文件，可拖到电脑").format(len(result.succeeded_paths)))
        return [Path(path) for path in result.succeeded_paths]

    # ------------------------------------------------------------------
    def load_dir(self, remote_dir: str) -> None:
        if self._thread is not None and self._thread.isRunning():
            return
        self.current_dir = remote_dir.rstrip("/") or "/"
        self.path_label.setText(self.current_dir)
        self.status_label.setText(tr("正在读取…"))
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
        self._populating = True
        self.tree.clear()
        pending_keys = set(self.pending_list.keys())
        for entry in entries:
            is_dir = bool(entry.get("is_dir"))
            name = entry["name"]
            item = QTreeWidgetItem([
                name + ("/" if is_dir else ""),
                "" if is_dir else format_size(int(entry.get("size") or 0)),
                tr("文件夹") if is_dir else (Path(name).suffix.lower().lstrip(".") or tr("文件")),
            ])
            remote_path = join_remote(remote_dir, name)
            item.setData(0, Qt.UserRole, {
                **entry,
                "remote_path": remote_path,
                "name": name,
            })
            item.setIcon(0, icon(
                "folder" if is_dir else "copy",
                COLORS["accent_hover"] if is_dir else COLORS["muted"],
                17,
            ))
            if not is_dir:
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(
                    0, Qt.Checked if remote_path in pending_keys else Qt.Unchecked
                )
            self.tree.addTopLevelItem(item)
        self._populating = False
        if not self.tree.topLevelItemCount():
            empty = QTreeWidgetItem([tr("当前目录为空"), "", ""])
            empty.setFlags(Qt.NoItemFlags)
            self.tree.addTopLevelItem(empty)
        self.status_label.setText(tr("当前目录 {} 项").format(self.tree.topLevelItemCount()))

    def _on_failed(self, remote_dir: str, message: str) -> None:
        if remote_dir != self.current_dir:
            return
        self.tree.clear()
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
        self.tree.setEnabled(not busy)

    @staticmethod
    def _entry_at(item: QTreeWidgetItem | None) -> dict:
        return item.data(0, Qt.UserRole) if item is not None else {}

    def _enter_item(self, item: QTreeWidgetItem, column: int) -> None:
        entry = self._entry_at(item)
        if entry and entry.get("is_dir"):
            self.load_dir(entry["remote_path"])

    def _go_up(self) -> None:
        if self.current_dir == "/":
            return
        self.load_dir(self.current_dir.rsplit("/", 1)[0] or "/")

    def _on_item_changed(self, item: QTreeWidgetItem, column: int) -> None:
        if self._populating or column != 0:
            return
        entry = self._entry_at(item)
        if not entry or entry.get("is_dir"):
            return
        remote_path = entry["remote_path"]
        if item.checkState(0) == Qt.Checked:
            self.pending_list.add_item(
                remote_path,
                entry["name"],
                int(entry.get("size") or 0),
                payload=entry,
            )
        else:
            self.pending_list.remove_key(remote_path)

    def _set_current_checked(self, checked: bool) -> None:
        self._populating = True
        state = Qt.Checked if checked else Qt.Unchecked
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            entry = self._entry_at(item)
            if entry and not entry.get("is_dir"):
                item.setCheckState(0, state)
                remote_path = entry["remote_path"]
                if checked:
                    self.pending_list.add_item(
                        remote_path,
                        entry["name"],
                        int(entry.get("size") or 0),
                        payload=entry,
                    )
                else:
                    self.pending_list.remove_key(remote_path)
        self._populating = False

    def _clear_pending(self) -> None:
        self.pending_list.clear()
        self._populating = True
        for index in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(index)
            entry = self._entry_at(item)
            if entry and not entry.get("is_dir"):
                item.setCheckState(0, Qt.Unchecked)
        self._populating = False

    def _confirm(self) -> None:
        if not self.pending_list.count():
            self.status_label.setText(tr("请先勾选至少一个手机文件"))
            return
        self.selected_files = [
            dict(item["payload"])
            for item in self.pending_list.payloads()
            if item.get("payload")
        ]
        self.accept()

    def reject(self) -> None:
        if self._thread is not None and self._thread.isRunning():
            self._close_after_work = True
            self.status_label.setText(tr("正在结束当前 ADB 操作，请稍候…"))
            return
        super().reject()

    def closeEvent(self, event) -> None:
        if (
            (self._thread is not None and self._thread.isRunning())
            or (self._drag_thread is not None and self._drag_thread.isRunning())
        ):
            self._close_after_work = True
            self.status_label.setText(tr("正在结束当前 ADB 操作，请稍候…"))
            event.ignore()
            return
        super().closeEvent(event)
