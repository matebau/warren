"""Warren Unified Android & Desktop App (Security Print Flet 1.1.4 shell)."""

from __future__ import annotations

import asyncio
import json
import os
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import flet as ft

try:
    import flet_camera as fc
except ImportError:
    fc = None  # type: ignore[assignment]

try:
    import flet_permission_handler as fph
except ImportError:
    fph = None  # type: ignore[assignment]

try:
    import flet_secure_storage as fss
except ImportError:
    fss = None  # type: ignore[assignment]

try:
    from warren_device_calendar import DeviceCalendar
except ImportError:
    DeviceCalendar = None  # type: ignore[assignment,misc]

try:
    from bank_statement import BankStatement, extract_statement, iter_saved_statements, save_statement
    from read_receipt import (
        IMAGE_TYPES,
        OUTPUT_DIR,
        Receipt,
        find_possible_duplicate,
        iter_saved_receipts,
        read_receipt_image,
        receipt_items_summary,
        save_receipt,
    )
except ImportError:
    BankStatement = None  # type: ignore[assignment,misc]
    Receipt = None  # type: ignore[assignment,misc]
    IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
    OUTPUT_DIR = Path(__file__).resolve().parent / "output"

    def iter_saved_receipts(output_dir: Path = OUTPUT_DIR):  # type: ignore[misc]
        return iter(())

    def iter_saved_statements(output_dir: Path = OUTPUT_DIR):  # type: ignore[misc]
        return iter(())

    def receipt_items_summary(_receipt) -> str:  # type: ignore[misc]
        return ""

    def find_possible_duplicate(*_a, **_kw):  # type: ignore[misc]
        return None

    def read_receipt_image(*_a, **_kw):  # type: ignore[misc]
        raise RuntimeError("Install google-genai to scan receipts on desktop.")

    def save_receipt(*_a, **_kw):  # type: ignore[misc]
        raise RuntimeError("Install google-genai to save receipts on desktop.")

    def extract_statement(*_a, **_kw):  # type: ignore[misc]
        raise RuntimeError("Install google-genai to extract bank statements on desktop.")

    def save_statement(*_a, **_kw):  # type: ignore[misc]
        raise RuntimeError("Install google-genai to save bank statements on desktop.")

from bank_statement_parser import parse_statement_pdf
from calendar_sync import (
    CalendarConfig,
    CalendarError,
    CalendarStore,
    compute_free_slots,
    local_tz,
    parse_device_calendar_payload,
    parse_ics_text,
    sync_calendar,
)
from calendar_view import create_calendar_view
from chat_view import create_chat_view
from finance_host_view import FinanceHostController
from gemini_models import FREE_CHAT_MODEL, GeminiModel, list_available_models, model_label
from gemini_preferences import GeminiPreferences
from health_host_view import HealthHostController
from home_view import HomeSnapshot, create_home_view
from theme import (
    ThemePalette,
    apply_page_theme,
    build_badge,
    build_brand_title,
    build_card,
    build_pill_button,
    palette_for,
)
from warren_chat import ChatStore

GEMINI_PREFERENCES_KEY = "gemini_model_preferences"
THEME_MODE_KEY = "warren_theme_mode"

SECTIONS = (
    ("Home", ft.Icons.HOME_OUTLINED),
    ("Import", ft.Icons.UPLOAD_FILE_OUTLINED),
    ("Finance", ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED),
    ("Calendar", ft.Icons.CALENDAR_MONTH_OUTLINED),
    ("Health", ft.Icons.MONITOR_HEART_OUTLINED),
    ("Warren Chat", ft.Icons.AUTO_AWESOME_OUTLINED),
    ("Profile", ft.Icons.PERSON_OUTLINE),
)


