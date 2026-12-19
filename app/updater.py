"""GitHub Releases 更新检查和带校验的安装包下载。"""
from __future__ import annotations

import hashlib
from http.client import HTTPException
import json
import platform
import ssl
import re
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

from app.delta_update import prepare_delta
from app.qt.QtCore import QThread, Signal

RELEASES_PAGE = "https://github.com/remake1026/ImageFlow/releases"
LATEST_PAGE = f"{RELEASES_PAGE}/latest"
RELEASE_URL = f"{LATEST_PAGE}/download/ImageFlow-update.json"
CHECKSUM_URL = f"{LATEST_PAGE}/download/SHA256SUMS.txt"
MAX_METADATA_BYTES = 64 * 1024
MAX_INSTALLER_BYTES = 1024 * 1024 * 1024


def version_tuple(value: str) -> tuple[int, int, int]:
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", value.strip())
    if not match:
        raise ValueError("版本号格式无效")
    return tuple(int(part) for part in match.groups())


def _installer_name(version: str) -> str:
    if sys.platform == "darwin":
        architecture = platform.machine()
        if architecture not in ("arm64", "x86_64"):
            raise ValueError("暂不支持此 Mac 处理器的更新。")
        return f"ImageFlow-{version}-macOS-{architecture}.dmg"
    return f"ImageFlow-{version}-Windows-x86-x64-Setup.exe"


def parse_release(data: dict, current: str) -> dict | None:
    tag = data.get("tag_name", "")
    if version_tuple(tag) <= version_tuple(current):
        return None
    version = tag.lstrip("v")
    name = _installer_name(version)
    assets = [asset for asset in data.get("assets", []) if asset.get("name") == name]
    if not assets and sys.platform == "darwin":
        return {"current": current, "version": version,
                "unavailable": f"最新版本 {version} 尚未提供适用于此 Mac 的安装包（{name}）。"}
    if len(assets) != 1:
        raise ValueError(f"新版本没有找到唯一匹配的安装包（{name}）。")
    asset = assets[0]
    url = asset.get("browser_download_url", "")
    if url != f"{RELEASES_PAGE}/download/{tag}/{name}":
        raise ValueError("安装包下载地址无效。")
    digest = asset.get("digest") or ""
    if not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest):
        raise ValueError("安装包缺少 SHA-256 校验值，请联系发布者。")
    size = asset.get("size")
    if type(size) is not int or not 0 < size <= MAX_INSTALLER_BYTES:
        raise ValueError("安装包大小无效。")
    result = {"current": current, "version": version, "notes": str(data.get("body") or "暂无更新说明"),
            "url": url, "sha256": digest[7:].lower(), "size": size, "name": name}
    result['delta'] = {}
    if sys.platform == 'darwin':
        return result
    for arch in ('x64', 'x86'):
        try:
            entries = {}
            for kind, suffix in (('manifest', 'manifest.json'), ('pack', 'files.bin')):
                filename = f'ImageFlow-{version}-{arch}-{suffix}'
                matches = [a for a in data.get('assets', []) if a.get('name') == filename]
                if len(matches) != 1:
                    raise ValueError('Missing delta asset')
                item = matches[0]
                expected_url = f'{RELEASES_PAGE}/download/{tag}/{filename}'
                if item.get('browser_download_url') != expected_url or not re.fullmatch(r'sha256:[a-fA-F0-9]{64}', item.get('digest') or ''):
                    raise ValueError('Invalid delta asset')
                if type(item.get('size')) is not int or not 0 < item['size'] <= MAX_INSTALLER_BYTES:
                    raise ValueError('Invalid delta size')
                entries[kind] = {'url': expected_url, 'size': item['size'], 'sha256': item['digest'][7:].lower()}
            result['delta'][arch] = entries
        except (ValueError, KeyError, TypeError):
            pass  # A release without a usable delta always retains full-install fallback.
    return result


def _request(url: str, headers: dict | None = None):
    request = urllib.request.Request(url, headers={
        "User-Agent": "ImageFlow-Updater", "Accept": "application/octet-stream", **(headers or {})
    })
    if sys.platform == "darwin":
        # PyInstaller bundles certificate data under _MEIPASS; use that path
        # directly because importlib.resources can resolve the frozen package incorrectly.
        if getattr(sys, "frozen", False):
            cafile = Path(sys._MEIPASS) / "certifi" / "cacert.pem"
        else:
            import certifi
            cafile = Path(certifi.where())
        if not cafile.is_file():
            raise FileNotFoundError(f"HTTPS 根证书文件不存在：{cafile}")
        return urllib.request.urlopen(request, timeout=30, context=ssl.create_default_context(cafile=str(cafile)))
    return urllib.request.urlopen(request, timeout=30)


def _asset_size(url: str) -> int:
    # 只请求首字节，兼容不支持 Range、但提供完整 Content-Length 的服务器。
    with _request(url, {"Range": "bytes=0-0", "Accept-Encoding": "identity"}) as response:
        if response.status == 206:
            match = re.fullmatch(r"bytes 0-0/([0-9]+)", response.headers.get("Content-Range", ""))
            if match:
                return int(match[1])
        elif response.status == 200:
            return int(response.headers.get("Content-Length", "0"))
    raise ValueError("无法确认发布文件大小。")


