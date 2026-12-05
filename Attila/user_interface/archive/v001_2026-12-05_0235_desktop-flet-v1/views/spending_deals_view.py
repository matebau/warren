"""Spending & Deals view — Receipt log + indicative text-only Arfigyelo deals."""

from __future__ import annotations

from typing import Callable
import flet as ft

from ..state import AppState
from ..theme import build_badge, build_card, build_section_title


def build_spending_deals_view(
    state: AppState,
    refresh_cb: Callable[[], None],
) -> ft.Control:
    """Build the Spending & Deals Flet control tree."""
    t = state.theme

    def _toggle_receipt_notice(_e: ft.ControlEvent) -> None:
        state.show_receipt_plugin_notice = not state.show_receipt_plugin_notice
        refresh_cb()

    scan_button = ft.FilledButton(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.UPLOAD_FILE, size=16),
                ft.Text("Import / Scan Receipt", size=12.5, weight=ft.FontWeight.W_700),
            ],
            spacing=6,
            tight=True,
        ),
        on_click=_toggle_receipt_notice,
        style=ft.ButtonStyle(
            bgcolor=t.navy if not t.is_dark else t.blue_primary,
            color="#FFFFFF" if not t.is_dark else "#081126",
        ),
    )

    header = build_section_title(
        title="Spending & Indicative Deals",
        subtitle="Track impulse-risk spending alongside text-only indicative Árfigyelő swaps & walking routes.",
        theme=t,
        trailing=scan_button,
    )

    top_controls: list[ft.Control] = [header]

    if state.show_receipt_plugin_notice:
        top_controls.append(
            ft.Container(
                content=ft.Row(
                    [
                        ft.Icon(ft.Icons.INSIGHTS, color=t.blue_primary, size=22),
                        ft.Column(
                            [
                                ft.Text(
                                    "Receipt OCR / eNyugta Plug-In Socket Ready",
                                    size=13,
                                    weight=ft.FontWeight.W_700,
                                    color=t.text_primary,
                                ),
                                ft.Text(
                                    "Drop your teammate's receipt scanner module into adapters/receipts_adapter.py "
                                    "(see Tutorials for Attila/how_to_integrate_teammate_py_files.txt). "
                                    "Currently displaying 60-day mock_sheets/spending_log.csv.",
                                    size=12,
                                    color=t.text_secondary,
                                ),
                            ],
                            spacing=2,
                            expand=True,
                        ),
                        ft.OutlinedButton(
                            content=ft.Text("Dismiss", size=11.5),
                            on_click=_toggle_receipt_notice,
                        ),
                    ],
                    spacing=12,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                bgcolor=t.chip_bg,
                border=ft.Border.all(1, t.blue_primary),
                border_radius=ft.BorderRadius.all(12),
                padding=ft.Padding.all(14),
            )
        )

    # Left panel: Spending filter + recent spending list with impulse-risk badges
    categories = ["all", "groceries", "treats", "delivery", "coffee", "transport"]

    def _set_cat(cat: str) -> Callable[[ft.ControlEvent], None]:
        def _handler(_e: ft.ControlEvent) -> None:
            state.spending_category_filter = cat
            refresh_cb()

        return _handler

    cat_buttons = [
        (
            ft.FilledButton(
                content=ft.Text(cat.capitalize(), size=11.5, weight=ft.FontWeight.W_700),
                on_click=_set_cat(cat),
                style=ft.ButtonStyle(
                    bgcolor=t.navy if not t.is_dark else t.blue_primary,
                    color="#FFFFFF" if not t.is_dark else "#081126",
                ),
            )
            if state.spending_category_filter == cat
            else ft.OutlinedButton(
                content=ft.Text(cat.capitalize(), size=11.5, color=t.text_secondary),
                on_click=_set_cat(cat),
            )
        )
        for cat in categories
    ]

    filtered_entries = [
        e
        for e in reversed(state.spending_entries)
        if state.spending_category_filter == "all"
        or e.category.lower() == state.spending_category_filter
    ]

    spending_rows: list[ft.Control] = []
    for entry in filtered_entries[:25]:
        is_imp = state.receipts_adapter.is_impulse(entry)
        spending_rows.append(
            ft.Container(
                content=ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Row(
                                    [
                                        ft.Text(
                                            entry.merchant,
                                            size=13,
                                            weight=ft.FontWeight.W_700,
                                            color=t.text_primary,
                                        ),
                                        build_badge(
                                            entry.category.upper(),
                                            bgcolor=t.surface_alt,
                                            text_color=t.text_secondary,
                                        ),
                                        *(
                                            [
                                                build_badge(
                                                    "IMPULSE RISK",
                                                    bgcolor=t.danger_bg,
                                                    text_color=t.stress_high,
                                                )
                                            ]
                                            if is_imp
                                            else []
                                        ),
                                    ],
                                    spacing=6,
                                    wrap=True,
                                ),
                                ft.Text(
                                    f"{entry.timestamp.strftime('%Y-%m-%d %H:%M')} · {entry.notes or 'Logged receipt'}",
                                    size=11.5,
                                    color=t.text_muted,
                                ),
                            ],
                            spacing=3,
                            expand=True,
                        ),
                        ft.Text(
                            f"{entry.amount_huf:,} Ft",
                            size=14,
                            weight=ft.FontWeight.W_800,
                            color=t.stress_high if is_imp else t.text_primary,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                bgcolor=t.bg if not t.is_dark else t.surface_alt,
                border=ft.Border.all(1, t.border),
                border_radius=ft.BorderRadius.all(10),
                padding=ft.Padding.symmetric(horizontal=12, vertical=10),
            )
        )

    spending_panel = build_card(
        ft.Column(
            [
                ft.Row(
                    [
                        ft.Text(
                            f"Recent Spending ({len(filtered_entries)} entries)",
                            size=15,
                            weight=ft.FontWeight.W_700,
                            color=t.text_primary,
                        ),
                        ft.Text(
                            f"Sum: {sum(e.amount_huf for e in filtered_entries):,} Ft",
                            size=13,
                            weight=ft.FontWeight.W_700,
                            color=t.blue_primary,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Row(cat_buttons, wrap=True, spacing=6),
                ft.Column(spending_rows, spacing=8),
            ],
            spacing=12,
        ),
        theme=t,
        expand=3,
    )

    # Right panel: Arfigyelo indicative deals (STRICTLY TEXT-ONLY, zero scraped images/logos!)
    route_options = ["all", "fastest", "optimal", "cheapest"]

    def _set_route(opt: str) -> Callable[[ft.ControlEvent], None]:
        def _handler(_e: ft.ControlEvent) -> None:
            state.deal_route_filter = opt
            refresh_cb()

        return _handler

    route_buttons = [
        (
            ft.FilledButton(
                content=ft.Text(opt.capitalize(), size=11.5, weight=ft.FontWeight.W_700),
                on_click=_set_route(opt),
                style=ft.ButtonStyle(
                    bgcolor=t.lime,
                    color=t.lime_text,
                ),
            )
            if state.deal_route_filter == opt
            else ft.OutlinedButton(
                content=ft.Text(opt.capitalize(), size=11.5, color=t.text_secondary),
                on_click=_set_route(opt),
            )
        )
        for opt in route_options
    ]

    filtered_deals = [
        r
        for r in state.deal_routes
        if state.deal_route_filter == "all" or r.route_option == state.deal_route_filter
    ]

    deal_cards: list[ft.Control] = []
    for info in filtered_deals:
        d = info.deal
        route_badge_color = (
            t.lime
            if info.route_option == "optimal"
            else (t.blue_primary if info.route_option == "fastest" else t.stress_low)
        )
        route_text_color = t.lime_text if info.route_option == "optimal" else "#FFFFFF"

        deal_cards.append(
            build_card(
                ft.Column(
                    [
                        ft.Row(
                            [
                                build_badge(
                                    info.route_option.upper(),
                                    bgcolor=route_badge_color,
                                    text_color=route_text_color,
                                ),
                                build_badge(
                                    f"SAVE {info.savings_huf:,} Ft",
                                    bgcolor=t.success_bg,
                                    text_color=t.stress_low,
                                ),
                                ft.Text(
                                    f"+{info.extra_walk_m}m walk",
                                    size=11.5,
                                    color=t.text_muted,
                                ),
                            ],
                            spacing=6,
                            wrap=True,
                        ),
                        ft.Text(
                            d.item_name,
                            size=13.5,
                            weight=ft.FontWeight.W_700,
                            color=t.text_primary,
                        ),
                        ft.Row(
                            [
                                ft.Text(
                                    f"{d.store}: {d.price_huf:,} Ft",
                                    size=13,
                                    weight=ft.FontWeight.W_800,
                                    color=t.blue_primary,
                                ),
                                ft.Text(
                                    f"vs {info.usual_store} {d.original_price_huf or d.price_huf:,} Ft",
                                    size=12,
                                    color=t.text_muted,
                                ),
                            ],
                            spacing=8,
                        ),
                        ft.Text(info.note, size=11.5, color=t.text_secondary),
                    ],
                    spacing=5,
                ),
                theme=t,
                padding=14,
                bgcolor=t.bg if not t.is_dark else t.surface_alt,
            )
        )

    deals_panel = build_card(
        ft.Column(
            [
                ft.Row(
                    [
                        ft.Icon(ft.Icons.LOCAL_OFFER, color=t.blue_primary, size=20),
                        ft.Text(
                            "Árfigyelő Indicative Deals & Routes",
                            size=15,
                            weight=ft.FontWeight.W_700,
                            color=t.text_primary,
                        ),
                    ],
                    spacing=8,
                ),
                ft.Text(
                    "Indicative prices only (text-only display; no scraped retailer logos or product images).",
                    size=11.5,
                    color=t.text_muted,
                ),
                ft.Row(route_buttons, wrap=True, spacing=6),
                ft.Column(deal_cards, spacing=10),
            ],
            spacing=10,
        ),
        theme=t,
        expand=2,
    )

    top_controls.append(
        ft.Row(
            [spending_panel, deals_panel],
            spacing=16,
            vertical_alignment=ft.CrossAxisAlignment.START,
        )
    )

    return ft.Column(
        top_controls,
        spacing=16,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
