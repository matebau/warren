"""Profile & Account view — Guest Mode default + Sign In / Create Account (v004)."""

from __future__ import annotations

from typing import Callable
import flet as ft

from ..state import AppState
from ..theme import build_badge, build_card, build_pill_button, build_section_title


def build_profile_view(
    state: AppState,
    refresh_cb: Callable[[], None],
) -> ft.Control:
    """Build the Profile overlay screen (Guest Mode, Sign In, Create Account)."""
    t = state.theme
    compact = state.is_phone
    profile = state.current_profile

    def _close_profile(_e: ft.ControlEvent) -> None:
        state.show_profile_view = False
        state.profile_feedback = ""
        refresh_cb()

    def _set_auth_mode(mode: str) -> Callable[[ft.ControlEvent], None]:
        def _handler(_e: ft.ControlEvent) -> None:
            state.profile_auth_mode = "register" if mode == "register" else "signin"
            state.profile_feedback = ""
            refresh_cb()

        return _handler

    def _on_sign_out(_e: ft.ControlEvent) -> None:
        state.sign_out_to_guest()
        state.profile_feedback = "Switched to Guest Mode. Your guest planner is active."
        state.profile_feedback_is_error = False
        refresh_cb()

    back_btn = build_pill_button(
        "Back",
        active=False,
        on_click=_close_profile,
        theme=t,
        icon=ft.Icons.ARROW_BACK,
        font_size=12,
    )

    header = build_section_title(
        title="Profile & Account",
        subtitle="Use Warren right away in Guest Mode or save your Financial Plan to a local account.",
        theme=t,
        trailing=back_btn,
        compact=compact,
    )

    # Current Status Card
    avatar = ft.Container(
        content=ft.Text(
            profile.initials,
            size=18,
            weight=ft.FontWeight.W_900,
            color="#FFFFFF" if not profile.is_guest else t.navy,
        ),
        width=48,
        height=48,
        alignment=ft.Alignment.CENTER,
        border_radius=ft.BorderRadius.all(999),
        bgcolor=t.lime if profile.is_guest else t.blue_primary,
    )

    status_badge = build_badge(
        "GUEST MODE" if profile.is_guest else "SIGNED IN",
        bgcolor=t.lime if profile.is_guest else t.success_bg,
        text_color=t.lime_text if profile.is_guest else t.stress_low,
        icon=ft.Icons.PERSON_OUTLINE if profile.is_guest else ft.Icons.VERIFIED_USER,
    )

    status_items: list[ft.Control] = [
        ft.Row(
            [
                avatar,
                ft.Column(
                    [
                        ft.Text(
                            profile.name,
                            size=16,
                            weight=ft.FontWeight.W_800,
                            color=t.text_primary,
                        ),
                        ft.Text(
                            profile.email if profile.email else "Local Guest Session · Stored on device",
                            size=12,
                            color=t.text_muted,
                        ),
                    ],
                    spacing=2,
                    expand=True,
                ),
            ],
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        ft.Row([status_badge], wrap=True, spacing=6),
    ]

    if not profile.is_guest:
        status_items.append(
            ft.Row(
                [
                    build_pill_button(
                        "Sign Out · Continue as Guest",
                        active=False,
                        on_click=_on_sign_out,
                        theme=t,
                        icon=ft.Icons.LOGOUT,
                        expand=compact,
                    )
                ]
            )
        )

    status_card = build_card(
        ft.Column(status_items, spacing=10),
        theme=t,
        padding=16,
        bgcolor="#FFFFFF" if not t.is_dark else t.surface,
    )

    controls: list[ft.Control] = [header, status_card]

    # Feedback banner
    if state.profile_feedback:
        controls.append(
            ft.Container(
                content=ft.Text(
                    state.profile_feedback,
                    size=12.5,
                    weight=ft.FontWeight.W_600,
                    color=t.stress_high if state.profile_feedback_is_error else t.stress_low,
                ),
                bgcolor=t.danger_bg if state.profile_feedback_is_error else t.success_bg,
                border=ft.Border.all(
                    1, t.stress_high if state.profile_feedback_is_error else t.stress_low
                ),
                border_radius=ft.BorderRadius.all(12),
                padding=ft.Padding.symmetric(horizontal=14, vertical=10),
            )
        )

    # Auth Card (Sign In <-> Create Account)
    mode_switch = ft.Row(
        [
            build_pill_button(
                "Sign In",
                state.profile_auth_mode == "signin",
                _set_auth_mode("signin"),
                theme=t,
                expand=compact,
            ),
            build_pill_button(
                "Create Account",
                state.profile_auth_mode == "register",
                _set_auth_mode("register"),
                theme=t,
                expand=compact,
            ),
        ],
        spacing=8,
    )

    name_field = ft.TextField(
        label="Full Name",
        hint_text="e.g. Alex Nagy",
        border_radius=ft.BorderRadius.all(12),
        color=t.text_primary,
        dense=compact,
    )
    email_field = ft.TextField(
        label="Email Address",
        hint_text="you@example.com",
        border_radius=ft.BorderRadius.all(12),
        color=t.text_primary,
        dense=compact,
    )
    password_field = ft.TextField(
        label="Password",
        hint_text="At least 4 characters",
        password=True,
        can_reveal_password=True,
        border_radius=ft.BorderRadius.all(12),
        color=t.text_primary,
        dense=compact,
    )

    def _on_submit_auth(_e: ft.ControlEvent) -> None:
        try:
            if state.profile_auth_mode == "register":
                user = state.profile_store.register(
                    name=name_field.value or "",
                    email=email_field.value or "",
                    password=password_field.value or "",
                )
                state.set_profile(user)
                state.profile_feedback = f"Welcome, {user.name}! Your local account & Financial Plan are ready."
                state.profile_feedback_is_error = False
            else:
                user = state.profile_store.login(
                    email=email_field.value or "",
                    password=password_field.value or "",
                )
                state.set_profile(user)
                state.profile_feedback = f"Signed in as {user.name}. Your Financial Plan is loaded."
                state.profile_feedback_is_error = False
        except ValueError as err:
            state.profile_feedback = str(err)
            state.profile_feedback_is_error = True
        refresh_cb()

    form_fields: list[ft.Control] = [
        mode_switch,
        ft.Text(
            "Sign in to your local Warren profile."
            if state.profile_auth_mode == "signin"
            else "Create a local on-device profile (salted PBKDF2 password hash).",
            size=12,
            color=t.text_muted,
        ),
    ]
    if state.profile_auth_mode == "register":
        form_fields.append(name_field)
    form_fields.extend(
        [
            email_field,
            password_field,
            ft.Row(
                [
                    build_pill_button(
                        "Sign In" if state.profile_auth_mode == "signin" else "Create Account",
                        active=True,
                        on_click=_on_submit_auth,
                        theme=t,
                        icon=ft.Icons.LOGIN if state.profile_auth_mode == "signin" else ft.Icons.PERSON_ADD,
                        expand=True,
                    )
                ]
            ),
            ft.Row(
                [
                    build_pill_button(
                        "Continue as Guest",
                        active=False,
                        on_click=_close_profile,
                        theme=t,
                        expand=True,
                    )
                ]
            ),
        ]
    )

    auth_card = build_card(
        ft.Column(form_fields, spacing=11),
        theme=t,
        padding=16,
        bgcolor="#FFFFFF" if not t.is_dark else t.surface,
    )
    controls.append(auth_card)

    return ft.Column(
        controls,
        spacing=14 if compact else 16,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
