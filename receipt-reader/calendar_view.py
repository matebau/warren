"""Minimalistic, Android-friendly Flet view for inspecting synced calendar events."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Awaitable, Callable
from datetime import date, datetime, timedelta

import flet as ft

from calendar_sync import (
    CalendarConfig,
    CalendarError,
    CalendarEvent,
    CalendarStore,
    compute_free_slots,
    local_tz,
    sync_calendar,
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
    on_open_setup: Callable[[], Awaitable[None]],
) -> tuple[ft.Column, Callable[[], None]]:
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
        # If all synced events are in another month (e.g., imported semester/demo feed), show them cleanly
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
        if cfg.email and cfg.is_configured:
            subtitle.value = f"{cfg.email} · {cfg.mode_label}"
        elif cfg.email:
            subtitle.value = f"{cfg.email} · {len(events)} saved" if events else cfg.email
        elif cfg.is_configured:
            subtitle.value = f"Connected · {cfg.mode_label}"
        else:
            subtitle.value = f"{len(events)} imported events" if events else "No calendar connected"

        shown = _filtered_events()
        if not shown:
            empty_controls: list[ft.Control] = [
                ft.Text("No calendar events yet.", size=15, weight=ft.FontWeight.W_600),
                ft.Text(
                    "Set your email and Google Calendar link (or upload an .ics file) in Profile to see your schedule here.",
                    size=13,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                ft.Row(
                    [ft.FilledButton("Set up Calendar", icon=ft.Icons.CALENDAR_MONTH, on_click=_open_setup)],
                ),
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
        setup_button.disabled = busy

    def reload_from_store(message: str = "") -> None:
        nonlocal events
        try:
            events = store.load_events()
        except Exception:
            events = []
        status.value = message
        status.visible = bool(message)
        _render_list()

    async def _open_setup(event) -> None:
        if not busy:
            await on_open_setup()

    async def _sync_now(event) -> None:
        nonlocal busy, events
        if busy:
            return
        cfg = get_config()
        if not cfg.is_configured:
            status.value = "Add your calendar link or access token in Profile first."
            status.visible = True
            page.update()
            return
        busy = True
        status.value = "Syncing calendar…"
        status.visible = True
        _render_list()
        page.update()
        try:
            events = await asyncio.to_thread(sync_calendar, cfg, store)
            status.value = f"Synced {len(events)} events."
        except CalendarError as exc:
            status.value = str(exc)
        except Exception as exc:
            status.value = f"Calendar sync failed. {exc}"
        finally:
            busy = False
            status.visible = bool(status.value)
            _render_list()
            page.update()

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
    sync_button = ft.IconButton(ft.Icons.REFRESH, tooltip="Sync calendar", on_click=_sync_now)
    setup_button = ft.IconButton(ft.Icons.SETTINGS_OUTLINED, tooltip="Calendar setup", on_click=_open_setup)

    reload_from_store()

    view = ft.Column(
        [
            ft.Row([subtitle, sync_button, setup_button], vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Row(list(range_buttons.values()), spacing=8, wrap=True),
            status,
            event_list,
        ],
        spacing=10,
        expand=True,
    )
    return view, reload_from_store