class _LocalKeyStore:
    """Fallback settings store on desktop when flet-secure-storage isn't installed."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def _read_all(self) -> dict[str, str]:
        if not self._path.is_file():
            return {}
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _write_all(self, data: dict[str, str]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    async def get(self, key: str) -> str | None:
        return self._read_all().get(key)

    async def set(self, key: str, value: str) -> None:
        data = self._read_all()
        data[key] = value
        self._write_all(data)

    async def remove(self, key: str) -> None:
        data = self._read_all()
        if key in data:
            del data[key]
            self._write_all(data)


def receipt_total_text(receipt: Receipt) -> str:
    if receipt.total is None:
        return "Unknown total"
    return f"{str(receipt.total).removesuffix('.0')} {receipt.currency or ''}".strip()


def saved_receipts_dialog(page: ft.Page, receipts: list[Receipt]) -> ft.AlertDialog:
    async def close(_event) -> None:
        page.pop_dialog()

    def receipt_row(receipt: Receipt) -> ft.DataRow:
        merchant = receipt.merchant or "Unknown merchant"
        dt = str(receipt.date or "Unknown date")
        total = receipt_total_text(receipt)

        async def open_receipt(_event) -> None:
            page.show_dialog(
                ft.AlertDialog(
                    title=ft.Text(merchant),
                    content=ft.Column(
                        [ft.Text(f"{dt} · {total}"), ft.Text(receipt_items_summary(receipt), selectable=True)],
                        tight=True,
                    ),
                    scrollable=True,
                    actions=[ft.TextButton("Close", on_click=close)],
                )
            )

        return ft.DataRow(
            cells=[
                ft.DataCell(
                    ft.Text(merchant, width=128, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    on_tap=open_receipt,
                ),
                ft.DataCell(ft.Text(dt), on_tap=open_receipt),
                ft.DataCell(ft.Text(total), on_tap=open_receipt),
            ]
        )

    content: ft.Control = ft.Text("No receipts saved yet.")
    if receipts:
        table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Merchant")),
                ft.DataColumn(ft.Text("Date")),
                ft.DataColumn(ft.Text("Total"), numeric=True),
            ],
            rows=[receipt_row(r) for r in receipts],
            column_spacing=12,
            horizontal_margin=0,
        )
        content = ft.Row([table], scroll=ft.ScrollMode.AUTO)
    return ft.AlertDialog(
        title=ft.Text("Saved receipts"),
        content=ft.Container(width=460, content=content),
        scrollable=True,
        actions=[ft.TextButton("Close", on_click=close)],
    )


def saved_statements_dialog(page: ft.Page, statements: list[BankStatement]) -> ft.AlertDialog:
    async def close(_event) -> None:
        page.pop_dialog()

    def statement_tile(statement: BankStatement) -> ft.ListTile:
        title = f"Sample · {statement.filename}" if statement.is_sample else statement.filename

        async def open_statement(_event) -> None:
            rows = []
            for tx in statement.transactions:
                amount = format(tx.amount, "f") if tx.amount is not None else "—"
                rows.append(
                    ft.DataRow(
                        cells=[
                            ft.DataCell(ft.Text(str(tx.date or "—"))),
                            ft.DataCell(ft.Text(tx.description or "—")),
                            ft.DataCell(ft.Text(f"{amount} {tx.currency or ''}".strip())),
                        ]
                    )
                )
            content: ft.Control = ft.Text("No transactions extracted.")
            if rows:
                content = ft.Row(
                    [
                        ft.DataTable(
                            columns=[
                                ft.DataColumn(ft.Text("Date")),
                                ft.DataColumn(ft.Text("Description")),
                                ft.DataColumn(ft.Text("Amount"), numeric=True),
                            ],
                            rows=rows,
                            column_spacing=12,
                            horizontal_margin=0,
                        )
                    ],
                    scroll=ft.ScrollMode.AUTO,
                )
            page.show_dialog(
                ft.AlertDialog(
                    title=ft.Text(title),
                    content=ft.Container(width=460, content=content),
                    scrollable=True,
                    actions=[ft.TextButton("Close", on_click=close)],
                )
            )

        return ft.ListTile(
            title=ft.Text(title),
            subtitle=ft.Text(f"{len(statement.transactions)} transactions"),
            on_click=open_statement,
        )

    content = ft.Column([statement_tile(s) for s in statements], tight=True)
    if not statements:
        content.controls.append(ft.Text("No bank statements saved yet."))
    return ft.AlertDialog(
        title=ft.Text("Saved bank statements"),
        content=ft.Container(width=460, content=content),
        scrollable=True,
        actions=[ft.TextButton("Close", on_click=close)],
    )


async def confirm_statement_send(page: ft.Page, *, is_sample: bool) -> bool:
    choice = asyncio.get_running_loop().create_future()

    async def dismiss(_event) -> None:
        if not choice.done():
            choice.set_result(False)

    async def cancel(event) -> None:
        await dismiss(event)
        page.pop_dialog()

    async def send(_event) -> None:
        if not choice.done():
            choice.set_result(True)
        page.pop_dialog()

    message = (
        "The placeholder parser produced sample transactions. Send only the sample text to Gemini?"
        if is_sample
        else "Send the text extracted from this bank statement to Gemini?"
    )
    page.show_dialog(
        ft.AlertDialog(
            title=ft.Text("Send to Gemini?"),
            content=ft.Text(message),
            actions=[ft.TextButton("Cancel", on_click=cancel), ft.FilledButton("Send", on_click=send)],
            on_dismiss=dismiss,
        )
    )
    return await choice


async def keep_duplicate(page: ft.Page, saved: Receipt, new: Receipt) -> bool:
    choice = asyncio.get_running_loop().create_future()

    def resolve(keep: bool) -> None:
        if not choice.done():
            choice.set_result(keep)

    async def discard(_event) -> None:
        resolve(False)
        page.pop_dialog()

    async def keep(_event) -> None:
        resolve(True)
        page.pop_dialog()

    async def dismiss(_event) -> None:
        resolve(False)

    def summary(receipt: Receipt) -> list[str]:
        return [
            receipt.merchant or "Unknown merchant",
            str(receipt.date or "Unknown date"),
            receipt_total_text(receipt),
            receipt_items_summary(receipt),
        ]

    comparison = [
        ft.Row(
            [
                ft.Text("Saved receipt", expand=True, weight=ft.FontWeight.BOLD),
                ft.Text("New scan", expand=True, weight=ft.FontWeight.BOLD),
            ]
        )
    ]
    for saved_value, new_value in zip(summary(saved), summary(new), strict=True):
        comparison.append(
            ft.Row(
                [ft.Text(saved_value, expand=True), ft.Text(new_value, expand=True)],
                vertical_alignment=ft.CrossAxisAlignment.START,
            )
        )

    page.show_dialog(
        ft.AlertDialog(
            title=ft.Text("Possible duplicate"),
            content=ft.Container(width=460, content=ft.Column(comparison, tight=True)),
            scrollable=True,
            actions=[
                ft.FilledButton("Discard new scan", on_click=discard, autofocus=True),
                ft.TextButton("Keep both", on_click=keep),
            ],
            on_dismiss=dismiss,
        )
    )
    return await choice


async def main(page: ft.Page) -> None:
    android = page.platform == ft.PagePlatform.ANDROID
    page.title = "Warren"
    page.padding = 16

    if android:
        data_dir = os.environ.get("FLET_APP_STORAGE_DATA")
        if not data_dir:
            data_dir = await ft.StoragePaths().get_application_support_directory()
        storage_root = Path(data_dir)
        output_dir = storage_root / "receipts"
        default_key = ""
    else:
        storage_root = OUTPUT_DIR
        output_dir = OUTPUT_DIR / "receipts"
        try:
            from receipt_base_key import BASE_API_KEY
        except ModuleNotFoundError:
            BASE_API_KEY = ""
        default_key = os.environ.get("GEMINI_API_KEY", "").strip() or BASE_API_KEY

    statements_dir = storage_root / "statements"
    chats_dir = storage_root / "chats"
    calendar_dir = storage_root / "calendar"
    calendar_store = CalendarStore(calendar_dir / "calendar.sqlite3")

    # Single-context Flet services (constructed once per page lifetime)
    file_picker = ft.FilePicker()
    storage = fss.SecureStorage() if fss is not None else _LocalKeyStore(storage_root / "settings.json")
    device_calendar = DeviceCalendar() if (android and DeviceCalendar is not None) else None

    status = ft.Text(size=12)
    try:
        personal_key = await storage.get("gemini_api_key") or ""
    except Exception:
        personal_key = ""
        status.value = "Could not read the saved API key."
    try:
        gemini_preferences = GeminiPreferences.from_storage(await storage.get(GEMINI_PREFERENCES_KEY))
    except Exception:
        gemini_preferences = GeminiPreferences()
        status.value = "Could not read the saved Gemini model settings."
    try:
        calendar_config = CalendarConfig(
            use_device_calendar=(await storage.get("calendar_use_device") or "") == "1",
            email=(await storage.get("calendar_email") or "").strip(),
            ics_url=(await storage.get("calendar_ics_url") or "").strip(),
            access_token=(await storage.get("calendar_access_token") or "").strip(),
        )
    except Exception:
        calendar_config = CalendarConfig()
    try:
        saved_theme = (await storage.get(THEME_MODE_KEY) or "light").strip().lower()
    except Exception:
        saved_theme = "light"
    theme_mode = "dark" if saved_theme == "dark" else "light"
    current_palette: ThemePalette = apply_page_theme(page, theme_mode)

    def get_palette() -> ThemePalette:
        return current_palette

    active_section = 0  # 0=Home, 1=Import, 2=Finance, 3=Calendar, 4=Health, 5=Warren Chat, 6=Profile
    selected: tuple[str, bytes] | None = None
    captured_photo = False
    camera = None
    busy = False
    result = ft.Text(selectable=True, visible=False)
    camera_status = ft.Text(size=13, text_align=ft.TextAlign.CENTER)
    review_status = ft.Text(size=13)
    filename = ft.Text(size=12, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
    preview_unavailable = ft.Text("Preview unavailable for this photo.", text_align=ft.TextAlign.CENTER)
    preview = ft.Image(
        src="",
        fit=ft.BoxFit.CONTAIN,
        error_content=ft.Text("Preview unavailable for this photo.", text_align=ft.TextAlign.CENTER),
    )
    camera_preview = ft.Container(
        expand=True,
        alignment=ft.Alignment.CENTER,
        bgcolor=ft.Colors.BLACK,
        border_radius=14,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
    )
    review_preview = ft.Container(
        expand=True,
        alignment=ft.Alignment.CENTER,
        bgcolor=current_palette.paper_tint,
        border_radius=14,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
    )
    available_models: tuple[GeminiModel, ...] | None = None

    def gemini_api_key() -> str:
        return personal_key or default_key

    async def get_available_models() -> tuple[GeminiModel, ...]:
        nonlocal available_models
        key = gemini_api_key()
        if not key:
            return ()
        if available_models is None:
            models = await asyncio.to_thread(list_available_models, key)
            if key != gemini_api_key():
                raise RuntimeError("The Gemini API key changed while loading models.")
            available_models = models
        return available_models

    async def navigate_to(section_index: int) -> None:
        nonlocal active_section
        if active_section == 4 and section_index != 4:
            health_host.on_pause()
        if active_section == 2 and section_index != 2:
            finance_host.on_pause()

        active_section = section_index
        page.drawer.selected_index = section_index
        section_name = SECTIONS[section_index][0]

        if section_index == 0:
            rebuild_home()
            root.content = home_view
        elif section_index == 1:
            rebuild_import_card()
            section_content.content = import_section_slot
            root.content = document_view
        elif section_index == 2:
            root.content = finance_host.control
            await finance_host.open_view()
        elif section_index == 3:
            reload_calendar()
            root.content = calendar_view
        elif section_index == 4:
            root.content = health_host.control
            await health_host.open_view()
        elif section_index == 5:
            refresh_chat_model()
            root.content = chat_view
        elif section_index == 6:
            rebuild_profile_card()
            section_content.content = profile_section_slot
            root.content = document_view

        if section_index == 5:
            page.appbar.title = chat_header
            page.appbar.actions = chat_actions
        else:
            page.appbar.title = build_brand_title(section_name, current_palette)
            page.appbar.actions = [theme_quick_button]
        status.value = ""
        result.visible = False
        refresh()

    async def _go_home() -> None:
        await navigate_to(0)

    async def _go_import() -> None:
        await navigate_to(1)

    health_host = HealthHostController(
        page, storage_root, get_palette, is_android=android, on_back_home=_go_home
    )
    finance_host = FinanceHostController(
        page, storage_root, file_picker, get_palette, is_android=android, on_open_import=_go_import
    )

    def build_home_snapshot() -> HomeSnapshot:
        try:
            receipt_count = sum(1 for _ in iter_saved_receipts(output_dir=output_dir))
        except Exception:
            receipt_count = 0
        try:
            statement_count = sum(1 for _ in iter_saved_statements(output_dir=statements_dir))
        except Exception:
            statement_count = 0
        try:
            all_events = calendar_store.load_events()
        except Exception:
            all_events = []
        today = datetime.now(local_tz()).date()
        today_events = [ev for ev in all_events if ev.start.date() == today]
        slots = compute_free_slots(today_events, today, min_minutes=45)
        if slots:
            best = max(slots, key=lambda s: s.duration_minutes)
            best_window = f"{best.start.strftime('%H:%M')}–{best.end.strftime('%H:%M')}"
        else:
            best_window = "Open day" if not today_events else "Fully booked"
        h_stat, h_sub = health_host.summary_text()
        f_stat, f_sub = finance_host.summary_text()
        return HomeSnapshot(
            receipt_count=receipt_count,
            statement_count=statement_count,
            today_events_count=len(today_events),
            total_calendar_events=len(all_events),
            best_free_window=best_window,
            health_status=h_stat,
            health_subtext=h_sub,
            finance_status=f_stat,
            finance_subtext=f_sub,
            ai_ready=bool(gemini_api_key()),
            ai_model_label=model_label(gemini_preferences.base_model if gemini_preferences.paid_mode else FREE_CHAT_MODEL),
        )

    def refresh() -> None:
        views = []
        if selected is not None:
            views.append(review_view)
        if camera is not None:
            views.append(camera_view)
        if page.views[1:] != views:
            page.views[1:] = views

        for control in (
            menu_button, gallery_button, camera_button, key_button, connect_calendar_button,
            sync_email_calendar_button, calendar_email_field,
            disconnect_calendar_button, import_calendar_button, receipts_button,
            statement_button, statements_button, paid_mode_switch, receipt_model_button,
            dark_mode_switch, theme_quick_button,
        ):
            control.disabled = busy or camera is not None
        for control in (
            capture_button, cancel_camera_button, camera_back_button, send_button,
            change_photo_button, review_back_button, review_key_button,
        ):
            control.disabled = busy
        camera_view.can_pop = review_view.can_pop = not busy
        camera_status.visible = bool(camera_status.value)
        review_key_button.visible = not gemini_api_key()
        paid_mode_switch.value = gemini_preferences.paid_mode
        dark_mode_switch.value = theme_mode == "dark"
        receipt_model_button.visible = gemini_preferences.paid_mode
        receipt_model_label.value = model_label(gemini_preferences.base_model)
        model_status.visible = bool(model_status.value)
        page.update()

    async def set_theme_mode(new_mode: str) -> None:
        nonlocal theme_mode, current_palette
        theme_mode = "dark" if new_mode == "dark" else "light"
        current_palette = apply_page_theme(page, theme_mode)
        try:
            await storage.set(THEME_MODE_KEY, theme_mode)
        except Exception:
            pass
        page.appbar.bgcolor = current_palette.paper
        menu_button.icon_color = current_palette.ink
        theme_quick_button.icon = ft.Icons.LIGHT_MODE_OUTLINED if theme_mode == "dark" else ft.Icons.DARK_MODE_OUTLINED
        theme_quick_button.icon_color = current_palette.ink
        review_preview.bgcolor = current_palette.paper_tint
        status.color = current_palette.ink_muted
        page.drawer.bgcolor = current_palette.paper
        page.drawer.indicator_color = current_palette.nav_indicator
        primary_style = ft.ButtonStyle(
            bgcolor=current_palette.intaglio,
            color=current_palette.on_intaglio,
            shape=ft.RoundedRectangleBorder(radius=999),
        )
        outline_style = ft.ButtonStyle(
            color=current_palette.intaglio,
            side=ft.BorderSide(1.5, current_palette.intaglio),
            shape=ft.RoundedRectangleBorder(radius=999),
        )
        subtle_style = ft.ButtonStyle(color=current_palette.intaglio)
        for btn in (connect_calendar_button, camera_button, capture_button, send_button):
            btn.style = primary_style
        for btn in (key_button, sync_email_calendar_button, gallery_button, statement_button, cancel_camera_button, change_photo_button):
            btn.style = outline_style
        for btn in (disconnect_calendar_button, import_calendar_button, receipts_button, statements_button):
            btn.style = subtle_style
        if active_section != 5:
            page.appbar.title = build_brand_title(SECTIONS[active_section][0], current_palette)
        rebuild_home()
        rebuild_import_card()
        rebuild_profile_card()
        health_host.apply_theme()
        finance_host.apply_theme()
        reload_calendar()
        refresh_chat_model()
        refresh()

    async def toggle_theme_quick(_event) -> None:
        await set_theme_mode("light" if theme_mode == "dark" else "dark")

    async def on_dark_mode_switch(event) -> None:
        await set_theme_mode("dark" if bool(event.control.value) else "light")

    def select_photo(name: str, data: bytes, *, captured: bool = False) -> None:
        nonlocal selected, captured_photo
        suffix = Path(name).suffix.lower()
        if not data or suffix not in IMAGE_TYPES:
            raise ValueError("Choose a supported receipt photo.")
        selected = name, data
        captured_photo = captured
        filename.value = name
        filename.visible = not captured
        preview.src = data if suffix not in {".heic", ".heif"} else ""
        review_preview.content = preview if preview.src else preview_unavailable
        change_photo_button.content = "Retake" if captured else "Choose another"
        model = gemini_preferences.receipt_model
        review_status.value = (
            f"Using {model_label(model)}." if model else "Gemini may try another free-tier model if needed."
        )
        result.visible = False

    async def choose_photo(_event) -> None:
        nonlocal busy
        if busy or camera is not None:
            return
        busy = True
        refresh()
        try:
            files = await file_picker.pick_files(
                allow_multiple=False,
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=[ext[1:] for ext in IMAGE_TYPES],
                with_data=True,
            )
            if files:
                select_photo(files[0].name, files[0].bytes or b"")
        except Exception as exc:
            message = review_status if selected is not None else status
            message.value = f"Could not open the photo. {exc}"
        finally:
            busy = False
            refresh()

    async def open_camera(_event) -> None:
        nonlocal busy, camera
        if busy or camera is not None or fc is None or fph is None:
            return
        message = review_status if selected is not None else status
        busy = True
        refresh()
        try:
            permission = await fph.PermissionHandler().request(fph.Permission.CAMERA)
            if permission is None or permission.name != "GRANTED":
                message.value = "Allow camera access to take a photo."
                return
            camera = fc.Camera()
            camera_preview.content = camera
            camera_status.value = "Opening camera…"
            refresh()
            cameras = await camera.get_available_cameras()
            if not cameras:
                raise ValueError("No camera is available.")
            rear = next(
                (device for device in cameras if device.lens_direction == fc.CameraLensDirection.BACK),
                cameras[0],
            )
            await camera.initialize(
                description=rear,
                resolution_preset=fc.ResolutionPreset.HIGH,
                enable_audio=False,
                image_format_group=fc.ImageFormatGroup.JPEG,
            )
            camera_status.value = ""
        except Exception as exc:
            camera = None
            camera_preview.content = None
            message.value = f"Could not open the camera. {exc}"
        finally:
            busy = False
            refresh()

    async def close_camera(_event) -> None:
        nonlocal camera
        if not busy:
            camera = None
            camera_preview.content = None
            refresh()

    def clear_photo() -> None:
        nonlocal selected
        selected = None
        preview.src = ""
        review_preview.content = None

    async def close_review(_event) -> None:
        if not busy and camera is None:
            clear_photo()
            refresh()

    async def change_photo(event) -> None:
        if captured_photo:
            await open_camera(event)
        else:
            await choose_photo(event)

    async def view_pop(event) -> None:
        if event.view is camera_view:
            await close_camera(event)
        elif event.view is review_view:
            await close_review(event)

    async def capture_photo(_event) -> None:
        nonlocal busy, camera
        if busy or camera is None:
            return
        busy = True
        refresh()
        try:
            select_photo("receipt.jpg", await camera.take_picture(), captured=True)
        except Exception as exc:
            camera_status.value = f"Could not take the photo. {exc}"
        else:
            camera = None
            camera_preview.content = None
        finally:
            busy = False
            refresh()

    async def send_photo(_event) -> None:
        nonlocal busy
        if busy or selected is None or camera is not None:
            return
        api_key = gemini_api_key()
        if not api_key:
            review_status.value = "Save your Gemini API key to send photos."
            refresh()
            return

        busy = True
        review_status.value = "Reading receipt…"
        result.visible = False
        refresh()
        try:
            name, data = selected
            receipt = await asyncio.to_thread(
                read_receipt_image, data, name, model=gemini_preferences.receipt_model, api_key=api_key
            )
            result.value = receipt.model_dump_json(indent=2)
            result.visible = True
            duplicate = await asyncio.to_thread(find_possible_duplicate, receipt, output_dir=output_dir)
            if duplicate is not None and not await keep_duplicate(page, duplicate, receipt):
                status.value = "New scan discarded."
            else:
                await asyncio.to_thread(save_receipt, receipt, output_dir=output_dir)
                status.value = "Receipt saved."
            clear_photo()
        except Exception as exc:
            message = "Receipt could not be saved." if result.visible else "Receipt scan failed."
            review_status.value = f"{message} {exc}".replace(api_key, "[redacted]")
        finally:
            busy = False
            rebuild_home()
            refresh()

    async def open_saved_receipts(_event) -> None:
        nonlocal busy
        if busy or camera is not None:
            return
        busy = True
        refresh()
        try:
            receipts = await asyncio.to_thread(lambda: list(iter_saved_receipts(output_dir=output_dir)))
            page.show_dialog(saved_receipts_dialog(page, receipts))
        except OSError:
            status.value = "Could not read the saved receipts."
        finally:
            busy = False
            refresh()

    async def upload_statement(_event) -> None:
        nonlocal busy
        if busy or camera is not None:
            return
        api_key = gemini_api_key()
        if not api_key:
            status.value = "Save your Gemini API key in Profile to import a bank statement."
            refresh()
            return
        busy = True
        status.value = ""
        result.visible = False
        refresh()
        try:
            files = await file_picker.pick_files(
                allow_multiple=False,
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["pdf"],
                with_data=True,
            )
            if not files:
                return
            file = files[0]
            parsed = await asyncio.to_thread(parse_statement_pdf, file.bytes or b"")
            if not await confirm_statement_send(page, is_sample=parsed.is_sample):
                return
            status.value = "Structuring bank statement…"
            refresh()
            statement = await asyncio.to_thread(extract_statement, parsed, file.name, api_key=api_key)
            await asyncio.to_thread(save_statement, statement, output_dir=statements_dir)
            status.value = "Sample bank statement saved." if statement.is_sample else "Bank statement saved."
        except Exception as exc:
            status.value = f"Bank statement import failed. {exc}".replace(api_key, "[redacted]")
        finally:
            busy = False
            rebuild_home()
            refresh()

    async def open_saved_statements(_event) -> None:
        nonlocal busy
        if busy or camera is not None:
            return
        busy = True
        refresh()
        try:
            statements = await asyncio.to_thread(lambda: list(iter_saved_statements(output_dir=statements_dir)))
            page.show_dialog(saved_statements_dialog(page, statements))
        except OSError:
            status.value = "Could not read the saved bank statements."
        finally:
            busy = False
            refresh()

    async def edit_key(_event) -> None:
        key_field = ft.TextField(label="Gemini API key", password=True)
        message = ft.Text("Personal key saved." if personal_key else "")

        async def change_key(value: str) -> None:
            nonlocal personal_key, available_models
            save_key_button.disabled = delete_key_button.disabled = True
            page.update()
            try:
                if value:
                    await storage.set("gemini_api_key", value)
                else:
                    await storage.remove("gemini_api_key")
            except Exception:
                message.value = "Could not update the saved key."
            else:
                personal_key = value
                available_models = None
                refresh_chat_model(reset_selection=True)
                rebuild_home()
                status.value = "API key saved." if value else "Personal key deleted."
                if selected is not None:
                    review_status.value = status.value
                page.pop_dialog()
            finally:
                save_key_button.disabled = delete_key_button.disabled = False
                refresh()

        async def save_key(_ev) -> None:
            value = (key_field.value or "").strip()
            if value:
                await change_key(value)
            else:
                message.value = "Enter your Gemini API key."
                page.update()

        async def delete_key(_ev) -> None:
            await change_key("")

        save_key_button = ft.FilledButton("Save key", on_click=save_key)
        delete_key_button = ft.TextButton("Delete key", on_click=delete_key)
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("Gemini API key"),
                content=ft.Column([key_field, message], tight=True),
                actions=[delete_key_button, save_key_button],
            )
        )

    async def save_model_preferences(preferences: GeminiPreferences, message: ft.Text) -> bool:
        nonlocal busy, gemini_preferences
        if busy:
            return False
        busy = True
        refresh()
        try:
            await storage.set(GEMINI_PREFERENCES_KEY, preferences.to_storage())
        except Exception:
            message.value = "Could not save your Gemini model settings."
            return False
        else:
            gemini_preferences = preferences
            refresh_chat_model(reset_selection=True)
            rebuild_home()
            return True
        finally:
            busy = False
            refresh()

    async def change_paid_mode(event) -> None:
        enabled = bool(event.control.value)
        model_status.value = ""
        await save_model_preferences(replace(gemini_preferences, paid_mode=enabled), model_status)

    async def select_receipt_model(_event) -> None:
        nonlocal busy
        if busy or not gemini_preferences.paid_mode:
            return
        if not gemini_api_key():
            model_status.value = "Save your Gemini API key to choose a model."
            refresh()
            return
        busy = True
        model_status.value = "Loading Gemini models…"
        refresh()
        try:
            models = tuple(m for m in await get_available_models() if m.receipt)
        except Exception:
            model_status.value = "Could not load Gemini models. Check your API key and connection."
            return
        else:
            model_status.value = "" if models else "No receipt-compatible Gemini models were listed for this key."
        finally:
            busy = False
            refresh()
        if not models:
            return

        selection_status = ft.Text(size=12)

        async def close(_ev) -> None:
            if not busy:
                page.pop_dialog()

        def option(model: GeminiModel) -> ft.ListTile:
            async def select(_ev) -> None:
                if await save_model_preferences(replace(gemini_preferences, base_model=model.id), selection_status):
                    page.pop_dialog()

            return ft.ListTile(
                title=ft.Text(model.label), selected=model.id == gemini_preferences.base_model, on_click=select
            )

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("Default Gemini model"),
                content=ft.Column([*(option(m) for m in models), selection_status], tight=True),
                actions=[ft.TextButton("Cancel", on_click=close)],
                scrollable=True,
                modal=True,
            )
        )

    def _update_profile_calendar_ui() -> None:
        if calendar_config.use_device_calendar and calendar_config.email.strip():
            calendar_summary.value = f"Phone calendar connected (only {calendar_config.email.strip()})."
            connect_calendar_button.content = "Sync All Phone Calendars"
            disconnect_calendar_button.visible = True
        elif calendar_config.use_device_calendar:
            calendar_summary.value = "Phone calendar connected (all calendars synced on your phone)."
            connect_calendar_button.content = "Sync All Phone Calendars"
            disconnect_calendar_button.visible = True
        elif calendar_config.is_configured:
            calendar_summary.value = f"Connected via {calendar_config.mode_label}."
            connect_calendar_button.content = "Connect Phone Calendar"
            disconnect_calendar_button.visible = True
        else:
            calendar_summary.value = "Tap once to import all phone calendars, or filter by a single email below."
            connect_calendar_button.content = "Connect Phone Calendar"
            disconnect_calendar_button.visible = False

    async def _persist_calendar_config(new_cfg: CalendarConfig) -> None:
        nonlocal calendar_config
        for key, val in (
            ("calendar_use_device", "1" if new_cfg.use_device_calendar else ""),
            ("calendar_email", new_cfg.email),
            ("calendar_ics_url", new_cfg.ics_url),
            ("calendar_access_token", new_cfg.access_token),
        ):
            if val:
                await storage.set(key, val)
            else:
                await storage.remove(key)
        calendar_config = new_cfg
        calendar_email_field.value = new_cfg.email
        _update_profile_calendar_ui()
        rebuild_home()

    async def _sync_phone_calendar_impl(target_email: str = "") -> None:
        nonlocal busy
        if busy:
            return
        cleaned_email = target_email.strip()
        if device_calendar is None:
            scope_note = f" for {cleaned_email}" if cleaned_email else ""
            status.value = (
                f"Phone calendar 1-tap connect{scope_note} is available on Android. "
                "Use 'Import .ics file or link' on desktop."
            )
            reload_calendar(status.value)
            refresh()
            return
        busy = True
        status.value = (
            f"Syncing phone calendar for {cleaned_email}…"
            if cleaned_email
            else "Connecting to your phone calendar…"
        )
        refresh()
        try:
            perm = await device_calendar.request_permission()
            if perm != "granted":
                msg = "Calendar permission denied. Tap 'Connect Phone Calendar' and choose Allow."
                status.value = msg
                reload_calendar(msg)
                return
            payload = await device_calendar.read_events(
                days_back=14,
                days_ahead=45,
                account_email=cleaned_email or None,
            )
            events, cal_names = parse_device_calendar_payload(payload, account_email=cleaned_email)
            await asyncio.to_thread(calendar_store.replace_events, events)
            await _persist_calendar_config(CalendarConfig(use_device_calendar=True, email=cleaned_email))
            if cleaned_email:
                msg = (
                    f"Synced {len(events)} events for {cleaned_email}."
                    if events
                    else f"Connected {cleaned_email} — no events found in range on this phone."
                )
            else:
                cal_info = f" across {len(cal_names)} calendar(s)" if cal_names else ""
                msg = f"Synced {len(events)} events{cal_info}."
            status.value = msg
            reload_calendar(msg)
        except CalendarError as exc:
            status.value = str(exc)
            reload_calendar(status.value)
        except Exception as exc:
            status.value = f"Could not read phone calendar. {exc}"
            reload_calendar(status.value)
        finally:
            busy = False
            refresh()

    async def sync_phone_calendar(_event=None) -> None:
        await _sync_phone_calendar_impl("")

    async def sync_phone_calendar_by_email(_event=None) -> None:
        target = (calendar_email_field.value or "").strip()
        if not target or "@" not in target:
            status.value = "Enter a valid email address (e.g. name@gmail.com) to sync only that account."
            refresh()
            return
        await _sync_phone_calendar_impl(target)

    async def sync_active_calendar(event=None) -> None:
        if calendar_config.use_device_calendar or (android and not calendar_config.ics_url):
            await _sync_phone_calendar_impl(calendar_config.email)
            return
        if calendar_config.ics_url or calendar_config.access_token:
            try:
                synced = await asyncio.to_thread(sync_calendar, calendar_config, calendar_store)
                msg = f"Synced {len(synced)} events."
                status.value = msg
                reload_calendar(msg)
                rebuild_home()
            except CalendarError as exc:
                status.value = str(exc)
                reload_calendar(status.value)
            except Exception as exc:
                status.value = f"Calendar sync failed. {exc}"
                reload_calendar(status.value)
            refresh()
        else:
            reload_calendar("Connect your calendar in Profile first.")
            page.update()

    async def disconnect_calendar(_event=None) -> None:
        nonlocal busy
        if busy:
            return
        busy = True
        refresh()
        try:
            await _persist_calendar_config(CalendarConfig())
            await asyncio.to_thread(calendar_store.clear)
            status.value = "Calendar disconnected."
            reload_calendar(status.value)
        finally:
            busy = False
            refresh()

    async def open_import_calendar_dialog(_event=None) -> None:
        ics_field = ft.TextField(
            label="Calendar iCal URL (.ics)", hint_text="https://.../basic.ics", value=calendar_config.ics_url
        )
        message = ft.Text(size=12)

        async def save_link(_ev) -> None:
            url = (ics_field.value or "").strip()
            if not url:
                message.value = "Paste an .ics link or tap Upload .ics file."
                page.update()
                return
            save_link_button.disabled = upload_ics_button.disabled = True
            message.value = "Syncing link…"
            page.update()
            try:
                new_cfg = CalendarConfig(use_device_calendar=False, ics_url=url)
                synced = await asyncio.to_thread(sync_calendar, new_cfg, calendar_store)
                await _persist_calendar_config(new_cfg)
                msg = f"Synced {len(synced)} events from iCal link."
                status.value = msg
                reload_calendar(msg)
                page.pop_dialog()
            except CalendarError as exc:
                message.value = str(exc)
            except Exception as exc:
                message.value = f"Could not sync link. {exc}"
            finally:
                save_link_button.disabled = upload_ics_button.disabled = False
                refresh()

        async def upload_ics(_ev) -> None:
            save_link_button.disabled = upload_ics_button.disabled = True
            message.value = "Choose an .ics file…"
            page.update()
            try:
                files = await file_picker.pick_files(
                    allow_multiple=False,
                    file_type=ft.FilePickerFileType.CUSTOM,
                    allowed_extensions=["ics"],
                    with_data=True,
                )
                if not files:
                    message.value = ""
                    return
                raw_text = (files[0].bytes or b"").decode("utf-8", errors="replace")
                parsed = await asyncio.to_thread(parse_ics_text, raw_text, source="ical")
                if not parsed:
                    message.value = "No events found in that .ics file."
                    return
                await asyncio.to_thread(calendar_store.replace_events, parsed)
                msg = f"Imported {len(parsed)} events from {files[0].name}."
                status.value = msg
                reload_calendar(msg)
                rebuild_home()
                page.pop_dialog()
            except Exception as exc:
                message.value = f"Could not import .ics file. {exc}"
            finally:
                save_link_button.disabled = upload_ics_button.disabled = False
                refresh()

        async def close_dlg(_ev) -> None:
            page.pop_dialog()

        upload_ics_button = ft.OutlinedButton("Upload .ics file", icon=ft.Icons.UPLOAD_FILE, on_click=upload_ics)
        save_link_button = ft.FilledButton("Save & Sync Link", on_click=save_link)
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("Import calendar (.ics)"),
                content=ft.Container(
                    width=400,
                    content=ft.Column([upload_ics_button, ft.Divider(), ics_field, message], spacing=10, tight=True),
                ),
                scrollable=True,
                actions=[ft.TextButton("Cancel", on_click=close_dlg), save_link_button],
            )
        )

    async def open_menu(_event) -> None:
        if not busy:
            await page.show_drawer()

    async def select_drawer_section(event) -> None:
        idx = int(event.control.selected_index or 0)
        await page.close_drawer()
        await navigate_to(idx)

    async def on_lifecycle_change(event: ft.AppLifecycleStateChangeEvent) -> None:
        state_val = event.state
        if state_val == ft.AppLifecycleState.RESUME:
            await health_host.on_resume()
            await finance_host.on_resume()
        elif state_val in {
            ft.AppLifecycleState.PAUSE,
            ft.AppLifecycleState.INACTIVE,
            ft.AppLifecycleState.DETACH,
        }:
            health_host.on_pause()
            finance_host.on_pause()

    page.on_app_lifecycle_state_change = on_lifecycle_change

    # Reusable controls (re-themed cleanly when Light/Dark toggles)
    key_button = build_pill_button("Gemini API key", current_palette, variant="outline", on_click=edit_key)
    paid_mode_switch = ft.Switch(
        label="Paid mode", value=gemini_preferences.paid_mode, on_change=change_paid_mode
    )
    dark_mode_switch = ft.Switch(
        label="Dark mode", value=theme_mode == "dark", on_change=on_dark_mode_switch
    )
    model_status = ft.Text(size=12, visible=False)
    receipt_model_label = ft.Text(model_label(gemini_preferences.base_model))
    receipt_model_button = ft.ListTile(
        title=ft.Text("Default for receipts and new chats"),
        subtitle=receipt_model_label,
        trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT),
        on_click=select_receipt_model,
        visible=gemini_preferences.paid_mode,
    )
    connect_calendar_button = build_pill_button(
        "Sync All Phone Calendars" if calendar_config.use_device_calendar else "Connect Phone Calendar",
        current_palette,
        icon=ft.Icons.CALENDAR_MONTH,
        variant="primary",
        on_click=sync_phone_calendar,
    )
    calendar_email_field = ft.TextField(
        label="Email address (optional)",
        hint_text="name@gmail.com",
        value=calendar_config.email,
        border_radius=12,
    )
    sync_email_calendar_button = build_pill_button(
        "Sync Only This Email",
        current_palette,
        icon=ft.Icons.ALTERNATE_EMAIL,
        variant="outline",
        on_click=sync_phone_calendar_by_email,
    )
    disconnect_calendar_button = build_pill_button(
        "Disconnect",
        current_palette,
        variant="subtle",
        on_click=disconnect_calendar,
        visible=calendar_config.is_configured,
    )
    import_calendar_button = build_pill_button(
        "Import .ics file or link",
        current_palette,
        icon=ft.Icons.UPLOAD_FILE,
        variant="subtle",
        on_click=open_import_calendar_dialog,
    )
    calendar_summary = ft.Text(size=12)
    _update_profile_calendar_ui()

    camera_button = build_pill_button(
        "Take photo", current_palette, icon=ft.Icons.CAMERA_ALT_OUTLINED, variant="primary", on_click=open_camera, visible=android
    )
    gallery_button = build_pill_button(
        "Upload receipt", current_palette, icon=ft.Icons.PHOTO_LIBRARY_OUTLINED, variant="outline", on_click=choose_photo
    )
    receipts_button = build_pill_button(
        "Saved receipts", current_palette, variant="subtle", on_click=open_saved_receipts
    )
    statement_button = build_pill_button(
        "Upload bank statement (PDF)", current_palette, icon=ft.Icons.PICTURE_AS_PDF_OUTLINED, variant="outline", on_click=upload_statement
    )
    statements_button = build_pill_button(
        "Saved bank statements", current_palette, variant="subtle", on_click=open_saved_statements
    )

    profile_section_slot = ft.Container()
    import_section_slot = ft.Container()

    def rebuild_profile_card() -> None:
        pal = current_palette
        calendar_summary.color = pal.ink_muted
        model_status.color = pal.ink_muted
        profile_section_slot.content = ft.Column(
            [
                build_card(
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Text("Appearance", size=15, weight=ft.FontWeight.W_800, color=pal.ink, expand=True),
                                    build_badge("Security Print", pal, tone="lime"),
                                ],
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            dark_mode_switch,
                            ft.Text("Switch between crisp paper Light mode and deep navy Dark mode.", size=12, color=pal.ink_muted),
                        ],
                        spacing=6,
                        tight=True,
                    ),
                    pal,
                ),
                build_card(
                    ft.Column(
                        [
                            ft.Text("AI & API", size=15, weight=ft.FontWeight.W_800, color=pal.ink),
                            ft.Row([key_button], wrap=True),
                            paid_mode_switch,
                            ft.Text(
                                "Use a Free Tier project key for free use. Paid mode unlocks model selection and "
                                "web search in Warren. Gemini billing follows your key's project.",
                                size=12,
                                color=pal.ink_muted,
                            ),
                            receipt_model_button,
                            model_status,
                        ],
                        spacing=8,
                        tight=True,
                    ),
                    pal,
                ),
                build_card(
                    ft.Column(
                        [
                            ft.Text("Calendar", size=15, weight=ft.FontWeight.W_800, color=pal.ink),
                            calendar_summary,
                            ft.Row([connect_calendar_button, disconnect_calendar_button], wrap=True, spacing=8),
                            ft.Divider(height=1, color=pal.line),
                            ft.Text(
                                "Or pull calendar events for one email address only:",
                                size=12,
                                color=pal.ink_muted,
                            ),
                            calendar_email_field,
                            ft.Row([sync_email_calendar_button], wrap=True, spacing=8),
                            import_calendar_button,
                        ],
                        spacing=8,
                        tight=True,
                    ),
                    pal,
                ),
            ],
            spacing=12,
            tight=True,
        )

    def rebuild_import_card() -> None:
        pal = current_palette
        import_section_slot.content = ft.Column(
            [
                build_card(
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Text("Receipts", size=15, weight=ft.FontWeight.W_800, color=pal.ink, expand=True),
                                    build_badge("Gemini OCR", pal, tone="teal"),
                                ],
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            ft.Text(
                                "Snap a photo on Android or pick a receipt image to extract store, date, and items.",
                                size=12,
                                color=pal.ink_muted,
                            ),
                            ft.Row([camera_button, gallery_button, receipts_button], wrap=True, spacing=8, run_spacing=8),
                        ],
                        spacing=10,
                        tight=True,
                    ),
                    pal,
                ),
                build_card(
                    ft.Column(
                        [
                            ft.Text("Bank Statements", size=15, weight=ft.FontWeight.W_800, color=pal.ink),
                            ft.Text(
                                "Upload a bank statement PDF to inspect extracted transactions locally.",
                                size=12,
                                color=pal.ink_muted,
                            ),
                            ft.Row([statement_button, statements_button], wrap=True, spacing=8, run_spacing=8),
                        ],
                        spacing=10,
                        tight=True,
                    ),
                    pal,
                ),
            ],
            spacing=12,
            tight=True,
        )

    rebuild_profile_card()
    rebuild_import_card()

    menu_button = ft.IconButton(ft.Icons.MENU, tooltip="Menu", icon_color=current_palette.ink, on_click=open_menu)
    theme_quick_button = ft.IconButton(
        ft.Icons.LIGHT_MODE_OUTLINED if theme_mode == "dark" else ft.Icons.DARK_MODE_OUTLINED,
        tooltip="Toggle Light / Dark mode",
        icon_color=current_palette.ink,
        on_click=toggle_theme_quick,
    )
    page.appbar = ft.AppBar(
        title=build_brand_title("Home", current_palette),
        leading=menu_button,
        actions=[theme_quick_button],
        bgcolor=current_palette.paper,
    )
    page.drawer = ft.NavigationDrawer(
        selected_index=0,
        bgcolor=current_palette.paper,
        indicator_color=current_palette.nav_indicator,
        controls=[
            ft.Container(
                padding=ft.Padding.only(left=20, top=20, right=20, bottom=10),
                content=build_brand_title("", current_palette),
            ),
            ft.Divider(height=1, color=current_palette.line),
            *[ft.NavigationDrawerDestination(icon=icon, label=label) for label, icon in SECTIONS],
        ],
        on_change=select_drawer_section,
    )

    section_content = ft.Container(content=import_section_slot)
    capture_button = build_pill_button("Capture", current_palette, variant="primary", on_click=capture_photo, height=48, expand=2)
    cancel_camera_button = build_pill_button("Cancel", current_palette, variant="outline", on_click=close_camera, height=48, expand=1)
    camera_back_button = ft.IconButton(ft.Icons.ARROW_BACK, tooltip="Back", on_click=close_camera)
    review_back_button = ft.IconButton(ft.Icons.ARROW_BACK, tooltip="Back", on_click=close_review)
    review_key_button = ft.TextButton("API key", on_click=edit_key)
    change_photo_button = build_pill_button("Choose another", current_palette, variant="outline", on_click=change_photo, height=48, expand=True)
    send_button = build_pill_button("Send to Gemini", current_palette, variant="primary", on_click=send_photo, height=48, expand=True)

    camera_view = ft.View(
        route="/camera",
        padding=16,
        appbar=ft.AppBar(title=ft.Text("Take photo"), leading=camera_back_button),
        controls=[
            ft.SafeArea(
                expand=True,
                content=ft.Column(
                    [camera_preview, camera_status, ft.Row([cancel_camera_button, capture_button], spacing=8)],
                    expand=True,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                ),
            )
        ],
    )
    review_view = ft.View(
        route="/review",
        padding=16,
        appbar=ft.AppBar(
            title=ft.Text("Review photo"), leading=review_back_button, actions=[review_key_button]
        ),
        controls=[
            ft.SafeArea(
                expand=True,
                content=ft.Column(
                    [review_preview, filename, review_status, ft.Row([change_photo_button, send_button], spacing=8)],
                    expand=True,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                ),
            )
        ],
    )
    page.on_view_pop = view_pop

    document_view = ft.Column([section_content, status, result], scroll=ft.ScrollMode.AUTO, expand=True, spacing=10)
    home_view, rebuild_home = create_home_view(
        get_palette, build_home_snapshot, navigate_to, is_android=android
    )
    calendar_view, reload_calendar = create_calendar_view(
        page,
        calendar_store,
        lambda: calendar_config,
        sync_phone_calendar,
        sync_active_calendar,
        open_import_calendar_dialog,
        is_android=android,
        get_palette=get_palette,
    )
    chat_view, chat_header, chat_actions, refresh_chat_model = create_chat_view(
        page,
        ChatStore(chats_dir / "history.sqlite3"),
        gemini_api_key,
        get_paid_mode=lambda: gemini_preferences.paid_mode,
        get_default_model=lambda: gemini_preferences.base_model,
        get_available_models=get_available_models,
        get_palette=get_palette,
    )
    root = ft.SafeArea(expand=True, content=home_view)
    page.add(root)


if __name__ == "__main__":
    ft.run(main)
