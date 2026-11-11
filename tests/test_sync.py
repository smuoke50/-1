"""Tests for scripts/sync.py using a fake IPA and mocked network calls.

Run: python3 -m unittest discover -s tests
"""
import hashlib
import importlib.util
import io
import json
import plistlib
import shutil
import tempfile
import unittest
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("sync", ROOT / "scripts" / "sync.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


def make_ipa() -> bytes:
    info = {
        "CFBundleIdentifier": "com.example.demo",
        "CFBundleShortVersionString": "1.2.3",
        "CFBundleVersion": "45",
        "MinimumOSVersion": "15.0",
        "NSCameraUsageDescription": "Scan codes",
        "CFBundleName": "Demo",
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("Payload/Demo.app/Info.plist", plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
        zf.writestr("Payload/Demo.app/Frameworks/X.framework/Info.plist", plistlib.dumps({"CFBundleIdentifier": "x"}))
        zf.writestr("Payload/Demo.app/Demo", b"\x00" * 64)
    return buf.getvalue()


IPA = make_ipa()
REPO = "example/demo"
APP = {"id": "demo", "name": "Demo", "developer": "Ex", "category": "tools", "subtitle": "s",
       "description": "d", "repo": REPO, "license": "MIT", "ipa": {"assetPattern": "\\.ipa$"}, "appStore": None}
STORE = {"name": "M", "identifier": "x.y", "subtitle": "s", "url": "https://e/", "minReleaseAgeDays": 3, "maxIpaBytes": 10_000_000}


def release(tag, days_old, url=None, prerelease=False, name="Demo.ipa"):
    published = (datetime.now(timezone.utc) - timedelta(days=days_old)).isoformat().replace("+00:00", "Z")
    return {
        "tag_name": tag, "draft": False, "prerelease": prerelease, "published_at": published,
        "html_url": f"https://github.com/{REPO}/releases/tag/{tag}", "body": "notes",
        "assets": [{"name": name, "size": len(IPA), "updated_at": published,
                    "browser_download_url": url or f"https://github.com/{REPO}/releases/download/{tag}/{name}"}],
    }


def fake_download(url, dest, max_bytes):
    Path(dest).write_bytes(IPA)
    return hashlib.sha256(IPA).hexdigest(), len(IPA)


class FindReleaseTests(unittest.TestCase):
    def run_with(self, releases, previous=None):
        with mock.patch.object(sync, "http_json", return_value=releases), \
             mock.patch.object(sync, "download", side_effect=fake_download) as dl:
            return sync.find_release(APP, STORE, previous), dl

    def test_picks_stable_release_and_reads_plist(self):
        rel, _ = self.run_with([release("v2.0", 10)])
        self.assertEqual(rel["sha256"], hashlib.sha256(IPA).hexdigest())
        self.assertEqual(rel["bundleIdentifier"], "com.example.demo")
        self.assertEqual(rel["version"], "1.2.3")
        self.assertEqual(rel["minOSVersion"], "15.0")
        self.assertEqual(rel["privacy"], {"NSCameraUsageDescription": "Scan codes"})

    def test_skips_releases_inside_waiting_period(self):
        rel, _ = self.run_with([release("v3.0", 1), release("v2.0", 10)])
        self.assertEqual(rel["tag"], "v2.0")

    def test_skips_prereleases(self):
        rel, _ = self.run_with([release("v3.0-beta", 10, prerelease=True), release("v2.0", 20)])
        self.assertEqual(rel["tag"], "v2.0")

    def test_refuses_assets_hosted_elsewhere(self):
        rel, dl = self.run_with([release("v2.0", 10, url="https://evil.example/Demo.ipa")])
        self.assertIsNone(rel)
        dl.assert_not_called()

    def test_refuses_other_repository_on_github(self):
        rel, _ = self.run_with([release("v2.0", 10, url="https://github.com/other/demo/releases/download/v2.0/Demo.ipa")])
        self.assertIsNone(rel)

    def test_reuses_previous_hash_for_unchanged_asset(self):
        listing = [release("v2.0", 10)]
        first, _ = self.run_with(listing)
        again, dl = self.run_with(listing, previous=first)
        dl.assert_not_called()
        self.assertEqual(again["sha256"], first["sha256"])

    def test_rejects_size_mismatch(self):
        bad = release("v2.0", 10)
        bad["assets"][0]["size"] = len(IPA) + 1
        with self.assertRaises(ValueError):
            self.run_with([bad])


class SourceTests(unittest.TestCase):
    def test_source_only_lists_verified_apps(self):
        rel, _ = FindReleaseTests.run_with(FindReleaseTests(), [release("v2.0", 10)])
        apps = [dict(APP, release=rel, appStoreInfo=None), dict(APP, id="other", release=None, appStoreInfo=None)]
        src = sync.build_source(dict(STORE, tintColor="#1F7A6D"), apps)
        self.assertEqual(len(src["apps"]), 1)
        entry = src["apps"][0]
        self.assertEqual(entry["bundleIdentifier"], "com.example.demo")
        self.assertEqual(entry["versions"][0]["size"], len(IPA))
        self.assertTrue(entry["versions"][0]["downloadURL"].startswith(f"https://github.com/{REPO}/releases/download/"))
        self.assertEqual(entry["appPermissions"]["privacy"], {"NSCameraUsageDescription": "Scan codes"})


class ValidateTests(unittest.TestCase):
    def test_repository_files_pass_validation(self):
        spec_v = importlib.util.spec_from_file_location("validate", ROOT / "scripts" / "validate.py")
        validate = importlib.util.module_from_spec(spec_v)
        spec_v.loader.exec_module(validate)
        self.assertEqual(validate.main(), 0)


if __name__ == "__main__":
    unittest.main()
