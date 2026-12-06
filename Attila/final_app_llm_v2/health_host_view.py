"""Security Print host wrapper for the native health screen (Android Health Connect or iOS Apple Health)."""

from __future__ import annotations

import asyncio
import json
import sqlite3
from collections.abc import Awaitable, Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import flet as ft

from calendar_sync import local_tz
from platform_support import health_provider_name, materialize_picked_file
from theme import ThemePalette, build_card, build_pill_button

try:
    from warren_health_connect import HealthConnect, SourceMode
    from warren_health_connect.health_view import FixtureCoverage, HealthPalette, create_health_view
    from warren_health_connect.longitudinal import HistoryRepository, LongitudinalHealth
except ImportError:
    HealthConnect = None  # type: ignore[assignment,misc]
    SourceMode = None  # type: ignore[assignment,misc]
    FixtureCoverage = None  # type: ignore[assignment,misc]
    HealthPalette = None  # type: ignore[assignment,misc]
    create_health_view = None  # type: ignore[assignment]
    HistoryRepository = None  # type: ignore[assignment,misc]
    LongitudinalHealth = None  # type: ignore[assignment,misc]

try:
    from warren_health_connect.apple_export import AppleHealthExportError, device_timezone_name
    from warren_health_connect.apple_export_store import (
        AppleHealthExportConnector, AppleHealthExportStore, import_apple_health_export,
    )
except ImportError:
    AppleHealthExportError = None  # type: ignore[assignment,misc]
    AppleHealthExportConnector = None  # type: ignore[assignment,misc]
    AppleHealthExportStore = None  # type: ignore[assignment,misc]
    device_timezone_name = None  # type: ignore[assignment]
    import_apple_health_export = None  # type: ignore[assignment]


SOURCE_FILE = "health-source.json"
IMPORT_ERRORS = {
    "not_export": "That file isn’t an Apple Health export. Choose export.zip from the Health app.",
    "no_health_xml": "No Apple Health data was found in this file. Choose the export.zip made by the Health app.",
    "malformed": "The Health export couldn’t be read. Export it again from the Health app and retry.",
    "no_recent_data": "The export has no steps, sleep or workouts from the last 90 days.",
}


def _day_label(day: date | None) -> str:
    return f"{day.day} {day:%b %Y}" if day is not None else "?"


