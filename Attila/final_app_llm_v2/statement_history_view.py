"""Local history for the selected Revolut statement account."""

from __future__ import annotations

import asyncio
from collections.abc import Callable

import flet as ft

from revolut_statement_flow import REVOLUT_SCOPE
from statement_import import ImportBatch, StatementObservation, StatementStore


PAGE_SIZE = 25
_READ_FAILED = "Could not read the saved Revolut statements."


def _money(minor: int, currency: str, exponent: int) -> str:
    major, fraction = divmod(abs(minor), 10**exponent)
    sign = "−" if minor < 0 else ""
    return f"{sign}{major:,}.{fraction:0{exponent}d} {currency}"


def _entry(item: StatementObservation) -> ft.Control:
    row = item.row
    context = f"{row.started.local_date} · {row.raw_type} · {row.status.title()}"
    if item.requires_review:
        context += " · Needs review"
    if row.started.utc is None or row.completed.utc is None:
        context += " · Time unresolved"
    return ft.ListTile(
        dense=True,
        title=ft.Text(row.description),
        subtitle=ft.Column(
            [
                ft.Text(context, size=12),
                ft.Text(
                    f"{_money(row.amount_minor, row.currency, row.currency_exponent)} · "
                    f"Fee {_money(row.fee_minor, row.currency, row.currency_exponent)}",
                    size=12,
                ),
            ],
            spacing=2,
            tight=True,
        ),
    )


async def open_revolut_history(
    page: ft.Page, store: StatementStore, *, on_open_legacy=None, on_deleted: Callable[[], None] | None = None,
) -> None:
    """Open locally saved CSV imports and page through their unique observations."""
    body = ft.Column(tight=True, spacing=8)
    history = ft.Container(width=460, content=body)
    dialog = ft.AlertDialog(
        title=ft.Text("Saved statements"),
        content=history,
        scrollable=True,
    )
    active = True
    loading = False
    cursors: list[int | None] = [None]
    before: int | None = None

    def dismiss(_event) -> None:
        nonlocal active
        active = False

    def close(event) -> None:
        dismiss(event)
        page.pop_dialog()

    def read(cursor: int | None):
        return (
            store.list_import_batches(REVOLUT_SCOPE),
            store.read_statement_observations(REVOLUT_SCOPE, before_id=cursor, limit=PAGE_SIZE),
        )

    async def turn(_event, *, older: bool) -> None:
        nonlocal before, loading
        if not active or loading or (older and before is None) or (not older and len(cursors) == 1):
            return
        cursor = before if older else cursors[-2]
        loading = True
        try:
            batches, observations = await asyncio.to_thread(read, cursor)
        except (OSError, ValueError):
            if active:
                body.controls = [ft.Text(_READ_FAILED)]
                body.update()
            return
        finally:
            loading = False
        if not active:
            return
        if older:
            cursors.append(cursor)
        else:
            cursors.pop()
        render(batches, observations)
        body.update()

    async def older(event) -> None:
        await turn(event, older=True)

    async def newer(event) -> None:
        await turn(event, older=False)

    async def open_legacy(event) -> None:
        close(event)
        await on_open_legacy(event)

    def show_history() -> None:
        dialog.title = ft.Text("Saved statements")
        dialog.content = history
        dialog.actions = history_actions
        dialog.modal = False
        page.update()

    def saved_import(batch: ImportBatch) -> ft.ListTile:
        saved_at = batch.imported_at.astimezone().strftime("%d %b %Y, %H:%M")
        label = f"CSV imported {saved_at}"
        details = f"{batch.row_count:,} rows · {batch.timezone}"

        async def request_delete(_event) -> None:
            if loading or not active:
                return

            async def cancel(_ev) -> None:
                show_history()

            async def confirm(_ev) -> None:
                nonlocal loading
                if loading or not active:
                    return
                loading = True
                delete_button.disabled = cancel_button.disabled = True
                error.visible = False
                page.update()
                try:
                    deleted = await asyncio.to_thread(
                        store.delete_import_batch, REVOLUT_SCOPE, batch.batch_id, confirmed=True,
                    )
                except (OSError, ValueError):
                    error.visible = True
                    delete_button.disabled = cancel_button.disabled = False
                    page.update()
                    return
                finally:
                    loading = False

                if deleted and on_deleted is not None:
                    on_deleted()
                if not active:
                    return
                loading = True
                cursors[:] = [None]
                try:
                    batches, observations = await asyncio.to_thread(read, None)
                except (OSError, ValueError):
                    body.controls = [ft.Text(_READ_FAILED)]
                else:
                    render(batches, observations)
                finally:
                    loading = False
                if active:
                    show_history()

            error = ft.Text("Could not delete the statement. Try again.", color=ft.Colors.ERROR, visible=False)
            cancel_button = ft.TextButton("Cancel", on_click=cancel)
            delete_button = ft.FilledButton(
                "Delete", on_click=confirm,
                style=ft.ButtonStyle(bgcolor=ft.Colors.ERROR, color=ft.Colors.ON_ERROR),
            )
            dialog.title = ft.Text("Delete statement?")
            dialog.content = ft.Container(
                width=360,
                content=ft.Column([
                    ft.Text(label, weight=ft.FontWeight.W_600),
                    ft.Text(details),
                    ft.Text("Transactions found only in this import will be removed. Shared transactions stay."),
                    error,
                ], tight=True, spacing=8),
            )
            dialog.actions = [cancel_button, delete_button]
            dialog.modal = True
            page.update()

        return ft.ListTile(
            title=ft.Text(label), subtitle=ft.Text(details), dense=True,
            trailing=ft.TextButton("Delete", on_click=request_delete),
        )

    def render(batches, observations) -> None:
        nonlocal before
        before = observations.next_before_id
        if not batches:
            body.controls = [ft.Text("No Revolut CSV statements saved yet.")]
            return
        body.controls = [
            ft.Text(f"{len(batches)} saved import{'s' if len(batches) != 1 else ''}"),
            *(saved_import(batch) for batch in batches),
            ft.Divider(),
            ft.Text("Transactions", weight=ft.FontWeight.W_600),
            *(_entry(item) for item in observations.observations),
        ]
        if not observations.observations:
            body.controls.append(ft.Text("No saved transactions on this page."))
        if before is not None or len(cursors) > 1:
            body.controls.append(
                ft.Row(
                    [
                        ft.TextButton("Show newer", on_click=newer, disabled=len(cursors) == 1),
                        ft.TextButton("Show older", on_click=older, disabled=before is None),
                    ],
                    wrap=True,
                )
            )

    history_actions = [ft.TextButton("Close", on_click=close)]
    if on_open_legacy is not None:
        history_actions.insert(0, ft.TextButton("Earlier statements", on_click=open_legacy))
    dialog.actions = history_actions
    dialog.on_dismiss = dismiss
    try:
        batches, observations = await asyncio.to_thread(read, None)
    except (OSError, ValueError):
        body.controls = [ft.Text(_READ_FAILED)]
    else:
        render(batches, observations)
    page.show_dialog(dialog)
