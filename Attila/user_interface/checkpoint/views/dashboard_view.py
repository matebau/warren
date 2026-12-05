"""Patterns view — Webpage-aligned Dashboard & Crisp PNG Graphs + Coach Bubble (v004)."""

from __future__ import annotations

from typing import Callable
import flet as ft

from ..charts import (
    build_brand_wave_png,
    build_overlay_chart_png,
    build_stacked_subplots_png,
    write_chart_png_file,
)
from ..state import AppState
from ..theme import build_badge, build_card, build_pill_button


def _kpi_card(
    title: str,
    value: str,
    subtext: str,
    accent: str,
    icon: ft.IconData,
    state: AppState,
) -> ft.Container:
    t = state.theme
    compact = state.is_phone
    return build_card(
        ft.Column(
            [
                ft.Row(
                    [
                        ft.Text(
                            title,
                            size=10.5 if compact else 12,
                            weight=ft.FontWeight.W_600,
                            color=t.text_muted,
                            expand=True,
                        ),
                        ft.Icon(icon, size=15 if compact else 18, color=accent),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=4,
                ),
                ft.Text(
                    value,
                    size=18 if compact else 24,
                    weight=ft.FontWeight.W_800,
                    color=t.text_primary,
                ),
                ft.Text(subtext, size=11 if compact else 11.5, color=t.text_secondary),
            ],
            spacing=4 if compact else 5,
        ),
        theme=t,
        padding=13 if compact else 16,
        bgcolor="#FFFFFF" if not t.is_dark else t.surface,
        expand=True,
    )


def _build_coach_bubble(
    state: AppState,
    refresh_cb: Callable[[], None],
) -> ft.Container:
    """Prominent Neon-Lime / Electric-Blue speech pill jumping to Coach tab."""
    t = state.theme

    def _on_open_coach(_e: ft.ControlEvent) -> None:
        state.open_coach_from_bubble()
        refresh_cb()

    return ft.Container(
        content=ft.Row(
            [
                ft.Container(
                    content=ft.Icon(
                        ft.Icons.CHAT_BUBBLE_OUTLINE,
                        size=18,
                        color="#FFFFFF",
                    ),
                    width=36,
                    height=36,
                    alignment=ft.Alignment.CENTER,
                    border_radius=ft.BorderRadius.all(999),
                    gradient=ft.LinearGradient(
                        begin=ft.Alignment.TOP_LEFT,
                        end=ft.Alignment.BOTTOM_RIGHT,
                        colors=["#1366FF", "#29A8FF"],
                    ),
                ),
                ft.Column(
                    [
                        ft.Text(
                            "Ask your Coach",
                            size=13.5,
                            weight=ft.FontWeight.W_800,
                            color=t.lime_text if not t.is_dark else t.text_primary,
                        ),
                        ft.Text(
                            "Chat about your recent pattern →",
                            size=12,
                            color=t.text_secondary,
                        ),
                    ],
                    spacing=1,
                    expand=True,
                ),
                ft.Icon(
                    ft.Icons.ARROW_FORWARD_ROUNDED,
                    size=18,
                    color=t.blue_primary,
                ),
            ],
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        bgcolor=t.lime if not t.is_dark else t.surface_alt,
        border=ft.Border.all(1.5, t.navy if not t.is_dark else t.lime),
        border_radius=ft.BorderRadius.all(999),
        padding=ft.Padding.symmetric(horizontal=14, vertical=10),
        ink=True,
        on_click=_on_open_coach,
    )


def build_dashboard_view(
    state: AppState,
    refresh_cb: Callable[[], None],
) -> ft.Control:
    """Build the Patterns view (Dashboard ↔ Graphs) for Phone & Laptop modes."""
    t = state.theme
    compact = state.is_phone
    window_days = state.get_window_days()
    corr = state.correlation

    avg_busy = (
        int(round(sum(d.summary.stress_score for d in window_days) / len(window_days)))
        if window_days
        else 0
    )
    avg_steps = (
        int(round(sum(d.steps for d in window_days) / len(window_days)))
        if window_days
        else 0
    )
    total_spend = sum(d.total_spend_huf for d in window_days)
    window_saved, _ = state.get_window_savings(window_days)

    def _set_dashboard_mode(mode: str) -> Callable[[ft.ControlEvent], None]:
        def _handler(_e: ft.ControlEvent) -> None:
            state.dashboard_mode = "graphs" if mode == "graphs" else "dashboard"
            refresh_cb()

        return _handler

    # Top Dashboard <-> Graphs pill switch
    mode_switch = ft.Container(
        content=ft.Row(
            [
                build_pill_button(
                    "Dashboard",
                    state.dashboard_mode == "dashboard",
                    _set_dashboard_mode("dashboard"),
                    theme=t,
                    expand=compact,
                ),
                build_pill_button(
                    "Graphs",
                    state.dashboard_mode == "graphs",
                    _set_dashboard_mode("graphs"),
                    theme=t,
                    expand=compact,
                ),
            ],
            spacing=8,
        ),
        padding=ft.Padding.only(bottom=2),
    )

    controls: list[ft.Control] = [mode_switch]

    if state.dashboard_mode == "dashboard":
        # Webpage-aligned Brand Hero Card with Neon-Lime highlighter block & PNG wave
        hero_card = build_card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(
                                "EVERY DAY LEAVES A PATTERN.",
                                size=18 if compact else 24,
                                weight=ft.FontWeight.W_900,
                                color=t.text_primary,
                            ),
                            ft.Container(
                                content=ft.Text(
                                    "WARREN READS IT.",
                                    size=15 if compact else 20,
                                    weight=ft.FontWeight.W_900,
                                    color=t.lime_text,
                                ),
                                bgcolor=t.lime,
                                border_radius=ft.BorderRadius.all(6),
                                padding=ft.Padding.symmetric(horizontal=9, vertical=3),
                            ),
                        ],
                        wrap=True,
                        spacing=8,
                        run_spacing=6,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Text(
                        "See how busy stretches, daily movement, and everyday spending habits move together.",
                        size=12.5 if compact else 13.5,
                        color=t.text_muted,
                    ),
                    ft.Image(
                        src=write_chart_png_file(build_brand_wave_png(t, compact=compact), "brand_wave"),
                        width=348 if compact else 860,
                        height=30 if compact else 38,
                        fit=ft.BoxFit.CONTAIN,
                    ),
                ],
                spacing=8,
            ),
            theme=t,
            padding=16 if compact else 20,
            bgcolor="#FFFFFF" if not t.is_dark else t.surface,
        )
        controls.append(hero_card)

        # Warm, Friendly Busy Stretch Check-In Card
        if corr.peak_stress_period is not None:
            sp = corr.peak_stress_period
            date_range_badge = build_badge(
                f"{sp.start_date.strftime('%b %d')}–{sp.end_date.strftime('%b %d')}",
                bgcolor=t.chip_bg,
                text_color=t.blue_primary,
            )
            checkin_header: ft.Control = (
                ft.Column(
                    [
                        ft.Row(
                            [
                                build_badge(
                                    "BUSY STRETCH",
                                    bgcolor=t.stress_moderate,
                                    text_color="#FFFFFF",
                                ),
                                date_range_badge,
                            ],
                            wrap=True,
                            spacing=6,
                            run_spacing=6,
                        ),
                        ft.Row(
                            [
                                ft.Icon(ft.Icons.WAVING_HAND, color=t.blue_primary, size=18),
                                ft.Text(
                                    "Busy Stretch Check-In",
                                    size=14,
                                    weight=ft.FontWeight.W_700,
                                    color=t.text_primary,
                                    expand=True,
                                ),
                            ],
                            spacing=6,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                    ],
                    spacing=6,
                )
                if compact
                else ft.Row(
                    [
                        ft.Icon(ft.Icons.WAVING_HAND, color=t.blue_primary, size=20),
                        ft.Text(
                            "Busy Stretch Check-In",
                            size=14,
                            weight=ft.FontWeight.W_700,
                            color=t.text_primary,
                            expand=True,
                        ),
                        date_range_badge,
                    ],
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
            checkin_card = ft.Container(
                content=ft.Column(
                    [
                        checkin_header,
                        ft.Text(
                            state.proactive_checkin_text,
                            size=12.5,
                            color=t.text_secondary,
                        ),
                    ],
                    spacing=6,
                ),
                bgcolor=t.warning_bg,
                border=ft.Border.all(1, t.stress_moderate),
                border_radius=ft.BorderRadius.all(16),
                padding=ft.Padding.all(14 if compact else 16),
            )
            controls.append(checkin_card)

        # KPI Cards: 2x2 on Phone Mode, 4-across on Laptop Mode
        kpi_busy = _kpi_card(
            title="AVG BUSY" if compact else f"AVG BUSY ({state.window_days}D)",
            value=f"{avg_busy}/100",
            subtext=f"{len(state.stress_periods)} busy stretches",
            accent=t.stress_moderate if avg_busy >= 55 else t.blue_primary,
            icon=ft.Icons.CALENDAR_TODAY,
            state=state,
        )
        kpi_steps = _kpi_card(
            title="AVG STEPS" if compact else f"AVG STEPS ({state.window_days}D)",
            value=f"{avg_steps:,}",
            subtext=(
                f"-{corr.steps_drop_pct:.0f}% on busy days"
                if compact
                else f"Calm: {corr.normal_avg_steps:,} · Busy: {corr.stress_avg_steps:,}"
            ),
            accent=t.blue_primary,
            icon=ft.Icons.DIRECTIONS_WALK,
            state=state,
        )
        kpi_spend = _kpi_card(
            title="SPENDING" if compact else f"SPENDING ({state.window_days}D)",
            value=f"{total_spend:,} Ft",
            subtext=(
                f"Safe: ~{state.financial_plan.daily_safe_spend_huf:,} Ft/d"
                if compact
                else f"Safe daily spend: ~{state.financial_plan.daily_safe_spend_huf:,} Ft/day"
            ),
            accent=t.navy if not t.is_dark else t.blue_bright,
            icon=ft.Icons.SHOPPING_BAG,
            state=state,
        )
        kpi_saved = _kpi_card(
            title="SAVED" if compact else f"MONEY SAVED ({state.window_days}D)",
            value=f"+{window_saved:,} Ft",
            subtext="Deals, plans & habits" if compact else "Deals, free plans & calm days",
            accent=t.stress_low,
            icon=ft.Icons.SAVINGS,
            state=state,
        )

        if compact:
            controls.append(
                ft.Column(
                    [
                        ft.Row([kpi_busy, kpi_steps], spacing=10),
                        ft.Row([kpi_spend, kpi_saved], spacing=10),
                    ],
                    spacing=10,
                )
            )
        else:
            controls.append(
                ft.Row(
                    [kpi_busy, kpi_steps, kpi_spend, kpi_saved],
                    spacing=14,
                )
            )

        # Neon-Lime Pattern Insight Card
        insight_card = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Container(
                                content=ft.Icon(ft.Icons.AUTO_AWESOME, color=t.lime_text, size=18),
                                bgcolor=t.lime,
                                border_radius=ft.BorderRadius.all(8),
                                padding=ft.Padding.all(7),
                            ),
                            ft.Text(
                                "PATTERN SNAPSHOT",
                                size=12,
                                weight=ft.FontWeight.W_800,
                                color=t.text_primary,
                                expand=True,
                            ),
                            build_badge(
                                f"-{corr.steps_drop_pct:.0f}% STEPS",
                                bgcolor=t.lime,
                                text_color=t.lime_text,
                            ),
                        ],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Text(
                        f"On busier days ({corr.stress_days} days) compared to calmer days ({corr.normal_days} days), "
                        f"your steps dip about {corr.steps_drop_pct:.0f}% ({corr.normal_avg_steps:,} → {corr.stress_avg_steps:,}/day) "
                        f"and unplanned treats rise +{corr.impulse_increase_pct:.0f}% "
                        f"({corr.normal_daily_impulse_huf:,} → {corr.stress_daily_impulse_huf:,} Ft/day).",
                        size=12.5,
                        color=t.text_secondary,
                    ),
                    ft.Text(
                        state.daily_nudge,
                        size=12,
                        weight=ft.FontWeight.W_600,
                        color=t.text_primary,
                    ),
                ],
                spacing=8,
            ),
            bgcolor=t.lime_soft,
            border=ft.Border.all(1.5, t.lime if t.is_dark else t.navy),
            border_radius=ft.BorderRadius.all(16),
            padding=ft.Padding.all(15),
        )
        controls.append(insight_card)
        controls.append(_build_coach_bubble(state, refresh_cb))

    else:
        # GRAPHS TAB: Crisp 2x HiDPI PNG Charts (Overlay vs Stacked Subplots) + 7d / 30d / 60d
        def _set_chart_mode(mode: str) -> Callable[[ft.ControlEvent], None]:
            def _handler(_e: ft.ControlEvent) -> None:
                state.chart_mode = "stacked" if mode == "stacked" else "overlay"
                refresh_cb()

            return _handler

        def _set_window(days_val: int) -> Callable[[ft.ControlEvent], None]:
            def _handler(_e: ft.ControlEvent) -> None:
                state.window_days = days_val  # type: ignore[assignment]
                refresh_cb()

            return _handler

        chart_png = (
            build_stacked_subplots_png(window_days, t, compact=compact)
            if state.chart_mode == "stacked"
            else build_overlay_chart_png(window_days, t, compact=compact)
        )
        chart_height = (
            (340 if compact else 430)
            if state.chart_mode == "stacked"
            else (250 if compact else 335)
        )

        controls_row: ft.Control = (
            ft.Column(
                [
                    ft.Row(
                        [
                            build_pill_button("Overlay", state.chart_mode == "overlay", _set_chart_mode("overlay"), theme=t),
                            build_pill_button("Stacked", state.chart_mode == "stacked", _set_chart_mode("stacked"), theme=t),
                        ],
                        wrap=True,
                        spacing=6,
                        run_spacing=6,
                    ),
                    ft.Row(
                        [
                            build_pill_button("7d", state.window_days == 7, _set_window(7), theme=t),
                            build_pill_button("30d", state.window_days == 30, _set_window(30), theme=t),
                            build_pill_button("60d", state.window_days == 60, _set_window(60), theme=t),
                        ],
                        wrap=True,
                        spacing=6,
                        run_spacing=6,
                    ),
                ],
                spacing=8,
            )
            if compact
            else ft.Row(
                [
                    ft.Row(
                        [
                            build_pill_button("Overlay", state.chart_mode == "overlay", _set_chart_mode("overlay"), theme=t),
                            build_pill_button("Stacked Subplots", state.chart_mode == "stacked", _set_chart_mode("stacked"), theme=t),
                        ],
                        spacing=6,
                    ),
                    ft.Row(
                        [
                            build_pill_button("7d", state.window_days == 7, _set_window(7), theme=t),
                            build_pill_button("30d", state.window_days == 30, _set_window(30), theme=t),
                            build_pill_button("60d", state.window_days == 60, _set_window(60), theme=t),
                        ],
                        spacing=6,
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                wrap=True,
                spacing=8,
                run_spacing=8,
            )
        )

        chart_card = build_card(
            ft.Column(
                [
                    ft.Text(
                        "Pattern Timeline",
                        size=16,
                        weight=ft.FontWeight.W_700,
                        color=t.text_primary,
                    ),
                    ft.Text(
                        "See how busy stretches, daily steps, and spending line up over time.",
                        size=12,
                        color=t.text_muted,
                    ),
                    controls_row,
                    ft.Container(
                        content=ft.Image(
                            src=write_chart_png_file(chart_png, f"pattern_{state.chart_mode}"),
                            width=348 if compact else 860,
                            height=chart_height,
                            fit=ft.BoxFit.CONTAIN,
                        ),
                        alignment=ft.Alignment.CENTER,
                        padding=ft.Padding.only(top=4),
                    ),
                ],
                spacing=10,
            ),
            theme=t,
            padding=14 if compact else 18,
        )
        controls.append(chart_card)
        controls.append(_build_coach_bubble(state, refresh_cb))

    return ft.Column(
        controls,
        spacing=14 if compact else 16,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
