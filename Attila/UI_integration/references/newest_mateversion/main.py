"""Warren document imports for Android and desktop."""

import asyncio
import os
from dataclasses import replace
from pathlib import Path

import flet as ft
import flet_camera as fc
import flet_permission_handler as fph
import flet_secure_storage as fss

from bank_statement import BankStatement, extract_statement, iter_saved_statements, save_statement
from bank_statement_parser import parse_statement_pdf
from calendar_sync import (
    CalendarConfig,
    CalendarError,
    CalendarStore,
    parse_device_calendar_payload,
    parse_ics_text,
    sync_calendar,
)
from calendar_view import create_calendar_view
from chat_view import create_chat_view
from gemini_models import GeminiModel, list_available_models, model_label
from gemini_preferences import GeminiPreferences

try:
    from warren_device_calendar import DeviceCalendar
except ImportError:
    DeviceCalendar = None  # type: ignore[assignment,misc]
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
from warren_chat import ChatStore


GEMINI_PREFERENCES_KEY = "gemini_model_preferences"


def receipt_total_text(receipt: Receipt) -> str:
    if receipt.total is None:
        return "Unknown total"
    return f"{str(receipt.total).removesuffix('.0')} {receipt.currency or ''}".strip()


def saved_receipts_dialog(page: ft.Page, receipts: list[Receipt]) -> ft.AlertDialog:
    async def close(event) -> None:
        page.pop_dialog()

    def receipt_row(receipt: Receipt) -> ft.DataRow:
        merchant = receipt.merchant or "Unknown merchant"
        date = str(receipt.date or "Unknown date")
        total = receipt_total_text(receipt)

        async def open_receipt(event) -> None:
            page.show_dialog(ft.AlertDialog(
                title=ft.Text(merchant),
                content=ft.Column([
                    ft.Text(f"{date} · {total}"),
                    ft.Text(receipt_items_summary(receipt), selectable=True),
                ], tight=True),
                scrollable=True,
                actions=[ft.TextButton("Close", on_click=close)],
            ))

        return ft.DataRow(cells=[
            ft.DataCell(
                ft.Text(merchant, width=128, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                on_tap=open_receipt,
            ),
            ft.DataCell(ft.Text(date), on_tap=open_receipt),
            ft.DataCell(ft.Text(total), on_tap=open_receipt),
        ])

    content = ft.Text("No receipts saved yet.")
    if receipts:
        table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Merchant")),
                ft.DataColumn(ft.Text("Date")),
                ft.DataColumn(ft.Text("Total"), numeric=True),
            ],
            rows=[receipt_row(receipt) for receipt in receipts],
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
    async def close(event) -> None:
        page.pop_dialog()

    def statement_tile(statement: BankStatement) -> ft.ListTile:
        title = f"Sample · {statement.filename}" if statement.is_sample else statement.filename

        async def open_statement(event) -> None:
            rows = []
            for transaction in statement.transactions:
                amount = format(transaction.amount, "f") if transaction.amount is not None else "—"
                rows.append(ft.DataRow(cells=[
                    ft.DataCell(ft.Text(str(transaction.date or "—"))),
                    ft.DataCell(ft.Text(transaction.description or "—")),
                    ft.DataCell(ft.Text(f"{amount} {transaction.currency or ''}".strip())),
                ]))
            content = ft.Text("No transactions extracted.")
            if rows:
                content = ft.Row([ft.DataTable(
                    columns=[
                        ft.DataColumn(ft.Text("Date")),
                        ft.DataColumn(ft.Text("Description")),
                        ft.DataColumn(ft.Text("Amount"), numeric=True),
                    ],
                    rows=rows,
                    column_spacing=12,
                    horizontal_margin=0,
                )], scroll=ft.ScrollMode.AUTO)
            page.show_dialog(ft.AlertDialog(
                title=ft.Text(title),
                content=ft.Container(width=460, content=content),
                scrollable=True,
                actions=[ft.TextButton("Close", on_click=close)],
            ))

        return ft.ListTile(
            title=ft.Text(title),
            subtitle=ft.Text(f"{len(statement.transactions)} transactions"),
            on_click=open_statement,
        )

    content = ft.Column([statement_tile(statement) for statement in statements], tight=True)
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

    async def dismiss(event) -> None:
        if not choice.done():
            choice.set_result(False)

    async def cancel(event) -> None:
        await dismiss(event)
        page.pop_dialog()

    async def send(event) -> None:
        if not choice.done():
            choice.set_result(True)
        page.pop_dialog()

    message = (
        "The placeholder parser produced sample transactions. Send only the sample text to Gemini?"
        if is_sample else "Send the text extracted from this bank statement to Gemini?"
    )
    page.show_dialog(ft.AlertDialog(
        title=ft.Text("Send to Gemini?"),
        content=ft.Text(message),
        actions=[ft.TextButton("Cancel", on_click=cancel), ft.Button("Send", on_click=send)],
        on_dismiss=dismiss,
    ))
    return await choice


