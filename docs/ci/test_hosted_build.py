"""Offline product checks. These fixtures are not iOS binaries or device tests."""
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
import sys
from pathlib import Path
import plistlib
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import hosted_build as ci


class PreflightTests(unittest.TestCase):
    def test_unified_source_generator_uses_pinned_checkout(self):
        root = Path("temporary directory")
        args = ci.xcode_command(root, "16.5", 2)
        self.assertIn("BUILD_SCRIPTS_DIR=" + str(root / "WebKit/Source/WTF/Scripts"), args)

    def test_failed_link_prevents_source_checkout(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            settings = {"RUNNER_ENVIRONMENT": "github-hosted", "RUNNER_TEMP": d,
                        "GITHUB_STEP_SUMMARY": str(Path(d) / "summary"), "IMAGE": "macos-15"}
            with patch.dict(os.environ, settings), patch.object(sys, "platform", "darwin"), \
                 patch.object(ci, "output", side_effect=["arm64", "15.7", "Xcode 16.4", "18.5", "mock"]), \
                 patch.object(ci, "smoke", side_effect=RuntimeError("link failed")), \
                 patch.object(ci, "checkout") as checkout:
                with redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "link failed"):
                    ci.main("jsc17")
                checkout.assert_not_called()
            meta = json.loads((Path(d) / "wk-ci/report/manifest.json").read_text())
            self.assertEqual(meta["phase"], "sdk-smoke")
            self.assertEqual(meta["status"], "FAILED")
            self.assertNotIn("sdk_smoke", meta)


class ProductTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.report = self.root / "report"
        self.report.mkdir()
        self.products = self.root / "products/Release-iphoneos"
        self.frameworks = {}
        for name in ("JavaScriptCore", "WebCore", "WebKit"):
            path = self.products / (name + ".framework") / name
            path.parent.mkdir(parents=True)
            path.write_bytes(name.encode())
            self.frameworks[name] = path
        self.tools = {
            "lipo": "arm64",
            "vtool": "    platform IOS\n    minos 16.5\n      sdk 18.5",
            "dwarfdump": "UUID: E8EC949C-37DC-412C-A6E1-02A57766C298 (arm64)",
            "otool": "sample:\n    /usr/lib/libSystem.B.dylib",
        }
        fake = patch.object(ci, "output", side_effect=self.xcrun)
        fake.start()
        self.addCleanup(fake.stop)

    def xcrun(self, exe, tool, *args):
        self.assertEqual(exe, "xcrun")
        self.assertTrue(Path(args[-1]).is_file())
        return self.tools[tool]

    def helper(self, name, nested=False):
        top = self.products
        if nested:
            top = self.frameworks["WebKit"].parent / "XPCServices"
        bundle = top / f"com.apple.WebKit.{name}.xpc"
        bundle.mkdir(parents=True)
        (bundle / "Info.plist").write_bytes(plistlib.dumps({"CFBundleExecutable": name}))
        (bundle / name).write_bytes(b"test fixture")

    def test_reject_bad_binary_metadata(self):
        for tool, value, reason in (
            ("lipo", "x86_64", "arm64"),
            ("lipo", "arm64 arm64e", "arm64"),
            ("vtool", "platform IOSSIMULATOR\nminos 16.5", "iOS device"),
            ("vtool", "platform IOS\nminos 16.5.1", "minimum OS"),
            ("vtool", "platform IOS\nsdk 18.5", "minimum OS"),
            ("dwarfdump", "", "UUID"),
        ):
            with self.subTest(tool=tool, reason=reason), patch.dict(self.tools, {tool: value}):
                with self.assertRaisesRegex(ValueError, reason):
                    ci.collect(self.root, self.report, "16.5", True, True)
                self.assertFalse((self.root / "package").exists())

    def test_jsc_report_only(self):
        self.assertIsNone(ci.collect(self.root, self.report, "16.5", True, False))
        images = json.loads((self.report / "images.json").read_text())
        self.assertEqual(len(images), 1)
        self.assertEqual(images[0]["sha256"], hashlib.sha256(b"JavaScriptCore").hexdigest())
        self.assertFalse((self.root / "package").exists())

    def test_incomplete_engine_cannot_be_packaged(self):
        self.helper("WebContent", nested=True)
        with self.assertRaisesRegex(ValueError, "Networking"):
            ci.collect(self.root, self.report, "16.5", False, True)
        self.assertFalse((self.root / "package").exists())

    def test_archive_includes_both_helper_layouts(self):
        self.helper("WebContent", nested=True)
        self.helper("Networking")
        checksum = ci.collect(self.root, self.report, "16.5", False, True)
        archive = self.root / "package/ios-arm64-unsigned.tar.gz"
        self.assertEqual(checksum, hashlib.sha256(archive.read_bytes()).hexdigest())
        self.assertEqual((archive.parent / "SHA256SUMS").read_text().strip(),
                         checksum + "  " + archive.name)
        with tarfile.open(archive) as bundle:
            paths = bundle.getnames()
            self.assertIn("WebKit.framework/XPCServices/com.apple.WebKit.WebContent.xpc/WebContent", paths)
            self.assertIn("com.apple.WebKit.Networking.xpc/Networking", paths)
            self.assertIn("WebCore.framework/WebCore", paths)
            self.assertIn("JavaScriptCore.framework/JavaScriptCore", paths)


if __name__ == "__main__":
    unittest.main()
