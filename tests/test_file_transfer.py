
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
vendor = Path(__file__).resolve().parents[1] / "vendor"
if vendor.is_dir():
    sys.path.insert(0, str(vendor))

from core.file_transfer import FileTransferManager, TransferResult, quote_remote


class PushTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.file1 = self.base / "a.txt"
        self.file1.write_text("hello", encoding="utf-8")
        self.manager = FileTransferManager("adb")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_push_creates_dir_and_transfers(self) -> None:
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            class R:
                returncode = 0
                stdout = "1 file pushed"
                stderr = ""
            return R()

        with mock.patch("core.file_transfer.subprocess.run", side_effect=fake_run):
            result = self.manager.push_files("S1", [str(self.file1)])

        self.assertTrue(result.ok)
        self.assertEqual(result.succeeded, 1)
        # 先 mkdir 再 push
        self.assertIn("shell", calls[0])
        self.assertIn("mkdir -p", calls[0][-1])
        self.assertEqual(calls[1][:4], ["adb", "-s", "S1", "push"])
        self.assertTrue(calls[1][5].endswith("/a.txt"))
        self.assertNotIn("'", calls[1][5])

    def test_push_failure_collects_message(self) -> None:
        def fake_run(cmd, **kwargs):
            class R:
                returncode = 1
                stdout = ""
                stderr = "adb: error: failed to copy"
            return R()

        with mock.patch("core.file_transfer.subprocess.run", side_effect=fake_run):
            result = self.manager.push_files("S1", [str(self.file1)])

        self.assertFalse(result.ok)
        self.assertEqual(result.failed, 1)
        self.assertIn("failed to copy", result.messages[0])

    def test_no_valid_files(self) -> None:
        result = self.manager.push_files("S1", [str(self.base / "missing.txt")])
        self.assertFalse(result.ok)
        self.assertEqual(result.total, 0)

    def test_serial_isolation(self) -> None:
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            class R:
                returncode = 0
                stdout = ""
                stderr = ""
            return R()

        with mock.patch("core.file_transfer.subprocess.run", side_effect=fake_run):
            self.manager.push_files("192.168.1.9:5555", [str(self.file1)])
        self.assertEqual(calls[1][2], "192.168.1.9:5555")

    def test_push_progress_and_success_sources(self) -> None:
        events = []

        def fake_run(cmd, **kwargs):
            class R:
                returncode = 0
                stdout = "1 file pushed"
                stderr = ""
            return R()

        with mock.patch("core.file_transfer.subprocess.run", side_effect=fake_run):
            result = self.manager.push_files(
                "S1", [str(self.file1)], "/sdcard/新 目录",
                progress=events.append,
            )

        self.assertEqual(events[0]["name"], "a.txt")
        self.assertEqual(events[0]["phase"], "sending")
        self.assertEqual(result.succeeded_sources, (str(self.file1.resolve()),))
        self.assertEqual(result.succeeded_paths, ("/sdcard/新 目录/a.txt",))

    def test_remote_shell_quoting(self) -> None:
        self.assertEqual(quote_remote("/sdcard/a b"), "'/sdcard/a b'")
        self.assertEqual(
            quote_remote("/sdcard/it's.txt"),
            "'/sdcard/it'\\''s.txt'",
        )


