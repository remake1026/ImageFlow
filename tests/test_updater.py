import json
import hashlib
import tempfile
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from io import BytesIO
from urllib.error import HTTPError
from unittest.mock import Mock, patch

from app.updater import CHECKSUM_URL, RELEASE_URL, UpdateCheckWorker, UpdateDownloadWorker, parse_release, version_tuple


def release():
    return {"schema": 1, "tag_name": "v1.4.0", "body": "更新内容", "assets": [{
        "name": "ImageFlow-1.4.0-Windows-x86-x64-Setup.exe",
        "browser_download_url": "https://github.com/remake1026/ImageFlow/releases/download/v1.4.0/ImageFlow-1.4.0-Windows-x86-x64-Setup.exe",
        "digest": "sha256:" + "a" * 64, "size": 3,
    }]}


class DirectReleaseTests(unittest.TestCase):
    def setUp(self):
        platform_patch = patch("app.updater.sys", SimpleNamespace(platform="win32", maxsize=sys.maxsize))
        platform_patch.start()
        self.addCleanup(platform_patch.stop)
        self.asset = release()["assets"][0]
        self.line = ("a" * 64 + "  " + self.asset["name"] + "\r\n").encode()

    def check(self, current="1.3.1"):
        worker = UpdateCheckWorker(current)
        results, failures, missing = [], [], []
        worker.result.connect(results.append)
        worker.failed.connect(failures.append)
        worker.release_not_found.connect(lambda: missing.append(True))
        worker.run()
        self.assertFalse(missing)
        return results, failures

    def test_only_the_github_release_attachment_is_requested(self):
        self.assertEqual(RELEASE_URL, "https://github.com/remake1026/ImageFlow/releases/latest/download/ImageFlow-update.json")
        with patch("app.updater._request", return_value=BytesIO(json.dumps(release()).encode())) as request:
            results, failures = self.check()
            self.assertFalse(failures)
            self.assertEqual(results[0]["version"], "1.4.0")
            request.assert_called_once_with(RELEASE_URL, {"Cache-Control": "no-cache"})

    def test_generated_index_works_for_both_architectures(self):
        from installer.build_installer import write_update_index
        names = [self.asset["name"]] + [
            f"ImageFlow-1.4.0-{arch}-{suffix}" for arch in ("x64", "x86")
            for suffix in ("manifest.json", "files.bin")]
        with tempfile.TemporaryDirectory() as directory:
            paths = [Path(directory) / name for name in names]
            for path in paths:
                path.write_bytes(path.name.encode())
            index = write_update_index(Path(directory), "1.4.0", paths, "更新说明")
            self.assertEqual(index.name, RELEASE_URL.rsplit("/", 1)[1])
            raw = index.read_bytes()
            self.assertNotIn(directory.encode(), raw)
            with patch("app.updater._request", side_effect=[BytesIO(raw), BytesIO(raw)]):
                results, failures = self.check()
                self.assertFalse(failures)
                update = results[0]
                self.assertEqual(update["notes"], "更新说明")
                self.assertEqual(update["sha256"], hashlib.sha256(paths[0].read_bytes()).hexdigest())
                self.assertEqual(update["size"], paths[0].stat().st_size)
                self.assertEqual(set(update["delta"]), {"x64", "x86"})
                self.assertEqual(self.check("1.4.0"), ([None], []))

    def test_invalid_index_cannot_redirect_or_downgrade_validation(self):
        injected = release()
        injected["assets"][0]["browser_download_url"] += "?other=1"
        for raw in (b"{", b"[]", b"x" * 65537, b'{"schema": 12}', json.dumps(injected).encode()):
            with patch("app.updater._request", return_value=BytesIO(raw)) as request:
                results, failures = self.check()
                self.assertFalse(results)
                self.assertTrue(failures)
                self.assertEqual(request.call_count, 1)

    def test_missing_index_uses_release_checksums(self):
        for code in (403, 404, 429):
            error = HTTPError(RELEASE_URL, code, "Unavailable", {}, None)
            size = BytesIO(b"x")
            size.status, size.headers = 206, {"Content-Range": "bytes 0-0/3"}
            with self.subTest(code=code), patch(
                "app.updater._request", side_effect=[error, BytesIO(self.line), size]
            ) as request:
                results, failures = self.check()
                self.assertFalse(failures)
                self.assertEqual(results[0]["sha256"], "a" * 64)
                self.assertEqual(results[0]["url"], self.asset["browser_download_url"])
                self.assertEqual(results[0]["size"], 3)
                self.assertEqual([c.args[0] for c in request.call_args_list],
                                 [RELEASE_URL, CHECKSUM_URL, self.asset["browser_download_url"]])

    def test_older_release_never_triggers_an_installer_probe(self):
        with patch("app.updater._request", side_effect=[TimeoutError(), BytesIO(self.line)]) as request:
            self.assertEqual(self.check("1.5.0"), ([None], []))
            self.assertEqual(request.call_count, 2)

    def test_invalid_checksums_never_offer_an_update(self):
        for data in (b"", self.line * 2, self.line[1:], self.line.replace(b"ImageFlow", b"../ImageFlow"),
                     b"x" * 65537):
            with patch("app.updater._request", side_effect=[TimeoutError(), BytesIO(data)]) as request:
                results, failures = self.check()
                self.assertFalse(results)
                self.assertTrue(failures)
                self.assertEqual(request.call_count, 2)

    def test_browser_fallback_requires_consent_and_uses_official_page(self):
        from main import MainWindow, QMessageBox
        window = Mock()
        with patch("main.QMessageBox.question", side_effect=[
            QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes
        ]), patch("main.QDesktopServices.openUrl", return_value=False) as open_url:
            MainWindow._offer_release_page(window, "更新失败", "网络故障")
            open_url.assert_not_called()
            MainWindow._offer_release_page(window, "更新失败", "网络故障")
            open_url.assert_called_once()
            url = open_url.call_args.args[0].toString()
            self.assertEqual(url, "https://github.com/remake1026/ImageFlow/releases/latest")
            self.assertIn(url, window._info.call_args.args[1])

    def test_delta_probe_failure_retains_full_installer(self):
        arch = "x64" if sys.maxsize > 2**32 else "x86"
        data = self.line
        for suffix in ("manifest.json", "files.bin"):
            data += ("b" * 64 + f"  ImageFlow-1.4.0-{arch}-{suffix}\n").encode()
        size = BytesIO()
        size.status, size.headers = 200, {"Content-Length": "123"}
        error = HTTPError(RELEASE_URL, 403, "rate limit exceeded", {}, None)
        with patch("app.updater._request", side_effect=[error, BytesIO(data), size, TimeoutError()]):
            results, failures = self.check()
            self.assertFalse(failures)
            self.assertEqual(results[0]["size"], 123)
            self.assertEqual(results[0]["delta"], {})


