# Finance demo handoff

The unified Warren app uses the existing local SQLite statement store and `FinancialLedger` for both dashboard profiles. The Finance tab shows confirmed card spending first, with daily and merchant-category views, date and currency controls, and a paged activity list. Transfers and credits remain in activity without contributing to purchase principal.

## Rehearse the demo

1. Open **Finance → Sample data → Full sample**. The first open imports only the checksum-verified bundled fictional export. Full sample covers September 1 through December 5, 2026, inclusive. Sample history contains 225 rows, 214 completed purchases, 11 transfers, and 529,070 HUF in purchase principal. Fees are zero.
2. Select **7 days**, **30 days**, **90 days**, or **Custom**. On December 6, 2026, the presets are 43,870 HUF, 151,790 HUF and 493,140 HUF respectively. Filters use inclusive dates on screen and an exclusive end in reads. Today is partial. Gray chart marks indicate no statement rows for that day. A historical sample date range is used once the current seven-day window would miss the demo.
3. Switch between **Daily** and **Categories**. Only confirmed purchases in the chosen currency and interval contribute to the headline, daily series and category bars. The bar page buttons change which daily dates are visible. Categories are estimates based on a local normalized merchant lookup.
4. On an Android device approved for the demo, turn on **Automatic payment tracking** in Finance. Confirm the local 15-minute consent for Google Wallet and Revolut. If Android access is off, use the offered settings action to enable it manually and then toggle again. The switch reflects confirmed native access for both sources. Turning it off stops the native session and keeps saved statements.
5. For a personal English Revolut export, use **Import statement**, confirm the export timezone and approve the preview. Return to **Finance → My spending**. **Latest saved days** opens older imported records without changing the CSV dates. Sample and personal observations remain separate.

## Behavior and limitations

- The sample seed leaves existing databases in place and preserves an explicitly cleared sample on reopen. Personal statements stay in their existing app-private Revolut account scope. The chart uses the timezone confirmed during personal import.
- Real tracking calls the native start and stop methods and queries both per-source statuses. Returning to Finance or resuming only checks status. Consent remains process-local and expires within 15 minutes. Android OS grant management and local consent are separate.
- Wallet and Revolut formats remain unverified. The verified native format allowlist is unchanged. Personal notification observations are not projected into spending in this milestone. The dashboard can be demonstrated fully without granting notification access or making a purchase.
- The user chose to leave the Android phone unchanged. Device capture, switch activation, sideload behavior and Play Protect were not tested. The desktop preview exercised the actual dashboard in a narrow light and dark viewport with the bundled fictional CSV. Tracking lifecycle and native calls were tested with mocks.
- The existing host permissions and native plugins were retained for other sections of Warren. This work adds no permission and does not send Finance data to Gemini or chat.

## Build and verification

- Build `0.2.0+12` from `Attila/UI_integration/app/` for `android-arm64` with the established Flet and Flutter packaging workflow. From the generated Flutter project, with Flet's packaged Python staging available, run `flutter build apk --target-platform android-arm64 --build-name 0.2.0 --build-number 12 --no-pub`.
- Local output is `Attila/UI_integration/app/build/last-financial-polish/warren-android.apk`. APK SHA-256 is `7f367b93827a34240c31af776715dece1e79ede97670b6d0cb6f6161b80525e6`.
- `apksigner` verified the APK Signature Scheme v2 signature and the existing Android Debug signing certificate, SHA-256 `66cf6ff1f203e4f52db33943e072cd4d5c37c2108fa033f01b0cb12bf03e4c68`. Verified package `com.warren.warren_android`, ARM64 only, min SDK 28 and target SDK 36. Permissions match build 11, application backup is off, and the listener is not exported and requires the system notification-listener binding permission. Verified the packaged Finance Python bytecode and bundled sample checksum.
- All 16 dashboard and tracking tests and 89 underlying Finance regressions passed. The full integrated desktop suite passed 34 of 35. The remaining Profile receipt test fails with the same `Container.controls` error reproduced on main at `90ebff1`.
- Monthly sample purchase principal is 163,780 HUF in September, 188,700 HUF in October, 139,400 HUF in November and 37,190 HUF through December 5. The ledger, daily bars and category totals reconcile.