class PullTests(unittest.TestCase):
    def test_pull_success(self) -> None:
        manager = FileTransferManager("adb")
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("core.file_transfer.subprocess.run") as runner:
                runner.return_value.returncode = 0
                runner.return_value.stdout = ""
                runner.return_value.stderr = ""
                result = manager.pull_files("S1", ["/sdcard/a.txt"], tmp)
        self.assertTrue(result.ok)
        cmd = runner.call_args[0][0]
        self.assertEqual(cmd[:5], ["adb", "-s", "S1", "pull", "/sdcard/a.txt"])
        self.assertNotIn("'", cmd[4])

    def test_pull_uses_rename_policy_for_conflict(self) -> None:
        manager = FileTransferManager("adb")
        with tempfile.TemporaryDirectory() as tmp:
            existing = Path(tmp) / "a.txt"
            existing.write_text("old", encoding="utf-8")
            with mock.patch("core.file_transfer.subprocess.run") as runner:
                runner.return_value.returncode = 0
                runner.return_value.stdout = ""
                runner.return_value.stderr = ""
                result = manager.pull_files(
                    "S1", ["/sdcard/a.txt"], tmp, conflict="rename"
                )
            destination = Path(runner.call_args[0][0][5])
            self.assertEqual(destination.name, "a (1).txt")
            self.assertEqual(result.succeeded_paths, (str(destination),))
            self.assertEqual(existing.read_text(encoding="utf-8"), "old")

    def test_pull_skip_policy_does_not_run_adb(self) -> None:
        manager = FileTransferManager("adb")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "a.txt").write_text("old", encoding="utf-8")
            with mock.patch("core.file_transfer.subprocess.run") as runner:
                result = manager.pull_files(
                    "S1", ["/sdcard/a.txt"], tmp, conflict="skip"
                )
            runner.assert_not_called()
            self.assertEqual(result.skipped, 1)
            self.assertEqual(result.succeeded, 0)
            self.assertIn("已跳过", result.messages[0])

    def test_pull_overwrite_targets_exact_file(self) -> None:
        manager = FileTransferManager("adb")
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("core.file_transfer.subprocess.run") as runner:
                runner.return_value.returncode = 0
                runner.return_value.stdout = ""
                runner.return_value.stderr = ""
                manager.pull_files("S1", ["/sdcard/a.txt"], tmp, conflict="overwrite")
            cmd = runner.call_args[0][0]
            self.assertEqual(cmd[5], str(Path(tmp) / "a.txt"))


class DirectoryTests(unittest.TestCase):
    def test_list_dir_appends_trailing_slash_for_symlink_directories(self) -> None:
        with mock.patch("core.file_transfer.subprocess.run") as runner:
            runner.return_value.returncode = 0
            runner.return_value.stdout = "total 0\n"
            runner.return_value.stderr = ""
            FileTransferManager("adb").list_dir("S1", "/sdcard")
        self.assertIn("'/sdcard/'", runner.call_args[0][0][-1])

    def test_list_dir_parses_spaces_and_chinese_names(self) -> None:
        output = (
            "total 8\n"
            "drwxr-xr-x 2 root root 4096 2026-01-01 12:00 中文 目录\n"
            "-rw-r--r-- 1 root root 1234 2026-01-01 12:01 带 空格.txt\n"
        )
        with mock.patch("core.file_transfer.subprocess.run") as runner:
            runner.return_value.returncode = 0
            runner.return_value.stdout = output
            runner.return_value.stderr = ""
            entries = FileTransferManager("adb").list_dir("S1", "/sdcard")

        self.assertTrue(entries[0]["is_dir"])
        self.assertEqual(entries[0]["name"], "中文 目录")
        self.assertEqual(entries[1]["name"], "带 空格.txt")
        self.assertEqual(entries[1]["size"], 1234)

    def test_list_dir_failure_raises_clear_error(self) -> None:
        with mock.patch("core.file_transfer.subprocess.run") as runner:
            runner.return_value.returncode = 1
            runner.return_value.stdout = ""
            runner.return_value.stderr = "Permission denied"
            with self.assertRaisesRegex(RuntimeError, "无权访问"):
                FileTransferManager("adb").list_dir("S1", "/data")

    def test_list_dir_retries_transient_failure(self) -> None:
        responses = [
            mock.Mock(returncode=1, stdout="", stderr="error: closed"),
            mock.Mock(returncode=0, stdout="total 0\n", stderr=""),
        ]
        with mock.patch("core.file_transfer.subprocess.run", side_effect=responses) as runner:
            entries = FileTransferManager("adb").list_dir("S1", "/sdcard")
        self.assertEqual(entries, [])
        self.assertEqual(runner.call_count, 2)

    def test_list_dir_symlink_is_browsable(self) -> None:
        output = (
            "total 0\n"
            "lrw-r--r-- 1 root root 21 2025-05-25 20:05 sdcard -> /storage/self/primary\n"
        )
        with mock.patch("core.file_transfer.subprocess.run") as runner:
            runner.return_value.returncode = 0
            runner.return_value.stdout = output
            runner.return_value.stderr = ""
            entries = FileTransferManager("adb").list_dir("S1", "/")
        self.assertTrue(entries[0]["is_dir"])
        self.assertTrue(entries[0]["is_link"])
        self.assertEqual(entries[0]["name"], "sdcard")


if __name__ == "__main__":
    unittest.main()
