"""Security Print Flet 1.1.4 Calendar view (1-tap Android phone sync + .ics fallback)."""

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
from theme import LIGHT_PALETTE, ThemePalette, build_badge, build_card, build_pill_button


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
    get_palette: Callable[[], ThemePalette] = lambda: LIGHT_PALETTE,
) -> tuple[ft.Column, Callable[[str], None]]:
    """Build Warren's Security Print Calendar screen (Light & Dark aware)."""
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
    top_bar_slot = ft.Container()
    range_slot = ft.Container()

    def _filtered_events() -> list[CalendarEvent]:
        if not events or selected_range == "all":
            return events
        today = datetime.now(local_tz()).date()
        span = 7 if selected_range == "7d" else 30
        horizon = today + timedelta(days=span)
        upcoming = [ev for ev in events if today <= ev.start.date() <= horizon]
        return upcoming if upcoming else events

    def _day_card(day: date, day_events: list[CalendarEvent], pal: ThemePalette) -> ft.Container:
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
                    ft.Text(day_label, size=14, weight=ft.FontWeight.W_800, color=pal.ink, expand=True),
                    build_badge(busy_label, pal, tone="outline"),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            ft.Divider(height=1, color=pal.line),
        ]

        for ev in day_events:
            time_text = "All day" if ev.is_all_day else f"{ev.start.strftime('%H:%M')}–{ev.end.strftime('%H:%M')}"
            ev_lines: list[ft.Control] = [
                ft.Text(time_text, size=12, weight=ft.FontWeight.W_700, color=pal.intaglio),
                ft.Text(ev.title, size=14, weight=ft.FontWeight.W_600, color=pal.ink),
            ]
            if ev.location:
                ev_lines.append(ft.Text(ev.location, size=12, color=pal.ink_muted))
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
                    content=build_badge(free_summary, pal, tone="teal"),
                    padding=ft.Padding.only(top=4),
                )
            )

        return build_card(ft.Column(rows, spacing=6, tight=True), pal, padding=14, radius=16)

    async def _connect_clicked(_e) -> None:
        nonlocal busy
        if busy:
            return
        busy = True
        status.value = "Requesting calendar access…"
        status.visible = True
        render_header()
        page.update()
        try:
            await on_connect_phone()
        finally:
            busy = False
            reload()
            page.update()

    async def _sync_clicked(_e) -> None:
        nonlocal busy
        if busy:
            return
        busy = True
        status.value = "Syncing calendar…"
        status.visible = True
        render_header()
        page.update()
        try:
            await on_sync_now()
        finally:
            busy = False
            reload()
            page.update()

    async def _import_clicked(_e) -> None:
        if not busy:
            await on_open_import()

    def _set_range(key: str):
        async def _handler(_e) -> None:
            nonlocal selected_range
            selected_range = key
            render()
            page.update()

        return _handler

    def render_header() -> None:
        pal = get_palette()
        subtitle.color = pal.ink_muted
        status.color = pal.ink_muted
        sync_btn = ft.IconButton(
            ft.Icons.REFRESH,
            tooltip="Sync calendar",
            icon_color=pal.intaglio,
            disabled=busy,
            on_click=_sync_clicked,
        )
        import_btn = ft.IconButton(
            ft.Icons.UPLOAD_FILE,
            tooltip="Import .ics file or link",
            icon_color=pal.ink_muted,
            disabled=busy,
            on_click=_import_clicked,
        )
        top_bar_slot.content = ft.Row(
            [subtitle, sync_btn, import_btn],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=2,
        )
        range_slot.content = ft.Row(
            [
                build_pill_button(
                    "7 days",
                    pal,
                    variant="primary" if selected_range == "7d" else "outline",
                    height=34,
                    on_click=_set_range("7d"),
                ),
                build_pill_button(
                    "30 days",
                    pal,
                    variant="primary" if selected_range == "30d" else "outline",
                    height=34,
                    on_click=_set_range("30d"),
                ),
                build_pill_button(
                    "All",
                    pal,
                    variant="primary" if selected_range == "all" else "outline",
                    height=34,
                    on_click=_set_range("all"),
                ),
            ],
            wrap=True,
            spacing=8,
            run_spacing=6,
        )

    def _render_empty(cfg: CalendarConfig, pal: ThemePalette) -> ft.Container:
        if is_android:
            primary_btn = build_pill_button(
                "Connect Phone Calendar",
                pal,
                icon=ft.Icons.CALENDAR_MONTH,
                variant="primary",
                height=48,
                on_click=_connect_clicked,
                expand=True,
            )
            desc = (
                "Tap once to allow Warren to read the calendars already synced on your phone "
                "(Google Calendar, Neptun, Outlook, etc.). Stored locally on your device."
            )
        else:
            primary_btn = build_pill_button(
                "Import .ics file or link",
                pal,
                icon=ft.Icons.UPLOAD_FILE,
                variant="primary",
                height=48,
                on_click=_import_clicked,
                expand=True,
            )
            desc = (
                "On Android, Warren connects to your phone's calendar with 1 tap. "
                "On desktop, import an .ics calendar file or paste a Google/Neptun iCal link."
            )

        body_controls: list[ft.Control] = [
            ft.Icon(ft.Icons.CALENDAR_MONTH_OUTLINED, size=40, color=pal.intaglio),
            ft.Text(
                "No calendar connected yet" if not cfg.is_configured else "No events found in range",
                size=17,
                weight=ft.FontWeight.W_800,
                color=pal.ink,
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Text(desc, size=13, color=pal.ink_muted, text_align=ft.TextAlign.CENTER),
            ft.Row([primary_btn]),
        ]
        if is_android:
            body_controls.append(
                build_pill_button(
                    "Import .ics file or link instead",
                    pal,
                    variant="subtle",
                    on_click=_import_clicked,
                )
            )
        return build_card(
            ft.Column(
                body_controls,
                spacing=12,
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            pal,
            padding=24,
            radius=18,
        )

    def render() -> None:
        pal = get_palette()
        cfg = get_config()
        render_header()

        if cfg.use_device_calendar:
            subtitle.value = f"{cfg.mode_label} · {len(events)} events"
        elif cfg.is_configured:
            subtitle.value = f"{cfg.mode_label} · {len(events)} events"
        elif events:
            subtitle.value = f"Imported · {len(events)} events"
        else:
            subtitle.value = "Phone Calendar · Not connected"

        visible_events = _filtered_events()
        if not visible_events:
            event_list.controls = [_render_empty(cfg, pal)]
            return

        grouped: dict[date, list[CalendarEvent]] = defaultdict(list)
        for ev in visible_events:
            grouped[ev.start.date()].append(ev)
        event_list.controls = [_day_card(day, grouped[day], pal) for day in sorted(grouped)]

    def reload(status_message: str = "") -> None:
        nonlocal events
        try:
            events = store.load_events()
        except Exception:
            events = []
        if status_message:
            status.value = status_message
            status.visible = True
        elif not busy:
            status.visible = False
        render()

    reload()
    view = ft.Column(
        [top_bar_slot, range_slot, status, event_list],
        expand=True,
        spacing=10,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    return view, reload
