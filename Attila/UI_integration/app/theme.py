"""Warren 'Security Print' design system for Flet 1.1.4 (Light & Dark modes)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import flet as ft


@dataclass(frozen=True, slots=True)
class ThemePalette:
    mode: str  # "light" | "dark"
    paper: str
    paper_tint: str
    ink: str
    ink_muted: str
    line: str
    intaglio: str
    intaglio_deep: str
    on_intaglio: str
    teal: str
    teal_ink: str
    teal_surface: str
    lime: str
    lime_ink: str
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
    intaglio_deep="#071D63",
    on_intaglio="#FFFFFF",
    teal="#12C9B2",
    teal_ink="#0B6F63",
    teal_surface="#E6FAF7",
    lime="#C8F35A",
    lime_ink="#0A1A3A",
    warning="#D97706",
    danger="#DC2626",
    nav_indicator="#E4ECFF",
)

DARK_PALETTE = ThemePalette(
    mode="dark",
    paper="#0A1020",
    paper_tint="#131E38",
    ink="#F4F7FF",
    ink_muted="#9DB0D6",
    line="#253761",
    intaglio="#3B82F6",
    intaglio_deep="#0B2A8A",
    on_intaglio="#FFFFFF",
    teal="#2DD4BF",
    teal_ink="#5EEAD4",
    teal_surface="#102C30",
    lime="#C8F35A",
    lime_ink="#0A1A3A",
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
    page.theme = ft.Theme(
        color_scheme_seed=LIGHT_PALETTE.intaglio,
        use_material3=True,
    )
    page.dark_theme = ft.Theme(
        color_scheme_seed=DARK_PALETTE.intaglio,
        use_material3=True,
    )
    return pal


def build_brand_title(section_label: str, pal: ThemePalette) -> ft.Row:
    items: list[ft.Control] = []
    icon_file = logo_path()
    if icon_file:
        items.append(ft.Image(src=icon_file, width=26, height=26, border_radius=6))
    items.append(
        ft.Text(
            "WARREN",
            size=15,
            weight=ft.FontWeight.W_800,
            color=pal.ink,
        )
    )
    if section_label and section_label.lower() != "home":
        items.append(
            ft.Container(
                bgcolor=pal.paper_tint,
                border=ft.Border.all(1, pal.line),
                border_radius=999,
                padding=ft.Padding.symmetric(horizontal=10, vertical=3),
                content=ft.Text(section_label, size=12, weight=ft.FontWeight.W_600, color=pal.ink_muted),
            )
        )
    return ft.Row(items, spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER, tight=True)


def build_badge(
    text: str,
    pal: ThemePalette,
    *,
    tone: str = "lime",
) -> ft.Container:
    if tone == "lime":
        bg, fg, border = pal.lime, pal.lime_ink, None
    elif tone == "teal":
        bg, fg, border = pal.teal_surface, pal.teal_ink, ft.Border.all(1, pal.teal)
    elif tone == "intaglio":
        bg, fg, border = pal.intaglio, pal.on_intaglio, None
    else:
        bg, fg, border = pal.paper, pal.ink_muted, ft.Border.all(1, pal.line)
    return ft.Container(
        bgcolor=bg,
        border=border,
        border_radius=999,
        padding=ft.Padding.symmetric(horizontal=10, vertical=3),
        content=ft.Text(text, size=11, weight=ft.FontWeight.W_700, color=fg),
    )


def build_card(
    content: ft.Control,
    pal: ThemePalette,
    *,
    padding: int = 16,
    radius: int = 18,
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


def build_hero_card(
    content: ft.Control,
    pal: ThemePalette,
    *,
    padding: int = 20,
    radius: int = 20,
) -> ft.Container:
    bg = pal.intaglio_deep if pal.mode == "dark" else pal.intaglio
    border = ft.Border.all(1, pal.intaglio) if pal.mode == "dark" else None
    return ft.Container(
        content=content,
        bgcolor=bg,
        border=border,
        border_radius=radius,
        padding=padding,
    )


def build_pill_button(
    label: str,
    pal: ThemePalette,
    *,
    on_click=None,
    icon: str | None = None,
    variant: str = "primary",  # "primary" | "outline" | "lime" | "subtle"
    height: int = 44,
    expand: bool | int | None = None,
    visible: bool = True,
) -> ft.Control:
    norm_expand = safe_expand(expand)
    if variant == "outline":
        return ft.OutlinedButton(
            label,
            icon=icon,
            on_click=on_click,
            height=height,
            expand=norm_expand,
            visible=visible,
            style=ft.ButtonStyle(
                color=pal.intaglio,
                side=ft.BorderSide(1.5, pal.intaglio),
                shape=ft.RoundedRectangleBorder(radius=999),
            ),
        )
    if variant == "lime":
        return ft.FilledButton(
            label,
            icon=icon,
            on_click=on_click,
            height=height,
            expand=norm_expand,
            visible=visible,
            style=ft.ButtonStyle(
                bgcolor=pal.lime,
                color=pal.lime_ink,
                shape=ft.RoundedRectangleBorder(radius=999),
            ),
        )
    if variant == "subtle":
        return ft.TextButton(
            label,
            icon=icon,
            on_click=on_click,
            expand=norm_expand,
            visible=visible,
            style=ft.ButtonStyle(color=pal.intaglio),
        )
    return ft.FilledButton(
        label,
        icon=icon,
        on_click=on_click,
        height=height,
        expand=norm_expand,
        visible=visible,
        style=ft.ButtonStyle(
            bgcolor=pal.intaglio,
            color=pal.on_intaglio,
            shape=ft.RoundedRectangleBorder(radius=999),
        ),
    )


def build_kpi_tile(
    label: str,
    value: str,
    subtext: str,
    pal: ThemePalette,
    *,
    accent: str | None = None,
    on_click=None,
) -> ft.Container:
    return ft.Container(
        expand=True,
        bgcolor=pal.paper_tint,
        border=ft.Border.all(1, pal.line),
        border_radius=16,
        padding=14,
        on_click=on_click,
        content=ft.Column(
            [
                ft.Text(label.upper(), size=10, weight=ft.FontWeight.W_700, color=pal.ink_muted),
                ft.Text(
                    value,
                    size=18,
                    weight=ft.FontWeight.W_800,
                    color=accent or pal.ink,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                ft.Text(
                    subtext,
                    size=11,
                    color=pal.ink_muted,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            spacing=3,
            tight=True,
        ),
    )
