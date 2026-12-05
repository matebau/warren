"""Warren Coach (Lightweight) view — Impulse Check-In + Ask Warren Chat."""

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
        return t.stress_high, "#FFFFFF"
    if v == "SWAP":
        return t.stress_moderate, "#FFFFFF"
    if v == "GO AHEAD":
        return t.stress_low, "#FFFFFF"
    return t.lime, t.lime_text


def _render_reply_card(reply: CoachReply, state: AppState) -> ft.Container:
    t = state.theme
    bg, fg = _verdict_colors(reply.verdict, state)
    metric_chips = [
        build_badge(m, bgcolor=t.surface_alt, text_color=t.text_secondary)
        for m in reply.cited_metrics
    ]
    rows: list[ft.Control] = [
        ft.Row(
            [
                build_badge(reply.verdict, bgcolor=bg, text_color=fg),
                ft.Text(
                    reply.headline,
                    size=14,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                    expand=True,
                ),
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        ft.Text(reply.message, size=13, color=t.text_secondary),
    ]
    if reply.alternative:
        rows.append(
            ft.Container(
                content=ft.Text(
                    f"Suggested Swap / Action: {reply.alternative}",
                    size=12.5,
                    weight=ft.FontWeight.W_600,
                    color=t.text_primary,
                ),
                bgcolor=t.lime_soft,
                border_radius=ft.BorderRadius.all(8),
                padding=ft.Padding.symmetric(horizontal=10, vertical=8),
            )
        )
    if metric_chips:
        rows.append(ft.Row(metric_chips, wrap=True, spacing=6))

    return build_card(
        ft.Column(rows, spacing=8),
        theme=t,
        padding=14,
        bgcolor=t.bg if not t.is_dark else t.surface_alt,
        border_color=bg,
    )


def build_coach_view(
    state: AppState,
    refresh_cb: Callable[[], None],
) -> ft.Control:
    """Build the Warren Coach Flet control tree."""
    t = state.theme

    header = build_section_title(
        title="Warren Coach",
        subtitle=(
            f"Tone: {state.coach_tone} · Compact ~500-token context packing "
            "(offline MockCoachProvider; plug in Gemini in adapters/coach_adapter.py)."
        ),
        theme=t,
        trailing=build_badge(
            "OFFLINE COACH READY",
            bgcolor=t.lime,
            text_color=t.lime_text,
            icon=ft.Icons.PSYCHOLOGY,
        ),
    )

    # --- Left Panel: "Should I Buy This?" Impulse Check-In ---
    item_field = ft.TextField(
        label="What are you thinking of buying?",
        hint_text="e.g. Wolt burger menu, Milka chocolate, iced latte",
        border_radius=ft.BorderRadius.all(10),
        color=t.text_primary,
    )
    price_field = ft.TextField(
        label="Price (HUF)",
        hint_text="e.g. 3890",
        value="3890",
        border_radius=ft.BorderRadius.all(10),
        color=t.text_primary,
    )
    mood_dropdown = ft.Dropdown(
        label="How are you feeling right now?",
        value="Stressed",
        options=[
            ft.DropdownOption("Stressed"),
            ft.DropdownOption("Tired"),
            ft.DropdownOption("Hungry"),
            ft.DropdownOption("Planned"),
        ],
        width=260,
    )

    def _on_check_purchase(_e: ft.ControlEvent) -> None:
        raw_item = (item_field.value or "Late-night snack").strip()
        raw_price = (price_field.value or "0").replace(" ", "").replace(",", "")
        try:
            price_val = max(0, int(float(raw_price)))
        except ValueError:
            price_val = 2500
        mood_val = mood_dropdown.value or "Stressed"
        ctx = build_compact_context(state)
        state.last_check_reply = state.coach_provider.check_purchase(
            item=raw_item,
            price_huf=price_val,
            mood=mood_val,
            context=ctx,
        )
        refresh_cb()

    check_children: list[ft.Control] = [
        ft.Text(
            "Should I Buy This?",
            size=16,
            weight=ft.FontWeight.W_700,
            color=t.text_primary,
        ),
        ft.Text(
            "Run a 5-second behavioral check before an impulse treat or delivery order.",
            size=12,
            color=t.text_muted,
        ),
        item_field,
        ft.Row([ft.Container(content=price_field, expand=True), mood_dropdown], spacing=10, wrap=True),
        ft.FilledButton(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.CHECK_CIRCLE, size=16),
                    ft.Text("Ask Warren Before Buying", size=13, weight=ft.FontWeight.W_700),
                ],
                spacing=6,
                tight=True,
            ),
            on_click=_on_check_purchase,
            style=ft.ButtonStyle(
                bgcolor=t.navy if not t.is_dark else t.blue_primary,
                color="#FFFFFF" if not t.is_dark else "#081126",
            ),
        ),
    ]
    if state.last_check_reply is not None:
        check_children.append(_render_reply_card(state.last_check_reply, state))

    check_panel = build_card(
        ft.Column(check_children, spacing=12),
        theme=t,
        expand=2,
    )

    # --- Right Panel: "Ask Warren" Lightweight Chat ---
    question_field = ft.TextField(
        label="Ask Warren about your patterns...",
        hint_text="Type a question or click a starter chip below",
        border_radius=ft.BorderRadius.all(10),
        color=t.text_primary,
        expand=True,
    )

    def _submit_question(text: str) -> None:
        clean = text.strip()
        if not clean:
            return
        ctx = build_compact_context(state)
        reply = state.coach_provider.ask(clean, ctx)
        state.chat_history.append((clean, reply))
        if len(state.chat_history) > 12:
            state.chat_history = state.chat_history[-12:]
        refresh_cb()

    def _on_send(_e: ft.ControlEvent) -> None:
        _submit_question(question_field.value or "")

    question_field.on_submit = _on_send

    starter_prompts = [
        "Why did I spend more in mid-December?",
        "When is my best free window this week?",
        "How are my steps linked to spending?",
    ]

    def _make_starter(prompt_text: str) -> ft.Control:
        def _handler(_e: ft.ControlEvent) -> None:
            _submit_question(prompt_text)

        return ft.OutlinedButton(
            content=ft.Text(prompt_text, size=11.5, color=t.text_secondary),
            on_click=_handler,
        )

    history_controls: list[ft.Control] = []
    if not state.chat_history:
        history_controls.append(
            ft.Container(
                content=ft.Text(
                    "No questions asked yet. Click one of the starter prompts above to see Warren cite your real 60-day schedule, steps, and HUF numbers!",
                    size=12.5,
                    color=t.text_muted,
                ),
                bgcolor=t.surface_alt,
                border_radius=ft.BorderRadius.all(10),
                padding=ft.Padding.all(14),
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
                    "Ask Warren",
                    size=16,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                ),
                ft.Row(
                    [_make_starter(p) for p in starter_prompts],
                    wrap=True,
                    spacing=6,
                ),
                ft.Row(
                    [
                        question_field,
                        ft.FilledButton(
                            content=ft.Row(
                                [ft.Icon(ft.Icons.SEND, size=15), ft.Text("Ask", size=12.5)],
                                spacing=5,
                                tight=True,
                            ),
                            on_click=_on_send,
                            style=ft.ButtonStyle(
                                bgcolor=t.lime,
                                color=t.lime_text,
                            ),
                        ),
                    ],
                    spacing=8,
                ),
                ft.Column(history_controls, spacing=12),
            ],
            spacing=12,
        ),
        theme=t,
        expand=3,
    )

    return ft.Column(
        [
            header,
            ft.Row(
                [check_panel, chat_panel],
                spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.START,
            ),
        ],
        spacing=16,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
