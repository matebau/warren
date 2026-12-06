"""Calendar agenda and sync controls for Warren."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Awaitable, Callable
from datetime import date, datetime, timedelta

import flet as ft

from calendar_sync import CalendarConfig, CalendarEvent, CalendarStore, compute_free_slots, local_tz
from theme import LIGHT_PALETTE, ThemePalette, build_card, build_pill_button


_RANGES = ((7, "Next 7 days"), (30, "Next 30 days"), (None, "All events"))


def create_calendar_view(
    page: ft.Page,
    store: CalendarStore,
    get_config: Callable[[], CalendarConfig],
    on_connect_phone: Callable[[], Awaitable[None]],
    on_sync_now: Callable[[], Awaitable[None]],
    on_open_import: Callable[[], Awaitable[None]],
    *,
    is_android: bool = False,
    get_palette: Callable[[], ThemePalette] = lambda: LIGHT_PALETTE,
) -> tuple[ft.Column, Callable[[str], None]]:
    selected_range: int | None = 30
    syncing = False
    events: list[CalendarEvent] = []
    status = ft.Text(size=13, visible=False)
    event_list = ft.ListView(expand=True, spacing=12)
    toolbar = ft.Container()

    def day_card(day: date, day_events: list[CalendarEvent], now: datetime, pal: ThemePalette) -> ft.Container:
        day_label = f"{day:%A}, {day.day} {day:%b}"
        if day == now.date():
            day_label = f"Today, {day.day} {day:%b}"
        elif day == now.date() + timedelta(days=1):
            day_label = f"Tomorrow, {day.day} {day:%b}"
        rows: list[ft.Control] = [
            ft.Text(day_label, size=16, weight=ft.FontWeight.W_700, color=pal.ink),
            ft.Divider(height=8, color=pal.line),
        ]
        for event in day_events:
            if event.is_all_day:
                time_label = "All day"
            elif event.start.date() != event.end.date():
                time_label = f"{event.start:%H:%M}–\n{event.end:%d %b %H:%M}"
            else:
                time_label = f"{event.start:%H:%M}–{event.end:%H:%M}"
            rows.append(ft.Row(
                [
                    ft.Text(time_label, size=13, width=92, color=pal.ink_muted),
                    ft.Column(
                        [
                            ft.Text(event.title, size=15, weight=ft.FontWeight.W_600, color=pal.ink),
                            ft.Text(event.location, size=13, color=pal.ink_muted, visible=bool(event.location)),
                        ],
                        expand=True,
                        spacing=2,
                    ),
                ],
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.START,
            ))

        if day >= now.date():
            relevant = [ev for ev in events if ev.start.date() <= day <= ev.end.date()]
            free_slots = compute_free_slots(relevant, day, min_minutes=60)
            remaining = [(max(slot.start, now), slot.end) for slot in free_slots]
            remaining = [(start, end) for start, end in remaining if end - start >= timedelta(hours=1)]
            if remaining:
                start, end = max(remaining, key=lambda span: span[1] - span[0])
                free = f"until {end:%H:%M}" if start == now else f"{start:%H:%M}–{end:%H:%M}"
                rows.append(ft.Text(f"Free {free}", size=13, color=pal.teal_ink))
        return build_card(ft.Column(rows, spacing=8), pal)

    async def connect(_event) -> None:
        await on_connect_phone()

    async def import_calendar(_event) -> None:
        if not syncing:
            await on_open_import()

    async def sync(_event) -> None:
        nonlocal syncing
        if syncing:
            return
        syncing = True
        status.value = "Syncing calendar…"
        status.visible = True
        render()
        page.update()
        try:
            await on_sync_now()
        finally:
            syncing = False
            if status.value == "Syncing calendar…":
                status.visible = False
            render()
            page.update()

    def select_range(days: int | None):
        async def handler(_event) -> None:
            nonlocal selected_range
            selected_range = days
            render()
            page.update()

        return handler

    def render() -> None:
        pal = get_palette()
        cfg = get_config()
        connected = cfg.is_configured or bool(events)
        status.color = pal.ink_muted
        toolbar.visible = connected
        if connected:
            range_button = ft.PopupMenuButton(
                tooltip="Date range",
                content=ft.Container(
                    content=ft.Row(
                        [
                            ft.Text(dict(_RANGES)[selected_range], size=14, weight=ft.FontWeight.W_600, color=pal.ink),
                            ft.Icon(ft.Icons.EXPAND_MORE, size=18, color=pal.ink_muted),
                        ],
                        spacing=4,
                        tight=True,
                    ),
                    padding=ft.Padding.symmetric(horizontal=8, vertical=10),
                ),
                items=[ft.PopupMenuItem(content=label, on_click=select_range(days)) for days, label in _RANGES],
            )
            tools: list[ft.Control] = [range_button]
            if cfg.is_configured and not cfg.file_name:
                tools.append(ft.IconButton(
                    ft.Icons.REFRESH, tooltip="Sync calendar", on_click=sync, disabled=syncing, icon_color=pal.ink,
                ))
            toolbar.content = ft.Row(tools, spacing=4, alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

        now = datetime.now(local_tz())
        today = now.date()
        grouped: dict[date, list[CalendarEvent]] = defaultdict(list)
        for event in events:
            day = event.start.date()
            if selected_range is not None:
                day = max(day, today)
                last_day = (event.end - timedelta(microseconds=1)).date()
                if last_day < day:
                    continue
                if day >= today + timedelta(days=selected_range):
                    continue
            grouped[day].append(event)

        if grouped:
            event_list.controls = [day_card(day, grouped[day], now, pal) for day in sorted(grouped)]
        elif connected:
            event_list.controls = [build_card(
                ft.Text("No events in this date range" if events else "No events synced yet", size=15, color=pal.ink),
                pal,
            )]
        else:
            button = "Connect calendar" if is_android else "Import .ics file or link"
            event_list.controls = [build_card(
                ft.Column(
                    [
                        ft.Text("No calendar connected", size=17, weight=ft.FontWeight.W_600, color=pal.ink),
                        build_pill_button(button, pal, on_click=connect if is_android else import_calendar),
                    ],
                    spacing=10,
                ),
                pal,
            )]

    def reload(status_message: str = "") -> None:
        nonlocal events
        try:
            events = store.load_events()
        except Exception:
            events = []
        if status_message or not syncing:
            status.value = status_message
            status.visible = bool(status_message)
        render()

    reload()
    view = ft.Column(
        [toolbar, status, event_list],
        expand=True,
        spacing=10,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    return view, reload
