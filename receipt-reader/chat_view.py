"""Flet view for Warren's shopping and events chat."""

import asyncio
import re
import sqlite3
from collections.abc import Callable

import flet as ft
import flet_geolocator as ftg

from warren_chat import STARTER_PROMPTS, ChatError, ChatMessage, ChatReply, ChatStore, ask_gemini, chat_title


def create_chat_view(page: ft.Page, store: ChatStore, get_api_key: Callable[[], str]) -> ft.Column:
    chat_id: int | None = None
    title = ft.Text("New chat", expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
    messages: list[ChatMessage] = []
    live_replies: dict[int, ChatReply] = {}
    location: str | None = None
    location_label = ""
    busy = False

    thread = ft.ListView(expand=True, spacing=10, auto_scroll=True)
    status = ft.Text(size=12, visible=False)
    composer = ft.TextField(
        hint_text="Message Warren", expand=True, multiline=True, min_lines=1, max_lines=4,
        shift_enter=True,
    )
    web_search = ft.Switch(label="Web search", value=False)

    def message_card(message: ChatMessage) -> ft.Container:
        user = message.role == "user"
        content = [
            ft.Text("You" if user else "Warren", size=12, weight=ft.FontWeight.W_600),
            ft.Text(message.text, selectable=True),
        ]
        reply = live_replies.get(message.id)
        if reply and reply.sources:
            content.append(ft.Row([
                ft.TextButton(link.title, url=link.url) for link in reply.sources
            ], spacing=4, wrap=True))
            if reply.suggestions:
                content.append(ft.Row([
                    ft.OutlinedButton(link.title, url=link.url) for link in reply.suggestions
                ], spacing=4, wrap=True))
        return ft.Container(
            content=ft.Column(content, spacing=4, tight=True),
            padding=10,
            border_radius=10,
            bgcolor=ft.Colors.SECONDARY_CONTAINER if user else ft.Colors.SURFACE_CONTAINER_LOW,
        )

    def update(message: str = "") -> None:
        status.value = message
        status.visible = bool(message)
        location_button.content = location_label or "Set location"
        location_button.visible = bool(web_search.value)
        search_notice.visible = bool(web_search.value)
        for control in (composer, web_search, send_button, location_button, new_button, history_button, *shortcuts):
            control.disabled = busy
        page.update()

    async def close_dialog(event) -> None:
        page.pop_dialog()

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
        nonlocal chat_id, messages, location, location_label
        chat_id, messages = selected_id, loaded
        title.value = selected_title
        location, location_label = None, ""
        composer.value = ""
        web_search.value = False
        thread.controls = [message_card(message) for message in messages]
        update()

    async def new_chat(event) -> None:
        if not busy:
            show_chat(None, "New chat", [])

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
        nonlocal busy, chat_id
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
        if search and not location and re.search(r"\bnear me\b", prompt, re.IGNORECASE):
            await choose_location(event)
            return

        busy = True
        thread.controls.append(message_card(ChatMessage(0, "user", prompt)))
        composer.value = ""
        update("Searching the web…" if search else "Waiting for Gemini…")
        status_text = ""
        try:
            first_turn = chat_id is None
            reply = await asyncio.to_thread(
                ask_gemini, prompt, messages, api_key=key, search=search, location=location if search else None,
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

    def starter_button(label: str, prompt: str) -> ft.OutlinedButton:
        async def fill(event) -> None:
            if not busy:
                composer.value = prompt
                web_search.value = True
                update()

        return ft.OutlinedButton(label, on_click=fill)

    async def toggle_search(event) -> None:
        update()

    new_button = ft.IconButton(ft.Icons.ADD_COMMENT_OUTLINED, tooltip="New chat", on_click=new_chat)
    history_button = ft.IconButton(ft.Icons.HISTORY, tooltip="Chat history", on_click=open_history)
    location_button = ft.TextButton("Set location", on_click=choose_location, visible=False)
    search_notice = ft.Text("Web search uses a billing-enabled Gemini project.", size=12, visible=False)
    send_button = ft.IconButton(ft.Icons.SEND_ROUNDED, tooltip="Send to Gemini", on_click=send)
    shortcuts = [starter_button(label, prompt) for label, prompt in STARTER_PROMPTS]
    web_search.on_change = toggle_search
    composer.on_submit = send

    return ft.Column([
        ft.Row([title, new_button, history_button]),
        thread,
        status,
        ft.Row([web_search, location_button], wrap=True),
        search_notice,
        ft.Row(shortcuts, scroll=ft.ScrollMode.AUTO, spacing=6),
        ft.Row([composer, send_button], vertical_alignment=ft.CrossAxisAlignment.END),
    ], expand=True, spacing=6)
