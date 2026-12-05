"""一键构建发布包：PyInstaller -> 清理冗余 -> Inno Setup 安装包。"""
from __future__ import annotations

import subprocess
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist" / "SmartCast"
INTERNAL = DIST / "_internal"

# 依据源码实际 import 情况核实的无用 Qt 组件（app 为纯 QtWidgets + QtSvg）
REMOVE_PYSIDE_FILES = [
    "opengl32sw.dll",          # 19.7MB 软件光栅化兜底，正常机器不需要
    "Qt6Quick.dll",            # QML 渲染栈，纯 Widgets 应用未使用
    "Qt6Qml.dll",
    "Qt6QmlModels.dll",
    "Qt6QmlMeta.dll",
    "Qt6QmlWorkerScript.dll",
    "Qt6Pdf.dll",              # PDF 模块未使用
    "Qt6VirtualKeyboard.dll",
    "Qt6Network.dll",          # 更新检查使用标准库 urllib
]
REMOVE_DIRS = [
    INTERNAL / "PySide6" / "translations",   # Qt 官方翻译文件，App 自带全部文案
    INTERNAL / "PySide6" / "plugins" / "network",
]
REMOVE_INTERNAL_FILES = [
    INTERNAL / "resources" / "scrcpy" / "adb.exe",
    INTERNAL / "resources" / "scrcpy" / "AdbWinApi.dll",
    INTERNAL / "resources" / "scrcpy" / "AdbWinUsbApi.dll",
]


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=ROOT)


def cleanup() -> int:
    saved = 0
    for name in REMOVE_PYSIDE_FILES:
        f = INTERNAL / "PySide6" / name
        if f.exists():
            saved += f.stat().st_size
            f.unlink()
    for d in REMOVE_DIRS:
        if d.exists():
            saved += sum(f.stat().st_size for f in d.rglob("*") if f.is_file())
            shutil.rmtree(d)
    for f in REMOVE_INTERNAL_FILES:
        if f.exists():
            saved += f.stat().st_size
            f.unlink()
    return saved


def main() -> int:
    run([sys.executable, "-m", "PyInstaller", "SmartCast.spec", "--noconfirm"])
    saved = cleanup()
    print(f"cleaned {saved / 1048576:.1f} MB")
    iscc = Path.home() / "AppData/Local/Programs/Inno Setup 6/ISCC.exe"
    run([str(iscc), "SmartCast.iss"])
    setup = ROOT / "dist" / "SmartCastSetup.exe"
    print(f"installer: {setup} ({setup.stat().st_size / 1048576:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
