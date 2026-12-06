from dataclasses import dataclass

from utils.system_utils import resolve_tool, run_command
from utils.logger import setup_logger


@dataclass(frozen=True)
class RawDevice:
    serial: str
    state: str


class AdbError(Exception):
    pass


# ADB 服务端异常（客户端/服务端握手失败、服务未运行、端口被占用等）
SERVER_FAULT_MARKERS = (
    "protocol fault",
    # 注意：本地客户端超时（"Command timed out"）不算服务端故障——
    # 拉取大文件占用 USB 时扫描会超时，重启服务会误杀正在进行的传输
    "failed to check server version",
    "couldn't read status",
    "connection reset",
    "cannot connect to daemon",
    "failed to start daemon",
    "daemon not running",
    "connection refused",
)


def is_server_fault(message: str) -> bool:
    """判断错误是否属于 ADB 服务端故障（可尝试重启服务恢复）。"""
    text = (message or "").lower()
    return any(marker in text for marker in SERVER_FAULT_MARKERS)


def list_adb_processes() -> list[tuple[int, str]]:
    """列出系统中正在运行的 adb.exe 进程（PID, 可执行文件路径）。"""
    import json
    import subprocess

    try:
        completed = subprocess.run(
            [
                "powershell", "-NoProfile", "-Command",
                "Get-CimInstance Win32_Process -Filter \"Name='adb.exe'\" | "
                "Select-Object ProcessId,ExecutablePath | ConvertTo-Json -Compress",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=12,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        text = (completed.stdout or "").strip()
        if not text:
            return []
        data = json.loads(text)
        if isinstance(data, dict):
            data = [data]
        result: list[tuple[int, str]] = []
        for item in data:
            try:
                result.append((int(item.get("ProcessId")), str(item.get("ExecutablePath") or "")))
            except (TypeError, ValueError):
                continue
        return result
    except Exception:
        return []


def kill_foreign_adb_processes(own_path: str) -> list[int]:
    """关闭不是本程序自带 adb 的其它 adb 进程。

    其它工具（Android Studio、手机助手等）自带的 adb 版本不同，
    会与本程序的服务端互相踢，导致 protocol fault / connection reset。
    """
    import os
    import subprocess

    own = os.path.normcase(os.path.abspath(own_path)) if own_path else ""
    killed: list[int] = []
    for pid, exe_path in list_adb_processes():
        path = os.path.normcase(os.path.abspath(exe_path)) if exe_path else ""
        if path and own and path == own:
            continue
        try:
            subprocess.run(
                ["taskkill", "/F", "/PID", str(pid)],
                capture_output=True,
                timeout=8,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            killed.append(pid)
        except Exception:
            continue
    return killed


class AdbManager:
    def __init__(self, configured_path: str = "") -> None:
        self.logger = setup_logger()
        self.configured_path = configured_path
        self.adb_path = resolve_tool(configured_path, "resources/adb", "adb")

    def ensure_adb_path(self) -> bool:
        """检查 adb 路径是否有效；失效时自动回退到内置 adb。

        「Executable not found」通常意味着 adb.exe 被删除/移动，
        或配置里写了一个不存在的路径。这里自动重新解析并替换。
        """
        from pathlib import Path

        if self.adb_path and Path(self.adb_path).is_file():
            return True

        candidate = resolve_tool("", "resources/adb", "adb")
        if candidate and Path(candidate).is_file():
            self.logger.warning("ADB 路径失效，自动回退到内置：%s", candidate)
            self.adb_path = candidate
            return True

        # 再尝试系统 PATH
        import shutil

        found = shutil.which("adb")
        if found:
            self.logger.warning("ADB 路径失效，自动回退到系统 adb：%s", found)
            self.adb_path = found
            return True
        return False

    def start_server(self) -> None:
        code, _, error = run_command([self.adb_path, "start-server"], 10)
        if code == 127:
            raise AdbError(f"找不到 ADB：{self.adb_path}")
        if code not in (0, 1):
            raise AdbError(f"ADB Server 启动失败：{error or code}")

    def recover_server(self) -> bool:
        """受控重启 ADB Server（仅在检测到服务端故障时调用）。

        注意：重启会影响所有 ADB 连接，因此必须由调用方限制频率，
        不能每次扫描失败都执行。
        """
        self.logger.warning("ADB 服务端异常，尝试重启服务")
        try:
            killed = kill_foreign_adb_processes(self.adb_path)
            if killed:
                self.logger.warning("已关闭其它 adb 进程：%s", killed)
            run_command([self.adb_path, "kill-server"], 8)
            import time

            time.sleep(0.6)
            code, _, error = run_command([self.adb_path, "start-server"], 12)
            if code not in (0, 1):
                self.logger.error("ADB Server 重启失败：%s", (error or "").strip())
                return False
            self.logger.info("ADB Server 已重启")
            return True
        except Exception as exc:  # 恢复失败不应影响主流程
            self.logger.error("ADB Server 重启异常：%s", exc)
            return False

    def hard_reset_server(self) -> bool:
        """彻底重置：结束所有 adb 进程（含自身服务端）后重新启动。

        仅在一级恢复（kill-server/start-server）仍失败时使用。
        """
        import subprocess
        import time

        self.logger.warning("ADB 一级恢复失败，执行彻底重置")
        for pid, _path in list_adb_processes():
            try:
                subprocess.run(
                    ["taskkill", "/F", "/PID", str(pid)],
                    capture_output=True,
                    timeout=8,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except Exception:
                continue
        time.sleep(1.2)
        try:
            code, _, error = run_command([self.adb_path, "start-server"], 15)
            if code not in (0, 1):
                self.logger.error("ADB 服务启动失败：%s", (error or "").strip())
                return False
            self.logger.info("ADB 服务已重新启动")
            return True
        except Exception as exc:
            self.logger.error("ADB 彻底重置异常：%s", exc)
            return False

    def devices(self) -> list[RawDevice]:
        # 拉取大文件占用 USB 时扫描可能超时：20 秒超时 + 失败自动重试一次
        code, output, error = run_command([self.adb_path, "devices", "-l"], 20)
        timed_out = code == 124
        if code == 127 or "executable not found" in (error or "").lower():
            # 路径失效：自动回退并重试一次
            if self.ensure_adb_path():
                code, output, error = run_command([self.adb_path, "devices", "-l"], 20)
        if code != 0 and not timed_out:
            raise AdbError(error or f"ADB devices failed ({code})")
        if code != 0:
            # 超时：等待 1.5 秒重试一次（USB 通道可能被大文件传输占满）
            import time
            time.sleep(1.5)
            code, output, error = run_command([self.adb_path, "devices", "-l"], 25)
            if code != 0:
                raise AdbError(error or "ADB devices timed out")
        result: list[RawDevice] = []
        for line in output.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2:
                result.append(RawDevice(parts[0], parts[1]))
        return result

    def shell(self, serial: str, command: str, timeout: float = 5.0) -> str:
        code, output, error = run_command([self.adb_path, "-s", serial, "shell", command], timeout)
        if code != 0:
            raise AdbError(f"ADB shell {command} failed: {error or code}")
        return output.strip()
