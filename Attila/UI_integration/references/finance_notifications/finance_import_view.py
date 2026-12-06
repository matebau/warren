"""Explicit import controls for the checksum-identified fictional Revolut statement."""

import asyncio
import hashlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import BinaryIO

import flet as ft

from statement_import import ImportPreview, ImportResult, Scope, StatementError, StatementStore


DEMO_TIMEZONE = "Europe/Budapest"
DEMO_CSV = "warren_demo_revolut_huf.csv"
DEMO_BYTES = 25826
DEMO_SHA256 = "bbf5bbae2bcecadf487bd0e4a7c2dee1fd11b37f724001e11b4a685f66861fc2"
_PICKER_UNAVAILABLE = "Local file picker unavailable. Use Import demo statement instead."
_NOT_DEMO = "This file does not match the verified fictional demo CSV."
_PREVIEW_ERROR = "The demo statement could not be previewed."
_COMMIT_ERROR = "The statement import failed. Preview it again before retrying."
_CLEAR_ERROR = "The demo statements could not be cleared."


@dataclass(slots=True)
class _PreparedDemo:
    preview: ImportPreview
    temporary: TemporaryDirectory

    def close(self) -> None:
        self.temporary.cleanup()


class _WrongFile(ValueError):
    """The selected file was not the known fictional input."""


class DemoImportControls:
    """Host-mounted controls for one synthetic statement scope and one host picker."""

    def __init__(
        self,
        page: ft.Page,
        store: StatementStore,
        scope: Scope,
        storage_root: Path,
        picker: ft.FilePicker | None,
        on_change: Callable[[], Awaitable[None]],
        *,
        on_invalidate: Callable[[], None] | None = None,
    ) -> None:
        if scope.dataset_scope != "synthetic":
            raise ValueError("the demo importer requires a synthetic scope")
        self.page = page
        self.store = store
        self.scope = scope
        self.storage_root = Path(storage_root)
        self.picker = picker
        self.on_change = on_change
        self.on_invalidate = on_invalidate
        self.control = ft.Column(spacing=8, visible=False)
        self._active = False
        self._disposed = False
        self._operation: str | None = None
        self._revision = 0
        self._prepared: _PreparedDemo | None = None
        self._confirm_clear = False
        self._message = ""
        self._render()

    def resume(self) -> None:
        """Expose current import controls after the host resumes."""
        if not self._disposed:
            self._active = True
            self._render()

    def pause(self) -> None:
        """Hide pending previews while preserving a user-launched picker round trip."""
        if self._disposed:
            return
        self._active = False
        self._confirm_clear = False
        if self._operation != "picker":
            self._revision += 1
            self._discard_preview()
        self._render()

    def dispose(self) -> None:
        """Discard previews and suppress further UI publication."""
        self.pause()
        self._disposed = True
        self._revision += 1
        self._discard_preview()

    async def preview_bundled(self, _event=None) -> None:
        """Prepare the packaged, checksum-verified fictional statement."""
        await self._prepare()

    async def select_file(self, _event=None) -> None:
        """Let the user choose the exact demo fixture through the local OS picker."""
        await self._prepare(pick_file=True)

    def request_clear(self, _event=None) -> None:
        if self._active and self._operation is None:
            self._discard_preview()
            self._message = ""
            self._confirm_clear = True
            self._render()

    def cancel(self, _event=None) -> None:
        if self._active and self._operation is None:
            self._discard_preview()
            self._message = ""
            self._confirm_clear = False
            self._render()

    async def commit(self, _event=None) -> None:
        prepared = self._prepared
        if not self._can_start() or prepared is None or prepared.preview.issues:
            return
        self._prepared = None
        self._operation = "commit"
        self._message = "Importing demo statement…"
        self._render()
        try:
            result = await asyncio.to_thread(self._commit_prepared, prepared)
        except (StatementError, OSError):
            await self._finish_write(_COMMIT_ERROR)
        else:
            await self._finish_write(
                f"Added {result.inserted_rows} · Reused {result.matched_rows}", changed=True,
            )

    async def clear(self, _event=None) -> None:
        if not self._can_start() or not self._confirm_clear:
            return
        self._confirm_clear = False
        self._operation = "clear"
        self._message = "Clearing demo statements…"
        if self.on_invalidate is not None:
            self.on_invalidate()
        self._render()
        try:
            removed = await asyncio.to_thread(self.store.clear_scope, self.scope, confirmed=True)
        except (StatementError, OSError):
            await self._finish_write(_CLEAR_ERROR)
        else:
            await self._finish_write(f"Removed {removed} demo statement rows.", changed=True)

    def _can_start(self) -> bool:
        return self._active and not self._disposed and self._operation is None

    async def _prepare(self, *, pick_file: bool = False) -> None:
        if not self._can_start():
            return
        self._discard_preview()
        self._confirm_clear = False
        self._operation = "picker" if pick_file else "preview"
        self._message = "Choosing a local demo CSV…" if pick_file else "Checking demo statement…"
        revision = self._revision
        self._render()

        prepared = None
        try:
            selection = await self._selected_path() if pick_file else None
            if self._disposed or revision != self._revision:
                return
            if not pick_file or selection is not None:
                prepared = await asyncio.to_thread(self._prepare_verified, selection)
            if prepared is None:
                message = "No demo CSV selected."
            else:
                message = "Verified selected local demo CSV." if pick_file else "Verified bundled demo CSV."
        except _WrongFile:
            message = _NOT_DEMO
        except (StatementError, RuntimeError, OSError, TypeError, ValueError):
            message = _PICKER_UNAVAILABLE if pick_file else _PREVIEW_ERROR
        finally:
            self._operation = None
            if self._disposed or revision != self._revision:
                if prepared is not None:
                    prepared.close()
                if not self._disposed:
                    self._message = ""
                    self._render()
        if self._disposed or revision != self._revision:
            return
        self._prepared = prepared
        self._message = message
        self._render()

    async def _selected_path(self) -> Path | None:
        if self.picker is None:
            raise OSError("picker unavailable")
        selected = await self.picker.pick_files(
            dialog_title="Choose the fictional demo statement",
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["csv"],
            allow_multiple=False,
            with_data=False,
        )
        if not selected:
            return None
        if len(selected) != 1 or not selected[0].path:
            raise OSError("local path unavailable")
        if selected[0].size and selected[0].size != DEMO_BYTES:
            raise _WrongFile()
        path = Path(selected[0].path)
        if not path.is_absolute() or path.drive.startswith("\\"):
            raise OSError("local path unavailable")
        return path

    def _prepare_verified(self, selection: Path | None) -> _PreparedDemo:
        if selection is not None and not selection.is_file():
            raise OSError("local file unavailable")
        source = selection if selection is not None else files(__package__).joinpath("assets", DEMO_CSV)
        with source.open("rb") as stream:
            content = _verified_content(stream)
        # Snapshot only checksum-verified fictional bytes. The importer validates
        # and commits this same preview token without reopening an external path.
        self.storage_root.mkdir(mode=0o700, parents=True, exist_ok=True)
        temporary = TemporaryDirectory(prefix="finance-demo-", dir=self.storage_root, ignore_cleanup_errors=True)
        try:
            candidate = Path(temporary.name) / DEMO_CSV
            candidate.write_bytes(content)
            preview = self.store.preview_statement(candidate, timezone=DEMO_TIMEZONE, scope=self.scope)
            return _PreparedDemo(preview, temporary)
        except BaseException:
            temporary.cleanup()
            raise

    def _commit_prepared(self, prepared: _PreparedDemo) -> ImportResult:
        try:
            return self.store.commit_import(prepared.preview, confirmed=True)
        finally:
            prepared.close()

    async def _finish_write(self, message: str, *, changed: bool = False) -> None:
        self._operation = None
        if not self._disposed:
            self._message = message
            self._render()
            if changed:
                await self.on_change()

    def _discard_preview(self) -> None:
        prepared, self._prepared = self._prepared, None
        if prepared is not None:
            prepared.close()

    def _render(self) -> None:
        self.control.visible = self._active and not self._disposed
        if not self.control.visible:
            self.control.controls = []
        else:
            busy = self._operation is not None
            controls = [
                ft.Text("Demo statement", weight=ft.FontWeight.W_600),
                ft.Text("Fictional Revolut CSV · Europe/Budapest"),
                ft.Text("This screen accepts the verified demo file only."),
                ft.Row(
                    [
                        ft.OutlinedButton("Import demo statement", on_click=self.preview_bundled, disabled=busy),
                        ft.OutlinedButton("Choose demo CSV", on_click=self.select_file, disabled=busy),
                        ft.TextButton("Clear demo statements", on_click=self.request_clear, disabled=busy),
                    ],
                    wrap=True,
                ),
            ]
            if self._message:
                controls.append(ft.Text(self._message))
            if self._prepared is not None:
                preview = self._prepared.preview
                controls.extend(_preview_details(preview))
                if any(issue.reason == "future_timestamp" for issue in preview.issues):
                    controls.append(ft.Text("Some statement dates are later than the device clock."))
                controls.append(ft.Row(
                    [
                        ft.Button("Confirm statement import", on_click=self.commit, disabled=bool(preview.issues)),
                        ft.TextButton("Cancel", on_click=self.cancel),
                    ],
                    wrap=True,
                ))
            if self._confirm_clear:
                controls.append(ft.Text("Remove the statements and import history for this demo account?"))
                controls.append(ft.Row(
                    [
                        ft.Button("Confirm statement clear", on_click=self.clear),
                        ft.TextButton("Cancel", on_click=self.cancel),
                    ],
                    wrap=True,
                ))
            self.control.controls = controls
        try:
            mounted_page = self.control.page
        except RuntimeError:
            return
        if mounted_page is self.page:
            self.control.update()


