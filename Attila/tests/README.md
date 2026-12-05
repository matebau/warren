# Cross-Module Integration & Contract Tests

Contains `pytest` suites that verify:
- `Attila/calendar_integration/` (Google Calendar + Neptun `.ics` parsing, free-slot math, SQLite persistence)
- Contract compatibility between `Attila/calendar_integration/`, `Attila/shared/`, and `Attila/user_interface/`
- Mock teammate adapters and Flet UI import/smoke checks

## Hard Runtime Limit
No test run may exceed **300 seconds (5 minutes)**. If a test run hits 300s, abort it immediately and request permission from Attila with a clear reason before running longer.
