"""Security Print Flet 1.1.4 view for Warren Chat (standalone Gemini + model picker)."""

from __future__ import annotations

import asyncio
import re
import sqlite3
from collections.abc import Awaitable, Callable
from pathlib import Path

import flet as ft

try:
    import flet_geolocator as ftg
except ImportError:
    ftg = None  # type: ignore[assignment]

from gemini_models import DEFAULT_CHAT_MODEL, GeminiModel, model_label
from llm_analytics.chat_bridge import build_personal_context_for_prompt
from theme import LIGHT_PALETTE, ThemePalette, build_badge, build_card, build_pill_button
from warren_chat import STARTER_PROMPTS, ChatError, ChatMessage, ChatReply, ChatStore, ask_gemini, chat_title


ANALYZE_TEMPLATE = (
    "Analyze my habits over the {period}. Give me 3 brief insights based on my spending, "
    "schedule, and health data, then ask if I would like to discuss any of them further."
)


def create_chat_view(
    page: ft.Page,
    store: ChatStore,
    get_api_key: Callable[[], str],
    *,
    get_available_models: Callable[[], Awaitable[tuple[GeminiModel, ...]]] | None = None,
    get_palette: Callable[[], ThemePalette] = lambda: LIGHT_PALETTE,
    storage_root: Path | None = None,
    get_health_days: Callable[[], Awaitable[dict]] | None = None,
) -> tuple[ft.Column, ft.Container, list[ft.Control], Callable[..., None]]:
    chat_id: int | None = None
    title = ft.Text("Warren Chat", size=15, weight=ft.FontWeight.W_800, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
    messages: list[ChatMessage] = []
    live_replies: dict[int, ChatReply] = {}
    location: str | None = None
    location_label = ""
    busy = False
    model_override: str | None = None
    use_my_data = False
    data_dialog_open = False
    show_quick_tray = False
    show_analyze_periods = False

    thread = ft.ListView(expand=True, spacing=10, auto_scroll=True)
    status = ft.Text(size=12, visible=False)
    composer = ft.TextField(
        hint_text="Message Warren…",
        expand=True,
        multiline=True,
        min_lines=1,
        max_lines=4,
        shift_enter=True,
        border_radius=20,
    )
    compact_link_style = ft.ButtonStyle(
        padding=ft.Padding.symmetric(horizontal=8),
        visual_density=ft.VisualDensity.COMPACT,
    )

    def message_card(message: ChatMessage) -> ft.Container:
        pal = get_palette()
        user = message.role == "user"
        text_color = pal.on_intaglio if user else pal.ink
        role_color = pal.lime if user else pal.intaglio
        body = (
            ft.Text(message.text, selectable=True, color=text_color)
            if user
            else ft.Markdown(message.text, selectable=True, extension_set=ft.MarkdownExtensionSet.GITHUB_WEB)
        )
        content: list[ft.Control] = [
            ft.Text("YOU" if user else "WARREN", size=10, weight=ft.FontWeight.W_800, color=role_color),
            body,
        ]
        reply = live_replies.get(message.id)
        if reply and reply.sources:
            content.append(ft.Text("Sources", size=11, weight=ft.FontWeight.W_700, color=pal.ink_muted))
            content.append(
                ft.Row(
                    [ft.TextButton(link.title, url=link.url, style=compact_link_style) for link in reply.sources],
                    spacing=4,
                    run_spacing=2,
                    wrap=True,
                )
            )
        if reply and reply.suggestions:
            content.append(
                ft.Text("Google Search suggestions", size=11, weight=ft.FontWeight.W_700, color=pal.ink_muted)
            )
            content.append(
                ft.Row(
                    [ft.OutlinedButton(link.title, url=link.url, style=compact_link_style) for link in reply.suggestions],
                    spacing=4,
                    run_spacing=2,
                    wrap=True,
                )
            )
        return ft.Container(
            content=ft.Column(content, spacing=4, tight=True),
            padding=14,
            border_radius=16,
            bgcolor=pal.intaglio if user else pal.paper_tint,
            border=None if user else ft.Border.all(1, pal.line),
        )

    def thinking_bubble() -> ft.Container:
        pal = get_palette()
        label = "Reading your data & thinking…" if (use_my_data and storage_root is not None) else "Thinking…"
        return ft.Container(
            bgcolor=pal.paper_tint,
            border=ft.Border.all(1, pal.line),
            border_radius=16,
            padding=14,
            content=ft.Column(
                [
                    ft.Text("WARREN", size=10, weight=ft.FontWeight.W_800, color=pal.intaglio),
                    ft.Row(
                        [
                            ft.ProgressRing(width=16, height=16, stroke_width=2, color=pal.intaglio),
                            ft.Text(label, size=13, color=pal.ink_muted, expand=True),
                        ],
                        spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ],
                spacing=6,
                tight=True,
            ),
        )

    def render_thread() -> None:
        pal = get_palette()
        if messages:
            controls = [message_card(msg) for msg in messages]
            if busy:
                controls.append(thinking_bubble())
            thread.controls = controls
            return
        thread.controls = [
            ft.Container(
                bgcolor=pal.paper_tint,
                border=ft.Border.all(1, pal.line),
                border_radius=18,
                padding=20,
                content=ft.Column(
                    [
                        build_badge("WARREN AI", pal, tone="lime"),
                        ft.Text("Ask Warren anything", size=17, weight=ft.FontWeight.W_800, color=pal.ink),
                        ft.Text(
                            "Compare product prices, look for local deals, or ask money & planning questions. "
                            "Tap the sparkle icon below for quick prompts.",
                            size=13,
                            color=pal.ink_muted,
                        ),
                    ],
                    spacing=8,
                    tight=True,
                ),
            )
        ]

    def selected_model() -> str:
        return model_override or DEFAULT_CHAT_MODEL

    def refresh_model(*, reset_selection: bool = False) -> None:
        nonlocal model_override
        pal = get_palette()
        if reset_selection:
            model_override = None
        title.color = pal.ink
        model_text.value = model_label(selected_model())
        model_text.color = pal.ink_muted
        can_select_model = get_available_models is not None
        model_arrow.visible = can_select_model
        model_arrow.color = pal.intaglio
        header.on_click = choose_model if can_select_model and not busy else None
        header.tooltip = "Choose chat model" if can_select_model else None
        send_button.icon_color = pal.intaglio
        shortcuts.icon_color = pal.intaglio
        status.color = pal.ink_muted
        composer.bgcolor = pal.paper_tint
        composer.border_color = pal.line

        location_text.value = location_label or "Add location"
        data_pill_slot.visible = storage_root is not None
        render_data_pill()
        render_quick_tray()
        render_thread()

    def update(message: str = "", *, reset_model: bool = False) -> None:
        status.value = message
        status.visible = bool(message)
        refresh_model(reset_selection=reset_model)
        for control in (composer, send_button, location_button, new_button, history_button, shortcuts):
            control.disabled = busy
        page.update()

    async def close_dialog(_event) -> None:
        page.pop_dialog()

    async def choose_model(_event) -> None:
        if busy or get_available_models is None:
            return
        if not get_api_key():
            update("Save a Gemini API key in Profile to choose a model.")
            return
        active = True

        async def dismiss(_event) -> None:
            nonlocal active
            active = False

        async def close(ev) -> None:
            await dismiss(ev)
            page.pop_dialog()

        options = ft.Column([ft.Text("Loading models…")], tight=True, spacing=0)
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("Chat model"),
                content=ft.Container(width=360, content=options),
                scrollable=True,
                modal=True,
                on_dismiss=dismiss,
                actions=[ft.TextButton("Close", on_click=close)],
            )
        )
        try:
            models = await get_available_models()
        except Exception:
            if active:
                options.controls = [
                    ft.Text("Could not load models. Check your Gemini key or connection and try again.")
                ]
                page.update()
            return
        if not active:
            return

        current = selected_model()
        tiles: list[ft.Control] = []
        for model in (model for model in models if model.web_search):
            async def select(ev, choice: GeminiModel = model) -> None:
                nonlocal model_override
                if active:
                    model_override = choice.id if choice.id != DEFAULT_CHAT_MODEL else None
                    await close(ev)
                    update()

            tiles.append(
                ft.ListTile(
                    title=ft.Text(model.label),
                    subtitle=ft.Text("Default") if model.id == DEFAULT_CHAT_MODEL else None,
                    selected=model.id == current,
                    trailing=ft.Icon(ft.Icons.CHECK) if model.id == current else None,
                    on_click=select,
                )
            )
        options.controls = tiles or [ft.Text("No supported chat models are available for this key.")]
        page.update()

    async def choose_location(_event, *, offer_skip: bool = False) -> None:
        pal = get_palette()
        city = ft.TextField(
            label="Search city or area",
            hint_text="e.g. Budapest",
            prefix_icon=ft.Icons.SEARCH,
            max_length=100,
            border_radius=12,
            value=location_label if location == location_label else "",
        )
        note = ft.Text(size=12, color=pal.ink_muted, visible=False)
        active = True
        locating = False

        async def dismiss_location(_event) -> None:
            nonlocal active
            active = False

        async def cancel_location(ev) -> None:
            await dismiss_location(ev)
            page.pop_dialog()

        def set_location(value: str | None, label: str = "") -> None:
            nonlocal location, location_label, active
            if not active:
                return
            active = False
            location, location_label = value, label
            page.pop_dialog()
            update()

        async def confirm_location(_event) -> None:
            value = (city.value or "").strip()
            if value:
                set_location(value, value)
            else:
                note.value = "Enter a city or area."
                note.visible = True
                page.update()

        async def clear_location(_event) -> None:
            set_location(None)

        async def send_without_location(event) -> None:
            await cancel_location(event)
            await send(event, ask_for_location=False)

        async def locate(_event) -> None:
            nonlocal locating
            if locating or not active:
                return
            if page.platform != ft.PagePlatform.ANDROID or ftg is None:
                note.value = "Device GPS is available on Android. Search a city below."
                note.visible = True
                page.update()
                return
            locating = True
            locate_button.disabled = set_button.disabled = True
            note.value = "Getting device location…"
            note.visible = True
            page.update()
            try:
                geo = ftg.Geolocator()
                permission = await geo.request_permission()
                if permission not in {
                    ftg.GeolocatorPermissionStatus.WHILE_IN_USE,
                    ftg.GeolocatorPermissionStatus.ALWAYS,
                }:
                    note.value = "Location access denied. Search a city below."
                    return
                position = await geo.get_current_position(
                    ftg.GeolocatorAndroidConfiguration(
                        accuracy=ftg.GeolocatorPositionAccuracy.LOW,
                        time_limit=ft.Duration(seconds=12),
                    )
                )
                set_location(f"{position.latitude:.2f}, {position.longitude:.2f}", "Device location")
            except Exception:
                note.value = "Could not get device location. Search a city below."
            finally:
                locating = False
                locate_button.disabled = set_button.disabled = False
                if active:
                    page.update()

        locate_button = build_pill_button(
            "Use device location",
            pal,
            icon=ft.Icons.MY_LOCATION,
            variant="outline",
            height=42,
            on_click=locate,
            expand=True,
        )
        set_button = build_pill_button("Set", pal, variant="primary", height=40, on_click=confirm_location)
        controls: list[ft.Control] = [
            ft.Row([locate_button]),
            city,
            note,
        ]
        if offer_skip:
            controls.append(ft.TextButton("Send without location", on_click=send_without_location))
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("Location"),
                modal=True,
                content=ft.Container(width=340, content=ft.Column(controls, spacing=12, tight=True)),
                on_dismiss=dismiss_location,
                actions=[
                    ft.TextButton("Clear", on_click=clear_location, visible=location is not None),
                    ft.TextButton("Cancel", on_click=cancel_location),
                    set_button,
                ],
            )
        )

    def show_chat(selected_id: int | None, selected_title: str, loaded: list[ChatMessage]) -> None:
        nonlocal chat_id, messages, location, location_label
        chat_id, messages = selected_id, loaded
        title.value = selected_title
        location, location_label = None, ""
        composer.value = ""
        update(reset_model=True)

    async def new_chat(_event) -> None:
        if not busy:
            show_chat(None, "Warren Chat", [])

    async def open_history(_event) -> None:
        nonlocal busy
        if busy:
            return
        busy = True
        update()
        try:
            entries = await asyncio.to_thread(store.list_chats)
            tiles = []
            for entry_id, entry_title in entries:
                async def select(_ev, selected_id=entry_id, selected_title=entry_title) -> None:
                    nonlocal busy
                    if busy:
                        return
                    busy = True
                    page.pop_dialog()
                    update()
                    try:
                        loaded = await asyncio.to_thread(store.messages, selected_id)
                    except (OSError, sqlite3.Error):
                        update("Could not open this conversation.")
                    else:
                        show_chat(selected_id, selected_title, loaded)
                    finally:
                        busy = False
                        update(status.value or "")

                tiles.append(ft.ListTile(title=ft.Text(entry_title), on_click=select))
            page.show_dialog(
                ft.AlertDialog(
                    title=ft.Text("Chat history"),
                    content=ft.Container(
                        width=440,
                        content=ft.Column(tiles, tight=True) if tiles else ft.Text("No saved chats yet."),
                    ),
                    scrollable=True,
                    actions=[ft.TextButton("Close", on_click=close_dialog)],
                )
            )
        except (OSError, sqlite3.Error):
            update("Could not read chat history.")
        finally:
            busy = False
            update(status.value or "")

    async def send(event, *, ask_for_location: bool = True) -> None:
        nonlocal busy, chat_id, show_quick_tray, show_analyze_periods
        prompt = (composer.value or "").strip()
        if busy or not prompt:
            return
        if "[product]" in prompt or "[shopping list]" in prompt:
            update("Replace the bracketed text with what you want to find.")
            return
        if "[time period]" in prompt:
            update("Replace [time period] (e.g. last 7 days or last 30 days).")
            return
        key = get_api_key()
        if not key:
            update("Save a Gemini API key in Profile to send messages.")
            return
        if ask_for_location and not location and re.search(r"\bnear me\b", prompt, re.IGNORECASE):
            await choose_location(event, offer_skip=True)
            return
        model = selected_model()

        busy = True
        show_quick_tray = False
        show_analyze_periods = False
        pending_msg = ChatMessage(0, "user", prompt)
        messages.append(pending_msg)
        composer.value = ""
        update("Reading your data & asking Warren…" if (use_my_data and storage_root is not None) else "Working on your message…")
        status_text = ""
        try:
            first_turn = chat_id is None
            history_before = [message for message in messages[:-1] if use_my_data or not message.personal]
            personal_context = ""
            if use_my_data and storage_root is not None:
                health_days = await get_health_days() if get_health_days is not None else None
                personal_context = await asyncio.to_thread(
                    build_personal_context_for_prompt,
                    storage_root,
                    prompt,
                    include_personal_data=True,
                    health_by_day=health_days,
                )
            reply = await asyncio.to_thread(
                ask_gemini,
                prompt,
                history_before,
                api_key=key,
                location=location,
                model=model,
                personal_context=personal_context,
            )
            chat_id, sent, received = await asyncio.to_thread(
                store.save_turn, chat_id, prompt, reply, personal=bool(personal_context),
            )
            messages[-1] = sent
            messages.append(received)
            if reply.sources or reply.suggestions:
                live_replies[received.id] = reply
            if first_turn:
                title.value = chat_title(prompt)
        except ChatError as exc:
            status_text = str(exc)
        except (OSError, sqlite3.Error):
            status_text = "Could not save this reply to chat history."
        except Exception:
            status_text = "Could not complete the message. Try again."
        finally:
            if status_text:
                composer.value = prompt
                if messages and messages[-1] is pending_msg:
                    messages.pop()
            busy = False
            update(status_text)

    async def toggle_my_data(_event) -> None:
        nonlocal use_my_data, data_dialog_open
        if busy or storage_root is None or data_dialog_open:
            return
        if use_my_data:
            use_my_data = False
            update()
            return

        def dismiss(_event) -> None:
            nonlocal data_dialog_open
            data_dialog_open = False

        def respond(allow: bool):
            def handle(event) -> None:
                nonlocal use_my_data
                dismiss(event)
                use_my_data = allow
                page.pop_dialog()
                update()

            return handle

        data_dialog_open = True
        page.show_dialog(ft.AlertDialog(
            modal=True,
            title=ft.Text("Share a summary with Gemini?"),
            content=ft.Text(
                "While My Data is on, messages can send summaries and relevant details from "
                "your spending, receipts, calendar and authorized Health history to Gemini. "
                "Google Search is off for these messages. You can turn sharing off at any time."
            ),
            actions=[
                ft.TextButton("Cancel", on_click=respond(False)),
                ft.Button("Turn on My Data", on_click=respond(True)),
            ],
            on_dismiss=dismiss,
        ))

    async def toggle_quick_tray(_event) -> None:
        nonlocal show_quick_tray, show_analyze_periods
        if busy:
            return
        show_quick_tray = not show_quick_tray
        if not show_quick_tray:
            show_analyze_periods = False
        update()

    async def close_quick_tray(_event) -> None:
        nonlocal show_quick_tray, show_analyze_periods
        show_quick_tray = False
        show_analyze_periods = False
        update()

    def _fill_starter(prompt_text: str):
        async def _handler(_event) -> None:
            nonlocal show_quick_tray, show_analyze_periods
            if busy:
                return
            composer.value = prompt_text
            show_quick_tray = False
            show_analyze_periods = False
            update()

        return _handler

    async def _open_analyze_periods(_event) -> None:
        nonlocal show_analyze_periods
        if busy:
            return
        show_analyze_periods = not show_analyze_periods
        update()

    def _fill_analyze_period(period_label: str):
        async def _handler(_event) -> None:
            nonlocal show_quick_tray, show_analyze_periods
            if busy:
                return
            composer.value = ANALYZE_TEMPLATE.format(period=period_label)
            show_quick_tray = False
            show_analyze_periods = False
            update()

        return _handler

    data_pill_slot = ft.Container(visible=storage_root is not None)
    quick_tray_slot = ft.Container(visible=False)

    def render_data_pill() -> None:
        pal = get_palette()
        if storage_root is None:
            data_pill_slot.content = None
            return
        pill = build_badge(
            "My Data: ON" if use_my_data else "My Data: OFF",
            pal,
            tone="teal" if use_my_data else "outline",
        )
        pill.on_click = toggle_my_data
        data_pill_slot.content = pill

    def render_quick_tray() -> None:
        pal = get_palette()
        quick_tray_slot.visible = show_quick_tray
        if not show_quick_tray:
            quick_tray_slot.content = None
            return
        prompt_pills: list[ft.Control] = []
        for label, prompt_text in STARTER_PROMPTS:
            if label == "Analyze me":
                prompt_pills.append(
                    build_pill_button(
                        "Analyze me",
                        pal,
                        icon=ft.Icons.INSIGHTS,
                        variant="lime",
                        height=36,
                        on_click=_open_analyze_periods,
                    )
                )
            else:
                prompt_pills.append(
                    build_pill_button(
                        label,
                        pal,
                        variant="outline",
                        height=36,
                        on_click=_fill_starter(prompt_text),
                    )
                )
        tray_rows: list[ft.Control] = [
            ft.Row(
                [
                    ft.Text("QUICK PROMPTS", size=11, weight=ft.FontWeight.W_800, color=pal.ink_muted, expand=True),
                    ft.IconButton(
                        ft.Icons.CLOSE,
                        icon_size=18,
                        icon_color=pal.ink_muted,
                        tooltip="Close",
                        on_click=close_quick_tray,
                    ),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            ft.Row(prompt_pills, wrap=True, spacing=8, run_spacing=8),
        ]
        if show_analyze_periods:
            tray_rows.extend(
                [
                    ft.Divider(height=1, color=pal.line),
                    ft.Text("Choose time period for habit analysis:", size=12, color=pal.ink_muted),
                    ft.Row(
                        [
                            build_pill_button(
                                "Last 7 days",
                                pal,
                                variant="primary",
                                height=34,
                                on_click=_fill_analyze_period("last 7 days"),
                            ),
                            build_pill_button(
                                "Last 30 days",
                                pal,
                                variant="primary",
                                height=34,
                                on_click=_fill_analyze_period("last 30 days"),
                            ),
                            build_pill_button(
                                "Custom period",
                                pal,
                                variant="outline",
                                height=34,
                                on_click=_fill_analyze_period("[time period]"),
                            ),
                        ],
                        wrap=True,
                        spacing=8,
                        run_spacing=6,
                    ),
                ]
            )
        quick_tray_slot.content = build_card(
            ft.Column(tray_rows, spacing=8, tight=True),
            pal,
            padding=12,
            radius=16,
        )

    model_text = ft.Text(size=12, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
    model_arrow = ft.Icon(ft.Icons.ARROW_DROP_DOWN, size=18)
    header = ft.Container(
        content=ft.Column([title, ft.Row([model_text, model_arrow], spacing=0)], tight=True, spacing=0),
        padding=ft.Padding.symmetric(vertical=4),
        ink=True,
    )
    new_button = ft.IconButton(ft.Icons.ADD_COMMENT_OUTLINED, tooltip="New chat", on_click=new_chat)
    history_button = ft.IconButton(ft.Icons.HISTORY, tooltip="Chat history", on_click=open_history)
    location_text = ft.Text("Add location", max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
    location_button = ft.TextButton(
        location_text, on_click=choose_location, expand=True, style=compact_link_style
    )
    send_button = ft.IconButton(ft.Icons.SEND_ROUNDED, tooltip="Send to Gemini", on_click=send)
    shortcuts = ft.IconButton(
        ft.Icons.AUTO_AWESOME_OUTLINED,
        tooltip="Quick prompts",
        on_click=toggle_quick_tray,
    )
    composer.on_submit = send

    view = ft.Column(
        [
            thread,
            status,
            quick_tray_slot,
            ft.Row(
                [location_button, data_pill_slot, shortcuts],
                spacing=6,
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            ft.Row([composer, send_button], vertical_alignment=ft.CrossAxisAlignment.END),
        ],
        expand=True,
        spacing=6,
    )
    refresh_model()
    return view, header, [new_button, history_button], refresh_model