class HealthHostController:
    """Owns the health service, coordinator, and view lifecycle.

    Android reads the synthetic Demo Seeder source from Health Connect with a fixed
    demo cutoff. iOS reads the user's Apple Health store (``SourceMode.HEALTHKIT``)
    through the same bridge, with its own cache file and no demo fixture.

    iOS and desktop/web can also import an Apple Health ``export.zip``
    (``SourceMode.HEALTH_EXPORT``, its own cache). HealthKit cannot report denied
    read access, so the import stays reachable on iOS; the chosen source
    (``live`` | ``export``) persists in ``health-source.json``. Android is unchanged.
    """

    def __init__(
        self,
        page: ft.Page,
        storage_root: Path,
        get_palette: Callable[[], ThemePalette],
        *,
        is_android: bool,
        is_ios: bool = False,
        on_back_home: Callable[[], Awaitable[None]],
        file_picker: ft.FilePicker | None = None,
    ) -> None:
        self._page = page
        self._storage_root = storage_root
        self._get_palette = get_palette
        self._is_android = is_android
        self._is_ios = is_ios and not is_android
        self._on_back_home = on_back_home
        self._file_picker = file_picker

        self._connector: Any = None
        self._history: Any = None
        self._mode: Any = None
        self._fixture: Any = None
        self._mounted_view: Any = None
        self._visible = False

        self._live: tuple[Any, Any, Any, Any] | None = None
        if (is_android or self._is_ios) and HealthConnect is not None and SourceMode is not None:
            connector = HealthConnect()
            mode = SourceMode.HEALTHKIT if self._is_ios else SourceMode.DEMO_SEEDER
            repo = HistoryRepository.for_source(storage_root, mode)
            history = LongitudinalHealth(connector, repo, source_mode=mode)
            # Real Apple Health data has no sample cutoff, so iOS marks no partial day.
            fixture = None if self._is_ios else FixtureCoverage(datetime(2026, 12, 5, 19, tzinfo=local_tz()))
            self._live = (connector, history, mode, fixture)

        # Export import: iOS and desktop/web only. Android keeps its exact behaviour.
        self._export_store: Any = None
        if not is_android and AppleHealthExportStore is not None and SourceMode is not None:
            self._export_store = AppleHealthExportStore.in_storage(storage_root)
        self._export: tuple[Any, Any, Any, Any] | None = None
        self._source = "live"
        self._import_busy = False
        self._import_message = ""
        self._import_failed = False
        self._scanned = 0
        self._progress_text: ft.Text | None = None

        self._source_row = ft.Column(spacing=6, tight=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        self._body_slot = ft.Column(expand=True, spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        self.control = ft.Column(
            [self._source_row, self._body_slot] if self._export_enabled else [self._body_slot],
            expand=True,
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        self._activate(self._preferred_source())
        self.apply_theme()

    # ----- sources -------------------------------------------------------

    @property
    def _export_enabled(self) -> bool:
        return self._export_store is not None

    @property
    def active_source(self) -> str:
        return self._source

    def _source_path(self) -> Path:
        return self._storage_root / SOURCE_FILE

    def _read_source(self) -> str:
        try:
            value = json.loads(self._source_path().read_text(encoding="utf-8")).get("source")
        except (OSError, ValueError, AttributeError):
            return "live"
        return value if value in ("live", "export") else "live"

    def _write_source(self, source: str) -> None:
        try:
            self._source_path().write_text(json.dumps({"source": source}), encoding="utf-8")
        except OSError:
            pass

    def _preferred_source(self) -> str:
        if not self._export_enabled or not self._export_store.exists():
            return "live"
        if self._live is None:
            return "export"  # desktop/web: the export is the only source
        return self._read_source()

    def _export_parts(self, *, fresh: bool = False) -> tuple[Any, Any, Any, Any] | None:
        snapshot = self._export_store.load() if self._export_enabled else None
        if snapshot is None:
            return None
        if self._export is None or fresh:
            mode = SourceMode.HEALTH_EXPORT
            connector = AppleHealthExportConnector(self._export_store)
            repo = HistoryRepository.for_source(self._storage_root, mode)
            history = LongitudinalHealth(connector, repo, source_mode=mode)
            cutoff = snapshot.coverage_cutoff.astimezone(ZoneInfo(snapshot.timezone))
            self._export = (connector, history, mode, FixtureCoverage(cutoff))
        return self._export

    def _activate(self, source: str) -> None:
        parts = self._export_parts() if source == "export" else None
        if parts is None:
            source, parts = "live", self._live
        self._source = source
        self._connector, self._history, self._mode, self._fixture = parts or (None, None, None, None)

    async def _switch(self, source: str, *, fresh: bool = False, show: bool = False) -> None:
        opened = self._mounted_view is not None
        if self._mounted_view is not None:
            self._mounted_view.dispose()
            self._mounted_view = None
        if self._history is not None:
            self._history.on_pause()
        if fresh:
            self._export_parts(fresh=True)
        self._activate(source)
        if self._live is not None:
            self._write_source(self._source)
        if opened or show or self._visible:
            await self.open_view()
        else:
            self.apply_theme()
        self._update()

    # ----- summary and rendering ----------------------------------------

    @property
    def is_native_ready(self) -> bool:
        return self._connector is not None and self._history is not None

    def summary_text(self) -> tuple[str, str]:
        if self.is_native_ready and self._source == "export":
            return "Ready", SourceMode.HEALTH_EXPORT.provider_name
        if self.is_native_ready:
            return "Ready", health_provider_name(ios=self._is_ios)
        return "Phone only", "Open on phone"

    def apply_theme(self) -> None:
        self._render_source_row()
        if self._mounted_view is None:
            self._render_fallback()
        else:
            self._mounted_view.apply_theme()

    def _health_palette(self) -> HealthPalette:
        pal = self._get_palette()
        return HealthPalette(
            surface=pal.paper_tint, text=pal.ink, muted=pal.ink_muted, border=pal.line,
            accent=pal.intaglio, on_accent=pal.on_intaglio, error=pal.danger,
        )

    def _import_button(self, pal: ThemePalette) -> ft.Control:
        button = build_pill_button(
            "Import Health export", pal, variant="outline", icon=ft.Icons.UPLOAD_FILE, on_click=self._on_import_click,
        )
        button.disabled = self._import_busy
        return button

    def _import_status(self, pal: ThemePalette) -> list[ft.Control]:
        if self._import_busy:
            self._progress_text = ft.Text(self._progress_label(), size=12, color=pal.ink_muted)
            return [ft.ProgressBar(color=pal.intaglio), self._progress_text]
        if self._import_message:
            return [ft.Text(self._import_message, size=12, color=pal.danger if self._import_failed else pal.ink_muted)]
        return []

    def _progress_label(self) -> str:
        return f"Reading Health export… {self._scanned:,} records scanned" if self._scanned else "Reading Health export…"

    def _render_source_row(self) -> None:
        if not self._export_enabled:
            return
        pal = self._get_palette()
        export_active = self._source == "export" and self.is_native_ready
        if self._live is None and not export_active:
            # Desktop/web without an import: the controls live in the fallback card.
            self._source_row.controls = []
            return
        buttons: list[ft.Control] = [self._import_button(pal)]
        if self._live is not None and export_active:
            use_live = build_pill_button(
                "Use live Apple Health", pal, variant="subtle", icon=ft.Icons.FAVORITE_BORDER, on_click=self._on_use_live,
            )
            use_live.disabled = self._import_busy
            buttons.append(use_live)
        elif self._live is not None and self._export_store.exists():
            use_export = build_pill_button(
                "Use imported export", pal, variant="subtle", icon=ft.Icons.HISTORY, on_click=self._on_use_export,
            )
            use_export.disabled = self._import_busy
            buttons.append(use_export)
        controls: list[ft.Control] = [ft.Row(buttons, wrap=True, spacing=8, run_spacing=6)]
        snapshot = self._export_store.load() if export_active else None
        if snapshot is not None:
            controls.append(ft.Text(
                f"Showing Apple Health export · {_day_label(snapshot.first_day)} – {_day_label(snapshot.last_day)}",
                size=12, color=pal.ink_muted,
            ))
        controls.extend(self._import_status(pal))
        self._source_row.controls = controls

    def _render_fallback(self) -> None:
        pal = self._get_palette()

        async def _go_home(_e) -> None:
            await self._on_back_home()

        if self.is_native_ready:
            self._body_slot.controls = [ft.ProgressBar()]
            return
        lines: list[ft.Control] = [
            ft.Text("Health data is available in the phone app", weight=ft.FontWeight.W_700, color=pal.ink),
        ]
        if self._export_enabled:
            lines.append(ft.Text(
                "Or import an Apple Health export (export.zip) to view it here. It is processed on this device.",
                size=13, color=pal.ink_muted,
            ))
            lines.append(self._import_button(pal))
            lines.extend(self._import_status(pal))
        lines.append(build_pill_button("Back to Home", pal, variant="subtle", on_click=_go_home))
        self._body_slot.controls = [build_card(ft.Column(lines, spacing=10, tight=True), pal)]

    def _update(self) -> None:
        try:
            self.control.update()
        except (RuntimeError, AttributeError, AssertionError):
            pass  # not mounted on a live page (tests, or the section is hidden)

    # ----- import --------------------------------------------------------

    async def _on_use_live(self, _e=None) -> None:
        await self._switch("live")

    async def _on_use_export(self, _e=None) -> None:
        await self._switch("export")

    async def _on_import_click(self, _e=None) -> None:
        if self._import_busy or not self._export_enabled:
            return
        if self._file_picker is None:
            self._set_import_message("File picking isn’t available here.", failed=True)
            return
        web = getattr(self._page, "web", False) is True
        try:
            files = await self._file_picker.pick_files(
                allow_multiple=False,
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["zip", "xml"],
                # Exports can be several GB: read from the path, never into memory, except on web.
                with_data=web,
            )
        except Exception:
            self._set_import_message("Could not open the file picker. Try again.", failed=True)
            return
        if not files:
            return
        picked = files[0]
        if Path(getattr(picked, "name", "") or "").suffix.lower() not in (".zip", ".xml"):
            self._set_import_message(IMPORT_ERRORS["not_export"], failed=True)
            return
        try:
            path, is_temp = materialize_picked_file(picked, self._storage_root / "tmp")
        except OSError:
            path, is_temp = None, False
        if path is None:
            self._set_import_message("Could not read that file. Try choosing it again.", failed=True)
            return
        await self.import_export(path, remove_after=is_temp)

    def _set_import_message(self, message: str, *, failed: bool) -> None:
        self._import_message, self._import_failed = message, failed
        self.apply_theme()
        self._update()

    async def _import_timezone(self) -> str:
        """Prefer the zone the live HealthKit bridge reports; otherwise the device zone."""
        if self._is_ios and self._live is not None:
            try:
                snapshot = await asyncio.wait_for(self._live[0].access_snapshot(), 15)
                if snapshot.status == "ok" and snapshot.timezone:
                    ZoneInfo(snapshot.timezone)
                    return snapshot.timezone
            except Exception:
                pass
        return device_timezone_name()

    def _on_scanned(self, count: int) -> None:
        self._scanned = count  # called from the worker thread; the UI polls it

    async def import_export(self, path: Path, *, remove_after: bool = False, timezone: str | None = None,
                            today: date | None = None) -> bool:
        """Parse an export off the event loop, then show it. Returns True on success."""
        if self._import_busy or not self._export_enabled:
            return False
        self._import_busy, self._scanned = True, 0
        self._import_message, self._import_failed = "", False
        self.apply_theme()
        self._update()
        ok = False
        try:
            zone = timezone or await self._import_timezone()
            task = asyncio.create_task(asyncio.to_thread(
                import_apple_health_export, path, self._export_store, timezone=zone, today=today,
                on_progress=self._on_scanned,
            ))
            while not task.done():
                await asyncio.wait({task}, timeout=0.5)
                if self._progress_text is not None:
                    self._progress_text.value = self._progress_label()
                    self._update()
            summary = task.result()
            # A new import replaces the previous one: start its history cache from scratch.
            repo = HistoryRepository.for_source(self._storage_root, SourceMode.HEALTH_EXPORT)
            repo.clear()
            repo.enable()
            self._import_message = (
                f"Imported {summary.days_covered} days · {_day_label(summary.first_day)} – "
                f"{_day_label(summary.last_day)}"
            )
            ok = True
        except Exception as error:  # noqa: BLE001 - every failure becomes a friendly message
            code = getattr(error, "code", None)
            self._import_message = IMPORT_ERRORS.get(code, "Import failed. Try again with the export.zip file.")
            self._import_failed = True
        finally:
            self._import_busy = False
            self._progress_text = None
            if remove_after:
                try:
                    Path(path).unlink(missing_ok=True)
                except OSError:
                    pass
        if ok:
            # The user started the import from this screen, so show the result.
            await self._switch("export", fresh=True, show=True)
        else:
            self.apply_theme()
            self._update()
        return ok

    # ----- lifecycle -----------------------------------------------------

    async def open_view(self) -> None:
        self._visible = True
        self.apply_theme()
        if not self.is_native_ready or create_health_view is None:
            return
        if self._mounted_view is None:
            if self._source == "export":
                # Local SQLite only: import the export's days into the history cache first.
                try:
                    await self._history.refresh(manual=False)
                except (RuntimeError, ValueError, OSError, sqlite3.Error):
                    pass
            self._mounted_view = create_health_view(
                self._page,
                self._connector,
                self._history,
                source_mode=self._mode,
                fixture=self._fixture,
                embedded=True,
                get_palette=self._health_palette,
            )
            self._body_slot.controls = [self._mounted_view.control]
            await self._mounted_view.mount()
        else:
            await self._mounted_view.resume()

    async def on_resume(self) -> None:
        if not self.is_native_ready:
            return
        opened = self._mounted_view
        if opened is None:
            await self._history.on_resume()
            return
        await opened.resume()
        if self._mounted_view is opened and not getattr(opened, "operation_pending", False):
            await self._history.on_resume()
            if self._mounted_view is opened:
                await opened.resume()

    def on_pause(self) -> None:
        self._visible = False
        if self._mounted_view is not None:
            self._mounted_view.pause()
        if self._history is not None:
            self._history.on_pause()

    def close_view(self) -> None:
        self._visible = False
        if self._mounted_view is not None:
            self._mounted_view.dispose()
            self._mounted_view = None
            self._render_fallback()