class UpdateTests(unittest.TestCase):
    def setUp(self):
        platform_patch = patch("app.updater.sys", SimpleNamespace(platform="win32", maxsize=sys.maxsize))
        platform_patch.start()
        self.addCleanup(platform_patch.stop)

    def test_release_lookup_404_has_a_separate_result(self):
        worker = UpdateCheckWorker("1.3.0")
        missing, failures = [], []
        worker.release_not_found.connect(lambda: missing.append(True))
        worker.failed.connect(failures.append)
        with patch("app.updater._request", side_effect=HTTPError(RELEASE_URL, 404, "Not Found", {}, None)):
            worker.run()
        self.assertEqual(missing, [True])
        self.assertEqual(failures, [])

    def test_other_http_errors_remain_failures(self):
        worker = UpdateCheckWorker("1.3.0")
        missing, failures = [], []
        worker.release_not_found.connect(lambda: missing.append(True))
        worker.failed.connect(failures.append)
        with patch("app.updater._request", side_effect=HTTPError(RELEASE_URL, 403, "Forbidden", {}, None)):
            worker.run()
        self.assertEqual(missing, [])
        self.assertEqual(len(failures), 1)

    def test_version_and_release_validation(self):
        self.assertGreater(version_tuple("1.10.0"), version_tuple("1.9.0"))
        self.assertIsNone(parse_release(release(), "1.4.0"))
        self.assertEqual(parse_release(release(), "1.3.0")["version"], "1.4.0")
        data = release()
        data["assets"][0]["digest"] = None
        with self.assertRaises(ValueError):
            parse_release(data, "1.3.0")
        data = release()
        data["assets"][0]["browser_download_url"] = "https://example.com/setup.exe"
        with self.assertRaises(ValueError):
            parse_release(data, "1.3.0")

    def test_bad_download_is_rejected(self):
        worker = UpdateDownloadWorker(parse_release(release(), "1.3.0"))
        failures, results = [], []
        worker.failed.connect(failures.append)
        worker.result.connect(results.append)
        with patch("app.updater._request", return_value=BytesIO(b"bad")):
            worker.run()
        self.assertEqual(len(failures), 1)
        self.assertEqual(results, [])


