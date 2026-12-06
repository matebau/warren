# Mount Financial Data

Financial Data is a reusable Flet 1.1.4 view for Warren's fictional finance demo. The host owns the page, theme, navigation and lifecycle. Create a single finance service and file picker in the active page context. Share the service and ledger across visits.

## Python package and mount

Use Python 3.12 and the local `warren-finance-notifications` extension. For a host configured like the diagnostic spike:

```toml
[project]
dependencies = ["flet==1.1.4", "warren-finance-notifications"]

[tool.flet.dev_packages]
warren-finance-notifications = "../extension"
```

Set the relative path to the finance extension in the host checkout. Its wheel contains the canonical top-level `statement_import` and `financial_ledger` packages, the existing Flutter extension, the view and one verified fictional CSV. The two directories in the spike root redirect source-checkout imports to these canonical packages, including the existing `python -m statement_import` CLI.

```python
from os import environ
from pathlib import Path

import flet as ft

from financial_ledger import DEMO_SCOPE, FinancialLedger
from statement_import import StatementStore
from warren_finance_notifications import FinanceNotifications
from warren_finance_notifications.finance_view import create_financial_view

# Construct these inside main(page), once per host page.
service = FinanceNotifications()
picker = ft.FilePicker()
app_data = Path(environ["FLET_APP_STORAGE_DATA"])
store = StatementStore(app_data / "finance-statements")
ledger = FinancialLedger(store, service)

# Run in the host's async navigation action.
view = create_financial_view(
    page, service, ledger, store, scope=DEMO_SCOPE, storage_root=app_data,
    picker=picker, timezone="Europe/Budapest",
)
slot.controls = [view.control]
slot.update()
await view.mount()
```

Call `view.pause()` synchronously on background or before hiding the screen. Call `await view.resume()` on foreground, and `await view.refresh()` for an explicit reload. Call `view.dispose()` before permanently removing the handle. Reopen with the same service, picker, store and coordinator. Refreshes are coalesced and late ones cannot publish after pause or disposal. The foreground access check watches permission and connection state. New records load on explicit refresh or resume. The native listener operates independently when the view is out of the foreground.

## Source and file actions

**Select fictional demo** opens the local dataset `Scope("synthetic", "demo")`. It performs reads only. **Choose demo CSV** uses the OS document picker and requires the exact checksum-verified fictional export. Flet returns the selected local path with `with_data=False`. **Import demo statement** supplies the same fictional CSV from the package if the selected path is unavailable. The module reads a bounded number of bytes, verifies the hash, and makes a short-lived app-private snapshot of the verified fictional content so preview and commit use the same bytes. It cleans up the snapshot after normal completion or cancellation. The import summary precedes **Confirm statement import**. The app uses the fixture's explicit Europe/Budapest timezone. There is no arbitrary personal import route or file upload in this view. The separately scoped personal CLI remains available under its own consent.

**Open notification access settings** opens the OS screen. **Enable synthetic capture** records separate local consent for the fixed fixture emitter. This view cannot start the real Wallet/Revolut pilot. **Stop and clear synthetic capture** confirms deletion only from the synthetic notification store. **Clear demo statements** confirms deletion only from the synthetic demo statement scope. Statement storage is under app-private `finance-statements`, and the Android app disables backup. The unencrypted local stores are for the prototype.

## Date and analytics behavior

The default is the last seven calendar days including today. The view labels today partial. The 7, 30 and 90 day presets follow the same rule. Custom pickers show inclusive start and end dates in Europe/Budapest, and the ledger reads an exclusive end. The custom maximum is 366 days. For the full fictional statement choose September 1 through December 5, 2026. A 90-day preset on December 6 begins September 8.

The currency filter applies to the selected snapshot. The Activity filter affects the transaction list. Totals and the chart continue to represent all activity for the selected dates and currency. The list grows by 25 records on request. The chart pages 14 days at a time. It shows an observed zero when statement rows are present but contribute no confirmed purchase principal, and an unknown day when statement rows are absent. It displays any provisional amount separately. This establishes coverage of available evidence only.

Analytics consumers should call the typed ledger API rather than parse screen text. Use `LedgerView.purchase_series()` and `spending_summary()` with source coverage, confidence and time basis. For a HUF-only legacy quantity, require `transaction.currency == "HUF"` and exact divisibility by 100 before converting minor units with integer division. Retain the source transaction, fee, status and provenance. [Ledger API](FINANCIAL-LEDGER.md)

The host owner should add the menu item, include the local extension, keep Flet aligned at 1.1.4, and wire page lifecycle and navigation. Verify the final combined APK's merged manifest, backup behavior, local storage boundaries and Android grants independently. Personal statements and actual Wallet/Revolut notifications remain outside the demo.
