from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from core.update_manager import UpdateManager


class UpdateCheckThread(QThread):
    finished_with_result = Signal(object, str)

    def __init__(self, manager: UpdateManager, parent=None) -> None:
        super().__init__(parent)
        self.manager = manager

    def run(self) -> None:
        try:
            info = self.manager.check()
        except Exception as error:
            self.finished_with_result.emit(None, str(error))
            return
        self.finished_with_result.emit(info, "")

