"""Public events adapter reading ``mock_sheets/public_events.csv``.

Implements ``Attila.shared.protocols.EventsProvider`` and matches public
events against ``CalendarService`` ``FreeSlot``s.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from .._paths import ensure_attila_on_path, get_mock_sheets_dir

ensure_attila_on_path()

from Attila.calendar_integration.tz_utils import get_budapest_tz
from Attila.shared.models import FreeSlot, PublicEvent, WorkDaySummary


@dataclass(frozen=True)
class MatchedPublicEvent:
    """A public event paired with whether it fits inside a detected FreeSlot."""

    event: PublicEvent
    perk: str
    fits_free_slot: bool
    matching_slot: Optional[FreeSlot] = None

    @property
    def is_free_pizza(self) -> bool:
        haystack = f"{self.event.title} {self.perk}".lower()
        return "pizza" in haystack


class CsvEventsAdapter:
    """Reads Budapest & ELTE campus public events from CSV."""

    def __init__(self, csv_path: Optional[Path | str] = None) -> None:
        self.csv_path = (
            Path(csv_path) if csv_path is not None else get_mock_sheets_dir() / "public_events.csv"
        )
        self.source_label: str = "Mock CSV (public_events.csv)"
        self.perks_by_id: dict[str, str] = {}

    def fetch_public_events(
        self,
        start: datetime,
        end: datetime,
        free_only: bool = False,
    ) -> list[PublicEvent]:
        """Return ``PublicEvent`` records overlapping ``[start, end]``."""
        events: list[PublicEvent] = []
        self.perks_by_id.clear()

        if not self.csv_path.exists():
            self.source_label = "Fallback (public_events.csv not found)"
            return events

        tz = get_budapest_tz()
        try:
            with self.csv_path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                for idx, row in enumerate(reader):
                    raw_date = (row.get("date") or "").strip()
                    if not raw_date:
                        continue
                    evt_date = date.fromisoformat(raw_date)
                    sh, sm = ((row.get("start_time") or "18:00").strip().split(":") + ["0"])[:2]
                    eh, em = ((row.get("end_time") or "20:00").strip().split(":") + ["0"])[:2]
                    evt_start = datetime(
                        evt_date.year, evt_date.month, evt_date.day, int(sh), int(sm), tzinfo=tz
                    )
                    evt_end = datetime(
                        evt_date.year, evt_date.month, evt_date.day, int(eh), int(em), tzinfo=tz
                    )
                    if evt_end < start or evt_start > end:
                        continue
                    cost = int(float(row.get("cost_huf") or 0))
                    is_free = cost == 0
                    if free_only and not is_free:
                        continue
                    evt_id = (row.get("id") or f"evt_{idx + 1:02d}").strip()
                    perk = (row.get("perk") or "").strip()
                    self.perks_by_id[evt_id] = perk

                    events.append(
                        PublicEvent(
                            id=evt_id,
                            title=(row.get("title") or "Campus Event").strip(),
                            start=evt_start,
                            end=evt_end,
                            location=(row.get("location") or "Budapest").strip(),
                            is_free=is_free,
                            price_huf=cost,
                            category=(row.get("category") or "community").strip(),
                            url="",
                        )
                    )
        except Exception as exc:
            self.source_label = f"Fallback (CSV error: {type(exc).__name__})"
            return []

        events.sort(key=lambda item: item.start)
        return events

    def match_events_to_free_slots(
        self,
        events: list[PublicEvent],
        summaries: list[WorkDaySummary],
    ) -> list[MatchedPublicEvent]:
        """Check which public events fit completely inside a detected ``FreeSlot``."""
        by_date = {summary.date: summary for summary in summaries}
        matched: list[MatchedPublicEvent] = []
        for event in events:
            summary = by_date.get(event.start.date())
            fitting_slot: Optional[FreeSlot] = None
            if summary is not None:
                for slot in summary.free_slots:
                    if slot.start <= event.start and event.end <= slot.end:
                        fitting_slot = slot
                        break
            matched.append(
                MatchedPublicEvent(
                    event=event,
                    perk=self.perks_by_id.get(event.id, ""),
                    fits_free_slot=fitting_slot is not None,
                    matching_slot=fitting_slot,
                )
            )
        return matched
