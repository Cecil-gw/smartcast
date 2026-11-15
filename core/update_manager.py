from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from core.version import UPDATE_API_URL, UPDATE_REPOSITORY


UPDATE_FEED_URL = f"https://github.com/{UPDATE_REPOSITORY}/releases.atom"


class UpdateError(RuntimeError):
    pass


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    tag_name: str
    title: str
    notes: str
    html_url: str
    installer_url: str
    published_at: str


def version_tuple(value: str) -> tuple[int, ...]:
    match = re.search(r"(\d+(?:\.\d+){0,3})", value or "")
    if not match:
        return ()
    return tuple(int(part) for part in match.group(1).split("."))


def is_newer_version(latest: str, current: str) -> bool:
    latest_parts = version_tuple(latest)
    current_parts = version_tuple(current)
    if not latest_parts or not current_parts:
        return False
    size = max(len(latest_parts), len(current_parts))
    return latest_parts + (0,) * (size - len(latest_parts)) > (
        current_parts + (0,) * (size - len(current_parts))
    )


class UpdateManager:
    def __init__(
        self,
        current_version: str,
        api_url: str = UPDATE_API_URL,
        feed_url: str = UPDATE_FEED_URL,
    ) -> None:
        self.current_version = current_version
        self.api_url = api_url
        self.feed_url = feed_url

    def check(self, timeout: float = 10.0) -> UpdateInfo | None:
        try:
            return self._check_api(timeout)
        except urllib.error.HTTPError as error:
            if error.code not in {403, 404}:
                raise UpdateError(f"GitHub 返回 HTTP {error.code}") from error
        except UpdateError:
            # API 被匿名限流或暂不可用时，公开 Release Feed 仍可工作。
            pass
        return self._check_feed(timeout)

    def _check_api(self, timeout: float) -> UpdateInfo | None:
        request = urllib.request.Request(
            self.api_url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "SmartCast-Update-Checker",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise UpdateError(f"无法连接更新服务器：{error}") from error
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise UpdateError("更新服务器返回了无法解析的数据") from error

        tag_name = str(payload.get("tag_name") or "").strip()
        latest_version = tag_name.lstrip("vV")
        if not latest_version or not is_newer_version(latest_version, self.current_version):
            return None

        installer_url = ""
        for asset in payload.get("assets") or []:
            if isinstance(asset, dict) and asset.get("name") == "SmartCastSetup.exe":
                installer_url = str(asset.get("browser_download_url") or "").strip()
                break
        return UpdateInfo(
            version=latest_version,
            tag_name=tag_name,
            title=str(payload.get("name") or tag_name or f"SmartCast v{latest_version}"),
            notes=str(payload.get("body") or "").strip(),
            html_url=str(payload.get("html_url") or "").strip(),
            installer_url=installer_url,
            published_at=str(payload.get("published_at") or "").strip(),
        )

    def _check_feed(self, timeout: float) -> UpdateInfo | None:
        request = urllib.request.Request(
            self.feed_url,
            headers={"User-Agent": "SmartCast-Update-Checker"},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = response.read()
        except urllib.error.HTTPError as error:
            raise UpdateError(f"GitHub 返回 HTTP {error.code}") from error
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise UpdateError(f"无法连接更新服务器：{error}") from error

        try:
            root = ET.fromstring(payload)
        except ET.ParseError as error:
            raise UpdateError("更新服务器返回了无法解析的数据") from error
        namespace = {"atom": "http://www.w3.org/2005/Atom"}
        entry = root.find("atom:entry", namespace)
        if entry is None:
            raise UpdateError("GitHub 上还没有可用版本")
        link = entry.find("atom:link", namespace)
        href = str(link.get("href") if link is not None else "").strip()
        tag_name = href.rstrip("/").rsplit("/", 1)[-1]
        latest_version = tag_name.lstrip("vV")
        if not latest_version:
            raise UpdateError("无法识别最新版本号")
        if not is_newer_version(latest_version, self.current_version):
            return None
        title = (entry.findtext("atom:title", default="", namespaces=namespace) or "").strip()
        notes_html = entry.findtext("atom:content", default="", namespaces=namespace) or ""
        notes = re.sub(r"<[^>]+>", "", notes_html)
        notes = re.sub(r"\n{3,}", "\n\n", notes).strip()
        published = (
            entry.findtext("atom:updated", default="", namespaces=namespace) or ""
        ).strip()
        installer_url = (
            f"https://github.com/{UPDATE_REPOSITORY}/releases/download/"
            f"{tag_name}/SmartCastSetup.exe"
        )
        return UpdateInfo(
            version=latest_version,
            tag_name=tag_name,
            title=title or f"SmartCast v{latest_version}",
            notes=notes,
            html_url=href,
            installer_url=installer_url,
            published_at=published,
        )

