"""Basic tests for 123pan module."""

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pan123_core
from sign_py import getSign


class _FakeResponse:
    """最小 requests 响应替身，避免测试依赖真实网络。"""

    def __init__(self, status_code=200, body=b"REAL-FILE-CONTENT"):
        self.status_code = status_code
        self._body = body
        self.headers = {"Content-Length": str(len(body))}

    def iter_content(self, chunk_size=8192):
        yield self._body

    def close(self):
        pass


class _FakeCore:
    """只提供 Pan123Tool 下载路径所需接口。"""

    file_list = []

    def list_dir_all(self, parent_id=None, limit=100):
        return pan123_core.make_result(0, "ok", {"items": [], "total": 0})

    def get_item_download_url(self, item):
        return pan123_core.make_result(0, "ok", {"url": "http://example.invalid/f"})


class TestSign(unittest.TestCase):
    def test_get_sign_returns_signature_pair(self):
        # 原用例 import 的是不存在的 generate_sign，并把它包在 skipTest 里，
        # 导致签名模块从未被 CI 断言过。这里改为断言真实导出的 getSign。
        sig = getSign("/b/api/file/list/new")
        self.assertIsInstance(sig, list)
        self.assertEqual(len(sig), 2)
        self.assertIsInstance(sig[1], str)
        self.assertIn("-", sig[1])


class TestDownloadSafety(unittest.TestCase):
    def test_http_error_not_saved_as_file(self):
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(
                pan123_core.requests,
                "get",
                return_value=_FakeResponse(404, b"<html>404 Not Found</html>"),
            ):
                r = pan123_core.Pan123Tool(_FakeCore()).download_url(
                    "http://example.invalid/f", "report.pdf", save_dir=d
                )
            self.assertNotEqual(r["code"], 0)
            self.assertFalse(os.path.exists(os.path.join(d, "report.pdf")))

    def test_download_directory_does_not_escape_save_dir(self):
        root = tempfile.TemporaryDirectory()
        save_dir = os.path.join(root.name, "download")
        os.makedirs(save_dir)
        try:
            r = pan123_core.Pan123Tool(_FakeCore()).download_directory(
                {"Type": 1, "FileId": 9, "FileName": "../ESCAPED"},
                save_dir=save_dir,
            )
            self.assertEqual(r["code"], 0)
            self.assertFalse(os.path.exists(os.path.join(root.name, "ESCAPED")))
            self.assertTrue(os.path.isdir(os.path.join(save_dir, "ESCAPED")))
        finally:
            root.cleanup()

    def test_normal_download_still_succeeds(self):
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(
                pan123_core.requests,
                "get",
                return_value=_FakeResponse(200),
            ):
                r = pan123_core.Pan123Tool(_FakeCore()).download_url("http://example.invalid/f", "ok.bin", save_dir=d)
            self.assertEqual(r["code"], 0)
            with open(os.path.join(d, "ok.bin"), "rb") as f:
                self.assertEqual(f.read(), b"REAL-FILE-CONTENT")


if __name__ == "__main__":
    unittest.main()
