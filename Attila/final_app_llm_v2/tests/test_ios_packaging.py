"""Offline iOS packaging and platform-helper checks."""

from __future__ import annotations

import tempfile
import tomllib
import unittest
from pathlib import Path
from types import SimpleNamespace

from platform_support import materialize_picked_file, resolve_storage_root

APP_ROOT = Path(__file__).resolve().parent.parent


class TestIosPackaging(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = tomllib.loads((APP_ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["flet"]

    def test_info_plist_usage_strings(self) -> None:
        info = self.cfg["ios"]["info"]
        for key in (
            "NSCameraUsageDescription", "NSPhotoLibraryUsageDescription", "NSLocationWhenInUseUsageDescription",
            "NSCalendarsFullAccessUsageDescription", "NSCalendarsUsageDescription",
            "NSHealthShareUsageDescription", "NSHealthUpdateUsageDescription",
        ):
            self.assertTrue(info.get(key, "").strip(), key)

    def test_healthkit_entitlements(self) -> None:
        ent = self.cfg["ios"]["entitlement"]
        self.assertIs(ent["com.apple.developer.healthkit"], True)
        self.assertEqual(ent["com.apple.developer.healthkit.access"], [])

    def test_ios_bundle_id_is_explicit(self) -> None:
        # Without it flet-cli derives com.warren.warren-android from the [project] name.
        self.assertEqual(self.cfg["ios"]["bundle_id"], "com.warren.warren")

    def test_android_config_untouched(self) -> None:
        self.assertEqual(self.cfg["android"]["min_sdk_version"], 28)

    def test_ios_uses_app_private_storage_not_bundle(self) -> None:
        fallback = Path("/bundle/output")
        for env, support, expected in (
            ("/data/env", "/data/support", Path("/data/env")),
            (None, "/data/support", Path("/data/support")),
        ):
            self.assertEqual(
                resolve_storage_root(native_mobile=True, env_dir=env, support_dir=support, fallback=fallback), expected,
            )
        self.assertEqual(
            resolve_storage_root(native_mobile=False, env_dir="/x", support_dir="/y", fallback=fallback), fallback,
        )

    def test_picked_file_prefers_path_then_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path, temp = materialize_picked_file(SimpleNamespace(path="/a/b.csv", bytes=None), Path(tmp))
            self.assertEqual((path, temp), (Path("/a/b.csv"), False))
            path, temp = materialize_picked_file(SimpleNamespace(path=None, bytes=b"x", name="s.csv"), Path(tmp) / "tmp")
            self.assertTrue(temp)
            self.assertEqual(path.read_bytes(), b"x")
            self.assertEqual(path.suffix, ".csv")
            self.assertEqual(materialize_picked_file(SimpleNamespace(path=None, bytes=None), Path(tmp)), (None, False))


if __name__ == "__main__":
    unittest.main()