class MacUpdateTests(unittest.TestCase):
    def setUp(self):
        platform_patch = patch("app.updater.sys", SimpleNamespace(platform="darwin", maxsize=sys.maxsize))
        platform_patch.start()
        self.addCleanup(platform_patch.stop)

    def test_release_selects_and_downloads_matching_dmg(self):
        payload = b"test dmg"
        data = release()
        for arch in ("arm64", "x86_64"):
            name = f"ImageFlow-1.4.0-macOS-{arch}.dmg"
            data["assets"].append({"name": name, "size": len(payload),
                "digest": "sha256:" + hashlib.sha256(payload).hexdigest(),
                "browser_download_url": f"https://github.com/remake1026/ImageFlow/releases/download/v1.4.0/{name}"})
        for arch in ("arm64", "x86_64"):
            with self.subTest(arch=arch), patch("app.updater.platform.machine", return_value=arch):
                update = parse_release(data, "1.3.0")
                self.assertEqual(update["name"], f"ImageFlow-1.4.0-macOS-{arch}.dmg")
                self.assertEqual(update["delta"], {})
                self.assertIsNone(parse_release(data, "1.4.0"))
                worker = UpdateDownloadWorker(update)
                results, failures = [], []
                worker.result.connect(results.append)
                worker.failed.connect(failures.append)
                with patch("app.updater._request", return_value=BytesIO(payload)):
                    worker.run()
                self.assertFalse(failures)
                path = Path(results[0])
                try:
                    self.assertEqual(path.suffix, ".dmg")
                    self.assertEqual(path.read_bytes(), payload)
                finally:
                    path.unlink()
                data_without_mac = parse_release(release(), "1.3.0")
                self.assertIn("unavailable", data_without_mac)
                self.assertNotIn("url", data_without_mac)

    def test_checksum_fallback_uses_matching_mac_asset(self):
        from app.updater import check_release
        name = "ImageFlow-1.4.0-macOS-arm64.dmg"
        data = ("a" * 64 + "  " + name + "\n" + "b" * 64 + "  " + release()["assets"][0]["name"] + "\n").encode()
        size = BytesIO(b"x")
        size.status, size.headers = 206, {"Content-Range": "bytes 0-0/3"}
        with patch("app.updater.platform.machine", return_value="arm64"), patch(
            "app.updater._request", side_effect=[TimeoutError(), BytesIO(data), size]
        ):
            update = check_release("1.3.0")
        self.assertEqual(update["name"], name)
        self.assertEqual(update["size"], 3)
        self.assertFalse(update["delta"])

    def test_frozen_mac_request_uses_bundled_ca_path(self):
        from app.updater import _request
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cafile = root / "certifi" / "cacert.pem"
            cafile.parent.mkdir()
            cafile.write_text("test certificate bundle")
            frozen = SimpleNamespace(platform="darwin", frozen=True, _MEIPASS=directory)
            with patch("app.updater.sys", frozen), patch("app.updater.ssl.create_default_context") as context, patch(
                "app.updater.urllib.request.urlopen"
            ) as open_url:
                _request(RELEASE_URL)
            context.assert_called_once_with(cafile=str(cafile))
            self.assertIs(open_url.call_args.kwargs["context"], context.return_value)

    def test_mac_update_opens_dmg_and_closes_application(self):
        from main import MainWindow
        window = Mock()
        window.import_worker = window.worker = window._destination_worker = None
        window.presets = {}
        with patch("main.sys", SimpleNamespace(platform="darwin")), patch("main.save_presets") as save, patch(
            "main.QDesktopServices.openUrl", return_value=True
        ) as open_url:
            MainWindow._on_update_downloaded(window, "/tmp/ImageFlow.dmg")
        save.assert_called_once_with(window.presets)
        self.assertEqual(open_url.call_args.args[0].toLocalFile(), "/tmp/ImageFlow.dmg")
        window.close.assert_called_once()
