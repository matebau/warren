"""Minimalistic, Android-friendly Flet view for inspecting synced calendar events."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Awaitable, Callable
from datetime import date, datetime, timedelta

import flet as ft

from calendar_sync import (
    CalendarConfig,
    CalendarEvent,
    CalendarStore,
    compute_free_slots,
    local_tz,
)


def _format_duration(minutes: int) -> str:
    hours, rem = divmod(minutes, 60)
    if hours and rem:
        return f"{hours}h {rem}m"
    if hours:
        return f"{hours}h"
    return f"{rem}m"


def create_calendar_view(
    page: ft.Page,
    store: CalendarStore,
    get_config: Callable[[], CalendarConfig],
    on_connect_phone: Callable[[], Awaitable[None]],
    on_sync_now: Callable[[], Awaitable[None]],
    on_open_import: Callable[[], Awaitable[None]],
    *,
    is_android: bool = False,
) -> tuple[ft.Column, Callable[[str], None]]:
    """Build a clean, single-column phone-friendly Calendar screen."""
    selected_range = "30d"  # "7d" | "30d" | "all"
    busy = False
    events: list[CalendarEvent] = []

    subtitle = ft.Text(
        "Not connected",
        size=13,
        expand=True,
        max_lines=1,
        overflow=ft.TextOverflow.ELLIPSIS,
    )
    status = ft.Text(size=12, visible=False)
    event_list = ft.ListView(expand=True, spacing=10)

    def _filtered_events() -> list[CalendarEvent]:
        if not events or selected_range == "all":
            return events
        today = datetime.now(local_tz()).date()
        span = 7 if selected_range == "7d" else 30
        horizon = today + timedelta(days=span)
        upcoming = [ev for ev in events if today <= ev.start.date() <= horizon]
        return upcoming if upcoming else events

    def _day_card(day: date, day_events: list[CalendarEvent]) -> ft.Container:
        today = datetime.now(local_tz()).date()
        day_label = day.strftime("%a, %b %d")
        if day == today:
            day_label = f"Today · {day_label}"
        elif day == today + timedelta(days=1):
            day_label = f"Tomorrow · {day_label}"

        timed_mins = sum(ev.duration_minutes for ev in day_events if not ev.is_all_day)
        busy_label = _format_duration(timed_mins) if timed_mins else "All-day"

        rows: list[ft.Control] = [
            ft.Row(
                [
                    ft.Text(day_label, size=14, weight=ft.FontWeight.W_700, expand=True),
                    ft.Text(busy_label, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.Divider(height=1),
        ]

        for ev in day_events:
            time_text = "All day" if ev.is_all_day else f"{ev.start.strftime('%H:%M')}–{ev.end.strftime('%H:%M')}"
            ev_lines: list[ft.Control] = [
                ft.Text(time_text, size=12, weight=ft.FontWeight.W_600, color=ft.Colors.PRIMARY),
                ft.Text(ev.title, size=14, weight=ft.FontWeight.W_500),
            ]
            if ev.location:
                ev_lines.append(
                    ft.Text(ev.location, size=12, color=ft.Colors.ON_SURFACE_VARIANT)
                )
            rows.append(
                ft.Container(
                    content=ft.Column(ev_lines, spacing=2, tight=True),
                    padding=ft.Padding.symmetric(vertical=4),
                )
            )

        free_slots = compute_free_slots(day_events, day, min_minutes=60)
        if free_slots:
            best = max(free_slots, key=lambda s: s.duration_minutes)
            free_summary = (
                f"Best free window: {best.start.strftime('%H:%M')}–{best.end.strftime('%H:%M')} "
                f"({_format_duration(best.duration_minutes)})"
            )
            rows.append(
                ft.Container(
                    content=ft.Text(free_summary, size=12, color=ft.Colors.PRIMARY),
                    padding=ft.Padding.only(top=4),
                )
            )

        return ft.Container(
            content=ft.Column(rows, spacing=6, tight=True),
            padding=12,
            border_radius=12,
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
        )

    def _render_list() -> None:
        cfg = get_config()
        if cfg.use_device_calendar:
            subtitle.value = f"Phone calendar · {len(events)} events"
        elif cfg.is_configured:
            subtitle.value = f"{cfg.mode_label} · {len(events)} events"
        elif events:
            subtitle.value = f"{len(events)} imported events"
        else:
            subtitle.value = "Calendar not connected"

        shown = _filtered_events()
        if not shown:
            actions: list[ft.Control] = []
            if is_android:
                actions.append(
                    ft.Row(
                        [
                            ft.FilledButton(
                                "Connect Phone Calendar",
                                icon=ft.Icons.CALENDAR_MONTH,
                                on_click=_handle_connect_phone,
                                expand=True,
                            )
                        ]
                    )
                )
            actions.append(
                ft.Row(
                    [
                        ft.TextButton(
                            "Import .ics file or link",
                            icon=ft.Icons.UPLOAD_FILE,
                            on_click=_handle_open_import,
                        )
                    ]
                )
            )
            empty_controls: list[ft.Control] = [
                ft.Text("Connect your calendar", size=16, weight=ft.FontWeight.W_600),
                ft.Text(
                    (
                        "Tap once to allow Warren to read your phone's calendar (Google Calendar, Neptun, etc.)."
                        if is_android
                        else "Import a calendar .ics file or iCal link to view your schedule here."
                    ),
                    size=13,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                *actions,
            ]
            event_list.controls = [
                ft.Container(
                    content=ft.Column(empty_controls, spacing=10, tight=True),
                    padding=16,
                    border_radius=12,
                    bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
                )
            ]
        else:
            grouped: dict[date, list[CalendarEvent]] = defaultdict(list)
            for ev in shown:
                grouped[ev.start.date()].append(ev)
            event_list.controls = [
                _day_card(day, grouped[day])
                for day in sorted(grouped.keys())
            ]

        for range_key, btn in range_buttons.items():
            btn.disabled = busy
            if range_key == selected_range:
                btn.style = ft.ButtonStyle(
                    bgcolor=ft.Colors.PRIMARY,
                    color=ft.Colors.ON_PRIMARY,
                )
            else:
                btn.style = None

        sync_button.disabled = busy
        import_button.disabled = busy

    def reload_from_store(message: str = "") -> None:
        nonlocal events
        try:
            events = store.load_events()
        except Exception:
            events = []
        status.value = message
        status.visible = bool(message)
        _render_list()

    async def _handle_connect_phone(event) -> None:
        nonlocal busy
        if busy:
            return
        busy = True
        status.value = "Requesting calendar access…"
        status.visible = True
        _render_list()
        page.update()
        try:
            await on_connect_phone()
        finally:
            busy = False
            _render_list()
            page.update()

    async def _handle_sync_now(event) -> None:
        nonlocal busy
        if busy:
            return
        busy = True
        status.value = "Syncing calendar…"
        status.visible = True
        _render_list()
        page.update()
        try:
            await on_sync_now()
        finally:
            busy = False
            _render_list()
            page.update()

    async def _handle_open_import(event) -> None:
        if not busy:
            await on_open_import()

    def _make_range_handler(key: str):
        async def _handler(event) -> None:
            nonlocal selected_range
            if busy:
                return
            selected_range = key
            _render_list()
            page.update()

        return _handler

    range_buttons: dict[str, ft.OutlinedButton] = {
        "7d": ft.OutlinedButton("7 days", on_click=_make_range_handler("7d")),
        "30d": ft.OutlinedButton("30 days", on_click=_make_range_handler("30d")),
        "all": ft.OutlinedButton("All", on_click=_make_range_handler("all")),
    }
    sync_button = ft.IconButton(ft.Icons.REFRESH, tooltip="Sync calendar", on_click=_handle_sync_now)
    import_button = ft.IconButton(ft.Icons.UPLOAD_FILE, tooltip="Import .ics / link", on_click=_handle_open_import)

    reload_from_store()

    view = ft.Column(
        [
            ft.Row([subtitle, sync_button, import_button], vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Row(list(range_buttons.values()), spacing=8, wrap=True),
            status,
            event_list,
        ],
        spacing=10,
        expand=True,
    )
    return view, reload_from_store
