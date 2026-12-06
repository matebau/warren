"""Flet view for Warren's shopping and events chat."""

import asyncio
import re
import sqlite3
from collections.abc import Awaitable, Callable

import flet as ft
import flet_geolocator as ftg

from gemini_models import FREE_CHAT_MODEL, GeminiModel, model_label, supports_web_search
from warren_chat import STARTER_PROMPTS, ChatError, ChatMessage, ChatReply, ChatStore, ask_gemini, chat_title


def create_chat_view(
    page: ft.Page, store: ChatStore, get_api_key: Callable[[], str],
    *,
    get_paid_mode: Callable[[], bool] = lambda: False,
    get_default_model: Callable[[], str] = lambda: FREE_CHAT_MODEL,
    get_available_models: Callable[[], Awaitable[tuple[GeminiModel, ...]]] | None = None,
) -> tuple[ft.Column, ft.Container, list[ft.Control], Callable[..., None]]:
    chat_id: int | None = None
    title = ft.Text("Warren Chat", max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
    messages: list[ChatMessage] = []
    live_replies: dict[int, ChatReply] = {}
    location: str | None = None
    location_label = ""
    busy = False
    show_search_notice = False
    model_override: str | None = None

    thread = ft.ListView(expand=True, spacing=10, auto_scroll=True)
    status = ft.Text(size=12, visible=False)
    composer = ft.TextField(
        hint_text="Message Warren", expand=True, multiline=True, min_lines=1, max_lines=4,
        shift_enter=True,
    )
    web_search = ft.Switch(label="Web search", value=False)
    compact_link_style = ft.ButtonStyle(
        padding=ft.Padding.symmetric(horizontal=8),
        visual_density=ft.VisualDensity.COMPACT,
    )

    def message_card(message: ChatMessage) -> ft.Container:
        user = message.role == "user"
        body = (
            ft.Text(message.text, selectable=True) if user
            else ft.Markdown(message.text, selectable=True, extension_set=ft.MarkdownExtensionSet.GITHUB_WEB)
        )
        content = [
            ft.Text("You" if user else "Warren", size=12, weight=ft.FontWeight.W_600),
            body,
        ]
        reply = live_replies.get(message.id)
        if reply and reply.sources:
            content.append(ft.Text("Sources", size=12, weight=ft.FontWeight.W_600))
            content.append(ft.Row([
                ft.TextButton(link.title, url=link.url, style=compact_link_style)
                for link in reply.sources
            ], spacing=2, run_spacing=0, wrap=True))
            if reply.suggestions:
                content.append(ft.Text("Google Search suggestions", size=12, weight=ft.FontWeight.W_600))
                content.append(ft.Row([
                    ft.OutlinedButton(link.title, url=link.url, style=compact_link_style)
                    for link in reply.suggestions
                ], spacing=4, run_spacing=0, wrap=True))
        return ft.Container(
            content=ft.Column(content, spacing=4, tight=True),
            padding=10,
            border_radius=10,
            bgcolor=ft.Colors.SECONDARY_CONTAINER if user else ft.Colors.SURFACE_CONTAINER_LOW,
        )

    def selected_model() -> str:
        return (model_override or get_default_model()) if get_paid_mode() else FREE_CHAT_MODEL

    def can_search() -> bool:
        return get_paid_mode() and supports_web_search(selected_model())

    def search_unavailable() -> str:
        if not get_paid_mode():
            return "Turn on Paid mode in Profile to use Web search."
        return "Choose a model that supports Web search."

    def refresh_model(*, reset_selection: bool = False) -> None:
        nonlocal model_override, show_search_notice
        if reset_selection:
            model_override = None
        paid = get_paid_mode()
        model_text.value = model_label(selected_model())
        model_arrow.visible = paid
        header.on_click = choose_model if paid and not busy else None
        header.tooltip = "Choose chat model" if paid else None

        search_allowed = can_search()
        web_search.tooltip = None if search_allowed else search_unavailable()
        web_search.disabled = busy or not search_allowed
        if not search_allowed:
            web_search.value = False
            show_search_notice = False
        location_text.value = location_label or "Set location"
        location_button.visible = bool(web_search.value)
        search_notice.visible = bool(web_search.value) and show_search_notice

    def update(message: str = "", *, reset_model: bool = False) -> None:
        status.value = message
        status.visible = bool(message)
        refresh_model(reset_selection=reset_model)
        for control in (composer, send_button, location_button, new_button, history_button, shortcuts):
            control.disabled = busy
        page.update()

    async def close_dialog(event) -> None:
        page.pop_dialog()

    async def choose_model(event) -> None:
        if busy or not get_paid_mode():
            return
        if not get_api_key():
            update("Save a Gemini API key in Profile to choose a model.")
            return
        if get_available_models is None:
            update("Model selection is unavailable.")
            return

        active = True

        async def dismiss(event) -> None:
            nonlocal active
            active = False

        async def close(event) -> None:
            await dismiss(event)
            page.pop_dialog()

        options = ft.Column([ft.Text("Loading models…")], tight=True, spacing=0)
        page.show_dialog(ft.AlertDialog(
            title=ft.Text("Chat model"),
            content=ft.Container(width=360, content=options),
            scrollable=True,
            modal=True,
            on_dismiss=dismiss,
            actions=[ft.TextButton("Close", on_click=close)],
        ))
        try:
            models = await get_available_models()
        except Exception:
            if active:
                options.controls = [ft.Text("Could not load models. Check your Gemini key or connection and try again.")]
                page.update()
            return
        if not active:
            return

        current = selected_model()
        default = get_default_model()
        tiles: list[ft.Control] = []
        for model in models:
            async def select(event, choice: GeminiModel = model) -> None:
                nonlocal model_override
                if active and get_paid_mode():
                    model_override = choice.id if choice.id != get_default_model() else None
                    await close(event)
                    update()

            details = []
            if model.id == default:
                details.append("Profile default")
            if model.web_search:
                details.append("Web search")
            tiles.append(ft.ListTile(
                title=ft.Text(model.label),
                subtitle=ft.Text(" · ".join(details)) if details else None,
                selected=model.id == current,
                trailing=ft.Icon(ft.Icons.CHECK) if model.id == current else None,
                on_click=select,
            ))
        options.controls = tiles or [ft.Text("No supported chat models are available for this key.")]
        page.update()

    async def choose_location(event) -> None:
        city = ft.TextField(label="City or area", max_length=100, value=location_label if location == location_label else "")
        note = ft.Text("Gemini will receive this location when you send a search.", size=12)
        active = True
        locating = False

        async def dismiss_location(event) -> None:
            nonlocal active
            active = False

        async def cancel_location(event) -> None:
            await dismiss_location(event)
            page.pop_dialog()

        def set_location(value: str | None, label: str = "") -> None:
            nonlocal location, location_label, active
            if not active:
                return
            active = False
            location, location_label = value, label
            page.pop_dialog()
            update()

        async def use_city(event) -> None:
            value = (city.value or "").strip()
            if value:
                set_location(value, value)
            else:
                note.value = "Enter a city or area."
                page.update()

        async def clear_location(event) -> None:
            set_location(None)

        async def locate(event) -> None:
            nonlocal locating
            if locating or not active:
                return
            locating = True
            locate_button.disabled = city_button.disabled = True
            note.value = "Getting approximate location…"
            page.update()
            try:
                geo = ftg.Geolocator()
                permission = await geo.request_permission()
                if permission not in {
                    ftg.GeolocatorPermissionStatus.WHILE_IN_USE, ftg.GeolocatorPermissionStatus.ALWAYS,
                }:
                    note.value = "Location access is unavailable. Enter a city instead."
                    return
                position = await geo.get_current_position(ftg.GeolocatorAndroidConfiguration(
                    accuracy=ftg.GeolocatorPositionAccuracy.LOW, time_limit=ft.Duration(seconds=12),
                ))
                set_location(f"{position.latitude:.2f}, {position.longitude:.2f}", "Approximate location")
            except Exception:
                note.value = "Could not get your location. Enter a city instead."
            finally:
                locating = False
                locate_button.disabled = city_button.disabled = False
                if active:
                    page.update()

        city_button = ft.FilledButton("Use city", on_click=use_city)
        locate_button = ft.TextButton("Use approximate device location", on_click=locate)
        controls = [city, note]
        if page.platform == ft.PagePlatform.ANDROID:
            controls.append(locate_button)
        page.show_dialog(ft.AlertDialog(
            title=ft.Text("Search location"),
            modal=True,
            content=ft.Column(controls, tight=True),
            on_dismiss=dismiss_location,
            actions=[
                ft.TextButton("Clear", on_click=clear_location, visible=location is not None),
                ft.TextButton("Cancel", on_click=cancel_location),
                city_button,
            ],
        ))

    def show_chat(selected_id: int | None, selected_title: str, loaded: list[ChatMessage]) -> None:
        nonlocal chat_id, messages, location, location_label, show_search_notice
        chat_id, messages = selected_id, loaded
        title.value = selected_title
        location, location_label = None, ""
        composer.value = ""
        web_search.value = False
        show_search_notice = False
        thread.controls = [message_card(message) for message in messages]
        update(reset_model=True)

    async def new_chat(event) -> None:
        if not busy:
            show_chat(None, "Warren Chat", [])

    async def open_history(event) -> None:
        nonlocal busy
        if busy:
            return
        busy = True
        update()
        try:
            entries = await asyncio.to_thread(store.list_chats)
            tiles = []
            for entry_id, entry_title in entries:
                async def select(event, selected_id=entry_id, selected_title=entry_title) -> None:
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
            page.show_dialog(ft.AlertDialog(
                title=ft.Text("Chat history"),
                content=ft.Container(
                    width=440,
                    content=ft.Column(tiles, tight=True) if tiles else ft.Text("No saved chats yet."),
                ),
                scrollable=True,
                actions=[ft.TextButton("Close", on_click=close_dialog)],
            ))
        except (OSError, sqlite3.Error):
            update("Could not read chat history.")
        finally:
            busy = False
            update(status.value or "")

    async def send(event) -> None:
        nonlocal busy, chat_id, show_search_notice
        prompt = (composer.value or "").strip()
        if busy or not prompt:
            return
        if "[product]" in prompt or "[shopping list]" in prompt:
            update("Replace the bracketed text with what you want to find.")
            return
        key = get_api_key()
        if not key:
            update("Save a Gemini API key in Profile to send messages.")
            return
        search = bool(web_search.value)
        if search and not can_search():
            update(search_unavailable())
            return
        if search and not location and re.search(r"\bnear me\b", prompt, re.IGNORECASE):
            await choose_location(event)
            return
        model = selected_model()

        busy = True
        show_search_notice = False
        thread.controls.append(message_card(ChatMessage(0, "user", prompt)))
        composer.value = ""
        update("Searching the web…" if search else "Waiting for Gemini…")
        status_text = ""
        try:
            first_turn = chat_id is None
            reply = await asyncio.to_thread(
                ask_gemini, prompt, messages, api_key=key, search=search, location=location if search else None,
                model=model,
            )
            chat_id, sent, received = await asyncio.to_thread(store.save_turn, chat_id, prompt, reply)
            messages.extend((sent, received))
            if reply.sources:
                live_replies[received.id] = reply
            if first_turn:
                title.value = chat_title(prompt)
            thread.controls.append(message_card(received))
        except ChatError as exc:
            status_text = str(exc)
        except (OSError, sqlite3.Error):
            status_text = "Could not save this reply to chat history."
        except Exception:
            status_text = "Could not complete the message. Try again."
        finally:
            if status_text:
                composer.value = prompt
                thread.controls.pop()
            busy = False
            update(status_text)

    def starter_item(label: str, prompt: str) -> ft.PopupMenuItem:
        async def fill(event) -> None:
            nonlocal show_search_notice
            if not busy:
                composer.value = prompt
                search_allowed = can_search()
                if search_allowed and not web_search.value:
                    show_search_notice = True
                web_search.value = search_allowed
                update("" if search_allowed else search_unavailable())

        return ft.PopupMenuItem(content=label, on_click=fill)

    async def toggle_search(event) -> None:
        nonlocal show_search_notice
        if web_search.value and not can_search():
            update(search_unavailable())
            return
        show_search_notice = bool(web_search.value)
        update()

    model_text = ft.Text(size=12, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
    model_arrow = ft.Icon(ft.Icons.ARROW_DROP_DOWN, size=18)
    header = ft.Container(
        content=ft.Column([title, ft.Row([model_text, model_arrow], spacing=0)], tight=True, spacing=0),
        padding=ft.Padding.symmetric(vertical=4),
        ink=True,
    )
    new_button = ft.IconButton(ft.Icons.ADD_COMMENT_OUTLINED, tooltip="New chat", on_click=new_chat)
    history_button = ft.IconButton(ft.Icons.HISTORY, tooltip="Chat history", on_click=open_history)
    location_text = ft.Text("Set location", max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
    location_button = ft.TextButton(
        location_text, on_click=choose_location, visible=False, expand=True, style=compact_link_style,
    )
    search_notice = ft.Text("Web search requires billing on your Gemini project.", size=12, visible=False)
    send_button = ft.IconButton(ft.Icons.SEND_ROUNDED, tooltip="Send to Gemini", on_click=send)
    shortcuts = ft.PopupMenuButton(
        icon=ft.Icons.AUTO_AWESOME_OUTLINED,
        tooltip="Quick prompts",
        items=[starter_item(label, prompt) for label, prompt in STARTER_PROMPTS],
    )
    web_search.on_change = toggle_search
    composer.on_submit = send

    view = ft.Column([
        thread,
        status,
        ft.Row([web_search, location_button, shortcuts], spacing=4, alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        search_notice,
        ft.Row([composer, send_button], vertical_alignment=ft.CrossAxisAlignment.END),
    ], expand=True, spacing=4)
    refresh_model()
    return view, header, [new_button, history_button], refresh_model