def _verified_content(stream: BinaryIO) -> bytes:
    content = stream.read(DEMO_BYTES + 1)
    if len(content) != DEMO_BYTES or hashlib.sha256(content).hexdigest() != DEMO_SHA256:
        raise _WrongFile()
    return content


def _preview_details(preview: ImportPreview) -> list[ft.Control]:
    currencies = ", ".join(preview.currencies) or "No currency"
    types = " · ".join(f"{count} {kind}" for kind, count in preview.type_counts)
    states = " · ".join(f"{count} {state}" for state, count in preview.state_counts)
    bounds = (
        f"Started dates {preview.first_date:%d %b %Y} to {preview.last_date:%d %b %Y}"
        if preview.first_date is not None and preview.last_date is not None else "No started dates"
    )
    return [
        ft.Text(f"{preview.accepted_rows} valid rows · {preview.invalid_rows} invalid rows · {currencies}"),
        ft.Text(bounds),
        ft.Text("These dates show the imported file period. Bank coverage remains unknown."),
        ft.Text(f"{types} · {states}" if types and states else "No transaction types"),
        ft.Text(
            f"{preview.duplicate_rows} previously imported · {preview.unresolved_times} unresolved times · "
            f"{len(preview.balance_warnings)} balance warnings · {preview.ambiguous_rows} rows for review"
        ),
    ]
