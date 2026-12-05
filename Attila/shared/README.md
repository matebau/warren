# Shared Contracts & Mock Fixtures

Single source of truth for data models, `Protocol` interfaces, and synthetic demo fixtures shared across `Attila/calendar_integration/` and `Attila/user_interface/`.

## Intended Contents
- Domain models (`CalendarEvent`, `FreeSlot`, `WorkDaySummary`, `SpendingEntry`, `DailyHealthMetrics`, `DealRecommendation`, `PublicEvent`).
- Provider `Protocol` interfaces so teammates' modules (receipts, Health Connect, Árfigyelő, public events) plug cleanly into the Flet UI.
- Offline synthetic fixtures (7 days of Hungarian/HUF demo data) for `DEMO_MODE` and `pytest`.

Any change to models or interfaces here MUST be recorded in `Attila/PROJECT_STATE.md` under **Shared Contracts & Interfaces**.
