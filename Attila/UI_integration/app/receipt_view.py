"""Readable summaries and item details for captured receipts."""

from __future__ import annotations

from typing import TYPE_CHECKING

import flet as ft

if TYPE_CHECKING:
    from read_receipt import Receipt, ReceiptItem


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


def receipt_details_dialog(page: ft.Page, receipt: Receipt) -> ft.AlertDialog:
    async def close(_event) -> None:
        page.pop_dialog()

    return ft.AlertDialog(
        title=ft.Text("Receipt details"),
        content=ft.Container(width=360, content=receipt_card(receipt)),
        scrollable=True,
        actions=[ft.TextButton("Close", on_click=close)],
    )


def saved_receipts_dialog(page: ft.Page, receipts: list[Receipt]) -> ft.AlertDialog:
    """Show receipts in storage order, with the newest imports first."""
    async def close(_event) -> None:
        page.pop_dialog()

    def receipt_tile(receipt: Receipt) -> ft.ListTile:
        async def open_receipt(_event) -> None:
            page.show_dialog(receipt_details_dialog(page, receipt))

        return ft.ListTile(
            title=ft.Text(_merchant(receipt), max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
            subtitle=ft.Text(f"{receipt.date or 'Unknown date'} · {receipt_total_text(receipt)}"),
            trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT),
            on_click=open_receipt,
        )

    content: ft.Control = ft.Text("No receipts saved yet.")
    if receipts:
        content = ft.Column([receipt_tile(receipt) for receipt in receipts], spacing=0, tight=True)
    return ft.AlertDialog(
        title=ft.Text("Saved receipts"),
        content=ft.Container(width=360, content=content),
        scrollable=True,
        actions=[ft.TextButton("Close", on_click=close)],
    )
