# Warren UI — Editable Mock Sheets (`mock_sheets/`)

These four CSV files power Warren's **Demo Mode** across the full 60-day window (`2026-11-01` – `2026-12-30`), aligned 1-for-1 with the 4 behavioral phases in `Attila/calendar_integration/mock_data/`:

| File | Rows | Purpose | Target Adapter (`Attila/user_interface/adapters/`) |
|---|---:|---|---|
| `health_daily.csv` | 60 | Daily steps, active minutes, workouts, sleep (`mock_health_connect`) | `health_adapter.py` -> `DailyHealthMetrics` |
| `spending_log.csv` | 101 | Hungarian merchant receipts & stress-phase impulse purchases | `receipts_adapter.py` -> `SpendingEntry` |
| `deals_list.csv` | 12 | Árfigyelő-style text + indicative price comparisons (`fastest` / `optimal` / `cheapest`) | `deals_adapter.py` -> `DealRecommendation` |
| `public_events.csv` | 10 | Budapest community/public events matched to real calendar `FreeSlot` windows | `events_adapter.py` -> `PublicEvent` |

> **Árfigyelő Compliance (`docs/IDEA.md` §XIV.2 & §XII.7):** `deals_list.csv` contains **text and indicative prices only** — never add scraped product images or store logos.

---

## How Attila Can Edit These Sheets in Excel or Notepad

1. **Opening in Excel (preserving Hungarian accents like `á, é, í, ó, ö, ő, ú, ü, ű`):**
   - Do **not** double-click the `.csv` directly if Excel scrambles accents.
   - Instead, open Excel -> **Data** tab -> **From Text/CSV** -> select the file -> set **File Origin** to `65001: Unicode (UTF-8)` and **Delimiter** to `Comma` -> click **Load**.
   - When saving, choose **CSV UTF-8 (Comma delimited) (*.csv)**.
2. **Opening in Notepad / VS Code:**
   - Any plain text editor works cleanly with UTF-8 encoding.
3. **Rules while editing:**
   - Keep the **first header row** unchanged.
   - Keep dates in `YYYY-MM-DD` format (`2026-11-01` through `2026-12-30`) and times in 24-hour `HH:MM` format.
   - Keep `amount_huf`, `usual_price_huf`, `best_price_huf`, `savings_huf`, `cost_huf`, `steps`, `active_minutes`, `workout_count`, and `extra_walk_m` as whole integers (no `"Ft"` or spaces inside the number).
   - Keep `is_impulse_risk` as lowercase `true` or `false`.
   - Keep `route_option` as one of `fastest`, `optimal`, or `cheapest`.

---

## Regenerating the Clean Baseline

If you edit a sheet for a test and want to reset all four CSVs back to the exact deterministic baseline, run:

```powershell
C:\Users\atiba\AppData\Local\Python\bin\python.exe Attila/user_interface/mock_sheets/generate_mock_sheets.py
```

---

## How Teammates Replace These Mock Sheets

Each CSV maps directly to an adapter inside `Attila/user_interface/adapters/`:
- **Receipt OCR / eNyugta** -> `receipts_adapter.py`
- **Health Connect / Apple Health** -> `health_adapter.py`
- **Árfigyelő JSON fetcher** -> `deals_adapter.py`
- **Public Events scraper** -> `events_adapter.py`

When a teammate's real `.py` module is ready, plug it into the matching adapter with a try/except fallback to these CSVs. **You never need to edit Flet UI files.** See `Attila/user_interface/Tutorials for Attila/how_to_integrate_teammate_py_files.txt` for the copy-paste walkthrough.
