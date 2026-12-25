import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import publish


class TestPublishHelper(unittest.TestCase):
    def test_validate_spec_platform_limits(self):
        base = {
            "platform": "xiaohongshu",
            "video": "demo.mp4",
            "title": "刚刚好的标题",
            "description": "正文内容",
            "tags": ["古风", "短视频"],
        }
        self.assertEqual(publish.validate_spec(base, check_files=False), [])

        too_long_xhs = {**base, "title": "字" * 21}
        self.assertTrue(any("20" in e for e in publish.validate_spec(too_long_xhs, check_files=False)))

        ok_dy = {**base, "platform": "douyin", "title": "字" * 30}
        self.assertEqual(publish.validate_spec(ok_dy, check_files=False), [])

        bad_dy = {**base, "platform": "douyin", "title": "字" * 31}
        self.assertTrue(any("30" in e for e in publish.validate_spec(bad_dy, check_files=False)))

        bad_tags = {**base, "tags": ["#不能带井号", "a,b"]}
        errs = publish.validate_spec(bad_tags, check_files=False)
        self.assertEqual(len(errs), 2)

        bad_chars = {**base, "description": "不能有{花括号}"}
        self.assertTrue(publish.validate_spec(bad_chars, check_files=False))

    def test_build_upload_args_thumbnail_orientation(self):
        cli = Path("/opt/sau/sau_cli.py")
        spec = {
            "platform": "tencent",
            "video": "video.mp4",
            "cover": "cover.png",
            "title": "-leading-dash title",
            "description": "line1\nline2",
            "tags": ["标签一", "标签二"],
        }
        land = publish.build_upload_args(cli, spec, "acct", landscape=True)
        self.assertIn("--thumbnail-landscape", land)
        self.assertIn("--title=-leading-dash title", land)
        self.assertIn("--tags=标签一,标签二", land)

        xhs = publish.build_upload_args(cli, {**spec, "platform": "xiaohongshu"}, "acct", landscape=True)
        self.assertIn("--thumbnail", xhs)
        self.assertNotIn("--thumbnail-landscape", xhs)

    def test_detect_accounts_reads_filenames_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            sau = Path(tmp)
            cookies = sau / "cookies"
            cookies.mkdir()
            (cookies / "tencent_demo.json").write_text("{}", encoding="utf-8")
            (cookies / "xiaohongshu_demo.json").write_text("{}", encoding="utf-8")
            (cookies / "douyin_demo.json").write_text("", encoding="utf-8")
            (cookies / "wechat_demo.identity.json").write_text("{}", encoding="utf-8")
            found = publish.detect_accounts(sau)
            self.assertEqual(
                found,
                {"demo": {"douyin": False, "tencent": True, "xiaohongshu": True}},
            )

    def test_find_sau_dir_uses_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            sau = Path(tmp)
            (sau / "sau_cli.py").write_text("", encoding="utf-8")
            with mock.patch.dict(os.environ, {"SAU_HOME": str(sau)}):
                self.assertEqual(publish.find_sau_dir(), sau.resolve())

    def test_publish_requires_confirmed_flag(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = publish.main(["publish", "--spec", "missing.json"])
        self.assertEqual(code, 2)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["status"], "rejected")


if __name__ == "__main__":
    unittest.main()
