"""Spending, Financial Planner & Árfigyelő Deals view (v004).

Clean 3-way pill switch at the top:
  - ``Spending`` (List ↔ crisp PNG Graphs + Import Receipt plug-in)
  - ``Planner`` (Monthly Income, Savings Goal, Fixed Bills, Safe-to-Spend, Category Budgets)
  - ``Árfigyelő Deals`` (strictly text-only indicative deals & route filters)
"""

from __future__ import annotations

from typing import Callable
import flet as ft

from ..charts import (
    build_savings_trend_png,
    build_spending_trend_png,
    write_chart_png_file,
)
from ..state import AppState
from ..theme import build_badge, build_card, build_pill_button, build_section_title


def _parse_positive_int(raw: str | None, fallback: int) -> int:
    cleaned = (raw or "").replace(",", "").replace(" ", "").replace("Ft", "").strip()
    if not cleaned:
        return fallback
    try:
        return max(0, int(round(float(cleaned))))
    except ValueError:
        return fallback


def _build_planner_section(
    state: AppState,
    refresh_cb: Callable[[], None],
) -> list[ft.Control]:
    """Build the Phone-friendly single-column Financial Planner section."""
    t = state.theme
    compact = state.is_phone
    plan = state.financial_plan
    spent_30d, spent_by_cat = state.get_recent_30d_spending()

    disposable = plan.disposable_income_huf
    remaining = disposable - spent_30d
    progress_val = min(1.0, max(0.0, spent_30d / max(1, disposable))) if disposable > 0 else 1.0
    status_col = t.stress_low if remaining >= 0 else t.stress_high

    controls: list[ft.Control] = []

    if state.planner_feedback:
        controls.append(
            ft.Container(
                content=ft.Text(
                    state.planner_feedback,
                    size=12,
                    weight=ft.FontWeight.W_600,
                    color=t.stress_low if "error" not in state.planner_feedback.lower() else t.stress_high,
                ),
                bgcolor=t.success_bg if "error" not in state.planner_feedback.lower() else t.danger_bg,
                border=ft.Border.all(
                    1,
                    t.stress_low if "error" not in state.planner_feedback.lower() else t.stress_high,
                ),
                border_radius=ft.BorderRadius.all(12),
                padding=ft.Padding.symmetric(horizontal=12, vertical=8),
            )
        )

    # 1. Live Safe-to-Spend Summary Card + Progress Bar
    kpi_safe = build_card(
        ft.Column(
            [
                ft.Text("SAFE TO SPEND", size=10.5, weight=ft.FontWeight.W_700, color=t.text_muted),
                ft.Text(
                    f"{remaining:,} Ft",
                    size=18 if compact else 22,
                    weight=ft.FontWeight.W_900,
                    color=status_col,
                ),
                ft.Text(
                    f"of {disposable:,} Ft/mo",
                    size=11,
                    color=t.text_secondary,
                ),
            ],
            spacing=3,
        ),
        theme=t,
        padding=13,
        bgcolor="#FFFFFF" if not t.is_dark else t.surface,
        expand=True,
    )
    kpi_daily = build_card(
        ft.Column(
            [
                ft.Text("DAILY SAFE PACE", size=10.5, weight=ft.FontWeight.W_700, color=t.text_muted),
                ft.Text(
                    f"~{plan.daily_safe_spend_huf:,} Ft",
                    size=18 if compact else 22,
                    weight=ft.FontWeight.W_900,
                    color=t.blue_primary,
                ),
                ft.Text("after bills & savings", size=11, color=t.text_secondary),
            ],
            spacing=3,
        ),
        theme=t,
        padding=13,
        bgcolor="#FFFFFF" if not t.is_dark else t.surface,
        expand=True,
    )

    progress_card = build_card(
        ft.Column(
            [
                ft.Row(
                    [
                        ft.Text(
                            "Monthly Safe-to-Spend Pace",
                            size=14,
                            weight=ft.FontWeight.W_700,
                            color=t.text_primary,
                            expand=True,
                        ),
                        build_badge(
                            f"{int(round(progress_val * 100))}% USED",
                            bgcolor=t.lime if remaining >= 0 else t.danger_bg,
                            text_color=t.lime_text if remaining >= 0 else t.stress_high,
                        ),
                    ],
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.ProgressBar(
                    value=progress_val,
                    color=t.blue_primary if remaining >= 0 else t.stress_high,
                    bgcolor=t.border,
                    height=8,
                    border_radius=ft.BorderRadius.all(999),
                ),
                ft.Row(
                    [
                        build_badge(
                            f"Income: {plan.monthly_income_huf:,} Ft",
                            bgcolor=t.chip_bg,
                            text_color=t.blue_primary,
                        ),
                        build_badge(
                            f"Bills: {plan.total_fixed_bills_huf:,} Ft",
                            bgcolor=t.surface_alt,
                            text_color=t.text_secondary,
                        ),
                        build_badge(
                            f"Goal: {plan.monthly_savings_goal_huf:,} Ft",
                            bgcolor=t.success_bg,
                            text_color=t.stress_low,
                        ),
                        build_badge(
                            f"30d Spent: {spent_30d:,} Ft",
                            bgcolor=t.warning_bg,
                            text_color=t.stress_moderate,
                        ),
                    ],
                    wrap=True,
                    spacing=6,
                    run_spacing=6,
                ),
            ],
            spacing=9,
        ),
        theme=t,
        padding=14 if compact else 16,
        bgcolor="#FFFFFF" if not t.is_dark else t.surface,
    )

    controls.extend([ft.Row([kpi_safe, kpi_daily], spacing=10), progress_card])

    # 2. Edit Monthly Income & Savings Goal
    income_field = ft.TextField(
        label="Monthly Income (HUF)",
        value=str(plan.monthly_income_huf),
        border_radius=ft.BorderRadius.all(12),
        color=t.text_primary,
        dense=compact,
    )
    savings_field = ft.TextField(
        label="Monthly Savings Goal (HUF)",
        value=str(plan.monthly_savings_goal_huf),
        border_radius=ft.BorderRadius.all(12),
        color=t.text_primary,
        dense=compact,
    )

    def _on_save_income(_e: ft.ControlEvent) -> None:
        plan.monthly_income_huf = _parse_positive_int(income_field.value, plan.monthly_income_huf)
        plan.monthly_savings_goal_huf = _parse_positive_int(
            savings_field.value, plan.monthly_savings_goal_huf
        )
        state.financial_plan = state.planner_store.save_plan(plan)
        state.refresh_coach_messages()
        state.planner_feedback = (
            f"Saved! Safe daily spend updated to ~{state.financial_plan.daily_safe_spend_huf:,} Ft/day."
        )
        refresh_cb()

    income_card = build_card(
        ft.Column(
            [
                ft.Text(
                    "Income & Savings Target",
                    size=15,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                ),
                ft.Text(
                    "Set your monthly income and target savings to calculate your Safe-to-Spend limit.",
                    size=12,
                    color=t.text_muted,
                ),
                income_field,
                savings_field,
                ft.Row(
                    [
                        build_pill_button(
                            "Save Income & Goal",
                            active=True,
                            on_click=_on_save_income,
                            theme=t,
                            icon=ft.Icons.SAVE_OUTLINED,
                            expand=compact,
                        )
                    ]
                ),
            ],
            spacing=10,
        ),
        theme=t,
        padding=14 if compact else 16,
        bgcolor="#FFFFFF" if not t.is_dark else t.surface,
    )

    # 3. Fixed Bills Card (list + delete + add new bill)
    def _delete_bill(bill_id: int) -> Callable[[ft.ControlEvent], None]:
        def _handler(_e: ft.ControlEvent) -> None:
            state.planner_store.delete_fixed_bill(bill_id)
            state.financial_plan = state.planner_store.load_plan(state.current_profile.id)
            state.refresh_coach_messages()
            state.planner_feedback = "Removed fixed bill and recalculated Safe-to-Spend."
            refresh_cb()

        return _handler

    bill_rows: list[ft.Control] = []
    for bill in plan.fixed_bills:
        bill_rows.append(
            ft.Container(
                content=ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(
                                    bill.name,
                                    size=13,
                                    weight=ft.FontWeight.W_700,
                                    color=t.text_primary,
                                ),
                                ft.Text(
                                    f"Due day {bill.due_day} · {bill.amount_huf:,} Ft/mo",
                                    size=11.5,
                                    color=t.text_muted,
                                ),
                            ],
                            spacing=1,
                            expand=True,
                        ),
                        ft.IconButton(
                            icon=ft.Icons.DELETE_OUTLINE,
                            icon_color=t.stress_high,
                            icon_size=19,
                            tooltip=f"Delete {bill.name}",
                            on_click=_delete_bill(bill.id),
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=8,
                ),
                bgcolor=t.surface if not t.is_dark else t.surface_alt,
                border=ft.Border.all(1, t.border),
                border_radius=ft.BorderRadius.all(10),
                padding=ft.Padding.symmetric(horizontal=12, vertical=6),
            )
        )

    if not bill_rows:
        bill_rows.append(
            ft.Text("No fixed bills added yet.", size=12, color=t.text_muted)
        )

    new_bill_name = ft.TextField(
        label="Bill Name",
        hint_text="e.g. Gym Pass, Streaming",
        border_radius=ft.BorderRadius.all(12),
        color=t.text_primary,
        dense=compact,
    )
    new_bill_amount = ft.TextField(
        label="Monthly Amount (HUF)",
        hint_text="e.g. 12000",
        border_radius=ft.BorderRadius.all(12),
        color=t.text_primary,
        dense=compact,
    )

    def _on_add_bill(_e: ft.ControlEvent) -> None:
        try:
            amt = _parse_positive_int(new_bill_amount.value, 0)
            state.planner_store.add_fixed_bill(
                profile_id=state.current_profile.id,
                name=new_bill_name.value or "",
                amount_huf=amt,
                due_day=1,
            )
            state.financial_plan = state.planner_store.load_plan(state.current_profile.id)
            state.refresh_coach_messages()
            state.planner_feedback = "Added fixed bill and updated your Safe-to-Spend."
        except ValueError as err:
            state.planner_feedback = f"Error: {err}"
        refresh_cb()

    bills_card = build_card(
        ft.Column(
            [
                ft.Row(
                    [
                        ft.Text(
                            "Fixed Monthly Bills",
                            size=15,
                            weight=ft.FontWeight.W_700,
                            color=t.text_primary,
                            expand=True,
                        ),
                        ft.Text(
                            f"{plan.total_fixed_bills_huf:,} Ft",
                            size=13.5,
                            weight=ft.FontWeight.W_800,
                            color=t.blue_primary,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Column(bill_rows, spacing=7),
                ft.Divider(height=1, color=t.border),
                ft.Text(
                    "Add a Fixed Bill",
                    size=13,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                ),
                new_bill_name,
                new_bill_amount,
                ft.Row(
                    [
                        build_pill_button(
                            "Add Fixed Bill",
                            active=False,
                            on_click=_on_add_bill,
                            theme=t,
                            icon=ft.Icons.ADD,
                            expand=compact,
                        )
                    ]
                ),
            ],
            spacing=10,
        ),
        theme=t,
        padding=14 if compact else 16,
        bgcolor="#FFFFFF" if not t.is_dark else t.surface,
    )

    # 4. Category Budgets Card
    cat_items: list[ft.Control] = []
    for cat_key, budget_huf in plan.category_budgets_huf.items():
        actual = spent_by_cat.get(cat_key.lower(), 0)
        ratio = min(1.0, actual / max(1, budget_huf)) if budget_huf > 0 else 1.0
        over = actual > budget_huf
        cat_items.append(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(
                                cat_key.capitalize(),
                                size=12.5,
                                weight=ft.FontWeight.W_700,
                                color=t.text_primary,
                                expand=True,
                            ),
                            ft.Text(
                                f"{actual:,} / {budget_huf:,} Ft",
                                size=12,
                                weight=ft.FontWeight.W_600,
                                color=t.stress_high if over else t.text_secondary,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.ProgressBar(
                        value=ratio,
                        color=t.stress_high if over else t.blue_primary,
                        bgcolor=t.border,
                        height=6,
                        border_radius=ft.BorderRadius.all(999),
                    ),
                ],
                spacing=4,
            )
        )

    cat_card = build_card(
        ft.Column(
            [
                ft.Text(
                    "Monthly Category Budgets (vs. 30d Spend)",
                    size=15,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                ),
                ft.Column(cat_items, spacing=10),
            ],
            spacing=10,
        ),
        theme=t,
        padding=14 if compact else 16,
        bgcolor="#FFFFFF" if not t.is_dark else t.surface,
    )

    if compact:
        controls.extend([income_card, bills_card, cat_card])
    else:
        controls.append(
            ft.Row(
                [
                    ft.Column([income_card, cat_card], spacing=14, expand=1),
                    ft.Column([bills_card], spacing=14, expand=1),
                ],
                spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.START,
            )
        )

    return controls


def build_spending_deals_view(
    state: AppState,
    refresh_cb: Callable[[], None],
) -> ft.Control:
    """Build the Spending, Financial Planner & Árfigyelő Deals view."""
    t = state.theme
    compact = state.is_phone

    def _toggle_receipt_notice(_e: ft.ControlEvent) -> None:
        state.show_receipt_plugin_notice = not state.show_receipt_plugin_notice
        refresh_cb()

    def _set_tab(tab: str) -> Callable[[ft.ControlEvent], None]:
        def _handler(_e: ft.ControlEvent) -> None:
            if tab in ("spending", "planner", "deals"):
                state.spending_tab = tab  # type: ignore[assignment]
            refresh_cb()

        return _handler

    def _set_spending_mode(mode: str) -> Callable[[ft.ControlEvent], None]:
        def _handler(_e: ft.ControlEvent) -> None:
            state.spending_mode = "graphs" if mode == "graphs" else "overview"
            refresh_cb()

        return _handler

    scan_button = build_pill_button(
        "Import Receipt",
        active=True,
        on_click=_toggle_receipt_notice,
        theme=t,
        icon=ft.Icons.UPLOAD_FILE,
        font_size=12,
    )

    header = build_section_title(
        title="Spending, Planner & Deals",
        subtitle="Track daily spending, plan your safe monthly budget, and browse text-only Árfigyelő swaps.",
        theme=t,
        trailing=scan_button,
        compact=compact,
    )

    # Clean 3-way wrap-safe pill switch at the top
    top_tabs = ft.Row(
        [
            build_pill_button(
                "Spending",
                state.spending_tab == "spending",
                _set_tab("spending"),
                theme=t,
                icon=ft.Icons.RECEIPT_LONG,
            ),
            build_pill_button(
                "Planner",
                state.spending_tab == "planner",
                _set_tab("planner"),
                theme=t,
                icon=ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED,
            ),
            build_pill_button(
                "Árfigyelő Deals",
                state.spending_tab == "deals",
                _set_tab("deals"),
                theme=t,
                icon=ft.Icons.LOCAL_OFFER_OUTLINED,
            ),
        ],
        wrap=True,
        spacing=6,
        run_spacing=6,
    )

    top_controls: list[ft.Control] = [header, top_tabs]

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
                            build_pill_button("Hide", False, _toggle_receipt_notice, theme=t, font_size=11),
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
                    build_pill_button("Hide", False, _toggle_receipt_notice, theme=t, font_size=11),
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
                border_radius=ft.BorderRadius.all(14),
                padding=ft.Padding.all(12),
            )
        )

    # =========================================================================
    # TAB 1: SPENDING (List <-> Crisp PNG Graphs)
    # =========================================================================
    if state.spending_tab == "spending":
        list_graph_switch = ft.Row(
            [
                build_pill_button(
                    "List",
                    state.spending_mode == "overview",
                    _set_spending_mode("overview"),
                    theme=t,
                    expand=compact,
                ),
                build_pill_button(
                    "Graphs",
                    state.spending_mode == "graphs",
                    _set_spending_mode("graphs"),
                    theme=t,
                    expand=compact,
                ),
            ],
            spacing=8,
        )
        top_controls.append(list_graph_switch)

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
                    build_pill_button("7d", state.window_days == 7, _set_window(7), theme=t),
                    build_pill_button("30d", state.window_days == 30, _set_window(30), theme=t),
                    build_pill_button("60d", state.window_days == 60, _set_window(60), theme=t),
                ],
                wrap=True,
                spacing=6,
                run_spacing=6,
            )

            spend_png = build_spending_trend_png(window_days, t, compact=compact)
            save_png = build_savings_trend_png(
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
                                src=write_chart_png_file(spend_png, "spending_trend"),
                                width=348 if compact else 860,
                                height=290 if compact else 325,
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
                                src=write_chart_png_file(save_png, "savings_trend"),
                                width=348 if compact else 860,
                                height=230 if compact else 270,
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
            # Recent Spending List + category filters
            categories = ["all", "groceries", "treats", "delivery", "coffee", "transport"]

            def _set_cat(cat: str) -> Callable[[ft.ControlEvent], None]:
                def _handler(_e: ft.ControlEvent) -> None:
                    state.spending_category_filter = cat
                    refresh_cb()

                return _handler

            cat_buttons = [
                build_pill_button(
                    cat.capitalize(),
                    state.spending_category_filter == cat,
                    _set_cat(cat),
                    theme=t,
                    font_size=11.5,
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
                        bgcolor="#FFFFFF" if not t.is_dark else t.surface_alt,
                        border=ft.Border.all(1, t.border),
                        border_radius=ft.BorderRadius.all(12),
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
            )
            top_controls.append(spending_panel)

    # =========================================================================
    # TAB 2: FINANCIAL PLANNER
    # =========================================================================
    elif state.spending_tab == "planner":
        top_controls.extend(_build_planner_section(state, refresh_cb))

    # =========================================================================
    # TAB 3: ÁRFIGYELŐ DEALS (STRICTLY TEXT-ONLY, ZERO IMAGES/LOGOS)
    # =========================================================================
    else:
        route_options = ["all", "fastest", "optimal", "cheapest"]

        def _set_route(opt: str) -> Callable[[ft.ControlEvent], None]:
            def _handler(_e: ft.ControlEvent) -> None:
                state.deal_route_filter = opt
                refresh_cb()

            return _handler

        route_buttons = [
            build_pill_button(
                opt.capitalize(),
                state.deal_route_filter == opt,
                _set_route(opt),
                theme=t,
                font_size=11.5,
                use_lime_active=True,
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
                                size=14,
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
                    bgcolor="#FFFFFF" if not t.is_dark else t.surface_alt,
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
        )
        top_controls.append(deals_panel)

    return ft.Column(
        top_controls,
        spacing=14 if compact else 16,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