async def keep_duplicate(page: ft.Page, saved: Receipt, new: Receipt) -> bool:
    choice = asyncio.get_running_loop().create_future()

    def resolve(keep: bool) -> None:
        if not choice.done():
            choice.set_result(keep)

    async def discard(event) -> None:
        resolve(False)
        page.pop_dialog()

    async def keep(event) -> None:
        resolve(True)
        page.pop_dialog()

    async def dismiss(event) -> None:
        resolve(False)

    def summary(receipt: Receipt) -> list[str]:
        return [
            receipt.merchant or "Unknown merchant",
            str(receipt.date or "Unknown date"),
            receipt_total_text(receipt),
            receipt_items_summary(receipt),
        ]

    comparison = [
        ft.Row([
            ft.Text("Saved receipt", expand=True, weight=ft.FontWeight.BOLD),
            ft.Text("New scan", expand=True, weight=ft.FontWeight.BOLD),
        ])
    ]
    for saved_value, new_value in zip(summary(saved), summary(new), strict=True):
        comparison.append(ft.Row(
            [ft.Text(saved_value, expand=True), ft.Text(new_value, expand=True)],
            vertical_alignment=ft.CrossAxisAlignment.START,
        ))

    page.show_dialog(ft.AlertDialog(
        title=ft.Text("Possible duplicate"),
        content=ft.Container(width=460, content=ft.Column(comparison, tight=True)),
        scrollable=True,
        actions=[
            ft.Button("Discard new scan", on_click=discard, autofocus=True),
            ft.TextButton("Keep both", on_click=keep),
        ],
        on_dismiss=dismiss,
    ))
    return await choice


