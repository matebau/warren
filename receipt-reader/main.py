"""Flet receipt reader for Android and desktop."""

import asyncio
import os
from pathlib import Path

import flet as ft
import flet_camera as fc
import flet_permission_handler as fph
import flet_secure_storage as fss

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
    page.title = "Warren Receipts"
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

    storage = fss.SecureStorage()
    status = ft.Text()
    try:
        personal_key = await storage.get("gemini_api_key") or ""
    except Exception:
        personal_key = ""
        status.value = "Could not read the saved API key."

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

    def refresh() -> None:
        views = []
        if selected is not None:
            views.append(review_view)
        if camera is not None:
            views.append(camera_view)
        if page.views[1:] != views:
            page.views[1:] = views

        for control in (gallery_button, camera_button, key_button, receipts_button):
            control.disabled = busy or camera is not None
        for control in (
            capture_button, cancel_camera_button, camera_back_button, send_button,
            change_photo_button, review_back_button, review_key_button,
        ):
            control.disabled = busy
        camera_view.can_pop = review_view.can_pop = not busy
        camera_status.visible = bool(camera_status.value)
        review_key_button.visible = not (personal_key or default_key)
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
        review_status.value = "Gemini may try another model if needed."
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
        api_key = personal_key or default_key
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
            receipt = await asyncio.to_thread(read_receipt_image, data, name, api_key=api_key)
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

    async def edit_key(event) -> None:
        key_field = ft.TextField(label="Gemini API key", password=True)
        message = ft.Text("Personal key saved." if personal_key else "")

        async def change_key(value: str) -> None:
            nonlocal personal_key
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

        async def delete_key(event) -> None:
            await change_key("")

        save_key_button = ft.Button("Save key", on_click=save_key)
        delete_key_button = ft.TextButton("Delete key", on_click=delete_key)
        page.show_dialog(ft.AlertDialog(
            title=ft.Text("Gemini API key"),
            content=ft.Column([key_field, message], tight=True),
            actions=[delete_key_button, save_key_button],
        ))

    key_button = ft.TextButton("API key", on_click=edit_key)
    page.appbar = ft.AppBar(title=ft.Text("Warren Receipts"), actions=[key_button])
    camera_button = ft.FilledButton("Take photo", on_click=open_camera, visible=android)
    gallery_button = ft.OutlinedButton("Choose image", on_click=choose_photo)
    receipts_button = ft.TextButton("Saved receipts", on_click=open_saved_receipts)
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
    page.add(ft.SafeArea(
        expand=True,
        content=ft.Column([
            ft.Row([camera_button, gallery_button, receipts_button], wrap=True),
            status, result,
        ], scroll=ft.ScrollMode.AUTO, expand=True),
    ))


if __name__ == "__main__":
    ft.run(main)
