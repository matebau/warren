"""Readable summaries and item details for captured receipts."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

import flet as ft

if TYPE_CHECKING:
    from pathlib import Path

    from read_receipt import Receipt, ReceiptItem, SavedReceipt


def _number(value: float) -> str:
    return f"{value:,}".removesuffix(".0")


def _amount(value: float, currency: str | None) -> str:
    return f"{_number(value)} {(currency or '').strip()}".strip()


def _merchant(receipt: Receipt) -> str:
    return (receipt.merchant or "").strip() or "Unknown merchant"


def receipt_total_text(receipt: Receipt) -> str:
    if receipt.total is None:
        return "Unknown total"
    return _amount(receipt.total, receipt.currency)


def _item_row(item: ReceiptItem, currency: str | None) -> ft.Row:
    name = (item.name or "").strip() or "Unreadable item"
    details = []
    if item.quantity is not None:
        details.append(f"{_number(item.quantity)} {item.unit or ''}".strip())
    if item.unit_price is not None:
        details.append(f"{_amount(item.unit_price, currency)} per unit")

    description = [ft.Text(name)]
    if details:
        description.append(ft.Text(" · ".join(details), size=12, color=ft.Colors.ON_SURFACE_VARIANT))

    row: list[ft.Control] = [ft.Column(description, expand=True, spacing=2, tight=True)]
    if item.line_total is not None:
        row.append(ft.Text(_amount(item.line_total, currency), weight=ft.FontWeight.W_600))
    return ft.Row(row, vertical_alignment=ft.CrossAxisAlignment.START)


def receipt_card(receipt: Receipt) -> ft.Column:
    """Display receipt fields and line items without exposing extraction JSON."""
    items: list[ft.Control] = [_item_row(item, receipt.currency) for item in receipt.items]
    if not items:
        items.append(ft.Text("No line items could be read.", color=ft.Colors.ON_SURFACE_VARIANT))

    return ft.Column(
        [
            ft.Column(
                [
                    ft.Text(_merchant(receipt), size=20, weight=ft.FontWeight.W_700),
                    ft.Text(str(receipt.date or "Unknown date"), color=ft.Colors.ON_SURFACE_VARIANT),
                ],
                spacing=2,
                tight=True,
            ),
            ft.Container(
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                border_radius=12,
                padding=12,
                content=ft.Row(
                    [
                        ft.Text("Total", expand=True, weight=ft.FontWeight.W_600),
                        ft.Text(receipt_total_text(receipt), size=18, weight=ft.FontWeight.W_700),
                    ],
                ),
            ),
            ft.Text("Items", weight=ft.FontWeight.W_600),
            *items,
        ],
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        spacing=12,
        tight=True,
    )


def receipt_details_dialog(
    page: ft.Page, receipt: Receipt, *, on_delete: Callable[[], Awaitable[None]] | None = None,
) -> ft.AlertDialog:
    async def close(_event) -> None:
        page.pop_dialog()

    details = ft.Container(width=360, content=receipt_card(receipt))
    dialog = ft.AlertDialog(
        title=ft.Text("Receipt details"),
        content=details,
        scrollable=True,
        actions=[ft.TextButton("Close", on_click=close)],
    )
    if on_delete is None:
        return dialog

    async def cancel_delete(_event) -> None:
        dialog.title = ft.Text("Receipt details")
        dialog.content = details
        dialog.actions = detail_actions
        dialog.modal = False
        page.update()

    async def request_delete(_event) -> None:
        error = ft.Text(color=ft.Colors.ERROR, visible=False)

        async def delete(_ev) -> None:
            if confirm.disabled:
                return
            confirm.disabled = cancel.disabled = True
            error.visible = False
            page.update()
            try:
                await on_delete()
            except OSError:
                error.value = "Could not delete this receipt. Try again."
                error.visible = True
                confirm.disabled = cancel.disabled = False
                page.update()
                return
            if dialog.open:
                page.pop_dialog()

        cancel = ft.TextButton("Cancel", on_click=cancel_delete)
        confirm = ft.FilledButton(
            "Delete", on_click=delete,
            style=ft.ButtonStyle(color=ft.Colors.ON_ERROR, bgcolor=ft.Colors.ERROR),
        )
        dialog.title = ft.Text("Delete receipt?")
        dialog.content = ft.Container(
            width=360,
            content=ft.Column(
                [
                    ft.Text(_merchant(receipt), weight=ft.FontWeight.W_600),
                    ft.Text(f"{receipt.date or 'Unknown date'} · {receipt_total_text(receipt)}"),
                    ft.Text("This permanently removes the saved receipt from Warren."),
                    error,
                ],
                tight=True,
                spacing=8,
            ),
        )
        dialog.actions = [cancel, confirm]
        dialog.modal = True
        page.update()

    detail_actions = [
        ft.TextButton("Delete", style=ft.ButtonStyle(color=ft.Colors.ERROR), on_click=request_delete),
        *dialog.actions,
    ]
    dialog.actions = detail_actions
    return dialog


def saved_receipts_dialog(
    page: ft.Page, receipts: list[SavedReceipt], *, on_delete: Callable[[Path], Awaitable[None]],
) -> ft.AlertDialog:
    """Show receipts in storage order, with the newest imports first."""
    content = ft.Column(spacing=0, tight=True)

    async def close(_event) -> None:
        page.pop_dialog()

    def receipt_tile(record: SavedReceipt) -> ft.ListTile:
        receipt = record.receipt

        async def delete() -> None:
            await on_delete(record.path)
            receipts[:] = [item for item in receipts if item.path != record.path]
            render()
            page.update()

        async def open_receipt(_event) -> None:
            page.show_dialog(receipt_details_dialog(page, receipt, on_delete=delete))

        return ft.ListTile(
            title=ft.Text(_merchant(receipt), max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
            subtitle=ft.Text(f"{receipt.date or 'Unknown date'} · {receipt_total_text(receipt)}"),
            trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT),
            on_click=open_receipt,
        )

    def render() -> None:
        content.controls = [receipt_tile(record) for record in receipts] if receipts else [
            ft.Text("No receipts saved yet."),
        ]

    render()
    return ft.AlertDialog(
        title=ft.Text("Saved receipts"),
        content=ft.Container(width=360, content=content),
        scrollable=True,
        actions=[ft.TextButton("Close", on_click=close)],
    )