async def main(page: ft.Page) -> None:
    android = page.platform == ft.PagePlatform.ANDROID
    page.title = "Warren"
    page.padding = 16

    output_dir = OUTPUT_DIR
    default_key = ""
    if android:
        data_dir = os.environ.get("FLET_APP_STORAGE_DATA")
        if not data_dir:
            data_dir = await ft.StoragePaths().get_application_support_directory()
        output_dir = Path(data_dir) / "receipts"
    else:
        try:
            from receipt_base_key import BASE_API_KEY
        except ModuleNotFoundError:
            BASE_API_KEY = ""
        default_key = os.environ.get("GEMINI_API_KEY", "").strip() or BASE_API_KEY

    statements_dir = output_dir.with_name("statements") if android else output_dir / "statements"
    chats_dir = output_dir.with_name("chats") if android else output_dir / "chats"
    calendar_dir = output_dir.with_name("calendar") if android else output_dir / "calendar"
    calendar_store = CalendarStore(calendar_dir / "calendar.sqlite3")
    device_calendar = DeviceCalendar() if (android and DeviceCalendar is not None) else None
    storage = fss.SecureStorage()
    status = ft.Text()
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

    selected: tuple[str, bytes] | None = None
    captured_photo = False
    camera: fc.Camera | None = None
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
        border_radius=12,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
    )
    review_preview = ft.Container(
        expand=True,
        alignment=ft.Alignment.CENTER,
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
        border_radius=12,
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
            disconnect_calendar_button, import_calendar_button, receipts_button,
            statement_button, statements_button, paid_mode_switch, receipt_model_button,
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
        receipt_model_button.visible = gemini_preferences.paid_mode
        receipt_model_label.value = model_label(gemini_preferences.base_model)
        model_status.visible = bool(model_status.value)
        page.update()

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

    async def choose_photo(event) -> None:
        nonlocal busy
        if busy or camera is not None:
            return
        busy = True
        refresh()
        try:
            files = await ft.FilePicker().pick_files(
                allow_multiple=False,
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=[extension[1:] for extension in IMAGE_TYPES],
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

    async def open_camera(event) -> None:
        nonlocal busy, camera
        if busy or camera is not None:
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

    async def close_camera(event) -> None:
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

    async def close_review(event) -> None:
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

    async def capture_photo(event) -> None:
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

    async def send_photo(event) -> None:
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
                read_receipt_image, data, name, model=gemini_preferences.receipt_model, api_key=api_key,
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
            refresh()

    async def open_saved_receipts(event) -> None:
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

    async def upload_statement(event) -> None:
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
            files = await ft.FilePicker().pick_files(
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
            refresh()

    async def open_saved_statements(event) -> None:
        nonlocal busy
        if busy or camera is not None:
            return
        busy = True
        refresh()
        try:
            statements = await asyncio.to_thread(
                lambda: list(iter_saved_statements(output_dir=statements_dir))
            )
            page.show_dialog(saved_statements_dialog(page, statements))
        except OSError:
            status.value = "Could not read the saved bank statements."
        finally:
            busy = False
            refresh()

    async def edit_key(event) -> None:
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
                status.value = "API key saved." if value else "Personal key deleted."
                if selected is not None:
                    review_status.value = status.value
                page.pop_dialog()
            finally:
                save_key_button.disabled = delete_key_button.disabled = False
                refresh()

        async def save_key(event) -> None:
            value = (key_field.value or "").strip()
            if value:
                await change_key(value)
            else:
                message.value = "Enter your Gemini API key."
                page.update()

        async def delete_key(event) -> None:
            await change_key("")

        save_key_button = ft.Button("Save key", on_click=save_key)
        delete_key_button = ft.TextButton("Delete key", on_click=delete_key)
        page.show_dialog(ft.AlertDialog(
            title=ft.Text("Gemini API key"),
            content=ft.Column([key_field, message], tight=True),
            actions=[delete_key_button, save_key_button],
        ))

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
            return True
        finally:
            busy = False
            refresh()

    async def change_paid_mode(event) -> None:
        enabled = bool(event.control.value)
        model_status.value = ""
        await save_model_preferences(replace(gemini_preferences, paid_mode=enabled), model_status)

    async def select_receipt_model(event) -> None:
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
            models = tuple(model for model in await get_available_models() if model.receipt)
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

        async def close(event) -> None:
            if not busy:
                page.pop_dialog()

        def option(model: GeminiModel) -> ft.ListTile:
            async def select(event) -> None:
                if await save_model_preferences(replace(gemini_preferences, base_model=model.id), selection_status):
                    page.pop_dialog()

            return ft.ListTile(
                title=ft.Text(model.label), selected=model.id == gemini_preferences.base_model, on_click=select,
            )

        page.show_dialog(ft.AlertDialog(
            title=ft.Text("Default Gemini model"),
            content=ft.Column([*(option(model) for model in models), selection_status], tight=True),
            actions=[ft.TextButton("Cancel", on_click=close)], scrollable=True, modal=True,
        ))

    def _update_profile_calendar_ui() -> None:
        if calendar_config.use_device_calendar:
            calendar_summary.value = "Phone calendar connected (reads calendars synced on your phone)."
            connect_calendar_button.content = "Sync Phone Calendar"
            disconnect_calendar_button.visible = True
        elif calendar_config.is_configured:
            calendar_summary.value = f"Connected via {calendar_config.mode_label}."
            connect_calendar_button.content = "Connect Phone Calendar"
            disconnect_calendar_button.visible = True
        else:
            calendar_summary.value = "Tap once to allow Warren to read your phone's calendar."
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
        _update_profile_calendar_ui()

    async def sync_phone_calendar(event=None) -> None:
        nonlocal busy
        if busy:
            return
        if device_calendar is None:
            status.value = "Phone calendar 1-tap connect is available on Android. Use 'Import .ics file or link' on desktop."
            reload_calendar(status.value)
            refresh()
            return
        busy = True
        status.value = "Connecting to your phone calendar…"
        refresh()
        try:
            perm = await device_calendar.request_permission()
            if perm != "granted":
                msg = "Calendar permission denied. Tap 'Connect Phone Calendar' and choose Allow."
                status.value = msg
                reload_calendar(msg)
                return
            payload = await device_calendar.read_events(days_back=14, days_ahead=45)
            events, cal_names = parse_device_calendar_payload(payload)
            await asyncio.to_thread(calendar_store.replace_events, events)
            await _persist_calendar_config(CalendarConfig(use_device_calendar=True))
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

    async def sync_active_calendar(event=None) -> None:
        if calendar_config.use_device_calendar or (android and not calendar_config.ics_url):
            await sync_phone_calendar(event)
            return
        if calendar_config.ics_url or calendar_config.access_token:
            try:
                synced = await asyncio.to_thread(sync_calendar, calendar_config, calendar_store)
                msg = f"Synced {len(synced)} events."
                status.value = msg
                reload_calendar(msg)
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

    async def disconnect_calendar(event=None) -> None:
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

    async def open_import_calendar_dialog(event=None) -> None:
        ics_field = ft.TextField(
            label="Calendar iCal URL (.ics)",
            hint_text="https://.../basic.ics",
            value=calendar_config.ics_url,
        )
        message = ft.Text(size=12)

        async def save_link(ev) -> None:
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

        async def upload_ics(ev) -> None:
            save_link_button.disabled = upload_ics_button.disabled = True
            message.value = "Choose an .ics file…"
            page.update()
            try:
                files = await ft.FilePicker().pick_files(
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
                page.pop_dialog()
            except Exception as exc:
                message.value = f"Could not import .ics file. {exc}"
            finally:
                save_link_button.disabled = upload_ics_button.disabled = False
                refresh()

        async def close_dlg(ev) -> None:
            page.pop_dialog()

        upload_ics_button = ft.OutlinedButton("Upload .ics file", icon=ft.Icons.UPLOAD_FILE, on_click=upload_ics)
        save_link_button = ft.FilledButton("Save & Sync Link", on_click=save_link)
        page.show_dialog(ft.AlertDialog(
            title=ft.Text("Import calendar (.ics)"),
            content=ft.Container(
                width=400,
                content=ft.Column([upload_ics_button, ft.Divider(), ics_field, message], spacing=10, tight=True),
            ),
            scrollable=True,
            actions=[ft.TextButton("Cancel", on_click=close_dlg), save_link_button],
        ))

    async def open_menu(event) -> None:
        if not busy:
            await page.show_drawer()

    async def select_section(event) -> None:
        section = event.control.selected_index
        await page.close_drawer()
        if section == 0:
            appbar_title.value = "Profile"
            section_content.content = profile_section
            root.content = document_view
        elif section == 1:
            appbar_title.value = "Import"
            section_content.content = import_section
            root.content = document_view
        elif section == 2:
            appbar_title.value = "Calendar"
            reload_calendar()
            root.content = calendar_view
        elif section == 3:
            refresh_chat_model()
            root.content = chat_view
        page.appbar.title = chat_header if section == 3 else appbar_title
        page.appbar.actions = chat_actions if section == 3 else []
        status.value = ""
        result.visible = False
        refresh()

    key_button = ft.OutlinedButton("Gemini API key", on_click=edit_key)
    paid_mode_switch = ft.Switch(
        label="Paid mode", value=gemini_preferences.paid_mode, on_change=change_paid_mode,
    )
    model_status = ft.Text(size=12, visible=False)
    receipt_model_label = ft.Text(model_label(gemini_preferences.base_model))
    receipt_model_button = ft.ListTile(
        title=ft.Text("Default for receipts and new chats"), subtitle=receipt_model_label,
        trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT), on_click=select_receipt_model, visible=gemini_preferences.paid_mode,
    )
    connect_calendar_button = ft.FilledButton(
        "Sync Phone Calendar" if calendar_config.use_device_calendar else "Connect Phone Calendar",
        icon=ft.Icons.CALENDAR_MONTH,
        on_click=sync_phone_calendar,
    )
    disconnect_calendar_button = ft.TextButton(
        "Disconnect",
        on_click=disconnect_calendar,
        visible=calendar_config.is_configured,
    )
    import_calendar_button = ft.TextButton(
        "Import .ics file or link",
        icon=ft.Icons.UPLOAD_FILE,
        on_click=open_import_calendar_dialog,
    )
    calendar_summary = ft.Text(size=12, color=ft.Colors.ON_SURFACE_VARIANT)
    _update_profile_calendar_ui()
    menu_button = ft.IconButton(ft.Icons.MENU, tooltip="Menu", on_click=open_menu)
    appbar_title = ft.Text("Import")
    page.appbar = ft.AppBar(title=appbar_title, leading=menu_button)
    page.drawer = ft.NavigationDrawer(
        selected_index=1,
        controls=[
            ft.NavigationDrawerDestination(icon=ft.Icons.PERSON_OUTLINE, label="Profile"),
            ft.NavigationDrawerDestination(icon=ft.Icons.UPLOAD_FILE, label="Import"),
            ft.NavigationDrawerDestination(icon=ft.Icons.CALENDAR_MONTH_OUTLINED, label="Calendar"),
            ft.NavigationDrawerDestination(icon=ft.Icons.CHAT_BUBBLE_OUTLINE, label="Warren Chat"),
        ],
        on_change=select_section,
    )
    camera_button = ft.FilledButton("Take photo", on_click=open_camera, visible=android)
    gallery_button = ft.OutlinedButton("Upload receipt", on_click=choose_photo)
    receipts_button = ft.TextButton("Saved receipts", on_click=open_saved_receipts)
    statement_button = ft.OutlinedButton("Upload bank statement (PDF)", on_click=upload_statement)
    statements_button = ft.TextButton("Saved bank statements", on_click=open_saved_statements)
    profile_section = ft.Column([
        ft.Text("AI & API", weight=ft.FontWeight.BOLD),
        key_button,
        paid_mode_switch,
        ft.Text(
            "Use a Free Tier project key for free use. Paid mode unlocks model selection and "
            "web search in Warren. Gemini billing follows your key's project.", size=12,
        ),
        receipt_model_button,
        model_status,
        ft.Divider(),
        ft.Text("Calendar", weight=ft.FontWeight.BOLD),
        calendar_summary,
        ft.Row([connect_calendar_button, disconnect_calendar_button], wrap=True, spacing=8),
        import_calendar_button,
    ], spacing=8, tight=True)
    import_section = ft.Column([
        ft.Text("Receipts", weight=ft.FontWeight.BOLD),
        ft.Row([camera_button, gallery_button, receipts_button], wrap=True),
        ft.Divider(),
        ft.Text("Bank statements", weight=ft.FontWeight.BOLD),
        ft.Row([statement_button, statements_button], wrap=True),
    ], tight=True)
    section_content = ft.Container(content=import_section)
    capture_button = ft.FilledButton("Capture", on_click=capture_photo, expand=2, height=48)
    cancel_camera_button = ft.OutlinedButton("Cancel", on_click=close_camera, expand=1, height=48)
    camera_back_button = ft.IconButton(ft.Icons.ARROW_BACK, tooltip="Back", on_click=close_camera)
    review_back_button = ft.IconButton(ft.Icons.ARROW_BACK, tooltip="Back", on_click=close_review)
    review_key_button = ft.TextButton("API key", on_click=edit_key)
    change_photo_button = ft.OutlinedButton("Choose another", on_click=change_photo, expand=True, height=48)
    send_button = ft.FilledButton("Send to Gemini", on_click=send_photo, expand=True, height=48)

    camera_view = ft.View(
        route="/camera",
        padding=16,
        appbar=ft.AppBar(title=ft.Text("Take photo"), leading=camera_back_button),
        controls=[ft.SafeArea(
            expand=True,
            content=ft.Column([
                camera_preview,
                camera_status,
                ft.Row([cancel_camera_button, capture_button]),
            ], expand=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        )],
    )
    review_view = ft.View(
        route="/review",
        padding=16,
        appbar=ft.AppBar(
            title=ft.Text("Review photo"), leading=review_back_button, actions=[review_key_button]
        ),
        controls=[ft.SafeArea(
            expand=True,
            content=ft.Column([
                review_preview,
                filename,
                review_status,
                ft.Row([change_photo_button, send_button]),
            ], expand=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        )],
    )
    page.on_view_pop = view_pop
    document_view = ft.Column([section_content, status, result], scroll=ft.ScrollMode.AUTO, expand=True)
    calendar_view, reload_calendar = create_calendar_view(
        page,
        calendar_store,
        lambda: calendar_config,
        sync_phone_calendar,
        sync_active_calendar,
        open_import_calendar_dialog,
        is_android=android,
    )
    chat_view, chat_header, chat_actions, refresh_chat_model = create_chat_view(
        page, ChatStore(chats_dir / "history.sqlite3"), gemini_api_key,
        get_paid_mode=lambda: gemini_preferences.paid_mode,
        get_default_model=lambda: gemini_preferences.base_model,
        get_available_models=get_available_models,
    )
    root = ft.SafeArea(expand=True, content=document_view)
    page.add(root)


if __name__ == "__main__":
    ft.run(main)
