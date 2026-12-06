"""Single place for platform checks (Android, iOS, desktop).

The app was Android-first. iOS uses the same Flet UI, so most "phone only"
features (camera, device calendar, on-device health data, app-private storage)
apply to both. Use these helpers instead of comparing ``page.platform`` inline.
"""

from __future__ import annotations

from pathlib import Path

import flet as ft


def is_android(page: ft.Page) -> bool:
    return page.platform == ft.PagePlatform.ANDROID


def is_ios(page: ft.Page) -> bool:
    return page.platform == ft.PagePlatform.IOS


def is_native_mobile(page: ft.Page) -> bool:
    """True on the packaged phone apps (Android or iOS), False on desktop/web."""
    return is_android(page) or is_ios(page)


def health_provider_name(*, ios: bool) -> str:
    """User-facing name of the on-device health data source."""
    return "Apple Health" if ios else "Health Connect"


def resolve_storage_root(*, native_mobile: bool, env_dir: str | None, support_dir: str | None, fallback: Path) -> Path:
    """App-private data root: phones use the sandbox (never the read-only app bundle)."""
    if native_mobile:
        chosen = (env_dir or "").strip() or (support_dir or "").strip()
        if chosen:
            return Path(chosen)
    return fallback


def materialize_picked_file(picked, tmp_dir: Path) -> tuple[Path | None, bool]:
    """Return a readable path for a FilePicker result.

    Uses ``picked.path`` when present. Otherwise writes ``picked.bytes`` to a
    temp file under ``tmp_dir``. Returns ``(path, is_temp)``; ``(None, False)``
    when the file has neither.
    """
    path = getattr(picked, "path", None)
    if path:
        return Path(path), False
    data = getattr(picked, "bytes", None)
    if not data:
        return None, False
    import uuid

    tmp_dir.mkdir(parents=True, exist_ok=True)
    suffix = Path(getattr(picked, "name", "") or "").suffix
    target = tmp_dir / f"{uuid.uuid4().hex}{suffix}"
    target.write_bytes(data)
    return target, True
