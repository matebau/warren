"""Spending & Deals view — Receipt log, text-only Árfigyelő deals, & Graphs."""

from __future__ import annotations

from typing import Callable
import flet as ft

from ..charts import build_savings_trend_svg, build_spending_trend_svg
from ..state import AppState
from ..theme import build_badge, build_card, build_section_title


def build_spending_deals_view(
    state: AppState,
    refresh_cb: Callable[[], None],
) -> ft.Control:
    """Build the Spending & Deals view (Summary & List ↔ Graphs)."""
    t = state.theme
    compact = state.is_phone

    def _toggle_receipt_notice(_e: ft.ControlEvent) -> None:
        state.show_receipt_plugin_notice = not state.show_receipt_plugin_notice
        refresh_cb()

    def _set_spending_mode(mode: str) -> Callable[[ft.ControlEvent], None]:
        def _handler(_e: ft.ControlEvent) -> None:
            state.spending_mode = "graphs" if mode == "graphs" else "overview"
            refresh_cb()

        return _handler

    def _pill_btn(
        label: str,
        active: bool,
        on_click: Callable[[ft.ControlEvent], None],
        expand: bool = False,
    ) -> ft.Control:
        if active:
            return ft.FilledButton(
                content=ft.Text(label, size=12, weight=ft.FontWeight.W_700),
                on_click=on_click,
                expand=expand,
                style=ft.ButtonStyle(
                    bgcolor=t.navy if not t.is_dark else t.blue_primary,
                    color="#FFFFFF" if not t.is_dark else "#081126",
                ),
            )
        return ft.OutlinedButton(
            content=ft.Text(label, size=12, color=t.text_secondary),
            on_click=on_click,
            expand=expand,
        )

    scan_button = ft.FilledButton(
        content=ft.Row(
            [
                ft.Icon(ft.Icons.UPLOAD_FILE, size=15),
                ft.Text("Import Receipt", size=12, weight=ft.FontWeight.W_700),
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
        title="Spending & Deals",
        subtitle="Track everyday spending trends, savings, and text-only indicative Árfigyelő swaps.",
        theme=t,
        trailing=scan_button,
        compact=compact,
    )

    mode_switch = ft.Row(
        [
            _pill_btn(
                "Summary & List",
                state.spending_mode == "overview",
                _set_spending_mode("overview"),
                expand=compact,
            ),
            _pill_btn(
                "Graphs",
                state.spending_mode == "graphs",
                _set_spending_mode("graphs"),
                expand=compact,
            ),
        ],
        spacing=8,
    )

    top_controls: list[ft.Control] = [header, mode_switch]

    if state.show_receipt_plugin_notice:
        notice_content: ft.Control = (
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(ft.Icons.INSIGHTS, color=t.blue_primary, size=18),
                            ft.Text(
                                "Receipt OCR Plug-In Ready",
                                size=13,
                                weight=ft.FontWeight.W_700,
                                color=t.text_primary,
                                expand=True,
                            ),
                            ft.OutlinedButton(
                                content=ft.Text("Hide", size=11.5),
                                on_click=_toggle_receipt_notice,
                            ),
                        ],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Text(
                        "Plug a teammate's receipt scanner into adapters/receipts_adapter.py "
                        "(currently showing 60-day mock_sheets/spending_log.csv).",
                        size=11.5,
                        color=t.text_secondary,
                    ),
                ],
                spacing=6,
            )
            if compact
            else ft.Row(
                [
                    ft.Icon(ft.Icons.INSIGHTS, color=t.blue_primary, size=20),
                    ft.Column(
                        [
                            ft.Text(
                                "Receipt OCR / eNyugta Plug-In Socket Ready",
                                size=13,
                                weight=ft.FontWeight.W_700,
                                color=t.text_primary,
                            ),
                            ft.Text(
                                "Plug a teammate's receipt scanner into adapters/receipts_adapter.py "
                                "(currently showing 60-day mock_sheets/spending_log.csv).",
                                size=11.5,
                                color=t.text_secondary,
                            ),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    ft.OutlinedButton(
                        content=ft.Text("Hide", size=11.5),
                        on_click=_toggle_receipt_notice,
                    ),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )
        top_controls.append(
            ft.Container(
                content=notice_content,
                bgcolor=t.chip_bg,
                border=ft.Border.all(1, t.blue_primary),
                border_radius=ft.BorderRadius.all(12),
                padding=ft.Padding.all(12),
            )
        )

    if state.spending_mode == "graphs":
        window_days = state.get_window_days()
        total_saved, brk = state.get_window_savings(window_days)

        def _set_window(days_val: int) -> Callable[[ft.ControlEvent], None]:
            def _handler(_e: ft.ControlEvent) -> None:
                state.window_days = days_val  # type: ignore[assignment]
                refresh_cb()

            return _handler

        window_bar = ft.Row(
            [
                _pill_btn("7d", state.window_days == 7, _set_window(7)),
                _pill_btn("30d", state.window_days == 30, _set_window(30)),
                _pill_btn("60d", state.window_days == 60, _set_window(60)),
            ],
            wrap=True,
            spacing=6,
            run_spacing=6,
        )

        spend_svg = build_spending_trend_svg(window_days, t, compact=compact)
        save_svg = build_savings_trend_svg(
            window_days, state.deals, state.matched_events, t, compact=compact
        )

        spending_chart_header: ft.Control = (
            ft.Column(
                [
                    ft.Text(
                        "Spending Trends & Categories",
                        size=15,
                        weight=ft.FontWeight.W_700,
                        color=t.text_primary,
                    ),
                    window_bar,
                ],
                spacing=8,
            )
            if compact
            else ft.Row(
                [
                    ft.Text(
                        "Spending Trends & Categories",
                        size=15,
                        weight=ft.FontWeight.W_700,
                        color=t.text_primary,
                        expand=True,
                    ),
                    window_bar,
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )

        spending_chart_card = build_card(
            ft.Column(
                [
                    spending_chart_header,
                    ft.Text(
                        "Daily planned vs. unplanned buys alongside category totals.",
                        size=12,
                        color=t.text_muted,
                    ),
                    ft.Container(
                        content=ft.Image(
                            src=spend_svg.encode("utf-8"),
                            height=285 if compact else 320,
                            fit=ft.BoxFit.CONTAIN,
                        ),
                        alignment=ft.Alignment.CENTER,
                    ),
                ],
                spacing=8,
            ),
            theme=t,
            padding=14 if compact else 18,
        )

        savings_chart_card = build_card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(
                                "Money Saved Over Time",
                                size=15,
                                weight=ft.FontWeight.W_700,
                                color=t.text_primary,
                                expand=True,
                            ),
                            build_badge(
                                f"+{total_saved:,} Ft",
                                bgcolor=t.lime,
                                text_color=t.lime_text,
                            ),
                        ],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Text(
                        "Cumulative savings from Árfigyelő swaps, free community plans, and calmer weeks.",
                        size=12,
                        color=t.text_muted,
                    ),
                    ft.Row(
                        [
                            build_badge(
                                f"Deals: +{brk['deals']:,} Ft",
                                bgcolor=t.chip_bg,
                                text_color=t.blue_primary,
                            ),
                            build_badge(
                                f"Free Plans: +{brk['events']:,} Ft",
                                bgcolor=t.success_bg,
                                text_color=t.stress_low,
                            ),
                            build_badge(
                                f"Calm Days: +{brk['habits']:,} Ft",
                                bgcolor=t.surface_alt,
                                text_color=t.text_secondary,
                            ),
                        ],
                        wrap=True,
                        spacing=6,
                        run_spacing=6,
                    ),
                    ft.Container(
                        content=ft.Image(
                            src=save_svg.encode("utf-8"),
                            height=225 if compact else 265,
                            fit=ft.BoxFit.CONTAIN,
                        ),
                        alignment=ft.Alignment.CENTER,
                    ),
                ],
                spacing=8,
            ),
            theme=t,
            padding=14 if compact else 18,
        )

        top_controls.extend([spending_chart_card, savings_chart_card])

    else:
        # SUMMARY & LIST TAB
        categories = ["all", "groceries", "treats", "delivery", "coffee", "transport"]

        def _set_cat(cat: str) -> Callable[[ft.ControlEvent], None]:
            def _handler(_e: ft.ControlEvent) -> None:
                state.spending_category_filter = cat
                refresh_cb()

            return _handler

        cat_buttons = [
            _pill_btn(
                cat.capitalize(),
                state.spending_category_filter == cat,
                _set_cat(cat),
            )
            for cat in categories
        ]

        filtered_entries = [
            e
            for e in reversed(state.spending_entries)
            if state.spending_category_filter == "all"
            or e.category.lower() == state.spending_category_filter
        ]

        max_rows = 15 if compact else 25
        spending_rows: list[ft.Control] = []
        for entry in filtered_entries[:max_rows]:
            is_imp = state.receipts_adapter.is_impulse(entry)
            tx_badges: list[ft.Control] = [
                build_badge(
                    entry.category.upper(),
                    bgcolor=t.surface_alt,
                    text_color=t.text_secondary,
                ),
            ]
            if is_imp:
                tx_badges.append(
                    build_badge(
                        "UNPLANNED",
                        bgcolor=t.warning_bg,
                        text_color=t.stress_moderate,
                    )
                )

            if compact:
                # Mobile-native transaction card: merchant + HUF on line 1, full-width note on line 2, wrap-safe badges below
                tx_content: ft.Control = ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(
                                    entry.merchant,
                                    size=13,
                                    weight=ft.FontWeight.W_700,
                                    color=t.text_primary,
                                    expand=True,
                                ),
                                ft.Text(
                                    f"{entry.amount_huf:,} Ft",
                                    size=13.5,
                                    weight=ft.FontWeight.W_800,
                                    color=t.stress_moderate if is_imp else t.text_primary,
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=8,
                        ),
                        ft.Text(
                            f"{entry.timestamp.strftime('%b %d · %H:%M')} · {entry.notes or 'Logged receipt'}",
                            size=11.5,
                            color=t.text_muted,
                        ),
                        ft.Row(tx_badges, wrap=True, spacing=6, run_spacing=6),
                    ],
                    spacing=5,
                )
            else:
                tx_content = ft.Row(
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
                                        *tx_badges,
                                    ],
                                    spacing=6,
                                    wrap=True,
                                    run_spacing=4,
                                ),
                                ft.Text(
                                    f"{entry.timestamp.strftime('%b %d · %H:%M')} · {entry.notes or 'Logged receipt'}",
                                    size=11.5,
                                    color=t.text_muted,
                                ),
                            ],
                            spacing=3,
                            expand=True,
                        ),
                        ft.Text(
                            f"{entry.amount_huf:,} Ft",
                            size=13.5,
                            weight=ft.FontWeight.W_800,
                            color=t.stress_moderate if is_imp else t.text_primary,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                )

            spending_rows.append(
                ft.Container(
                    content=tx_content,
                    bgcolor=t.bg if not t.is_dark else t.surface_alt,
                    border=ft.Border.all(1, t.border),
                    border_radius=ft.BorderRadius.all(10),
                    padding=ft.Padding.symmetric(horizontal=12, vertical=9),
                )
            )

        spending_panel = build_card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(
                                f"Recent Spending ({len(filtered_entries)})",
                                size=15,
                                weight=ft.FontWeight.W_700,
                                color=t.text_primary,
                                expand=True,
                            ),
                            ft.Text(
                                f"{sum(e.amount_huf for e in filtered_entries):,} Ft",
                                size=13,
                                weight=ft.FontWeight.W_700,
                                color=t.blue_primary,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        spacing=8,
                    ),
                    ft.Row(cat_buttons, wrap=True, spacing=6, run_spacing=6),
                    ft.Column(spending_rows, spacing=8),
                ],
                spacing=10,
            ),
            theme=t,
            padding=14 if compact else 18,
            expand=None if compact else 3,
        )

        # Indicative Árfigyelő deals (STRICTLY TEXT-ONLY, zero scraped images/logos!)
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
                    style=ft.ButtonStyle(bgcolor=t.lime, color=t.lime_text),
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
                                run_spacing=6,
                                wrap=True,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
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
                                run_spacing=4,
                                wrap=True,
                            ),
                            ft.Text(info.note, size=11.5, color=t.text_secondary),
                        ],
                        spacing=5,
                    ),
                    theme=t,
                    padding=13,
                    bgcolor=t.bg if not t.is_dark else t.surface_alt,
                )
            )

        deals_panel = build_card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(ft.Icons.LOCAL_OFFER, color=t.blue_primary, size=19),
                            ft.Text(
                                "Árfigyelő Indicative Deals",
                                size=15,
                                weight=ft.FontWeight.W_700,
                                color=t.text_primary,
                                expand=True,
                            ),
                        ],
                        spacing=8,
                    ),
                    ft.Text(
                        "Indicative prices only (text-only display; no scraped store logos or product images).",
                        size=11.5,
                        color=t.text_muted,
                    ),
                    ft.Row(route_buttons, wrap=True, spacing=6, run_spacing=6),
                    ft.Column(deal_cards, spacing=10),
                ],
                spacing=10,
            ),
            theme=t,
            padding=14 if compact else 18,
            expand=None if compact else 2,
        )

        if compact:
            top_controls.extend([deals_panel, spending_panel])
        else:
            top_controls.append(
                ft.Row(
                    [spending_panel, deals_panel],
                    spacing=16,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                )
            )

    return ft.Column(
        top_controls,
        spacing=14 if compact else 16,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
