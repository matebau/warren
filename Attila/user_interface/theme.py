"""Warren Brand Theme (Light & Dark modes) for Flet 1.1.4 (v004).

Aligned to ``Attila/user_interface/materials/warren_brand_preview.jpg`` and
``BRAND_GUIDE.md``:
- Pure crisp White canvas (``#FFFFFF``) with subtle ``#F7F9FD`` card tint and
  crisp ``#E2E8F5`` 1px hairline borders in Light Mode.
- Clean Midnight Navy (``#070F26``) canvas with ``#0F1C3A`` cards and
  ``#1E325C`` hairlines in Dark Mode.
- Primary Deep Navy: ``#0B1B4A``
- Electric Blue: ``#1366FF`` / ``#29A8FF`` (``#38BDF8`` in Dark Mode)
- Signature Neon Lime Highlight: ``#C8FF3D``
- Pill-shaped Deep Navy primary buttons and Navy-outlined secondary buttons.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable
import flet as ft

from ._paths import get_materials_dir


@dataclass(frozen=True)
class WarrenTheme:
    """Color palette and styling tokens for Warren's Flet UI."""

    mode: str  # "light" | "dark"
    bg: str
    surface: str
    surface_alt: str
    rail_bg: str
    border: str
    text_primary: str
    text_secondary: str
    text_muted: str
    navy: str
    blue_primary: str
    blue_bright: str
    lime: str
    lime_text: str
    lime_soft: str
    stress_low: str
    stress_moderate: str
    stress_high: str
    stress_critical: str
    stress_band_high: str
    stress_band_mod: str
    chart_grid: str
    chart_axis: str
    chart_bar_normal: str
    chart_bar_impulse: str
    chip_bg: str
    danger_bg: str
    warning_bg: str
    success_bg: str

    @property
    def is_dark(self) -> bool:
        return self.mode == "dark"

    def stress_color(self, level: str) -> str:
        mapping = {
            "low": self.stress_low,
            "moderate": self.stress_moderate,
            "high": self.stress_high,
            "critical": self.stress_critical,
        }
        return mapping.get(level.lower(), self.stress_low)


LIGHT_THEME = WarrenTheme(
    mode="light",
    bg="#FFFFFF",
    surface="#F7F9FD",
    surface_alt="#EEF3FA",
    rail_bg="#FAFBFD",
    border="#E2E8F5",
    text_primary="#0B1B4A",
    text_secondary="#33456D",
    text_muted="#5A6B8A",
    navy="#0B1B4A",
    blue_primary="#1366FF",
    blue_bright="#29A8FF",
    lime="#C8FF3D",
    lime_text="#0B1B4A",
    lime_soft="#F1FDDC",
    stress_low="#10B981",
    stress_moderate="#F59E0B",
    stress_high="#EF4444",
    stress_critical="#DC2626",
    stress_band_high="rgba(239, 68, 68, 0.14)",
    stress_band_mod="rgba(245, 158, 11, 0.12)",
    chart_grid="#E2E8F5",
    chart_axis="#64748B",
    chart_bar_normal="#0B1B4A",
    chart_bar_impulse="#EF4444",
    chip_bg="#EAF1FF",
    danger_bg="#FEF2F2",
    warning_bg="#FFFBEB",
    success_bg="#ECFDF5",
)


DARK_THEME = WarrenTheme(
    mode="dark",
    bg="#070F26",
    surface="#0F1C3A",
    surface_alt="#16274D",
    rail_bg="#0A1430",
    border="#1E325C",
    text_primary="#EBF2FF",
    text_secondary="#B8CBEB",
    text_muted="#7E97C2",
    navy="#0B1B4A",
    blue_primary="#38BDF8",
    blue_bright="#60A5FA",
    lime="#C8FF3D",
    lime_text="#070F26",
    lime_soft="#182E26",
    stress_low="#34D399",
    stress_moderate="#FBBF24",
    stress_high="#F87171",
    stress_critical="#EF4444",
    stress_band_high="rgba(248, 113, 113, 0.18)",
    stress_band_mod="rgba(251, 191, 36, 0.14)",
    chart_grid="#1E325C",
    chart_axis="#93AEDB",
    chart_bar_normal="#38BDF8",
    chart_bar_impulse="#C8FF3D",
    chip_bg="#162B54",
    danger_bg="#2B1420",
    warning_bg="#2B2112",
    success_bg="#0F2922",
)


def get_theme(mode: str) -> WarrenTheme:
    """Return ``DARK_THEME`` for ``'dark'``, else ``LIGHT_THEME``."""
    return DARK_THEME if str(mode).lower() == "dark" else LIGHT_THEME


