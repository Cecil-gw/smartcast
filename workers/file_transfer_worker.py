
from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from core.file_transfer import FileTransferManager, TransferResult


class _ProgressThread(QThread):
    """把底层文件级进度回调安全地转发到 GUI 线程。"""

    progress = Signal(object)

    def _emit_progress(self, payload: dict) -> None:
        self.progress.emit(dict(payload))


class FilePushThread(_ProgressThread):
    """把本地文件推送到手机（不阻塞 UI）。"""

    finished_with_result = Signal(str, object)

    def __init__(self, manager: FileTransferManager, serial: str,
                 local_paths: list[str], remote_dir: str, parent=None) -> None:
        super().__init__(parent)
        self.manager = manager
        self.serial = serial
        self.local_paths = list(local_paths)
        self.remote_dir = remote_dir

    def run(self) -> None:
        try:
            result: TransferResult = self.manager.push_files(
                self.serial,
                self.local_paths,
                self.remote_dir,
                progress=self._emit_progress,
            )
        except Exception as error:
            result = TransferResult(len(self.local_paths), 0, len(self.local_paths), (str(error),))
        self.finished_with_result.emit(self.serial, result)


class FilePullThread(_ProgressThread):
    """把手机文件拉取到电脑（不阻塞 UI）。"""

    finished_with_result = Signal(str, object)

    def __init__(self, manager: FileTransferManager, serial: str,
                 remote_paths: list[str], local_dir: str, parent=None,
                 conflict: str = "rename") -> None:
        super().__init__(parent)
        self.manager = manager
        self.serial = serial
        self.remote_paths = list(remote_paths)
        self.local_dir = local_dir
        self.conflict = conflict

    def run(self) -> None:
        try:
            result = self.manager.pull_files(
                self.serial,
                self.remote_paths,
                self.local_dir,
                progress=self._emit_progress,
                conflict=self.conflict,
            )
        except Exception as error:
            result = TransferResult(len(self.remote_paths), 0, len(self.remote_paths), (str(error),))
        self.finished_with_result.emit(self.serial, result)


class DirectoryListThread(QThread):
    """异步读取手机目录，避免 ADB 超时冻结对话框。"""

    loaded = Signal(str, object)
    failed = Signal(str, str)

    def __init__(self, manager: FileTransferManager, serial: str,
                 remote_dir: str, parent=None) -> None:
        super().__init__(parent)
        self.manager = manager
        self.serial = serial
        self.remote_dir = remote_dir

    def run(self) -> None:
        try:
            entries = self.manager.list_dir(self.serial, self.remote_dir)
        except Exception as error:
            self.failed.emit(self.remote_dir, str(error))
            return
        self.loaded.emit(self.remote_dir, entries)


class DirectoryCreateThread(QThread):
    """异步创建手机目录。"""

    finished_with_result = Signal(str, bool, str)

    def __init__(self, manager: FileTransferManager, serial: str,
                 remote_dir: str, parent=None) -> None:
        super().__init__(parent)
        self.manager = manager
        self.serial = serial
        self.remote_dir = remote_dir

    def run(self) -> None:
        try:
            ok = self.manager.mkdir(self.serial, self.remote_dir)
            self.finished_with_result.emit(self.remote_dir, ok, "")
        except Exception as error:
            self.finished_with_result.emit(self.remote_dir, False, str(error))
