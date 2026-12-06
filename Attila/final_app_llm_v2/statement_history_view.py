"""Local read-only history for the selected Revolut statement account."""

from __future__ import annotations

import asyncio

import flet as ft

from revolut_statement_flow import REVOLUT_SCOPE
from statement_import import StatementObservation, StatementStore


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


async def open_revolut_history(page: ft.Page, store: StatementStore, *, on_open_legacy=None) -> None:
    """Open locally saved CSV imports and page through their unique observations."""
    body = ft.Column(tight=True, spacing=8)
    dialog = ft.AlertDialog(
        title=ft.Text("Saved statements"),
        content=ft.Container(width=460, content=body),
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

    def render(batches, observations) -> None:
        nonlocal before
        before = observations.next_before_id
        if not batches:
            body.controls = [ft.Text("No Revolut CSV statements saved yet.")]
            return
        body.controls = [
            ft.Text(f"{len(batches)} saved import{'s' if len(batches) != 1 else ''}"),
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

    dialog.actions = [ft.TextButton("Close", on_click=close)]
    if on_open_legacy is not None:
        dialog.actions.insert(0, ft.TextButton("Earlier statements", on_click=open_legacy))
    dialog.on_dismiss = dismiss
    try:
        batches, observations = await asyncio.to_thread(read, None)
    except (OSError, ValueError):
        body.controls = [ft.Text(_READ_FAILED)]
    else:
        render(batches, observations)
    page.show_dialog(dialog)