def _release_from_checksums(current: str) -> dict | None:
    """旧发布缺少更新清单时使用正式发布的校验表，下载地址仅从固定仓库和版本号构造。"""
    with _request(CHECKSUM_URL) as response:
        raw = response.read(MAX_METADATA_BYTES + 1)
    if len(raw) > MAX_METADATA_BYTES:
        raise ValueError("发布校验表过大。")
    checksums = {}
    for line in raw.decode("utf-8-sig").splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"([0-9a-fA-F]{64})[ \t]+\*?([^/\\\s]+)", line)
        if not match or match[2] in checksums:
            raise ValueError("发布校验表无效或包含重复文件。")
        checksums[match[2]] = match[1]
    versions = {match[1] for name in checksums if (match := re.fullmatch(
        r"ImageFlow-([0-9]+\.[0-9]+\.[0-9]+)-(?:Windows-x86-x64-Setup\.exe|macOS-(?:arm64|x86_64)\.dmg)", name))}
    if len(versions) != 1:
        raise ValueError("发布校验表缺少唯一的安装包版本。")
    version = versions.pop()
    installer = _installer_name(version)
    if version_tuple(version) <= version_tuple(current):
        return None
    tag = f"v{version}"

    def asset(name: str) -> dict:
        url = f"{RELEASES_PAGE}/download/{tag}/{name}"
        return {"name": name, "browser_download_url": url,
                "digest": "sha256:" + checksums[name], "size": _asset_size(url)}

    assets = [asset(installer)] if installer in checksums else []
    if sys.platform == "darwin":
        return parse_release({"tag_name": tag, "assets": assets,
                              "body": "已通过 GitHub 正式发布校验表获取版本信息。"}, current)
    arch = "x64" if sys.maxsize > 2**32 else "x86"
    delta = [f"ImageFlow-{version}-{arch}-{suffix}" for suffix in ("manifest.json", "files.bin")]
    if all(name in checksums for name in delta):
        try:
            assets.extend([asset(name) for name in delta])
        except urllib.error.HTTPError as error:
            error.close()
        except (OSError, HTTPException, ValueError):
            pass  # 增量附件不可用时，仍可下载经过校验的完整安装包。
    return parse_release({"tag_name": tag, "assets": assets,
                          "body": "已通过 GitHub 正式发布校验表获取版本信息。"}, current)


def check_release(current: str) -> dict | None:
    """直接访问正式发布附件。每次检查只读小清单，下载仍按固定版本地址校验。"""
    try:
        with _request(RELEASE_URL, {"Cache-Control": "no-cache"}) as response:
            raw = response.read(MAX_METADATA_BYTES + 1)
    except (OSError, HTTPException) as error:
        if isinstance(error, urllib.error.HTTPError):
            error.close()
        # 兼容 1.5.0 等只有 SHA256SUMS.txt 的发布，避免依赖匿名 API 配额。
        return _release_from_checksums(current)
    if len(raw) > MAX_METADATA_BYTES:
        raise ValueError("发布清单过大。")
    try:
        data = json.loads(raw)
    except ValueError as error:
        raise ValueError("GitHub 返回的发布清单格式无效。") from error
    if (not isinstance(data, dict) or type(data.get("schema")) is not int or data["schema"] != 1
            or not isinstance(data.get("tag_name"), str)
            or not isinstance(data.get("assets"), list)
            or not all(isinstance(item, dict) for item in data["assets"])):
        raise ValueError("发布清单格式无效。")
    return parse_release(data, current)


class UpdateCheckWorker(QThread):
    result = Signal(object)
    failed = Signal(str)
    release_not_found = Signal()

    def __init__(self, current: str):
        super().__init__()
        self.current = current

    def run(self):
        try:
            self.result.emit(check_release(self.current))
        except urllib.error.HTTPError as error:
            error.close()
            if error.code == 404:
                self.release_not_found.emit()
            else:
                self.failed.emit(f"GitHub 发布文件暂时无法访问（HTTP {error.code}）。")
        except Exception as error:
            self.failed.emit(str(error))


class UpdateDownloadWorker(QThread):
    progress = Signal(int)
    status = Signal(str)
    result = Signal(str)
    failed = Signal(str)

    def __init__(self, release: dict, install_dir: Path | None = None):
        super().__init__()
        self.release = release
        self.install_dir = install_dir or (Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else None)

    def run(self):
        path = None
        if self.install_dir and self.release.get('delta'):
            stage = Path(tempfile.mkdtemp(prefix='ImageFlow-delta-'))
            try:
                self.status.emit('正在检查增量更新……')
                plan = prepare_delta(self.release, self.install_dir, stage, _request, self.progress.emit, self.status.emit)
                self.result.emit(str(plan))
                return
            except Exception:
                # This directory was created by this worker, never an installation or user-data directory.
                if stage.parent.resolve() == Path(tempfile.gettempdir()).resolve() and stage.name.startswith('ImageFlow-delta-'):
                    shutil.rmtree(stage, ignore_errors=True)
                self.status.emit('增量更新不可用，正在下载完整安装包……')
                self.progress.emit(0)
        else:
            self.status.emit('正在下载完整安装包……')
        try:
            with tempfile.NamedTemporaryFile(prefix="ImageFlow-update-", suffix=Path(self.release["name"]).suffix, delete=False) as output:
                path = Path(output.name)
                digest = hashlib.sha256()
                count = 0
                with _request(self.release["url"]) as response:
                    while True:
                        block = response.read(64 * 1024)
                        if not block:
                            break
                        count += len(block)
                        if count > self.release["size"]:
                            raise ValueError("下载文件大小与发布信息不符。")
                        digest.update(block)
                        output.write(block)
                        self.progress.emit(int(count * 100 / self.release["size"]))
            if count != self.release["size"] or digest.hexdigest() != self.release["sha256"]:
                raise ValueError("安装包校验失败，请重试。")
            self.result.emit(str(path))
        except Exception as error:
            if path:
                path.unlink(missing_ok=True)
            self.failed.emit(str(error))
