"""Warren Flet Desktop UI package (Attila workspace, v001)."""

from __future__ import annotations

from ._paths import ensure_attila_on_path

ensure_attila_on_path()

from .app import main
from .state import AppState
from .theme import DARK_THEME, LIGHT_THEME, WarrenTheme, get_theme

__all__ = [
    "AppState",
    "DARK_THEME",
    "LIGHT_THEME",
    "WarrenTheme",
    "get_theme",
    "main",
]
