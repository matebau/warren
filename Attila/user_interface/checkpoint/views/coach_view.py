"""Warren Coach view — Friendly Proactive Check-In + Self-Aware Spending Chat."""

from __future__ import annotations

from typing import Callable
import flet as ft

from ..adapters import CoachReply, build_compact_context
from ..state import AppState
from ..theme import build_badge, build_card, build_section_title


def _verdict_colors(verdict: str, state: AppState) -> tuple[str, str]:
    t = state.theme
    v = verdict.upper()
    if v == "PAUSE":
        return t.stress_moderate, "#FFFFFF"
    if v == "SWAP":
        return t.blue_primary, "#FFFFFF"
    if v in ("GO AHEAD", "CHECK-IN"):
        return t.stress_low, "#FFFFFF"
    return t.lime, t.lime_text


def _render_reply_card(reply: CoachReply, state: AppState) -> ft.Container:
    t = state.theme
    compact = state.is_phone
    bg, fg = _verdict_colors(reply.verdict, state)
    metric_chips = [
        build_badge(m, bgcolor=t.surface_alt, text_color=t.text_secondary)
        for m in reply.cited_metrics
    ]
    header_ctrl: ft.Control = (
        ft.Column(
            [
                build_badge(reply.verdict, bgcolor=bg, text_color=fg),
                ft.Text(
                    reply.headline,
                    size=13.5,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                ),
            ],
            spacing=6,
            horizontal_alignment=ft.CrossAxisAlignment.START,
        )
        if compact
        else ft.Row(
            [
                build_badge(reply.verdict, bgcolor=bg, text_color=fg),
                ft.Text(
                    reply.headline,
                    size=13.5,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                    expand=True,
                ),
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
    )
    rows: list[ft.Control] = [
        header_ctrl,
        ft.Text(reply.message, size=12.5, color=t.text_secondary),
    ]
    if reply.alternative:
        rows.append(
            ft.Container(
                content=ft.Text(
                    f"Idea to try: {reply.alternative}",
                    size=12,
                    weight=ft.FontWeight.W_600,
                    color=t.text_primary,
                ),
                bgcolor=t.lime_soft,
                border_radius=ft.BorderRadius.all(8),
                padding=ft.Padding.symmetric(horizontal=10, vertical=8),
            )
        )
    if metric_chips:
        rows.append(ft.Row(metric_chips, wrap=True, spacing=6, run_spacing=6))

    return build_card(
        ft.Column(rows, spacing=8),
        theme=t,
        padding=13,
        bgcolor=t.bg if not t.is_dark else t.surface_alt,
        border_color=t.border,
    )


def build_coach_view(
    state: AppState,
    refresh_cb: Callable[[], None],
) -> ft.Control:
    """Build the Warren Coach view (Proactive Check-In + Monitoring Chat)."""
    t = state.theme
    compact = state.is_phone

    header = build_section_title(
        title="Warren Coach",
        subtitle=f"Style: {state.coach_tone} · Friendly spending & habit check-ins built on your own data.",
        theme=t,
        trailing=build_badge(
            "COACH READY",
            bgcolor=t.lime,
            text_color=t.lime_text,
            icon=ft.Icons.CHAT_BUBBLE_OUTLINE,
        ),
        compact=compact,
    )

    def _submit_question(text: str, dismiss_checkin: bool = False) -> None:
        clean = text.strip()
        if not clean:
            return
        ctx = build_compact_context(state)
        reply = state.coach_provider.ask(clean, ctx)
        state.chat_history.append((clean, reply))
        if len(state.chat_history) > 12:
            state.chat_history = state.chat_history[-12:]
        if dismiss_checkin:
            state.coach_checkin_dismissed = True
        refresh_cb()

    controls: list[ft.Control] = [header]

    # --- Top Card: Friendly Proactive Check-In ---
    if not state.coach_checkin_dismissed:
        checkin_chips_spec = [
            ("Review my last 7 days", False),
            ("Where are my spending triggers?", False),
            ("Find free/low-cost plans", False),
            ("All good, remind me later", True),
        ]

        def _make_chip(label: str, dismiss: bool) -> ft.Control:
            def _handler(_e: ft.ControlEvent) -> None:
                _submit_question(label, dismiss_checkin=dismiss)

            if dismiss:
                return ft.OutlinedButton(
                    content=ft.Text(label, size=11.5, color=t.text_muted),
                    on_click=_handler,
                )
            return ft.FilledButton(
                content=ft.Text(label, size=11.5, weight=ft.FontWeight.W_600),
                on_click=_handler,
                style=ft.ButtonStyle(
                    bgcolor=t.chip_bg,
                    color=t.blue_primary,
                ),
            )

        checkin_card = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Container(
                                content=ft.Icon(
                                    ft.Icons.WAVING_HAND,
                                    color=t.lime_text,
                                    size=18,
                                ),
                                bgcolor=t.lime,
                                border_radius=ft.BorderRadius.all(10),
                                padding=ft.Padding.all(8),
                            ),
                            ft.Column(
                                [
                                    ft.Text(
                                        "Friendly Check-In",
                                        size=14.5,
                                        weight=ft.FontWeight.W_800,
                                        color=t.text_primary,
                                    ),
                                    ft.Text(
                                        "Noticed a busy stretch in your week",
                                        size=11.5,
                                        color=t.text_muted,
                                    ),
                                ],
                                spacing=1,
                                expand=True,
                            ),
                        ],
                        spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Text(
                        state.proactive_checkin_text
                        or (
                            "Hey, just checking in — you've had a packed few days and fewer walks, "
                            "which is when impulse spending tends to sneak up. Everything going okay? "
                            "Want to look at your trends together?"
                        ),
                        size=13,
                        color=t.text_secondary,
                    ),
                    ft.Row(
                        [_make_chip(lbl, dis) for lbl, dis in checkin_chips_spec],
                        wrap=True,
                        spacing=7,
                        run_spacing=7,
                    ),
                ],
                spacing=10,
            ),
            bgcolor=t.surface,
            border=ft.Border.all(1.5, t.blue_primary if not t.is_dark else t.lime),
            border_radius=ft.BorderRadius.all(14),
            padding=ft.Padding.all(15),
        )
        controls.append(checkin_card)
    else:
        def _reopen_checkin(_e: ft.ControlEvent) -> None:
            state.coach_checkin_dismissed = False
            refresh_cb()

        controls.append(
            ft.Row(
                [
                    ft.Text(
                        "Check-in snoozed — ask anything below anytime.",
                        size=12,
                        color=t.text_muted,
                        expand=True,
                    ),
                    ft.TextButton(
                        content=ft.Text("Show check-in", size=12),
                        on_click=_reopen_checkin,
                    ),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )

    # --- Monitoring Chat ---
    question_field = ft.TextField(
        label="Ask Warren..." if compact else "Chat about your spending habits or savings...",
        hint_text="e.g. How was my week?" if compact else "e.g. How did my steps and spending line up this week?",
        border_radius=ft.BorderRadius.all(10),
        color=t.text_primary,
        dense=compact,
        expand=True,
    )

    def _on_send(_e: ft.ControlEvent) -> None:
        _submit_question(question_field.value or "")

    question_field.on_submit = _on_send

    send_control: ft.Control = (
        ft.IconButton(
            icon=ft.Icons.SEND_ROUNDED,
            icon_color=t.lime_text,
            bgcolor=t.lime,
            tooltip="Send message",
            on_click=_on_send,
        )
        if compact
        else ft.FilledButton(
            content=ft.Row(
                [ft.Icon(ft.Icons.SEND_ROUNDED, size=15), ft.Text("Send", size=12.5)],
                spacing=5,
                tight=True,
            ),
            on_click=_on_send,
            style=ft.ButtonStyle(
                bgcolor=t.lime,
                color=t.lime_text,
            ),
        )
    )

    history_controls: list[ft.Control] = []
    if not state.chat_history:
        history_controls.append(
            ft.Container(
                content=ft.Text(
                    "Tap one of the check-in chips above or ask a question below. Warren cites your real schedule, steps, spending, and savings numbers.",
                    size=12.5,
                    color=t.text_muted,
                ),
                bgcolor=t.surface_alt,
                border_radius=ft.BorderRadius.all(10),
                padding=ft.Padding.all(13),
            )
        )
    else:
        for q_text, ans in reversed(state.chat_history):
            history_controls.append(
                ft.Column(
                    [
                        ft.Container(
                            content=ft.Text(
                                f"You: {q_text}",
                                size=12.5,
                                weight=ft.FontWeight.W_600,
                                color=t.text_primary,
                            ),
                            bgcolor=t.chip_bg,
                            border_radius=ft.BorderRadius.all(10),
                            padding=ft.Padding.symmetric(horizontal=12, vertical=8),
                        ),
                        _render_reply_card(ans, state),
                    ],
                    spacing=6,
                )
            )

    chat_panel = build_card(
        ft.Column(
            [
                ft.Text(
                    "Pattern & Habit Chat",
                    size=15,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                ),
                ft.Row(
                    [
                        question_field,
                        send_control,
                    ],
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Column(history_controls, spacing=12),
            ],
            spacing=12,
        ),
        theme=t,
        padding=14 if compact else 18,
    )
    controls.append(chat_panel)

    return ft.Column(
        controls,
        spacing=14 if compact else 16,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
