"""Arfigyelo indicative deals adapter reading ``mock_sheets/deals_list.csv``.

Implements ``Attila.shared.protocols.DealsProvider``.
COMPLIANCE (``docs/IDEA.md``): Strictly text & indicative prices ONLY —
NEVER scrapes or displays store logos or product images.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence

from .._paths import ensure_attila_on_path, get_mock_sheets_dir

ensure_attila_on_path()

from Attila.shared.models import DealRecommendation


@dataclass(frozen=True)
class DealRouteInfo:
    """Route and comparison metadata paired with a ``DealRecommendation``."""

    deal: DealRecommendation
    usual_store: str
    savings_huf: int
    route_option: str  # "fastest" | "optimal" | "cheapest"
    extra_walk_m: int
    note: str


class CsvDealsAdapter:
    """Reads indicative grocery deals & route trade-offs from CSV."""

    def __init__(self, csv_path: Optional[Path | str] = None) -> None:
        self.csv_path = (
            Path(csv_path) if csv_path is not None else get_mock_sheets_dir() / "deals_list.csv"
        )
        self.source_label: str = "Mock CSV (deals_list.csv · indicative prices)"
        self.route_details: dict[str, DealRouteInfo] = {}

    def fetch_deals(
        self,
        categories: Optional[Sequence[str]] = None,
    ) -> list[DealRecommendation]:
        """Return ``DealRecommendation`` items (text & indicative HUF prices only)."""
        deals: list[DealRecommendation] = []
        self.route_details.clear()

        if not self.csv_path.exists():
            self.source_label = "Fallback (deals_list.csv not found)"
            return deals

        allowed = {c.lower() for c in categories} if categories else None
        try:
            with self.csv_path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                for idx, row in enumerate(reader):
                    deal_id = (row.get("id") or f"deal_{idx + 1:02d}").strip()
                    item_name = (row.get("item_name") or "").strip()
                    if not item_name:
                        continue
                    usual_store = (row.get("usual_store") or "Usual store").strip()
                    usual_price = int(float(row.get("usual_price_huf") or 0))
                    best_store = (row.get("best_store") or "Discount store").strip()
                    best_price = int(float(row.get("best_price_huf") or 0))
                    savings = int(float(row.get("savings_huf") or max(0, usual_price - best_price)))
                    route_option = (row.get("route_option") or "optimal").strip().lower()
                    extra_walk_m = int(float(row.get("extra_walk_m") or 0))
                    note = (row.get("note") or "Indicative Arfigyelo price").strip()

                    if allowed is not None and route_option not in allowed:
                        continue

                    discount_pct: Optional[float] = None
                    if usual_price > 0 and best_price < usual_price:
                        discount_pct = round(((usual_price - best_price) / usual_price) * 100.0, 1)

                    deal = DealRecommendation(
                        id=deal_id,
                        store=best_store,
                        item_name=item_name,
                        price_huf=best_price,
                        original_price_huf=usual_price if usual_price > 0 else None,
                        discount_pct=discount_pct,
                        valid_until=None,
                        url="",  # Strictly text-only, no external image/logo links
                    )
                    deals.append(deal)
                    self.route_details[deal_id] = DealRouteInfo(
                        deal=deal,
                        usual_store=usual_store,
                        savings_huf=savings,
                        route_option=route_option,
                        extra_walk_m=extra_walk_m,
                        note=note,
                    )
        except Exception as exc:
            self.source_label = f"Fallback (CSV error: {type(exc).__name__})"
            return []

        return deals

    def fetch_deal_routes(
        self,
        route_filter: Optional[str] = None,
    ) -> list[DealRouteInfo]:
        """Convenience helper returning ``DealRouteInfo`` rows for the UI."""
        cats = [route_filter] if route_filter and route_filter != "all" else None
        deals = self.fetch_deals(categories=cats)
        return [self.route_details[d.id] for d in deals if d.id in self.route_details]
