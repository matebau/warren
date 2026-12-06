"""Warren Unified Android & Desktop App (Security Print Flet 1.1.4 shell)."""

from __future__ import annotations

import asyncio
import json
import os
from collections import defaultdict
from datetime import datetime, timedelta
from functools import partial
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
    from bank_statement import BankStatement, iter_saved_statements
    from read_receipt import (
        IMAGE_TYPES,
        OUTPUT_DIR,
        iter_saved_receipt_records,
    )
except ImportError:
    BankStatement = None  # type: ignore[assignment,misc]
    IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
    OUTPUT_DIR = Path(__file__).resolve().parent / "output"

    def iter_saved_receipt_records(output_dir: Path = OUTPUT_DIR):  # type: ignore[misc]
        return iter(())

    def iter_saved_statements(output_dir: Path = OUTPUT_DIR):  # type: ignore[misc]
        return iter(())

try:
    from statement_import import StatementStore
    from revolut_statement_flow import import_revolut_statement
    from statement_history_view import open_revolut_history
except ImportError:
    StatementStore = None  # type: ignore[assignment,misc]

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
from gemini_models import GeminiModel, list_available_models
from health_host_view import HealthHostController
from home_view import HomeSnapshot, create_home_view
from llm_analytics.readers import load_finance_observations, load_health_days, load_receipts
from receipt_imports import ReceiptImports, ReceiptScan
from receipt_view import receipt_card, receipt_details_dialog, receipt_total_text, saved_receipts_dialog
from theme import (
    ThemePalette,
    apply_page_theme,
    build_brand_title,
    build_card,
    build_pill_button,
    button_style,
)
from warren_chat import ChatStore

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
        default_key = os.environ.get("GEMINI_API_KEY", "").strip()

    statements_dir = storage_root / "statements"
    statement_store = StatementStore(storage_root / "finance-statements") if StatementStore is not None else None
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
        calendar_config = CalendarConfig(
            use_device_calendar=(await storage.get("calendar_use_device") or "") == "1",
            email=(await storage.get("calendar_email") or "").strip(),
            ics_url=(await storage.get("calendar_ics_url") or "").strip(),
            access_token=(await storage.get("calendar_access_token") or "").strip(),
            file_name=(await storage.get("calendar_file_name") or "").strip(),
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
    pending_photo: tuple[str, bytes] | None = None
    photo_picker_active = False
    captured_photo = False
    camera = None
    busy = False
    camera_status = ft.Text(size=13, text_align=ft.TextAlign.CENTER)
    review_status = ft.Text(size=13)
    receipt_picker_status = ft.Text(size=12, visible=False)
    filename = ft.Text(size=12, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
    preview_unavailable = ft.Text("Photo ready to scan", text_align=ft.TextAlign.CENTER)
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
            page.appbar.actions = []
        status.value = ""
        refresh()

    async def _go_home() -> None:
        await navigate_to(0)

    async def _go_import() -> None:
        await navigate_to(1)

    async def scan_from_home(event) -> None:
        await _go_import()
        await (open_camera(event) if android else choose_photo(event))

    health_host = HealthHostController(
        page, storage_root, get_palette, is_android=android, on_back_home=_go_home
    )

    def on_statement_deleted() -> None:
        finance_host.statement_deleted()
        if active_section == 0:
            rebuild_home()
        page.update()

    async def open_saved_revolut(_event=None) -> None:
        if statement_store is None:
            await open_saved_statements(_event)
            return
        await open_revolut_history(
            page, statement_store, on_open_legacy=open_saved_statements, on_deleted=on_statement_deleted,
        )

    finance_host = FinanceHostController(
        page, storage_root, file_picker, get_palette, is_android=android, on_open_import=_go_import,
        on_open_statements=open_saved_revolut, statement_store=statement_store,
    )

    def build_home_snapshot() -> HomeSnapshot:
        now = datetime.now(local_tz())
        today = now.date()
        week_start = today - timedelta(days=6)
        try:
            all_events = calendar_store.load_events()
        except Exception:
            all_events = []
        has_calendar = calendar_config.is_configured or bool(all_events)
        today_events = [ev for ev in all_events if ev.start.date() <= today <= ev.end.date()]
        upcoming = next((ev for ev in today_events if not ev.is_all_day and ev.start >= now), None)
        if upcoming is None:
            upcoming = next((ev for ev in today_events if ev.end > now and ev.is_all_day), None)
        free_window = ""
        if has_calendar:
            for slot in compute_free_slots(today_events, today, min_minutes=45):
                start = max(now, slot.start)
                if slot.end - start >= timedelta(minutes=45):
                    free_window = f"Until {slot.end:%H:%M}" if start == now else f"{start:%H:%M}–{slot.end:%H:%M}"
                    break

        spending = defaultdict(float)
        try:
            transactions = load_finance_observations(storage_root, include_sample=False)
            for tx in transactions:
                if week_start <= tx.day <= today and tx.is_completed_outflow:
                    spending[tx.currency] += tx.amount_major
            first = transactions[0].day if transactions else None
            last = transactions[-1].day if transactions else None
            for receipt in load_receipts(storage_root):
                if receipt.day is None or receipt.total is None or not week_start <= receipt.day <= today:
                    continue
                if first is None or last is None or not first <= receipt.day <= last:
                    spending[receipt.currency] += receipt.total
        except (OSError, OverflowError, TypeError, ValueError):
            pass
        spend_text = " · ".join(f"{amount:,.2f} {currency}" for currency, amount in sorted(spending.items()))

        health = ""
        health_detail = ""
        try:
            health_days = load_health_days(storage_root, include_sample=False)
        except (OSError, OverflowError, TypeError, ValueError):
            health_days = {}
        for day, reading in sorted(health_days.items(), reverse=True):
            if not week_start <= day <= today:
                continue
            metrics = []
            if reading.steps is not None:
                metrics.append(f"{reading.steps:,} steps")
            if reading.sleep_hours is not None:
                hours, minutes = divmod(round(reading.sleep_hours * 60), 60)
                metrics.append(f"{hours}h {minutes:02}m sleep")
            if metrics:
                health = " · ".join(metrics)
                health_detail = "Today" if day == today else f"{day:%A}, {day.day} {day:%b}"
                break

        return HomeSnapshot(
            has_calendar=has_calendar,
            next_event=upcoming.title if upcoming else "",
            next_event_time=("All day" if upcoming.is_all_day else f"{upcoming.start:%H:%M}–{upcoming.end:%H:%M}")
            if upcoming else "",
            free_window=free_window,
            spending=spend_text,
            health=health,
            health_detail=health_detail,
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
            change_calendar_button, disconnect_calendar_button, receipts_button,
            statement_button, statements_button, dark_mode_switch,
        ):
            control.disabled = busy or camera is not None
        for control in (
            capture_button, cancel_camera_button, camera_back_button, send_button,
            change_photo_button, review_back_button, review_key_button,
        ):
            control.disabled = busy
        camera_view.can_pop = review_view.can_pop = not busy
        gallery_button.disabled = gallery_button.disabled or photo_picker_active
        camera_button.disabled = camera_button.disabled or photo_picker_active
        change_photo_button.disabled = change_photo_button.disabled or photo_picker_active
        pending_photo_button.visible = pending_photo is not None
        receipt_picker_status.visible = bool(receipt_picker_status.value)
        camera_status.visible = bool(camera_status.value)
        review_key_button.visible = not gemini_api_key()
        dark_mode_switch.value = theme_mode == "dark"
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
        review_preview.bgcolor = current_palette.paper_tint
        status.color = current_palette.ink_muted
        page.drawer.bgcolor = current_palette.paper
        page.drawer.indicator_color = current_palette.nav_indicator
        drawer_header.content = build_brand_title("", current_palette)
        drawer_rule.color = current_palette.line
        primary_style = button_style(current_palette, "primary")
        outline_style = button_style(current_palette, "outline")
        subtle_style = button_style(current_palette, "subtle")
        for btn in (connect_calendar_button, camera_button, capture_button, send_button):
            btn.style = primary_style
        for btn in (key_button, statement_button, cancel_camera_button, change_photo_button):
            btn.style = outline_style
        gallery_button.style = outline_style if android else primary_style
        for btn in (change_calendar_button, disconnect_calendar_button, receipts_button, statements_button):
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
        preview.src = data if suffix not in {".heic", ".heif"} and len(data) <= 4 * 1024 * 1024 else ""
        review_preview.content = preview if preview.src else preview_unavailable
        change_photo_button.content = "Retake" if captured else "Choose another"
        review_status.value = ""

    async def choose_photo(_event) -> None:
        nonlocal pending_photo, photo_picker_active
        if busy or photo_picker_active or camera is not None:
            return
        before_picker = selected
        photo_picker_active = True
        receipt_picker_status.value = ""
        refresh()
        try:
            files = await file_picker.pick_files(
                allow_multiple=False,
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=[ext[1:] for ext in IMAGE_TYPES],
                with_data=page.web is True,
            )
            if not files:
                return
            picked = files[0]
            if picked.path:
                data = await asyncio.to_thread(Path(picked.path).read_bytes)
            else:
                data = picked.bytes or b""
            if not data or Path(picked.name).suffix.lower() not in IMAGE_TYPES:
                raise ValueError("Invalid receipt photo")
            if active_section == 1 and selected is before_picker:
                select_photo(picked.name, data)
                pending_photo = None
            else:
                pending_photo = (picked.name, data)
        except Exception:
            message = review_status if selected is not None else receipt_picker_status
            message.value = "Could not open this photo. Try choosing it again."
        finally:
            photo_picker_active = False
            refresh()

    async def review_pending_photo(_event) -> None:
        nonlocal pending_photo
        if pending_photo is not None and not busy and not photo_picker_active:
            select_photo(*pending_photo)
            pending_photo = None
            refresh()

    async def open_camera(_event) -> None:
        nonlocal busy, camera
        if busy or photo_picker_active or camera is not None or fc is None or fph is None:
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
        if busy or photo_picker_active or selected is None or camera is not None:
            return
        api_key = gemini_api_key()
        if not api_key:
            review_status.value = "Save your Gemini API key to send photos."
            refresh()
            return

        name, data = selected
        clear_photo()
        refresh()
        receipt_imports.enqueue(name, data, api_key)

    async def delete_saved_receipt(path: Path) -> None:
        await receipt_imports.delete_saved(path)
        refresh_receipt_activity()
        if active_section == 0:
            rebuild_home()
        page.update()

    async def open_saved_receipts(_event) -> None:
        nonlocal busy
        if busy or camera is not None:
            return
        busy = True
        refresh()
        try:
            receipts = await asyncio.to_thread(lambda: list(iter_saved_receipt_records(output_dir=output_dir)))
            page.show_dialog(saved_receipts_dialog(page, receipts, on_delete=delete_saved_receipt))
        except OSError:
            status.value = "Could not read the saved receipts."
        finally:
            busy = False
            refresh()

    async def upload_statement(_event) -> None:
        nonlocal busy
        if busy or camera is not None:
            return
        if statement_store is None:
            status.value = "Install the Warren finance extension to import a Revolut CSV."
            refresh()
            return
        busy = True
        status.value = ""
        refresh()

        def report(message: str) -> None:
            status.value = message
            refresh()

        try:
            imported = await import_revolut_statement(page, file_picker, statement_store, report)
            if imported is not None:
                finance_host.statement_imported()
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
        message = ft.Text("Use a key from a billing-enabled Gemini project.", size=12)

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
                status.value = "API key saved." if value else "Saved key deleted."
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

    def _update_profile_calendar_ui() -> None:
        configured = calendar_config.is_configured
        legacy_import = False
        if not configured:
            try:
                legacy_import = bool(calendar_store.load_events())
            except Exception:
                pass
        if calendar_config.use_device_calendar:
            calendar_summary.value = calendar_config.email or "All phone calendars"
        elif configured:
            calendar_summary.value = calendar_config.mode_label
        elif legacy_import:
            calendar_summary.value = "Imported calendar"
        else:
            calendar_summary.value = "No calendar connected"
        connect_calendar_button.visible = not (calendar_config.file_name or legacy_import)
        connect_calendar_button.content = "Sync now" if configured else "Connect calendar"
        change_calendar_button.visible = disconnect_calendar_button.visible = configured or legacy_import

    async def _persist_calendar_config(new_cfg: CalendarConfig) -> None:
        nonlocal calendar_config
        for key, val in (
            ("calendar_use_device", "1" if new_cfg.use_device_calendar else ""),
            ("calendar_email", new_cfg.email),
            ("calendar_ics_url", new_cfg.ics_url),
            ("calendar_access_token", new_cfg.access_token),
            ("calendar_file_name", new_cfg.file_name),
        ):
            if val:
                await storage.set(key, val)
            else:
                await storage.remove(key)
        calendar_config = new_cfg
        _update_profile_calendar_ui()
        rebuild_home()

    async def _sync_phone_calendar_impl(target_email: str = "") -> None:
        nonlocal busy
        if busy:
            return
        cleaned_email = target_email.strip()
        if device_calendar is None:
            status.value = "Phone calendars are available on Android. You can also import an .ics file or link."
            reload_calendar(status.value)
            refresh()
            return
        busy = True
        status.value = "Syncing calendar…"
        refresh()
        try:
            perm = await device_calendar.request_permission()
            if perm != "granted":
                msg = "Allow calendar access to sync events."
                status.value = msg
                reload_calendar(msg)
                return
            payload = await device_calendar.read_events(
                days_back=14,
                days_ahead=45,
                account_email=cleaned_email or None,
            )
            events, _ = parse_device_calendar_payload(payload, account_email=cleaned_email)
            await asyncio.to_thread(calendar_store.replace_events, events)
            await _persist_calendar_config(CalendarConfig(use_device_calendar=True, email=cleaned_email))
            msg = f"Synced {len(events)} event{'s' if len(events) != 1 else ''}." if events else "No events found."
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

    async def choose_calendar(_event=None) -> None:
        if busy:
            return
        if device_calendar is None:
            await open_import_calendar_dialog()
            return

        email = ft.TextField(
            label="Calendar account email",
            hint_text="name@gmail.com",
            value=calendar_config.email,
            keyboard_type=ft.KeyboardType.EMAIL,
        )

        async def use_account(_e) -> None:
            target = (email.value or "").strip()
            name, separator, domain = target.partition("@")
            if not name or not separator or not domain or "@" in domain or any(c.isspace() for c in target):
                email.error_text = "Enter the email of an account on this phone."
                page.update()
                return
            page.pop_dialog()
            await _sync_phone_calendar_impl(target)

        async def use_all(_e) -> None:
            page.pop_dialog()
            await _sync_phone_calendar_impl()

        async def import_calendar(_e) -> None:
            page.pop_dialog()
            await open_import_calendar_dialog()

        async def cancel(_e) -> None:
            page.pop_dialog()

        email.on_submit = use_account
        page.show_dialog(ft.AlertDialog(
            title=ft.Text("Change calendar" if calendar_config.is_configured else "Connect calendar"),
            content=ft.Column(
                [
                    email,
                    ft.TextButton("All phone calendars", on_click=use_all),
                    ft.TextButton("Import .ics file or link", on_click=import_calendar),
                ],
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.START,
            ),
            actions=[ft.TextButton("Cancel", on_click=cancel), ft.FilledButton("Use this account", on_click=use_account)],
            scrollable=True,
        ))

    async def sync_active_calendar(event=None) -> None:
        nonlocal busy
        if busy or calendar_config.file_name:
            return
        if calendar_config.use_device_calendar:
            await _sync_phone_calendar_impl(calendar_config.email)
            return
        if calendar_config.ics_url or calendar_config.access_token:
            busy = True
            status.value = "Syncing calendar…"
            refresh()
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
            finally:
                busy = False
                refresh()
        else:
            await choose_calendar(event)

    async def disconnect_calendar(_event=None) -> None:
        nonlocal busy
        if busy:
            return
        busy = True
        refresh()
        try:
            await asyncio.to_thread(calendar_store.clear)
            await _persist_calendar_config(CalendarConfig())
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
                await _persist_calendar_config(CalendarConfig(file_name=files[0].name))
                msg = f"Imported {len(parsed)} events from {files[0].name}."
                status.value = msg
                reload_calendar(msg)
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
            if active_section == 2:
                await finance_host.on_resume()
        elif state_val in {
            ft.AppLifecycleState.PAUSE,
            ft.AppLifecycleState.INACTIVE,
            ft.AppLifecycleState.DETACH,
        }:
            health_host.on_pause()
            if state_val == ft.AppLifecycleState.DETACH:
                finance_host.close_view()
            else:
                finance_host.on_pause()
        elif state_val == ft.AppLifecycleState.HIDE:
            finance_host.on_pause()

    page.on_app_lifecycle_state_change = on_lifecycle_change

    # Reusable controls (re-themed cleanly when Light/Dark toggles)
    key_button = build_pill_button("Manage API key", current_palette, variant="outline", on_click=edit_key)
    dark_mode_switch = ft.Switch(
        label="Dark mode", value=theme_mode == "dark", on_change=on_dark_mode_switch
    )
    connect_calendar_button = build_pill_button(
        "Connect calendar", current_palette, variant="primary", on_click=sync_active_calendar,
    )
    change_calendar_button = build_pill_button(
        "Change calendar", current_palette, variant="subtle", on_click=choose_calendar,
    )
    disconnect_calendar_button = build_pill_button(
        "Disconnect",
        current_palette,
        variant="subtle",
        on_click=disconnect_calendar,
        visible=calendar_config.is_configured,
    )
    calendar_summary = ft.Text(size=14)
    _update_profile_calendar_ui()

    camera_button = build_pill_button(
        "Scan receipt", current_palette, icon=ft.Icons.CAMERA_ALT_OUTLINED, variant="primary", on_click=open_camera, visible=android
    )
    gallery_button = build_pill_button(
        "Choose photo", current_palette, icon=ft.Icons.PHOTO_LIBRARY_OUTLINED,
        variant="outline" if android else "primary", on_click=choose_photo,
    )
    pending_photo_button = ft.TextButton("Review selected photo", on_click=review_pending_photo, visible=False)
    receipts_button = build_pill_button(
        "Saved receipts", current_palette, variant="subtle", on_click=open_saved_receipts
    )
    statement_button = build_pill_button(
        "Import Revolut CSV", current_palette, icon=ft.Icons.UPLOAD_FILE_OUTLINED,
        variant="outline", on_click=upload_statement
    )
    statements_button = build_pill_button(
        "Saved statements", current_palette, variant="subtle", on_click=open_saved_revolut
    )

    profile_section_slot = ft.Container()
    import_section_slot = ft.Container()
    receipt_activity = ft.Column(spacing=8, tight=True, visible=False)

    def receipt_job_card(job: ReceiptScan) -> ft.Container:
        pal = current_palette
        labels = {
            "queued": "Queued",
            "processing": "Scanning receipt…",
            "saved": "Receipt saved",
            "already_saved": "This photo was already imported",
            "duplicate": "Possible duplicate",
            "failed": job.message,
        }

        async def open_receipt(_event) -> None:
            if job.receipt is not None:
                on_delete = partial(delete_saved_receipt, job.saved_path) if job.saved_path is not None else None
                page.show_dialog(receipt_details_dialog(
                    page, job.receipt, on_delete=on_delete,
                ))

        async def retry(_event) -> None:
            receipt_imports.retry(job, gemini_api_key())

        async def dismiss(_event) -> None:
            receipt_imports.dismiss(job)

        async def review_duplicate(_event) -> None:
            if job.match is None or job.receipt is None:
                return

            async def close(_ev) -> None:
                page.pop_dialog()

            async def discard(_ev) -> None:
                page.pop_dialog()
                receipt_imports.dismiss(job)

            async def keep(_ev) -> None:
                page.pop_dialog()
                receipt_imports.keep(job)

            page.show_dialog(ft.AlertDialog(
                title=ft.Text("Possible duplicate"),
                content=ft.Container(width=360, content=ft.Column([
                    ft.Text("Saved receipt", weight=ft.FontWeight.W_700),
                    receipt_card(job.match),
                    ft.Divider(),
                    ft.Text("New scan", weight=ft.FontWeight.W_700),
                    receipt_card(job.receipt),
                ], tight=True, spacing=8)),
                scrollable=True,
                actions=[
                    ft.TextButton("Close", on_click=close),
                    ft.TextButton("Discard new scan", on_click=discard),
                    ft.FilledButton("Keep both", on_click=keep),
                ],
            ))

        actions = []
        if job.state in {"saved", "already_saved"}:
            actions.append(ft.TextButton("View receipt", on_click=open_receipt))
        elif job.state == "duplicate":
            actions.append(ft.TextButton("Review duplicate", on_click=review_duplicate))
        elif job.state == "failed":
            actions.append(ft.TextButton("Retry", on_click=retry))
        if job.state not in {"queued", "processing", "duplicate"}:
            actions.append(ft.TextButton("Dismiss", on_click=dismiss))

        title = job.name
        if job.receipt is not None:
            title = f"{job.receipt.merchant or job.name} · {receipt_total_text(job.receipt)}"
        controls = [
            ft.Text(title, color=pal.ink, weight=ft.FontWeight.W_700, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
            ft.Text(labels[job.state], size=12, color=pal.ink_muted),
        ]
        if actions:
            controls.append(ft.Row(actions, wrap=True, spacing=4))
        return build_card(ft.Column(controls, tight=True, spacing=4), pal)

    def refresh_receipt_activity(changed: ReceiptScan | None = None) -> None:
        jobs = receipt_imports.jobs
        receipt_activity.visible = bool(jobs)
        receipt_activity.controls = [receipt_job_card(job) for job in jobs]
        if changed is not None:
            if active_section == 0 and changed.state == "saved":
                rebuild_home()
                page.update()
            elif active_section == 1:
                page.update()

    receipt_imports = ReceiptImports(output_dir, refresh_receipt_activity)

    def rebuild_profile_card() -> None:
        pal = current_palette
        calendar_summary.color = pal.ink_muted
        profile_section_slot.content = build_card(
            ft.Column(
                [
                    ft.Text("Appearance", size=16, weight=ft.FontWeight.W_600, color=pal.ink),
                    dark_mode_switch,
                    ft.Divider(height=16, color=pal.line),
                    ft.Text("Gemini", size=16, weight=ft.FontWeight.W_600, color=pal.ink),
                    key_button,
                    ft.Divider(height=16, color=pal.line),
                    ft.Text("Calendar", size=16, weight=ft.FontWeight.W_600, color=pal.ink),
                    calendar_summary,
                    ft.Row(
                        [connect_calendar_button, change_calendar_button, disconnect_calendar_button],
                        wrap=True, spacing=8, run_spacing=4,
                    ),
                ],
                spacing=8,
                tight=True,
            ),
            pal,
        )

    def rebuild_import_card() -> None:
        pal = current_palette
        refresh_receipt_activity()
        receipt_picker_status.color = pal.ink_muted
        import_section_slot.content = ft.Column(
            [
                build_card(
                    ft.Column(
                        [
                            ft.Text("Receipts", size=17, weight=ft.FontWeight.W_600, color=pal.ink),
                            ft.Row([camera_button, gallery_button], wrap=True, spacing=8, run_spacing=8),
                            receipts_button,
                            pending_photo_button,
                            receipt_picker_status,
                            receipt_activity,
                        ],
                        spacing=10,
                        tight=True,
                    ),
                    pal,
                ),
                build_card(
                    ft.Column(
                        [
                            ft.Text("Bank statements", size=17, weight=ft.FontWeight.W_600, color=pal.ink),
                            statement_button,
                            statements_button,
                        ],
                        spacing=10,
                        tight=True,
                    ),
                    pal,
                ),
            ],
            spacing=12,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    rebuild_profile_card()
    rebuild_import_card()

    menu_button = ft.IconButton(ft.Icons.MENU, tooltip="Menu", icon_color=current_palette.ink, on_click=open_menu)
    page.appbar = ft.AppBar(
        title=build_brand_title("Home", current_palette),
        leading=menu_button,
        actions=[],
        bgcolor=current_palette.paper,
    )
    drawer_header = ft.Container(
        padding=ft.Padding.only(left=20, top=20, right=20, bottom=10),
        content=build_brand_title("", current_palette),
    )
    drawer_rule = ft.Divider(height=1, color=current_palette.line)
    page.drawer = ft.NavigationDrawer(
        selected_index=0,
        bgcolor=current_palette.paper,
        indicator_color=current_palette.nav_indicator,
        controls=[
            drawer_header,
            drawer_rule,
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

    document_view = ft.Column(
        [section_content, status], scroll=ft.ScrollMode.AUTO, expand=True, spacing=10,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    home_view, rebuild_home = create_home_view(
        get_palette, build_home_snapshot, navigate_to, is_android=android, on_scan=scan_from_home,
    )
    calendar_view, reload_calendar = create_calendar_view(
        page,
        calendar_store,
        lambda: calendar_config,
        choose_calendar,
        sync_active_calendar,
        open_import_calendar_dialog,
        is_android=android,
        get_palette=get_palette,
    )
    chat_view, chat_header, chat_actions, refresh_chat_model = create_chat_view(
        page,
        ChatStore(chats_dir / "history.sqlite3"),
        gemini_api_key,
        get_available_models=get_available_models,
        get_palette=get_palette,
        storage_root=storage_root,
    )
    root = ft.SafeArea(expand=True, content=home_view)
    page.add(root)


if __name__ == "__main__":
    ft.run(main)
