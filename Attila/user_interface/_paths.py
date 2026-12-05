"""Promotion-safe path resolution for Warren's Flet UI.

Works identically whether the UI lives inside:
  - ``Attila/user_interface/checkpoint/``
  - ``Attila/user_interface/`` (after promotion)

Also ensures ``Attila`` (or its parent repo root) is importable on ``sys.path``
so ``Attila.calendar_integration`` and ``Attila.shared`` always resolve cleanly.
"""

from __future__ import annotations

import sys
from pathlib import Path

UI_ROOT: Path = Path(__file__).resolve().parent


def ensure_attila_on_path() -> Path:
    """Ensure the repository root containing ``Attila/`` is on ``sys.path``."""
    for candidate in (UI_ROOT, *UI_ROOT.parents):
        if candidate.name == "Attila":
            repo_root = candidate.parent
            for path_entry in (str(repo_root), str(candidate)):
                if path_entry not in sys.path:
                    sys.path.insert(0, path_entry)
            return candidate
    # Fallback: add parent dirs so relative imports still work
    fallback = UI_ROOT.parent
    if str(fallback) not in sys.path:
        sys.path.insert(0, str(fallback))
    return fallback


def resolve_asset_dir(folder_name: str) -> Path:
    """Resolve ``mock_sheets`` or ``materials`` from current dir or parent dir."""
    direct = UI_ROOT / folder_name
    if direct.exists() and direct.is_dir():
        return direct
    parent_dir = UI_ROOT.parent / folder_name
    if parent_dir.exists() and parent_dir.is_dir():
        return parent_dir
    grandparent_dir = UI_ROOT.parent.parent / folder_name
    if grandparent_dir.exists() and grandparent_dir.is_dir():
        return grandparent_dir
    return direct


def get_mock_sheets_dir() -> Path:
    """Return path to ``mock_sheets/``."""
    return resolve_asset_dir("mock_sheets")


def get_materials_dir() -> Path:
    """Return path to ``materials/``."""
    return resolve_asset_dir("materials")


def get_logo_path() -> Path | None:
    """Return path to Warren logo asset if present."""
    materials = get_materials_dir()
    for name in ("warren_logo_readme.jpg", "warren-logo.png", "warren_brand_preview.jpg"):
        candidate = materials / name
        if candidate.exists():
            return candidate
    return None


def get_local_db_path() -> Path:
    """Return promotion-safe path to ``Attila/user_interface/warren_local.db``."""
    if UI_ROOT.name == "checkpoint":
        return UI_ROOT.parent / "warren_local.db"
    return UI_ROOT / "warren_local.db"
