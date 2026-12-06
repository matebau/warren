"""Warren 'Security Print' design system for Flet 1.1.4 (Light & Dark modes)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import flet as ft


CARD_RADIUS = 14
CONTROL_RADIUS = 12


@dataclass(frozen=True, slots=True)
class ThemePalette:
    mode: str  # "light" | "dark"
    paper: str
    paper_tint: str
    ink: str
    ink_muted: str
    line: str
    intaglio: str
    on_intaglio: str
    teal: str
    teal_ink: str
    teal_surface: str
    warning: str
    danger: str
    nav_indicator: str


LIGHT_PALETTE = ThemePalette(
    mode="light",
    paper="#FFFFFF",
    paper_tint="#F4F7FF",
    ink="#0A1A3A",
    ink_muted="#3B4A6B",
    line="#C9D3EE",
    intaglio="#0B2A8A",
    on_intaglio="#FFFFFF",
    teal="#12C9B2",
    teal_ink="#0B6F63",
    teal_surface="#E6FAF7",
    warning="#D97706",
    danger="#DC2626",
    nav_indicator="#E4ECFF",
)

DARK_PALETTE = ThemePalette(
    mode="dark",
    paper="#101725",
    paper_tint="#182235",
    ink="#F1F4FA",
    ink_muted="#AEBBD0",
    line="#304059",
    intaglio="#8EAEF5",
    on_intaglio="#101B32",
    teal="#2DD4BF",
    teal_ink="#5EEAD4",
    teal_surface="#102C30",
    warning="#F59E0B",
    danger="#F87171",
    nav_indicator="#1E2F57",
)


def palette_for(mode: str) -> ThemePalette:
    return DARK_PALETTE if str(mode).lower() == "dark" else LIGHT_PALETTE


def logo_path() -> str | None:
    candidate = Path(__file__).resolve().parent / "assets" / "warren-logo.png"
    return str(candidate) if candidate.is_file() else None


def safe_expand(value: bool | int | None) -> bool | int | None:
    """Normalize falsy expand to None (Flet 1.1.4 crashes on expand=False inside Wrap)."""
    return value if value else None


def apply_page_theme(page: ft.Page, mode: str) -> ThemePalette:
    pal = palette_for(mode)
    page.theme_mode = ft.ThemeMode.DARK if pal.mode == "dark" else ft.ThemeMode.LIGHT
    page.bgcolor = pal.paper
    page.theme = _material_theme(LIGHT_PALETTE)
    page.dark_theme = _material_theme(DARK_PALETTE)
    return pal


def _material_theme(pal: ThemePalette) -> ft.Theme:
    return ft.Theme(
        color_scheme_seed=pal.intaglio,
        color_scheme=ft.ColorScheme(
            primary=pal.intaglio,
            on_primary=pal.on_intaglio,
            primary_container=pal.nav_indicator,
            on_primary_container=pal.ink,
            secondary_container=pal.nav_indicator,
            on_secondary_container=pal.ink,
            surface=pal.paper,
            surface_container_low=pal.paper_tint,
            surface_container=pal.paper_tint,
            surface_container_high=pal.paper_tint,
            surface_container_highest=pal.nav_indicator,
            on_surface=pal.ink,
            on_surface_variant=pal.ink_muted,
            outline=pal.ink_muted,
            outline_variant=pal.line,
            error=pal.danger,
        ),
        use_material3=True,
    )


def build_brand_title(section_label: str, pal: ThemePalette) -> ft.Row:
    branded = not section_label or section_label == "Home"
    items: list[ft.Control] = []
    if branded and (icon_file := logo_path()):
        items.append(ft.Image(src=icon_file, width=24, height=24, border_radius=6))
    items.append(
        ft.Text(
            "Warren" if branded else section_label,
            size=19,
            weight=ft.FontWeight.W_700,
            color=pal.ink,
        )
    )
    return ft.Row(items, spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER, tight=True)


def build_card(
    content: ft.Control,
    pal: ThemePalette,
    *,
    padding: int = 16,
    radius: int = CARD_RADIUS,
    tinted: bool = True,
    expand: bool | int | None = None,
) -> ft.Container:
    return ft.Container(
        content=content,
        bgcolor=pal.paper_tint if tinted else pal.paper,
        border=ft.Border.all(1, pal.line),
        border_radius=radius,
        padding=padding,
        expand=safe_expand(expand),
    )


def build_pill_button(
    label: str,
    pal: ThemePalette,
    *,
    on_click=None,
    icon: str | None = None,
    variant: str = "primary",  # "primary" | "outline" | "subtle"
    height: int = 44,
    expand: bool | int | None = None,
    visible: bool = True,
) -> ft.Control:
    norm_expand = safe_expand(expand)
    style = button_style(pal, variant)
    if variant == "outline":
        return ft.OutlinedButton(
            label,
            icon=icon,
            on_click=on_click,
            height=height,
            expand=norm_expand,
            visible=visible,
            style=style,
        )
    if variant == "subtle":
        return ft.TextButton(
            label,
            icon=icon,
            on_click=on_click,
            expand=norm_expand,
            visible=visible,
            style=style,
        )
    return ft.FilledButton(
        label,
        icon=icon,
        on_click=on_click,
        height=height,
        expand=norm_expand,
        visible=visible,
        style=style,
    )


def button_style(pal: ThemePalette, variant: str) -> ft.ButtonStyle:
    shape = ft.RoundedRectangleBorder(radius=CONTROL_RADIUS)
    if variant == "outline":
        return ft.ButtonStyle(color=pal.ink, side=ft.BorderSide(1, pal.line), shape=shape)
    if variant == "subtle":
        return ft.ButtonStyle(color=pal.intaglio, shape=shape)
    return ft.ButtonStyle(bgcolor=pal.intaglio, color=pal.on_intaglio, shape=shape)
