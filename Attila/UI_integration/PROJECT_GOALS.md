# Warren Unified Android App — Master Integration & Design Blueprint (`PROJECT_GOALS.md`)

> **Location:** `Attila/UI_integration/PROJECT_GOALS.md`  
> **Owner:** A (`atibau2003-prog`)  
> **Working Branch:** `attila-ui-integration` (branched from `main`, isolated from teammates' branches)  
> **Target Stack:** Strictly **Python 3.12+ · Flet `1.1.4` · SQLite** (on-device), plus minimal native Android Kotlin/Dart bridges only where Android OS APIs require them (`AGENTS.md` §0).  
> **Strategic Pivot:** We are **retiring the desktop-only Flet prototype (`Attila/user_interface/`)** as an active app shell and **continuing directly on our teammates' proven Android Flet `1.1.4` APK foundation**, unifying every completed connector and upgrading the visual identity toward the Warren "Security Print" webpage design.

---

## 1. Mission & Product North Star

Warren is a personal **pattern-reading AI companion for everyday finances, time, and health** (*"Every day leaves a pattern. Warren reads it."*).  
By now, the team has independently built and phone-verified almost every vertical slice across separate GitHub branches:

1. **Receipts + Camera + GPS + Gemini OCR + Warren Chat + Model Selector** (`newest-mateversion`)
2. **1-Tap Native Android Phone Calendar (`READ_CALENDAR`) + Working CI APK Pipeline** (`receipt-calendar-integration`)
3. **Native Android Health Connect (Steps, Sleep, Exercise + Longitudinal SQLite + Sleep Features + Reusable View)** (`feature/android-health-connect`)
4. **Native Android Finance Notifications (Wallet/Revolut Listener + Revolut CSV Import + Reconciled Ledger + Reusable View)** (`feature/android-finance-notifications`)
5. **Multi-Bank Hungarian & Neobank PDF Statement Parser with PII Redaction (`OTP`, `K&H`, `Erste`, `MBH`, `Revolut`, `Wise`)** (`zs/statement-parser`)
6. **Official "Security Print" Brand Design System (`DESIGN.md` + `warren_brand_preview.jpg` + `warren-logo.png`)** (`zs/website` + `main`)

**Our goal in `Attila/UI_integration/`** is to assemble **one cohesive, installable Android ARM64 APK** that:
- Plugs in all existing working connectors (**Receipts/Statements**, **Finance Notifications/Ledger**, **1-Tap Phone Calendar**, **Health Connect**, and **Warren Chat**) into one clean Android app shell;
- Replaces raw unstyled Material widgets with a **crisp, cohesive "Security Print" mobile UI** inspired by the Warren webpage (`#FFFFFF` paper, `#F4F7FF` tinted cards, `#0B2A8A` intaglio navy pills, `#C8F35A` neon-lime insight highlights, `#12C9B2` teal accents, `warren-logo.png` header), with a **Light / Dark mode toggle** in Profile;
- Uses a clean **Hamburger Drawer** navigation starting on **Home** (*"Today's Pattern"*), keeping existing Profile/API-key settings intact;
- Keeps **Warren Chat standalone for Phase 1** (deferring LLM-to-personal-SQLite context injection to a later data-wiring phase);
- Builds cleanly into a downloadable `.apk` via GitHub Actions on `attila-ui-integration`.

---

## 2. Complete Git Branch Inventory & Local Pull Pointers for Agents

Every future agent working in `Attila/UI_integration/` should start by inspecting the locally cached specs in `Attila/UI_integration/references/` (already extracted from all 8 branches) and pull full source modules directly from Git using the exact commands below — **never rebase or overwrite teammates' branches**.

### 2.1 Branch Map (Snapshot: 2026-12-06)

| Branch (Remote) | Verified Commit | Primary Owner | Core Assets / Capabilities | Integration Role |
|---|---|---|---|---|
| `origin/newest-mateversion` | `ed5518c` | M + A | `receipt-reader/` Android Flet `1.1.4` app: Camera + GPS + Gemini receipt OCR (`read_receipt.py`), Warren Chat (`warren_chat.py`, `chat_view.py`), Gemini model selector & Paid/Free mode (`gemini_models.py`, `gemini_preferences.py`), `flet-secure-storage`, placeholder PDF statement import (`bank_statement.py`), `v0.1.6` Calendar UI | **Primary App Shell Base** (start from this codebase) |
| `origin/receipt-calendar-integration` | `bf6ea85` | A + M | Fixed `warren_device_calendar` (`minSdk = 21`, Kotlin `CalendarContract.Instances`, `READ_CALENDAR` 1-tap sync) + working `.github/workflows/build-receipt-calendar-apk.yml` (verified green on Run `#47594291462`) | **Calendar Extension + Proven CI APK Builder** |
| `origin/feature/android-health-connect` | HEAD | A / Team | `spikes/android_health_connect/extension/`: Flet `1.1.4` extension `warren-health-connect` (`HealthConnect` service, `HistoryRepository`, `LongitudinalHealth`, `sleep_features.py`, reusable `create_health_view()`) | **Health Tab + Health Context Feed** |
| `origin/feature/android-finance-notifications` | `99cbc99` | A / Team | `spikes/android_finance_notifications/extension/`: Flet `1.1.4` extension `warren-finance-notifications` (`FinanceNotifications` service, `statement_import`, `financial_ledger` reconciliation, reusable `create_financial_view()`) | **Finance Ledger Tab + Live Purchase Capture** |
| `origin/zs/statement-parser` | `45ee1ff` | ZS | `statement-parser/warren_statements/`: Multi-bank Hungarian/neobank PDF parser (`otp`, `kh`, `erste`, `mbh`, `revolut`, `wise`, `generic`), strict PII redaction, SQLite `TransactionStore` | **Replace placeholder PDF statement parser** |
| `origin/zs/website` | `81c355e` | ZS | `website/DESIGN.md`, `website/.impeccable/design.json`, `PRODUCT.md`, `website/public/brand/warren-icon.png` | **Canonical Visual Design Tokens** |
| `origin/main` | `d4e3679` | Team | `AGENTS.md`, `docs/IDEA.md`, `docs/assets/warren-logo.png`, `Attila/.agents/`, `Attila/user_interface/materials/` (`BRAND_GUIDE.md`, `warren_brand_preview.jpg`) | **Workspace Rules, Agents, Skills & Brand Assets** |
| `origin/mate-receipt-reader` | `e74a076` | M | Earlier `v0.1.4` receipt reader (superseded by `newest-mateversion`) | Reference / history only |

### 2.2 Exact Commands for Agents to Pull Full Modules Locally (Non-Destructive)

Always run `git fetch --all --prune` first so remote refs are fresh. Never `git merge` unrelated spike branches directly into `attila-ui-integration` — instead extract only the target directories into our unified app directory (`Attila/UI_integration/app/`):

```powershell
# 0. Refresh remote refs (outside sandbox if .git/FETCH_HEAD requires it)
git fetch --all --prune

# 1. Pull base Android app shell from origin/newest-mateversion
git checkout origin/newest-mateversion -- receipt-reader/main.py receipt-reader/read_receipt.py receipt-reader/warren_chat.py receipt-reader/chat_view.py receipt-reader/gemini_models.py receipt-reader/gemini_preferences.py receipt-reader/bank_statement.py receipt-reader/bank_statement_parser.py receipt-reader/calendar_sync.py receipt-reader/calendar_view.py receipt-reader/pyproject.toml

# Better (keeps repo root clean — stays strictly inside Attila/UI_integration/app/):
# Use Python `git show <ref>:<path>` or `git archive <ref> <subdir>` -> extract into Attila/UI_integration/app/
```

**Recommended safe extraction helper pattern (keeps ALL edits strictly inside `Attila/UI_integration/`):**

```python
# Extract a directory from any remote branch cleanly into Attila/UI_integration/app/...
# Note: use `git archive --format=tar <ref> <subdir>` piped to Python `tarfile`
# (avoids Git LF->CRLF corruption on binary PNG/PDF assets and never touches files outside Attila/).
```

Specific branch paths to pull during Assembly Sprints:
1. **Base shell:** `origin/newest-mateversion` → `receipt-reader/` (Python modules + tests)
2. **Calendar extension (fixed `minSdk = 21`) & CI reference:** `origin/receipt-calendar-integration` → `receipt-reader/extensions/warren_device_calendar/` and `.github/workflows/build-receipt-calendar-apk.yml`
3. **Health Connect extension:** `origin/feature/android-health-connect` → `spikes/android_health_connect/extension/` → place at `Attila/UI_integration/app/extensions/warren_health_connect/`
4. **Finance Notifications + Ledger extension:** `origin/feature/android-finance-notifications` → `spikes/android_finance_notifications/extension/` → place at `Attila/UI_integration/app/extensions/warren_finance_notifications/`
5. **Multi-Bank PDF Statement Parser:** `origin/zs/statement-parser` → `statement-parser/warren_statements/` → place at `Attila/UI_integration/app/warren_statements/`
6. **Brand Logo Assets:** `origin/main` → `docs/assets/warren-logo.png` (or `Attila/user_interface/materials/warren-logo.png`) → `Attila/UI_integration/app/assets/warren-logo.png`

> **Already extracted locally for instant reading (43 files):** See `Attila/UI_integration/references/` (`newest_mateversion/`, `receipt_calendar_integration/`, `health_connect/`, `finance_notifications/`, `statement_parser/`, `website_design/`).

---

## 3. Target Project Structure Plan (Close to Teammates' Working Setup)

To keep Gradle builds, `[tool.flet.dev_packages]`, and eventual promotion to the root repo trivial, our unified Android app mirrors M's `receipt-reader/` layout almost 1:1 inside `Attila/UI_integration/app/`:

```text
Attila/UI_integration/
├── PROJECT_GOALS.md                   # This master architecture, code & design blueprint
├── PROJECT_STATE.md                   # Sprint tracker, APK verification log & handoff notes
├── references/                        # Read-only pulled docs, contracts & DESIGN.md from all 8 branches
└── app/                               # Unified Warren Android Flet 1.1.4 app (self-contained APK root)
    ├── pyproject.toml                 # Single Flet 1.1.4 build manifest (min_sdk_version = 28, all 3 extensions)
    ├── main.py                        # Clean app shell: Security Print theme, Bottom Nav + AppBar + lifecycle hooks
    ├── assets/
    │   └── warren-logo.png            # Official electric-blue W ribbon icon
    ├── ui/                            # Styled Flet 1.1.4 views & theme tokens (Security Print aesthetic)
    │   ├── __init__.py
    │   ├── theme.py                   # Security Print palette, typography, pill buttons, cards, safe layout helpers
    │   ├── home_view.py               # NEW: "Today's Pattern" overview (Spending + Calendar + Health KPIs + Quick Actions)
    │   ├── finance_hub_view.py        # Unified Finance tab: Ledger (warren_finance_notifications) + Receipts + PDF Statements
    │   ├── calendar_view.py           # Restyled 1-tap Phone Calendar view (from receipt-calendar-integration)
    │   ├── health_host_view.py        # Thin themed wrapper around warren_health_connect.health_view.create_health_view()
    │   ├── chat_view.py               # Restyled Warren Chat (from newest-mateversion) + "Include my data" context pill
    │   └── profile_view.py            # Clean Profile & Connections hub (Gemini API/Model, Calendar, Health, Finance, Privacy)
    ├── services/                      # Data-access & AI-context layer (all SQLite, zero UI code)
    │   ├── __init__.py
    │   ├── storage_paths.py           # Canonical FLET_APP_STORAGE_DATA directory layout for all SQLite DBs
    │   ├── context_builder.py         # NEW: Builds compact, PII-redacted personal summary for Warren Chat (Gemini)
    │   ├── calendar_sync.py           # 1-tap Android CalendarContract + .ics fallback + SQLite CalendarStore
    │   ├── read_receipt.py            # Camera/Gallery Gemini OCR + Receipt storage (from newest-mateversion)
    │   ├── statement_bridge.py        # Adapter wiring zs/statement-parser (warren_statements) into UI & SQLite
    │   ├── warren_chat.py             # Gemini ChatStore + system-context injection hook (from newest-mateversion)
    │   ├── gemini_models.py           # Model catalog (from newest-mateversion)
    │   └── gemini_preferences.py      # Paid/Free + default model persistence (from newest-mateversion)
    ├── warren_statements/             # Pulled from origin/zs/statement-parser (6-bank PDF parser + PII redaction)
    ├── extensions/                    # Local native Android Flet 1.1.4 bridges (registered in [tool.flet.dev_packages])
    │   ├── warren_device_calendar/    # From receipt-calendar-integration (READ_CALENDAR, minSdk 21)
    │   ├── warren_health_connect/     # From feature/android-health-connect (Steps/Sleep/Exercise, minSdk 28)
    │   └── warren_finance_notifications/ # From feature/android-finance-notifications (Ledger/Notifications, minSdk 28)
    └── tests/                         # Fast offline unittest suite (<= 300s cap)
        ├── test_calendar.py
        ├── test_warren_chat.py
        ├── test_gemini_preferences.py
        ├── test_context_builder.py
        ├── test_statement_bridge.py
        ├── test_android_packaging.py  # Validates pyproject.toml, minSdk >= 28, all 3 extensions, manifest hygiene
        └── test_ui_layout_safety.py   # Flet 1.1.4 tree linter (zero expand=False, zero unbounded flex, all 6 views)
```

### Why This Structure Works
1. **Zero rewrite of teammates' hard-won native code:** All three native extensions (`warren_device_calendar`, `warren_health_connect`, `warren_finance_notifications`) drop cleanly into `app/extensions/` and stay registered via `[tool.flet.dev_packages]`.
2. **Easy desktop development & offline testing:** Every native extension imports lazily with a safe `None` fallback (`try: from ... except ImportError: ...`), so the entire Python UI, SQLite stores, context builder, and layout tests run on Windows/Linux laptops without an Android SDK.
3. **One-step export later:** When the team is ready to ship from the repo root, `Attila/UI_integration/app/` can be promoted or pointed to directly by a GitHub Actions workflow (`working-directory: Attila/UI_integration/app`).

---

## 4. Full Code-Level Integration Plan

This section specifies **exactly how every teammate module connects in code**, including the Android packaging gotchas we already discovered and solved.

### 4.1 Native Android Packaging & Manifest Unification (`pyproject.toml`)

**Critical Discovery #1 — `minSdk` Alignment:**  
`warren_health_connect` and `warren_finance_notifications` both declare `defaultConfig { minSdk = 28 }` (Android 9.0, required by AndroidX Health Connect 1.1.0), whereas `warren_device_calendar` uses `minSdk = 21`. If the host `pyproject.toml` omits `min_sdk_version`, Gradle manifest merger **crashes immediately**.  
Therefore, `Attila/UI_integration/app/pyproject.toml` **MUST** include:

```toml
[project]
name = "warren-android"
version = "0.2.0"
requires-python = ">=3.12"
dependencies = [
    "flet==1.1.4",
    "flet-camera==1.1.4",
    "flet-geolocator==1.1.4",
    "flet-permission-handler==1.1.4",
    "flet-secure-storage==1.1.4",
    "google-genai>=3.3,<4",
    "httpx>=0.28.1",
    "tzdata>=2024.1",
    "warren-device-calendar",
    "warren-health-connect",
    "warren-finance-notifications",
]

[tool.flet]
product = "Warren"
org = "com.warren"
build_number = 10

[tool.flet.app]
path = "."
exclude = ["extensions", "tests", "apk-releases", "output", "images"]

[tool.flet.dev_packages]
warren-device-calendar = "extensions/warren_device_calendar"
warren-health-connect = "extensions/warren_health_connect"
warren-finance-notifications = "extensions/warren_finance_notifications"

[tool.flet.android]
min_sdk_version = 28

[tool.flet.flutter.pubspec.flutter.config]
enable-windows-desktop = false
enable-linux-desktop = false

[tool.flet.android.permission]
"android.permission.CAMERA" = true
"android.permission.ACCESS_COARSE_LOCATION" = true
"android.permission.INTERNET" = true
"android.permission.READ_CALENDAR" = true
```

**Critical Discovery #2 — `android:allowBackup="false"` Manifest Merger Check:**  
Both `warren_health_connect` and `warren_finance_notifications` declare `<application android:allowBackup="false">` in their plugin `AndroidManifest.xml`. During Sprint 1's first GitHub Actions APK build, verify Gradle merges `allowBackup` cleanly; if Gradle reports a `tools:replace="android:allowBackup"` conflict with Flet's generated manifest, align the host manifest setting explicitly (or document the exact `pyproject.toml` override).

**Critical Discovery #3 — `warren-health-connect` Pinned `tzdata` Conflict:**  
`warren_health_connect/pyproject.toml` currently pins `tzdata==2026.6` while `receipt-reader` uses `tzdata>=2024.1`. Verify `pip` resolves a single compatible `tzdata` version during `flet build apk` (adjusting `warren_health_connect`'s copy in `app/extensions/` to `tzdata>=2024.1` if PyPI version resolution conflicts).

**Critical Discovery #4 — `warren_statements` PDF Extraction on Android ARM64:**  
`zs/statement-parser` depends on `pdfplumber>=0.11`, which pulls in `pypdfium2` (a native C shared library with **no prebuilt Android ARM64 wheel** for `serious-python`!).  
- **Mitigation (Sprint 3):** Check what `warren_statements/pdf_extract.py` (or equivalent) actually uses. Since `warren_statements` only parses text-based PDFs (not OCR/rendering), we can provide a thin pure-Python fallback extractor using **`pypdf`** (100% pure Python wheel — zero native C code, works identically on Android ARM64 and desktop!) inside `statement_bridge.py` while keeping `warren_statements`'s exact 6-bank regex/table parsing and PII redaction logic intact!

---

### 4.2 Single-Page Service Instantiation & Lifecycle Wiring (`main.py`)

In Flet `1.1.4`, all `ft.Service` controls **MUST be constructed once inside `main(page)` in the active page context** and reused across tab switches — never recreated per visit:

```python
# Inside main(page: ft.Page):
android = page.platform == ft.PagePlatform.ANDROID
storage_root = resolve_storage_root()  # FLET_APP_STORAGE_DATA on Android, ./local_data on desktop

# 1. Core Flet services (constructed once)
secure_storage = fss.SecureStorage()
permission_handler = fph.PermissionHandler()
file_picker = ft.FilePicker()

# 2. Native Warren Android extensions (constructed once on Android, lazy fallback on desktop)
device_calendar = DeviceCalendar() if (android and DeviceCalendar is not None) else None
health_connector = HealthConnect() if (android and HealthConnect is not None) else None
finance_service = FinanceNotifications() if (android and FinanceNotifications is not None) else None

# 3. Local SQLite stores & coordinators (under storage_root)
calendar_store = CalendarStore(storage_root / "calendar.sqlite3")
chat_store = ChatStore(storage_root / "chats" / "history.sqlite3")
statement_store = StatementStore(storage_root / "finance-statements") if StatementStore else None
finance_ledger = FinancialLedger(statement_store, finance_service) if (FinancialLedger and finance_service) else None
health_repo = HistoryRepository.for_source(storage_root, SourceMode.DEMO_SEEDER) if HistoryRepository else None
health_history = LongitudinalHealth(health_connector, health_repo, source_mode=SourceMode.DEMO_SEEDER) if (LongitudinalHealth and health_connector) else None
```

**Foreground / Background Lifecycle Hook (`page.on_app_lifecycle_state_change`):**  
Both `warren_health_connect` and `warren_finance_notifications` require explicit lifecycle forwarding so permissions and local views refresh cleanly when the user returns from Android Settings:
- **`RESUMED`:** Call `await health_history.on_resume()` (and `await active_health_view.resume()` if Health tab is visible); call `await active_finance_view.resume()` if Finance tab is visible.
- **`PAUSED` / `INACTIVE` / `DETACHED`:** Call `active_health_view.pause()` + `health_history.on_pause()` synchronously; call `active_finance_view.pause()` synchronously.
- **Tab switch away:** Keep shared services/stores alive; pause/dispose mounted view handles cleanly (`health_view.dispose()` / `finance_view.pause()`) so late async callbacks never update detached controls.

---

### 4.3 Connecting Every Data Module into the Unified App

#### A. Calendar (`warren_device_calendar` + `calendar_sync.py` + `ui/calendar_view.py`)
- **Primary path (Android):** 1-tap **Connect Phone Calendar** → triggers Android `READ_CALENDAR` popup → `device_calendar.read_events(days_back=14, days_ahead=45)` → `parse_device_calendar_payload()` → stored in `calendar.sqlite3`.
- **Secondary path (Desktop / standalone `.ics`):** Quiet **Import `.ics` file or link** dialog.
- **Analytics exported to Home & Chat:** Today's busy hours, upcoming 7-day events, detected heavy/crunch days, and best waking-hours `FreeSlot`s (`compute_free_slots`).

#### B. Health Connect (`warren_health_connect` + `ui/health_host_view.py`)
- Mounts the team's battle-tested `create_health_view(page, connector, history, source_mode=mode, fixture=fixture)` inside a Security Print header shell.
- Preserves all clinical/privacy guarantees from `HEALTH-DATA-VIEW.md`: explicit user-triggered permission requests, distinct `None` vs `0` display, 7d/30d/90d/Custom views, and `sleep_features` attribution.
- **Analytics exported to Home & Chat:** Last 7 complete days of Steps, Sleep duration (elapsed sessions ending that day), and Exercise duration, preserving missingness (`None` = "No reading", never faked as `0`).

#### C. Unified Finance Hub (`ui/finance_hub_view.py`)
Brings all three spending sources under **one clear Finance tab** with a clean 3-pill sub-switcher:
1. **Ledger & Live Alerts** — mounts `create_financial_view(...)` from `warren_finance_notifications` (reconciled transactions, live Wallet/Revolut notifications, demo CSV import, spending series).
2. **Receipts (Camera / OCR)** — M's camera capture + GPS + gallery picker + Gemini receipt OCR (`read_receipt.py`) + saved receipts list.
3. **Bank Statements (PDF)** — replaces M's placeholder `bank_statement_parser.py` with ZS's PII-redacting `warren_statements` (`OTP`, `K&H`, `Erste`, `MBH`, `Revolut`, `Wise`), saving redacted rows into `statements.sqlite3` before anything is ever shown or sent to Gemini.

#### D. Context-Aware Warren Chat (`services/context_builder.py` + `services/warren_chat.py` + `ui/chat_view.py`)
Currently, `warren_chat.py` talks to Gemini with zero awareness of the user's synced data. We add a lightweight, **opt-in** `build_warren_context(...)` function:
- Reads local SQLite stores only (zero extra network calls).
- Produces a compact (~300–600 token) **redacted plain-text briefing**:
  - *Finance (last 14 days):* Total spend by currency, top 5 merchants/categories, recent receipt items, statement summary (zero IBANs/account numbers/names).
  - *Schedule (today + next 7 days):* Today's busy hours, best free windows, upcoming deadlines/heavy days.
  - *Health (last 7 complete days):* Daily steps, sleep hours, exercise minutes (explicitly noting missing days as "no data").
- Controlled by a visible toggle chip in Warren Chat (**"Context: On (Finance · Calendar · Health)"** vs **"Context: Off"**) so the user always sees and controls what goes to Gemini, respecting privacy and GDPR principles!
- Preserves M's Paid/Free mode switch, Gemini model picker, Markdown rendering, and labeled Google Search grounding links.

---

## 5. Visual & UX Design Plan — "Security Print" Mobile Theme

Our visual goal is to **keep the clean, proven mobile ergonomics of teammates' Flet views** while **dressing the entire app up to match the official Warren webpage** (`Attila/user_interface/materials/warren_brand_preview.jpg` and `origin/zs/website/website/DESIGN.md`).

### 5.1 Design Language: "Security Print" (Banknote Clarity)
> *"Every day leaves a pattern. Warren reads it."*  
Clean white paper canvas, crisp intaglio-blue structure, hairline borders instead of heavy shadows, high-contrast bold display headers, and surgical neon-lime highlights for Warren's insights.

### 5.2 Exact Flet Color Tokens (`ui/theme.py`)

| Token | Hex | Flet Usage |
|---|---|---|
| `PAPER` | `#FFFFFF` | Page background (`page.bgcolor`), primary clean surfaces |
| `PAPER_TINT` | `#F4F7FF` | Standard cards, chat assistant bubbles, KPI tiles, input fill |
| `INK` | `#0A1A3A` | Display headings, primary body text, strong metric numbers |
| `INK_MUTED` | `#3B4A6B` | Subtitles, timestamps, metadata labels, helper copy |
| `LINE` | `#C9D3EE` | 1px card borders, subtle section dividers, chip outlines |
| `INTAGLIO` | `#0B2A8A` | Primary pill CTA buttons, active nav indicator, brand headings, user chat bubbles |
| `INTAGLIO_DEEP` | `#071D63` | Pressed/accent deep blue panels (e.g. featured Warren Pattern card) |
| `TEAL` | `#12C9B2` | Health/sleep accent, free-slot badges, positive trend pills |
| `TEAL_INK` | `#0B6F63` | Accessible dark-teal text on light teal chips |
| `LIME` | `#C8F35A` | Signature Warren insight highlight strip, "Pattern detected" tags, CTA-on-blue |
| `WARNING` | `#F59E0B` | Moderate schedule crunch / pending sync |
| `DANGER` | `#EF4444` | Errors, denied permissions, destructive disconnect actions |

### 5.3 Typography & Component Rules
- **App Header (Branded Top Bar):**
  - Left: `warren-logo.png` (`26×26`) + bold tracked `WARREN` (`weight=W_800`, `letter_spacing=2`, color `#0A1A3A`) + subtle active tab chip.
  - Right: Compact **Profile / Connections icon button** (`ft.Icons.PERSON_OUTLINE`, showing a small teal dot when connectors are active) — removes the need to open a hidden drawer just to check API keys or sync settings.
  - Bottom edge of header: 1px `#C9D3EE` hairline (or ultra-subtle banknote wave accent on the Home screen).
- **Primary Navigation — 7-Destination Hamburger Drawer (`ft.NavigationDrawer`):**
  Matches M's familiar Android drawer layout while keeping the bottom of the screen uncluttered, with **Home** as the default screen on launch:
  1. **Home** *(launch screen)* — *"Today's Pattern"*: Branded Intaglio Blue (`#0B2A8A`) hero card with `#C8F35A` lime pill CTA, 2×2 compact KPI tiles (Receipts/Spend · Calendar · Health · AI Status), and quick-action pills (**Scan Receipt**, **Calendar**, **Health**, **Warren Chat**).
  2. **Import** — M's Receipts (Camera/GPS + Gallery + Saved) & Bank Statements upload.
  3. **Finance** — Teammates' `warren_finance_notifications` Ledger & live alerts screen (`create_financial_view()`).
  4. **Calendar** — 1-tap **Connect Phone Calendar** card + Security Print daily agenda cards + teal *"Best free window"* badges + `.ics` fallback.
  5. **Health** — Teammates' `warren_health_connect` screen (`create_health_view()`, Steps / Sleep / Exercise + 7d/30d/90d coverage).
  6. **Warren Chat** — M's existing Gemini chat + Markdown + model selector (kept standalone in Phase 1; personal SQLite context injection deferred to a later phase).
  7. **Profile** — Preserves the existing Gemini API key, Paid mode switch, default model picker, and Calendar connect/disconnect controls, plus a persisted **Light / Dark mode** toggle.
- **Light & Dark Mode:** Defaults to Light "Security Print" (`#FFFFFF` paper, `#F4F7FF` cards, `#0A1A3A` ink, `#0B2A8A` intaglio blue, `#C8F35A` lime, `#12C9B2` teal), with a matching Dark Mode (`#0A1020` canvas, `#131E38` cards, `#253761` borders, `#F4F7FF` text, `#3B82F6` blue, `#C8F35A` lime, `#12C9B2` teal).
- **Buttons & Cards:**
  - **Primary CTA:** Solid `#0B2A8A`, white text, `border_radius=9999`, `height=48` (full-width inside `ft.Row([btn(..., expand=True)])`).
  - **Secondary CTA:** White fill, `#0B2A8A` text & `1.5px` border, `border_radius=9999`, `height=48`.
  - **Highlight CTA (on dark blue cards):** Solid `#C8F35A` lime fill, `#0A1A3A` bold text, `border_radius=9999`.
  - **Cards:** `#F4F7FF` or `#FFFFFF` fill, `1px` `#C9D3EE` border, `border_radius=18`, `padding=16`, zero muddy drop shadows.

### 5.4 Mandatory Flet `1.1.4` Android Layout Safety Rules
Every view and themed component **MUST** pass our automated layout tree linter (lessons learned from our `v0.1.5`–`v0.1.6` & `Attila/user_interface` builds):
1. **NEVER pass `expand=False`** anywhere — always omit `expand` or pass `None` (`expand=False` inside `ft.Row(wrap=True)` crashes Flutter `Wrap` with a solid gray `ErrorWidget` box!).
2. **NEVER put `expand=True`** on a direct child inside a scrollable `ft.Column(scroll=...)` — causes Flutter unbounded-flex crash! Wrap full-width buttons in `ft.Row([btn(..., expand=True)])`.
3. **No `ft.ElevatedButton`** (removed in Flet `1.1.4`) — use `ft.FilledButton`, `ft.OutlinedButton`, `ft.Button`, `ft.TextButton`.
4. **Single-column cards on mobile:** Never place two wide content panels side-by-side in an `ft.Row`; only compact 2-up KPI tiles (short label + single number, each `expand=True`) are allowed side-by-side.
5. **Wrap-safe chips:** Every row of filter pills, starter prompts, or action badges uses `ft.Row(wrap=True, spacing=8, run_spacing=8)`.
6. **Zero vertical letter-by-letter wrapping:** Every `ft.Text` beside an icon/badge in an `ft.Row` sets `expand=True` (or sits on its own full-width line below a compact metadata row).

---

## 6. Agent & Skill Roster Plan (`Attila/.agents/`)

Because `Attila/UI_integration/` lives inside `Attila/`, we **reuse all existing agents, rules, and scripts** in `Attila/.agents/` and add **3 specialized Android-integration agents + 3 dedicated skills**:

### 6.1 Existing Agents Reused
- `flet-ui-architect` (**Neon Medium**) — Overall Flet view wiring, navigation shell, responsive state management.
- `calendar-integrator` (**Neon Medium**) — Maintaining `calendar_sync.py`, `parse_device_calendar_payload()`, free-slot & stress logic.
- `integration-tester` (**Hydrogen / Fast**) — Running `py_compile`, offline `unittest` suites, layout tree linter, packaging validators (`<= 300s` cap).
- `cross-check-reviewer` (**Hydrogen / Fast**) — Auditing imports, privacy/PII redaction, manifest hygiene, and zero edits outside `Attila/`.
- `export-packager` (**Hydrogen / Fast**) — Preparing clean branch commits, `docs/changes/` entries, and eventual root export when the team agrees.

### 6.2 New Specialist Agents & Skills Added in `Attila/.agents/`

| New Agent (`Attila/.agents/agents/`) | Paired Skill (`Attila/.agents/skills/`) | Model Tier | Exact Ownership |
|---|---|---|---|
| `android-bridge-integrator.md` | `android-flet-extensions/SKILL.md` | **Neon High** | Combining `warren_device_calendar`, `warren_health_connect`, and `warren_finance_notifications` into one `pyproject.toml`, enforcing `min_sdk_version = 28`, checking `allowBackup` / Gradle / manifest conflicts, wiring `page.on_app_lifecycle_state_change`, and maintaining the GitHub Actions ARM64 APK workflow. |
| `finance-data-integrator.md` | `finance-ledger-and-statements/SKILL.md` | **Neon Medium** | Unifying `read_receipt.py`, `warren_statements` (6-bank PDF parser with Android-safe pure-Python extraction & strict PII redaction), and `warren_finance_notifications` (`StatementStore` + `FinancialLedger`) into one Finance Hub + `services/context_builder.py` for Warren Chat. |
| `warren-design-stylist.md` | `warren-security-print-theme/SKILL.md` | **Neon Medium** | Authoring `ui/theme.py` from `DESIGN.md` + `warren_brand_preview.jpg`, styling all 6 mobile views (Home, Finance, Calendar, Health, Warren Chat, Profile) with the Security Print identity, and passing every Flet `1.1.4` layout-safety assertion. |

---

## 7. Sprint-by-Sprint Execution Roadmap

Each sprint ends with a passing offline test suite (`<= 300s`), an updated `Attila/UI_integration/PROJECT_STATE.md`, and (for Android milestones) a green GitHub Actions ARM64 `.apk` build on `attila-ui-integration`.

| Sprint | Goal | Lead Agent(s) + Tier | Concrete Definition of Done |
|---|---|---|---|
| **Sprint 0 (Done Now)** | Information gathering, branch mapping, local reference pull, `PROJECT_GOALS.md`, new agents & skills | Boss Agent (**Neon High**) | 43 reference files in `references/`, `PROJECT_GOALS.md` written, 3 new agents + 3 skills created, `PROJECT_STATE.md` initialized. |
| **Sprint 1 — Unified Android Shell + All 3 Native Bridges** | Assemble `Attila/UI_integration/app/` from `newest-mateversion` + `warren_device_calendar` (`minSdk=21`) + `warren_health_connect` + `warren_finance_notifications` with `min_sdk_version = 28`, 5-tab Bottom Nav, and lifecycle hooks | `android-bridge-integrator` (**Neon High**) + `flet-ui-architect` (**Neon Medium**) + `integration-tester` (**Hydrogen**) | App launches cleanly on desktop (mock/fallback mode), all 3 native extensions registered in `pyproject.toml`, `test_android_packaging.py` passes, and **GitHub Actions builds a green combined ARM64 APK**! |
| **Sprint 2 — Security Print Visual Redesign & Home Dashboard** | Build `ui/theme.py` + `ui/home_view.py` + restyle Calendar, Finance, Health wrapper, Chat, and Profile to match `warren_brand_preview.jpg` & `DESIGN.md` | `warren-design-stylist` (**Neon Medium**) + `flet-ui-architect` (**Neon Medium**) + `integration-tester` (**Hydrogen**) | Branded top bar with `warren-logo.png`, `#FFFFFF`/`#F4F7FF`/`#0B2A8A`/`#C8F35A`/`#12C9B2` palette across all views, Home "Today's Pattern" screen live, **0 `expand=False` / 0 unbounded-flex violations** in `test_ui_layout_safety.py`. |
| **Sprint 3 — Multi-Bank PDF Parser + Context-Aware Warren Chat** | Integrate `zs/statement-parser` (`warren_statements` with Android-safe pure-Python PDF text extraction) into Finance Hub + build `services/context_builder.py` feeding opt-in redacted Finance/Calendar/Health context into `warren_chat.py` | `finance-data-integrator` (**Neon Medium**) + `calendar-integrator` (**Neon Medium**) + `cross-check-reviewer` (**Hydrogen**) | Synthetic OTP/Revolut/Erste PDFs parse & redact PII with 0 leaks; Warren Chat sends opt-in personal briefing to Gemini when toggled on; full offline suite passes (`<= 300s`). |
| **Sprint 4 — Phone Verification & Branch Push / PR Prep** | Build final unified APK via GitHub Actions on `attila-ui-integration`, verify all 5 tabs + permissions on Attila's real Android phone, record change log in `docs/changes/` | `android-bridge-integrator` (**Neon High**) + `export-packager` (**Hydrogen**) | Real phone smoke test passes (Camera receipt, 1-tap Calendar, Health Connect view, Finance Ledger + PDF import, Context-aware Warren Chat) and branch `attila-ui-integration` is pushed cleanly for team review. |

---

## 8. Privacy, Security & Repo Hygiene Checklist (Non-Negotiable)

1. **Strict `Attila/` Boundary:** All planning, app assembly, tests, and agents stay inside `Attila/` while iterating locally (only adding a branch-scoped GitHub Actions workflow when Attila explicitly requests a CI APK build on `attila-ui-integration`).
2. **Zero Committed Personal Data:** Never commit real bank PDFs, `credentials.json`, `token.json`, `.env`, real Gemini API keys, or populated `.sqlite3` databases.
3. **PII Redaction Before AI:** Bank statements MUST pass through `warren_statements` redaction before storage or Gemini prompts; `context_builder.py` sends only aggregated/redacted merchant/amount/schedule/health summaries and requires explicit user toggle visibility.
4. **No Guessing / No Fake Zeros:** Missing Health Connect readings remain `None` ("No reading"); empty financial days distinguish observed zero vs unknown coverage (preserving teammates' exact data semantics).
5. **300-Second Hard Runtime Limit:** Every test or build verification script run locally must finish well under 300s.
6. **Commit Attribution (`AGENTS.md` §1–§2):** When pushing `attila-ui-integration`, include full trailers (`Team-Member: A`, `Orchestrator`, `Subagents`, `Change-Log`, `Co-Authored-By`) and a dedicated `docs/changes/YYYY-MM-DD-a-<slug>.md` file.
