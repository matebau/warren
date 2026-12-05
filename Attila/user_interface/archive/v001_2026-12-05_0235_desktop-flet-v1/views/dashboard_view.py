"""Patterns Dashboard view — Warren's signature multi-signal overview."""

from __future__ import annotations

from typing import Callable
import flet as ft

from ..charts import (
    build_brand_wave_svg,
    build_overlay_chart_svg,
    build_stacked_subplots_svg,
)
from ..state import AppState
from ..theme import build_badge, build_card


def _kpi_card(
    title: str,
    value: str,
    subtext: str,
    accent: str,
    icon: ft.IconData,
    state: AppState,
) -> ft.Container:
    t = state.theme
    return build_card(
        ft.Column(
            [
                ft.Row(
                    [
                        ft.Text(
                            title,
                            size=12,
                            weight=ft.FontWeight.W_600,
                            color=t.text_muted,
                        ),
                        ft.Icon(icon, size=18, color=accent),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Text(
                    value,
                    size=24,
                    weight=ft.FontWeight.W_800,
                    color=t.text_primary,
                ),
                ft.Text(subtext, size=11.5, color=t.text_secondary),
            ],
            spacing=5,
        ),
        theme=t,
        padding=16,
        expand=True,
    )


def build_dashboard_view(
    state: AppState,
    refresh_cb: Callable[[], None],
) -> ft.Control:
    """Build the Patterns Dashboard Flet control tree."""
    t = state.theme
    window_days = state.get_window_days()
    corr = state.correlation

    avg_stress = (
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
    impulse_spend = sum(d.impulse_spend_huf for d in window_days)
    impulse_share = (impulse_spend / total_spend * 100.0) if total_spend > 0 else 0.0

    # Brand Hero Header ("EVERY DAY LEAVES A PATTERN. WARREN READS IT.")
    hero = ft.Column(
        [
            ft.Row(
                [
                    ft.Text(
                        "EVERY DAY LEAVES A PATTERN.",
                        size=24,
                        weight=ft.FontWeight.W_900,
                        color=t.text_primary,
                    ),
                    ft.Container(
                        content=ft.Text(
                            "WARREN READS IT.",
                            size=22,
                            weight=ft.FontWeight.W_900,
                            color=t.lime_text,
                        ),
                        bgcolor=t.lime,
                        border_radius=ft.BorderRadius.all(8),
                        padding=ft.Padding.symmetric(horizontal=10, vertical=3),
                    ),
                ],
                wrap=True,
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            ft.Text(
                "Cross-correlating your ELTE schedule load, daily steps, and HUF spending to spot stress-triggered habits early.",
                size=13,
                color=t.text_muted,
            ),
            ft.Image(
                src=build_brand_wave_svg(t).encode("utf-8"),
                height=26,
                fit=ft.BoxFit.FILL,
            ),
        ],
        spacing=6,
    )

    controls: list[ft.Control] = [hero]

    # Proactive high-stress alert banner (when active stress period exists)
    if corr.peak_stress_period is not None:
        sp = corr.peak_stress_period
        alert_banner = ft.Container(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.WARNING_AMBER, color=t.stress_high, size=24),
                    ft.Column(
                        [
                            ft.Text(
                                f"Active Stress Window Detected: {sp.start_date.strftime('%b %d')} – {sp.end_date.strftime('%b %d')} "
                                f"(Peak {sp.peak_stress_score}/100 · {sp.exam_count} exams)",
                                size=13.5,
                                weight=ft.FontWeight.W_700,
                                color=t.text_primary,
                            ),
                            ft.Text(
                                sp.summary_note or state.daily_nudge,
                                size=12,
                                color=t.text_secondary,
                            ),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    build_badge(
                        f"{sp.stress_level.upper()} RISK",
                        bgcolor=t.stress_high,
                        text_color="#FFFFFF",
                    ),
                ],
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=t.danger_bg,
            border=ft.Border.all(1, t.stress_high),
            border_radius=ft.BorderRadius.all(12),
            padding=ft.Padding.symmetric(horizontal=16, vertical=12),
        )
        controls.append(alert_banner)

    # KPI Row
    kpi_row = ft.Row(
        [
            _kpi_card(
                title=f"AVG STRESS ({state.window_days}D)",
                value=f"{avg_stress}/100",
                subtext=f"{len(state.stress_periods)} multi-day crunch periods",
                accent=t.stress_high if avg_stress >= 55 else t.blue_primary,
                icon=ft.Icons.BOLT,
                state=state,
            ),
            _kpi_card(
                title=f"AVG STEPS ({state.window_days}D)",
                value=f"{avg_steps:,}",
                subtext=f"Normal: {corr.normal_avg_steps:,} · Stress: {corr.stress_avg_steps:,}",
                accent=t.blue_primary,
                icon=ft.Icons.DIRECTIONS_WALK,
                state=state,
            ),
            _kpi_card(
                title=f"TOTAL SPENDING ({state.window_days}D)",
                value=f"{total_spend:,} Ft",
                subtext=f"Weekly cap target: {state.weekly_budget_huf:,} Ft",
                accent=t.navy if not t.is_dark else t.blue_bright,
                icon=ft.Icons.SHOPPING_BAG,
                state=state,
            ),
            _kpi_card(
                title="IMPULSE TREAT SHARE",
                value=f"{impulse_share:.1f}%",
                subtext=f"{impulse_spend:,} Ft flagged as impulse-risk",
                accent=t.stress_moderate,
                icon=ft.Icons.COFFEE,
                state=state,
            ),
        ],
        spacing=14,
    )
    controls.append(kpi_row)

    # Graph Mode Switch + Window Switch + SVG Chart Card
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

    def _pill_btn(label: str, active: bool, on_click: Callable[[ft.ControlEvent], None]) -> ft.Control:
        if active:
            return ft.FilledButton(
                content=ft.Text(label, size=12, weight=ft.FontWeight.W_700),
                on_click=on_click,
                style=ft.ButtonStyle(
                    bgcolor=t.navy if not t.is_dark else t.blue_primary,
                    color="#FFFFFF" if not t.is_dark else "#081126",
                ),
            )
        return ft.OutlinedButton(
            content=ft.Text(label, size=12, color=t.text_secondary),
            on_click=on_click,
        )

    chart_svg = (
        build_stacked_subplots_svg(window_days, t)
        if state.chart_mode == "stacked"
        else build_overlay_chart_svg(window_days, t)
    )
    chart_height = 420 if state.chart_mode == "stacked" else 330

    chart_card = build_card(
        ft.Column(
            [
                ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(
                                    "Multi-Signal Pattern Timeline",
                                    size=16,
                                    weight=ft.FontWeight.W_700,
                                    color=t.text_primary,
                                ),
                                ft.Text(
                                    "Overlay mode combines signals on one canvas; Stacked Subplots aligns 3 synchronized physicist axes.",
                                    size=12,
                                    color=t.text_muted,
                                ),
                            ],
                            spacing=2,
                            expand=True,
                        ),
                        ft.Row(
                            [
                                _pill_btn("Overlay", state.chart_mode == "overlay", _set_chart_mode("overlay")),
                                _pill_btn("Stacked Subplots", state.chart_mode == "stacked", _set_chart_mode("stacked")),
                            ],
                            spacing=6,
                        ),
                        ft.Container(width=8),
                        ft.Row(
                            [
                                _pill_btn("7d", state.window_days == 7, _set_window(7)),
                                _pill_btn("30d", state.window_days == 30, _set_window(30)),
                                _pill_btn("60d", state.window_days == 60, _set_window(60)),
                            ],
                            spacing=6,
                        ),
                    ],
                    wrap=True,
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Container(
                    content=ft.Image(
                        src=chart_svg.encode("utf-8"),
                        height=chart_height,
                        fit=ft.BoxFit.CONTAIN,
                    ),
                    alignment=ft.Alignment.CENTER,
                    padding=ft.Padding.only(top=6),
                ),
            ],
            spacing=10,
        ),
        theme=t,
        padding=18,
    )
    controls.append(chart_card)

    # Neon-Lime Correlation Insight Card (computed dynamically from real 60-day data)
    insight_card = ft.Container(
        content=ft.Row(
            [
                ft.Container(
                    content=ft.Icon(ft.Icons.AUTO_AWESOME, color=t.lime_text, size=22),
                    bgcolor=t.lime,
                    border_radius=ft.BorderRadius.all(10),
                    padding=ft.Padding.all(10),
                ),
                ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(
                                    "WARREN PATTERN INSIGHT (LIVE 60-DAY COMPUTATION)",
                                    size=12,
                                    weight=ft.FontWeight.W_800,
                                    color=t.text_primary,
                                ),
                                build_badge(
                                    f"-{corr.steps_drop_pct:.0f}% STEPS",
                                    bgcolor=t.lime,
                                    text_color=t.lime_text,
                                ),
                                build_badge(
                                    f"+{corr.impulse_increase_pct:.0f}% COMFORT SPEND",
                                    bgcolor=t.navy if not t.is_dark else t.blue_primary,
                                    text_color="#FFFFFF" if not t.is_dark else "#081126",
                                ),
                            ],
                            wrap=True,
                            spacing=8,
                        ),
                        ft.Text(
                            f"Across {corr.stress_days} high-stress/exam days vs {corr.normal_days} normal days, "
                            f"your daily steps dropped {corr.steps_drop_pct:.1f}% "
                            f"({corr.normal_avg_steps:,} -> {corr.stress_avg_steps:,} steps/day), "
                            f"while impulse/treat spending surged +{corr.impulse_increase_pct:.1f}% "
                            f"({corr.normal_daily_impulse_huf:,} -> {corr.stress_daily_impulse_huf:,} Ft/day).",
                            size=13,
                            color=t.text_secondary,
                        ),
                        ft.Text(
                            f"Coach Nudge: {state.daily_nudge}",
                            size=12.5,
                            weight=ft.FontWeight.W_600,
                            color=t.text_primary,
                        ),
                    ],
                    spacing=6,
                    expand=True,
                ),
            ],
            spacing=14,
            vertical_alignment=ft.CrossAxisAlignment.START,
        ),
        bgcolor=t.lime_soft,
        border=ft.Border.all(1.5, t.lime if t.is_dark else t.navy),
        border_radius=ft.BorderRadius.all(14),
        padding=ft.Padding.all(16),
    )
    controls.append(insight_card)

    return ft.Column(
        controls,
        spacing=16,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
