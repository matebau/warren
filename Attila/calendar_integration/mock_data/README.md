# Mock Google Calendar & Neptun Data (60-Day Dataset)

These synthetic JSON fixtures mimic the exact **Google Calendar API v3** response shape so you can run, test, and preview Warren's calendar pipeline completely offline — with zero OAuth setup and zero real personal data.

## Dataset Overview (`2026-11-01` – `2026-12-30`, 60 Days)

The deterministic 2-month dataset models a Hungarian physics student (`Europe/Budapest`, `+01:00`) across **4 distinct behavioral phases**, built to exercise Warren's schedule stress detection and behavioral finance nudges:

1. **Phase 1 (`2026-11-01` – `2026-11-21`, Weeks 1–3): Normal Semester**
   - Regular Neptun lectures, labs, and seminars (Mon–Fri)
   - 2–3 part-time work shifts/week (`Diákmunka - Kutatócsoport` / `Adatfeldolgozás`)
   - Regular runs & gym workouts, balanced weekends with wide free windows
2. **Phase 2 (`2026-11-22` – `2026-12-05`, Weeks 4–5): ZH / Midterm Crunch**
   - Three midterms: `Kvantummechanika ZH` (Nov 24), `Statisztikus fizika ZH` (Nov 27), `Elektrodinamika ZH` (Dec 3)
   - Longer days, late study sessions, fewer workouts
   - **Preserved edge-case fixtures:**
     - `2026-12-01`: overlapping work + consultation (`14:00–18:30` & `17:30–19:00`) to test interval union
     - `2026-12-02`: all-day `Ösztöndíj beadási határidő` (shown in UI, does not block waking free slots)
     - `2026-12-03`: cross-calendar duplicate `Elektrodinamika ZH` in both Neptun & Primary (tests deduplication)
3. **Phase 3 (`2026-12-06` – `2026-12-19`, Weeks 6–7): Exam Period (*Vizsgaidőszak*)**
   - Intense multi-day stress streak with 5 major exams (`Kísérleti fizika kollokvium`, `Elektrodinamika vizsga`, `Statisztikus fizika vizsga`, `Kvantummechanika vizsga`, `Számítógépes fizika kollokvium`)
   - 9–11h study/exam/work marathons, minimal free slots, skipped workouts
   - Prime trigger window for mindset-driven comfort purchases (extra chocolate, impulse food delivery)
4. **Phase 4 (`2026-12-20` – `2026-12-30`, Weeks 8–9): Post-Exam Recovery & Holiday**
   - Relaxed schedule, wide free windows, returning workouts, Christmas & family events
   - Prime window for Árfigyelő deals and free local events

## Files & Scripts

- **`google_calendars.json`** — Mock `calendarList` response (`Attila - Személyes & Munka` + `Neptun - Fizika Órarend`).
- **`google_events.json`** — 60 days of deterministic events (160 raw events: 113 primary + 47 Neptun) in Google Calendar API v3 format.
- **`generate_mock_data.py`** — Pure-stdlib deterministic generator that regenerates `google_calendars.json` and `google_events.json`:
  ```powershell
  & "$env:LOCALAPPDATA\Python\bin\python.exe" Attila/calendar_integration/mock_data/generate_mock_data.py
  ```
- **`export_ics.py`** — Pure-stdlib RFC 5545 iCalendar (`.ics`) exporter (UTF-8, CRLF line endings, `Europe/Budapest` `VTIMEZONE`, proper escaping & line folding). Generates two ready-to-import files inside `ics_exports/` (gitignored):
  - `ics_exports/demo_primary_work.ics`
  - `ics_exports/demo_neptun_orarend.ics`
  ```powershell
  & "$env:LOCALAPPDATA\Python\bin\python.exe" Attila/calendar_integration/mock_data/export_ics.py
  ```
- **`calendar_preview.html`** — Generated automatically when you run `demo_run.py`. Open it in any browser to explore the 60-day stress heatmap, detected stress periods, interactive week switcher, and daily habit nudges!

## Testing Custom Edits

You can either edit `generate_mock_data.py` and re-run it, or hand-edit `google_events.json` directly:
- **Exam (Red):** `ZH`, `vizsga`, `zárthelyi`, `kollokvium`, `szigorlat`
- **Class (Blue):** `előadás`, `labor`, `szeminárium`, `gyakorlat`, `tanulás`, `felkészülés` (or anything in the Neptun calendar)
- **Work (Amber):** `diákmunka`, `munka`, `kutatócsoport`, `konzultáció`, `műszak`
- **Personal (Purple):** `edzés`, `futás`, `konditerem`, `ebéd`, `vacsora`, `karácsony`, `határidő`, `ösztöndíj`
