"""Offline packaging & manifest verification for Attila/UI_integration/app."""

from __future__ import annotations

import re
import sys
import tomllib
import unittest
from pathlib import Path

import flet as ft

APP_ROOT = Path(__file__).resolve().parent.parent


class TestAndroidPackaging(unittest.TestCase):
    def test_app_pyproject_declares_all_three_extensions_and_min_sdk_28(self) -> None:
        cfg = tomllib.loads((APP_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        deps = cfg["project"]["dependencies"]
        dev_pkgs = cfg["tool"]["flet"]["dev_packages"]
        perms = cfg["tool"]["flet"]["android"]["permission"]

        self.assertEqual(cfg["tool"]["flet"]["android"]["min_sdk_version"], 28)
        self.assertIn("extensions", cfg["tool"]["flet"]["app"]["exclude"])
        self.assertIn("tests", cfg["tool"]["flet"]["app"]["exclude"])

        for pkg in ("warren-device-calendar", "warren-health-connect", "warren-finance-notifications"):
            self.assertIn(pkg, deps)
            self.assertIn(pkg, dev_pkgs)
            ext_dir = APP_ROOT / dev_pkgs[pkg]
            self.assertTrue((ext_dir / "pyproject.toml").is_file(), f"Missing pyproject.toml in {ext_dir}")
            ext_cfg = tomllib.loads((ext_dir / "pyproject.toml").read_text(encoding="utf-8"))
            self.assertEqual(ext_cfg["project"]["name"], pkg)
            # Ensure no pinned tzdata== clash
            for dep in ext_cfg["project"]["dependencies"]:
                self.assertFalse(dep.startswith("tzdata=="), f"Pinned tzdata found in {pkg}: {dep}")

        for required_perm in (
            "android.permission.CAMERA",
            "android.permission.ACCESS_COARSE_LOCATION",
            "android.permission.INTERNET",
            "android.permission.READ_CALENDAR",
        ):
            self.assertTrue(perms.get(required_perm), f"Missing permission {required_perm}")

    def test_all_plugin_min_sdk_values_are_at_or_below_app_min_sdk(self) -> None:
        app_cfg = tomllib.loads((APP_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        app_min_sdk = int(app_cfg["tool"]["flet"]["android"]["min_sdk_version"])

        gradle_files = list((APP_ROOT / "extensions").rglob("build.gradle.kts"))
        self.assertEqual(len(gradle_files), 3)
        for gf in gradle_files:
            text = gf.read_text(encoding="utf-8")
            match = re.search(r"minSdk\s*=\s*(\d+)", text)
            self.assertIsNotNone(match, f"No minSdk declaration in {gf}")
            plugin_min = int(match.group(1))
            self.assertLessEqual(
                plugin_min,
                app_min_sdk,
                f"Plugin {gf} minSdk={plugin_min} exceeds app min_sdk_version={app_min_sdk}",
            )

    def test_extension_python_services_import_as_flet_services(self) -> None:
        ext_src_dirs = [
            APP_ROOT / "extensions" / "warren_device_calendar" / "src",
            APP_ROOT / "extensions" / "warren_health_connect" / "src",
            APP_ROOT / "extensions" / "warren_finance_notifications" / "src",
        ]
        added: list[str] = []
        for d in ext_src_dirs:
            s = str(d)
            if s not in sys.path:
                sys.path.insert(0, s)
                added.append(s)
        try:
            from warren_device_calendar import DeviceCalendar
            from warren_finance_notifications import FinanceNotifications
            from warren_health_connect import HealthConnect

            for cls in (DeviceCalendar, HealthConnect, FinanceNotifications):
                self.assertTrue(issubclass(cls, ft.Service), f"{cls} must subclass ft.Service")
        finally:
            for s in added:
                if s in sys.path:
                    sys.path.remove(s)

    def test_launcher_icon_uses_the_readme_logo(self) -> None:
        launcher_icon = APP_ROOT / "assets" / "icon.png"
        readme_logo = APP_ROOT.parents[1] / "docs" / "assets" / "warren-logo.png"
        self.assertEqual(launcher_icon.read_bytes(), readme_logo.read_bytes())


if __name__ == "__main__":
    unittest.main()
