
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from utils.logger import setup_logger


DEFAULT_REMOTE_DIR = "/sdcard/Download/SmartCast"


@dataclass(frozen=True)
class TransferResult:
    total: int
    succeeded: int
    failed: int
    messages: tuple[str, ...] = ()
    succeeded_names: tuple[str, ...] = ()
    succeeded_paths: tuple[str, ...] = ()
    succeeded_sources: tuple[str, ...] = ()
    skipped: int = 0

    @property
    def ok(self) -> bool:
        return self.failed == 0 and self.succeeded > 0


def quote_remote(path: str) -> str:
    """为设备端 shell 引用路径（单引号包裹，转义内部单引号）。"""
    return "'" + str(path).replace("'", "'\\''") + "'"


class FileTransferManager:
    """通过 adb push/pull 在电脑与手机之间传输文件与浏览目录。"""

    def __init__(self, adb_path: str) -> None:
        self.adb_path = adb_path
        self.logger = setup_logger()

    # ------------------------------------------------------------------
    def push_files(
        self,
        serial: str,
        local_paths: list[str],
        remote_dir: str = DEFAULT_REMOTE_DIR,
        progress=None,
    ) -> TransferResult:
        paths = [Path(p) for p in local_paths if Path(p).is_file()]
        if not paths:
            return TransferResult(0, 0, 0, ("没有可发送的文件",))

        # 确保目标目录存在
        self._run(
            [self.adb_path, "-s", serial, "shell",
             "mkdir -p " + quote_remote(remote_dir)],
            timeout=10,
        )

        succeeded = 0
        succeeded_names: list[str] = []
        succeeded_paths: list[str] = []
        succeeded_sources: list[str] = []
        messages: list[str] = []
        for index, path in enumerate(paths):
            target = remote_dir.rstrip("/") + "/" + path.name
            if progress is not None:
                progress({
                    "phase": "sending",
                    "current": index + 1,
                    "total": len(paths),
                    "name": path.name,
                    "size": path.stat().st_size,
                })
            code, output, error = self._run(
                # adb push 的参数没有经过本地 shell；远端空格由 argv 本身保留，
                # 这里不能再加 shell 单引号，否则部分 adb 版本会把引号当成路径字符。
                [self.adb_path, "-s", serial, "push", str(path), target],
                timeout=600,
            )
            if code == 0:
                succeeded += 1
                succeeded_names.append(path.name)
                succeeded_paths.append(target)
                succeeded_sources.append(str(path))
                self.logger.info("已推送 %s -> %s:%s", path.name, serial, target)
            else:
                detail = (error or output or f"退出码 {code}").strip()
                messages.append(f"{path.name}: {detail}")
                self.logger.warning("推送失败 %s：%s", path.name, detail)

        return TransferResult(
            len(paths), succeeded, len(paths) - succeeded,
            tuple(messages), tuple(succeeded_names), tuple(succeeded_paths),
            tuple(succeeded_sources),
        )

    def pull_files(
        self,
        serial: str,
        remote_paths: list[str],
        local_dir: str,
        progress=None,
        conflict: str = "rename",
    ) -> TransferResult:
        target_dir = Path(local_dir)
        target_dir.mkdir(parents=True, exist_ok=True)

        succeeded = 0
        skipped = 0
        succeeded_names: list[str] = []
        succeeded_sources: list[str] = []
        local_paths: list[str] = []
        messages: list[str] = []
        for index, remote in enumerate(remote_paths):
            name = remote.rstrip("/").rsplit("/", 1)[-1]
            if progress is not None:
                progress({
                    "phase": "receiving",
                    "current": index + 1,
                    "total": len(remote_paths),
                    "name": name,
                    "size": 0,
                })

            destination = target_dir / name
            if destination.exists():
                if conflict == "skip":
                    skipped += 1
                    messages.append(f"{name}: 已存在，已跳过")
                    continue
                if conflict == "rename":
                    destination = self._unique_local_path(destination)
                elif conflict != "overwrite":
                    messages.append(f"{name}: 未知的同名冲突策略 {conflict!r}")
                    continue

            code, output, error = self._run(
                [self.adb_path, "-s", serial, "pull", remote, str(destination)],
                timeout=600,
            )
            if code == 0:
                succeeded += 1
                succeeded_names.append(name)
                succeeded_sources.append(remote)
                local_paths.append(str(destination))
                self.logger.info("已拉取 %s:%s -> %s", serial, remote, target_dir)
            else:
                detail = (error or output or f"退出码 {code}").strip()
                messages.append(f"{remote}: {detail}")
                self.logger.warning("拉取失败 %s：%s", remote, detail)

        return TransferResult(
            len(remote_paths), succeeded, len(remote_paths) - succeeded - skipped,
            tuple(messages), tuple(succeeded_names), tuple(local_paths),
            tuple(succeeded_sources), skipped,
        )

    def list_dir(self, serial: str, remote_dir: str = "/") -> list[dict]:
        """列出手机目录内容，返回 [{name, is_dir, size}]，目录排在前面。"""
        target = remote_dir.rstrip("/") or "/"
        # toybox ls 对 /sdcard 这类符号链接参数会只显示链接本身；追加斜杠
        # 才能稳定读取链接指向的目录内容。
        ls_target = target if target == "/" else target + "/"
        code = -1
        output = ""
        error = ""
        for attempt in range(2):
            code, output, error = self._run(
                [self.adb_path, "-s", serial, "shell",
                 "ls -la " + quote_remote(ls_target)],
                timeout=30,
            )
            detail = (error or output or "").strip()
            transient = any(token in detail.lower() for token in (
                "command timed out", "connection reset", "error: closed",
                "device offline", "cannot connect to daemon",
            ))
            if code == 0 and not transient:
                break
            if attempt == 0 and transient:
                continue
            break
        if code != 0:
            detail = (error or output or f"退出码 {code}").strip()
            self.logger.warning("读取手机目录失败 %s:%s：%s", serial, target, detail)
            raise RuntimeError(self._friendly_dir_error(detail))

        entries: list[dict] = []
        for line in (output or "").splitlines():
            line = line.rstrip()
            if not line or line.startswith("total ") or line.startswith("opendir"):
                continue
            parts = line.split(None, 7)
            if len(parts) < 8:
                continue
            perms = parts[0]
            name = parts[7]
            is_link = perms.startswith("l")
            link_target = None
            if name in (".", ".."):
                continue
            if " -> " in name:
                name, link_target = name.split(" -> ", 1)
            # 常见于 /、/sdcard 等位置的目录符号链接。把链接显示为可进入项，
            # 真正的目标类型由后续 list_dir 再校验。
            is_dir = perms.startswith("d") or (is_link and bool(link_target))
            try:
                size = 0 if is_dir else int(parts[4])
            except ValueError:
                size = 0
            entries.append({
                "name": name,
                "is_dir": is_dir,
                "is_link": is_link,
                "link_target": link_target,
                "size": size,
            })

        entries.sort(key=lambda e: (not e["is_dir"], e["name"].lower()))
        return entries

    @staticmethod
    def _friendly_dir_error(detail: str) -> str:
        lower = detail.lower()
        if "permission denied" in lower:
            return "无权访问该文件夹；Android 系统目录或应用私有目录可能受限制"
        if "no such file or directory" in lower:
            return "文件夹不存在或已被移动"
        if "not a directory" in lower:
            return "所选项目不是文件夹"
        if "device offline" in lower or "error: closed" in lower:
            return "设备连接已断开，请重新连接后再试"
        if "command timed out" in lower:
            return "读取手机目录超时，请稍后重试"
        if "cannot connect to daemon" in lower or "connection reset" in lower:
            return "ADB 服务暂时不可用，请稍后重试"
        return detail or "读取手机目录失败"

    def mkdir(self, serial: str, remote_dir: str) -> bool:
        code, _, error = self._run(
            [self.adb_path, "-s", serial, "shell",
             "mkdir -p " + quote_remote(remote_dir)],
            timeout=10,
        )
        if code != 0:
            self.logger.warning("mkdir 失败 %s：%s", remote_dir, (error or "").strip())
        return code == 0

    @staticmethod
    def _unique_local_path(path: Path) -> Path:
        if not path.exists():
            return path
        index = 1
        while True:
            candidate = path.with_name(f"{path.stem} ({index}){path.suffix}")
            if not candidate.exists():
                return candidate
            index += 1

    def pull_files_to_temp(self, serial: str, remote_paths: list[str]) -> list[Path]:
        import tempfile

        temp_dir = Path(tempfile.gettempdir()) / "SmartCastPull"
        temp_dir.mkdir(parents=True, exist_ok=True)
        result = self.pull_files(serial, remote_paths, str(temp_dir))
        paths: list[Path] = []
        for name in result.succeeded_names:
            local = temp_dir / name
            if local.is_file():
                paths.append(local)
        return paths

    # ------------------------------------------------------------------
    def _shell(self, serial: str, command: str) -> None:
        self._run([self.adb_path, "-s", serial, "shell", command], timeout=10)

    @staticmethod
    def _run(command: list[str], timeout: float) -> tuple[int, str, str]:
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return completed.returncode, completed.stdout or "", completed.stderr or ""
        except subprocess.TimeoutExpired:
            return 124, "", "传输超时"
        except FileNotFoundError:
            return 127, "", "找不到 ADB"
        except Exception as exc:
            return 1, "", str(exc)