def build_card(
    content: ft.Control,
    theme: WarrenTheme,
    padding: int = 18,
    bgcolor: str | None = None,
    border_color: str | None = None,
    expand: bool | int | None = None,
    width: int | float | None = None,
    height: int | float | None = None,
) -> ft.Container:
    """Consistent Warren rounded card container with crisp 1px hairline border."""
    return ft.Container(
        content=content,
        bgcolor=bgcolor or theme.surface,
        border=ft.Border.all(1, border_color or theme.border),
        border_radius=ft.BorderRadius.all(16),
        padding=ft.Padding.all(padding),
        expand=expand if expand else None,
        width=width,
        height=height,
    )


def build_pill_button(
    label: str,
    active: bool,
    on_click: Callable[[ft.ControlEvent], None],
    theme: WarrenTheme,
    icon: ft.IconData | None = None,
    expand: bool | int | None = None,
    font_size: float = 12,
    use_lime_active: bool = False,
) -> ft.Control:
    """Webpage-aligned pill-shaped primary (Deep Navy) or outlined secondary button."""
    items: list[ft.Control] = []
    if icon is not None:
        items.append(ft.Icon(icon, size=15))
    items.append(
        ft.Text(
            label,
            size=font_size,
            weight=ft.FontWeight.W_700 if active else ft.FontWeight.W_600,
        )
    )
    content: ft.Control = (
        ft.Row(items, spacing=5, tight=True)
        if icon is not None
        else items[0]
    )

    resolved_expand = expand if expand else None
    pill_shape = ft.RoundedRectangleBorder(radius=999)
    if active:
        if use_lime_active:
            bg = theme.lime
            fg = theme.lime_text
        else:
            bg = theme.navy if not theme.is_dark else theme.blue_primary
            fg = "#FFFFFF" if not theme.is_dark else "#070F26"
        return ft.FilledButton(
            content=content,
            on_click=on_click,
            expand=resolved_expand,
            style=ft.ButtonStyle(
                bgcolor=bg,
                color=fg,
                shape=pill_shape,
            ),
        )

    outline_color = theme.navy if not theme.is_dark else theme.border
    return ft.OutlinedButton(
        content=content,
        on_click=on_click,
        expand=resolved_expand,
        style=ft.ButtonStyle(
            color=theme.text_primary if not theme.is_dark else theme.text_secondary,
            shape=pill_shape,
            side=ft.BorderSide(1.2, outline_color),
        ),
    )


def build_badge(
    label: str,
    bgcolor: str,
    text_color: str,
    icon: ft.IconData | None = None,
) -> ft.Container:
    """Compact pill badge for status, stress level, or Neon-Lime callouts."""
    items: list[ft.Control] = []
    if icon is not None:
        items.append(ft.Icon(icon, size=14, color=text_color))
    items.append(
        ft.Text(
            label,
            size=11,
            weight=ft.FontWeight.W_600,
            color=text_color,
        )
    )
    return ft.Container(
        content=ft.Row(items, spacing=5, tight=True),
        bgcolor=bgcolor,
        border_radius=ft.BorderRadius.all(999),
        padding=ft.Padding.symmetric(horizontal=10, vertical=4),
    )


def get_brand_logo_path() -> Path | None:
    """Return official ``warren-logo.png`` if present, else ``warren_logo_extracted.png``."""
    materials = get_materials_dir()
    for name in ("warren-logo.png", "warren_logo_extracted.png"):
        candidate = materials / name
        if candidate.exists():
            return candidate
    return None


def build_brand_logo(size: int = 34) -> ft.Control:
    """Render the exact Warren blue rounded-square 'W' icon from ``materials/``."""
    logo_path = get_brand_logo_path()
    radius = max(6, int(round(size * 0.22)))
    if logo_path is not None:
        return ft.Image(
            src=str(logo_path),
            width=size,
            height=size,
            fit=ft.BoxFit.CONTAIN,
            border_radius=ft.BorderRadius.all(radius),
        )
    return ft.Container(
        content=ft.Text(
            "W",
            size=max(14, int(round(size * 0.52))),
            weight=ft.FontWeight.W_900,
            color="#FFFFFF",
        ),
        width=size,
        height=size,
        alignment=ft.Alignment.CENTER,
        border_radius=ft.BorderRadius.all(radius),
        gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=["#1366FF", "#29A8FF"],
        ),
    )


def build_section_title(
    title: str,
    subtitle: str,
    theme: WarrenTheme,
    trailing: ft.Control | None = None,
    compact: bool = False,
) -> ft.Control:
    """Standard view header row (adapts cleanly for Phone & Laptop modes)."""
    in_row = (trailing is not None) and (not compact)
    left = ft.Column(
        [
            ft.Text(
                title,
                size=19 if compact else 22,
                weight=ft.FontWeight.W_800,
                color=theme.text_primary,
            ),
            ft.Text(subtitle, size=12 if compact else 13, color=theme.text_muted),
        ],
        spacing=2,
        expand=True if in_row else None,
    )
    if trailing is None:
        return left
    if compact:
        return ft.Column(
            [left, trailing],
            spacing=8,
            horizontal_alignment=ft.CrossAxisAlignment.START,
        )
    return ft.Row(
        [left, trailing],
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
