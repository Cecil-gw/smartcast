from __future__ import annotations

import json
import unittest
import urllib.error
from unittest import mock

from core.update_manager import UpdateError, UpdateManager, is_newer_version, version_tuple


class VersionTests(unittest.TestCase):
    def test_version_tuple(self) -> None:
        self.assertEqual(version_tuple("v1.1.0"), (1, 1, 0))
        self.assertEqual(version_tuple("2.0.1-beta"), (2, 0, 1))

    def test_newer_version(self) -> None:
        self.assertTrue(is_newer_version("1.2.0", "1.1.9"))
        self.assertTrue(is_newer_version("2.0", "1.9.9"))
        self.assertFalse(is_newer_version("1.1.0", "1.1.0"))
        self.assertFalse(is_newer_version("1.0.9", "1.1.0"))


class UpdateManagerTests(unittest.TestCase):
    def _response(self, payload: dict):
        response = mock.MagicMock()
        response.read.return_value = json.dumps(payload).encode("utf-8")
        response.__enter__.return_value = response
        response.__exit__.return_value = False
        return response

    def test_returns_update_with_installer_asset(self) -> None:
        payload = {
            "tag_name": "v1.2.0",
            "name": "SmartCast v1.2.0",
            "body": "- 新功能",
            "html_url": "https://github.com/Cecil-gw/smartcast/releases/tag/v1.2.0",
            "published_at": "2026-11-15T00:00:00Z",
            "assets": [
                {"name": "notes.txt", "browser_download_url": "https://example.com/notes"},
                {"name": "SmartCastSetup.exe", "browser_download_url": "https://example.com/setup.exe"},
            ],
        }
        with mock.patch("core.update_manager.urllib.request.urlopen", return_value=self._response(payload)):
            info = UpdateManager("1.1.0").check()
        self.assertIsNotNone(info)
        self.assertEqual(info.version, "1.2.0")
        self.assertEqual(info.installer_url, "https://example.com/setup.exe")

    def test_returns_none_when_current_is_latest(self) -> None:
        payload = {"tag_name": "v1.1.0", "assets": []}
        with mock.patch("core.update_manager.urllib.request.urlopen", return_value=self._response(payload)):
            self.assertIsNone(UpdateManager("1.1.0").check())

    def test_network_error_is_readable(self) -> None:
        with mock.patch(
            "core.update_manager.urllib.request.urlopen",
            side_effect=OSError("offline"),
        ):
            with self.assertRaisesRegex(UpdateError, "无法连接更新服务器"):
                UpdateManager("1.1.0").check()

    def test_api_rate_limit_falls_back_to_release_feed(self) -> None:
        feed = b"""<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <title>SmartCast v1.3.0</title>
            <link href="https://github.com/Cecil-gw/smartcast/releases/tag/v1.3.0"/>
            <updated>2026-11-15T00:00:00Z</updated>
            <content type="html">- Feed update</content>
          </entry>
        </feed>"""
        rate_limited = urllib.error.HTTPError(
            "https://api.github.com/repos/Cecil-gw/smartcast/releases/latest",
            403,
            "rate limit exceeded",
            None,
            None,
        )
        feed_response = mock.MagicMock()
        feed_response.read.return_value = feed
        feed_response.__enter__.return_value = feed_response
        feed_response.__exit__.return_value = False
        with mock.patch(
            "core.update_manager.urllib.request.urlopen",
            side_effect=[rate_limited, feed_response],
        ):
            info = UpdateManager("1.1.0").check()
        self.assertIsNotNone(info)
        self.assertEqual(info.version, "1.3.0")
        self.assertIn("/releases/download/v1.3.0/SmartCastSetup.exe", info.installer_url)


if __name__ == "__main__":
    unittest.main()
