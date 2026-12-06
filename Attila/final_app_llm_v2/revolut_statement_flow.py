"""Local Revolut statement import for the unified Warren app."""

import asyncio
import tempfile
from collections.abc import Callable
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import flet as ft

from financial_ledger import REVOLUT_SCOPE
from platform_support import is_ios, materialize_picked_file
from statement_import import ImportPreview, ImportResult, StatementError, StatementStore


ERROR_MESSAGES = {
    "invalid_header": "Choose an English Revolut personal-account CSV export.",
    "invalid_encoding": "The CSV must be encoded as UTF-8.",
    "empty_statement": "The CSV contains no transactions.",
    "file_unreadable": "The selected file could not be read locally. Download it to this device and try again.",
    "file_too_large": "Choose a CSV of 10 MiB or less.",
    "too_many_rows": "Choose a CSV with at most 50,000 transactions.",
    "account_timezone_conflict": "Use the same timezone as the existing Revolut account imports.",
    "file_changed_after_preview": "The selected file changed. Choose it again and review a new preview.",
    "scope_changed_after_preview": "The account history changed. Choose the CSV again and review a new preview.",
}


async def choose_statement_timezone(page: ft.Page, *, suggested: str = "") -> str | None:
    result = asyncio.get_running_loop().create_future()
    zone_field = ft.TextField(label="Statement timezone", hint_text="Example: Europe/Budapest", value=suggested)

    def dismissed(_event):
        if not result.done():
            result.set_result(None)

    async def cancel(event):
        dismissed(event)
        page.pop_dialog()

    async def confirm(_event):
        timezone = (zone_field.value or "").strip()
        try:
            if not timezone:
                raise ValueError()
            ZoneInfo(timezone)
        except (ValueError, ZoneInfoNotFoundError):
            zone_field.error_text = "Enter a valid IANA timezone from your export."
            zone_field.update()
            return
        if not result.done():
            result.set_result(timezone)
            page.pop_dialog()

    page.show_dialog(ft.AlertDialog(
        title=ft.Text("Revolut CSV settings"),
        content=ft.Column([
            ft.Text("Choose an English Revolut CSV. Use the same account and timezone for each import. "
                    "Warren processes and saves the transactions on this device."),
            zone_field,
        ], tight=True),
        actions=[ft.TextButton("Cancel", on_click=cancel), ft.FilledButton("Choose CSV", on_click=confirm)],
        modal=True, on_dismiss=dismissed,
    ))
    return await result


async def confirm_csv_preview(page: ft.Page, preview: ImportPreview) -> bool:
    result = asyncio.get_running_loop().create_future()

    def dismissed(_event):
        if not result.done():
            result.set_result(False)

    async def resolve(confirmed):
        if not result.done():
            result.set_result(confirmed)
            page.pop_dialog()

    async def cancel(_event):
        await resolve(False)

    async def save(_event):
        await resolve(True)

    currencies = ", ".join(preview.currencies) or "None"
    details = [
        ft.Text(f"Valid rows {preview.accepted_rows} · Invalid rows {preview.invalid_rows}"),
        ft.Text(f"Account currencies {currencies} · Timezone {preview.timezone}"),
    ]
    if preview.first_date is not None:
        details.append(ft.Text(f"Started dates {preview.first_date} to {preview.last_date}"))
    details.extend([
        ft.Text(f"Previously matched {preview.duplicate_rows} · Review rows {preview.ambiguous_rows}"),
        ft.Text(f"Unresolved times {preview.unresolved_times} · Balance warnings {len(preview.balance_warnings)}"),
    ])
    if preview.issues:
        details.append(ft.Text("Fix the reported rows before importing the file."))
        for issue in preview.issues[:5]:
            details.append(ft.Text(f"Row {issue.row} · {issue.reason.replace('_', ' ')}"))
        if len(preview.issues) > 5:
            details.append(ft.Text(f"{len(preview.issues) - 5} additional invalid rows"))
    page.show_dialog(ft.AlertDialog(
        title=ft.Text("Review Revolut CSV"),
        content=ft.Column(details, tight=True),
        actions=[ft.TextButton("Close" if preview.issues else "Cancel", on_click=cancel)]
        + ([] if preview.issues else [ft.FilledButton("Save statement", on_click=save)]),
        scrollable=True, modal=True, on_dismiss=dismissed,
    ))
    return await result


async def import_revolut_statement(
    page: ft.Page, picker: ft.FilePicker, store: StatementStore, set_status: Callable[[str], None],
    tmp_dir: Path | None = None,
) -> ImportResult | None:
    """Preview a selected local file and commit only after confirmation."""
    temp_path: Path | None = None
    try:
        batches = await asyncio.to_thread(store.list_import_batches, REVOLUT_SCOPE)
        timezone = await choose_statement_timezone(page, suggested=batches[0].timezone if batches else "")
        if timezone is None:
            return None
        files = await picker.pick_files(
            allow_multiple=False, file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["csv"], with_data=page is not None and is_ios(page),
        )
        if not files:
            return None
        if len(files) != 1:
            raise StatementError("file_unreadable")
        # iOS normally returns a temp-copy path; fall back to picker bytes if a path is missing.
        path, is_temp = materialize_picked_file(files[0], tmp_dir or Path(tempfile.gettempdir()) / "warren-import")
        if path is None:
            raise StatementError("file_unreadable")
        temp_path = path if is_temp else None
        if not path.is_absolute() or path.drive.startswith("\\\\"):
            raise StatementError("file_unreadable")
        set_status("Reading Revolut CSV…")
        preview = await asyncio.to_thread(
            store.preview_statement, path, timezone=timezone, scope=REVOLUT_SCOPE, personal_consent=True,
        )
        if not await confirm_csv_preview(page, preview):
            set_status("Statement was not saved." if preview.issues else "")
            return None

        set_status("Saving Revolut transactions…")
        result = await asyncio.to_thread(store.commit_import, preview, confirmed=True)
    except StatementError as error:
        set_status(ERROR_MESSAGES.get(error.reason, "Could not import the Revolut CSV. No changes were saved."))
        return None
    except (OSError, RuntimeError, TypeError, ValueError):
        set_status("Could not import the Revolut CSV. Check the selected file and try again.")
        return None
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)

    set_status(f"Revolut statement saved · Added {result.inserted_rows} · Reused {result.matched_rows}")
    return result
