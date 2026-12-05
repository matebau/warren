# Warren finance notification spike

This Android feasibility spike captures live posts from a separate synthetic emitter into app-private SQLite. A local Flet extension exposes the provisional observations to Python. The listener service is independent of the Flet activity. The separate real purchase pilot offers opt-in Google Wallet and Revolut source diagnostics. Both live formats remain unverified.

| APK | Package | Purpose |
|---|---|---|
| Warren Finance Notification Spike | `com.warren.financenotificationspike` | Local diagnostics and native listener |
| Warren Notification Fixture | `com.warren.financefixture` | Posts fictional normal, silent and test-channel notifications |

## Run on an approved synthetic Android profile

1. Install the distinct APKs in place with `adb -s <device> install -r <apk>`. The [test report](MILESTONE-1-TEST.md) records builds, signatures and device results.
2. Open Warren and read the notification-access disclosure. Local capture starts off. **Enable synthetic capture** records local consent. **Open notification access settings** opens the Android settings screen. Manually enable Warren there and return. Check the OS grant and actual listener connection separately.
3. In the emitter, use **Request posting permission** on Android 13 or later and approve in Android. Post an agreed fixture and return to Warren. **Refresh** reads the scoped staging cache. The displayed posting and capture times use Europe/Budapest.
4. To clear Warren's data, use **Disconnect local capture** and confirm **Clear and disconnect**. This clears the synthetic cache and turns off app consent. Use Android's notification-access setting separately to revoke the OS listener grant.

| Emitter action | Expected result, with required grants and a fresh cache |
|---|---|
| Normal | Fixture Grocery, 125,000 HUF minor units |
| Silent | Fixture Cafe, 350 EUR minor units |
| Block-test channel | Fixture Books, 725 USD minor units when enabled |
| Replay normal | Same normalized observation, duplicate counter increments |
| Update normal | Same key, changed payload, retain first observation and count ambiguity |
| Two distinct equal payments | Two Fixture Market records, each 199,000 HUF minor units |
| Delayed transit | Fixture Transit, 247,500 HUF minor units |
| Delayed lock | Fixture Lock Test, 267,500 HUF minor units |
| Negative sequence | No observations. Includes invalid amount, missing merchant, decline, refund, security, promotion and a group summary. |

For the blocked case, manually turn off only **Warren fixture block test** in the emitter's channel settings, attempt the fixture and verify no listener event. Restore the channel afterwards. Missing delivery and parser rejection are different events. A silent channel can still post visible notifications. An app or channel disabled in Android may prevent a callback entirely. Apps should expect missed intervals while access is absent or the listener is disconnected. [Android notification channels](https://developer.android.com/develop/ui/compose/notifications/channels)

## Evidence reviewed on December 5, 2026

- Android documents the service binding permission, notification posting callback and listener connection lifecycle. `StatusBarNotification.getPostTime()` is Android's posting time. The listener reads only title and text from the fixed source after authorization. [Listener API](https://developer.android.com/reference/android/service/notification/NotificationListenerService) · [Notification metadata](https://developer.android.com/reference/android/service/notification/StatusBarNotification) · [Notification extras](https://developer.android.com/reference/android/app/Notification)
- Android exposes a separate grant query and settings action. Android 13 requires the emitter's notification-post permission on supported targets. Android 15 can redact OTP content for untrusted listeners. This spike uses normal platform protections. [Grant query](https://developer.android.com/reference/android/app/NotificationManager#isNotificationListenerAccessGranted(android.content.ComponentName)) · [Settings action](https://developer.android.com/reference/android/provider/Settings#ACTION_NOTIFICATION_LISTENER_SETTINGS) · [Posting permission](https://developer.android.com/develop/ui/views/notifications/notification-permission) · [Android 15 redaction](https://developer.android.com/about/versions/15/behavior-changes-all#otp-redaction)
- BudgetBakers' June 2025 documentation lists `com.google.android.apps.walletnfcrel` and reports extracting merchant, amount and currency for successful purchases. The MIT-licensed Expense Notification Helper README describes a Google Wallet card-nickname example. These are third-party reports about their implementations. This spike uses original code and fictional fixture formats. Wallet locale, wording, card alias, redaction, posting latency and card-specific delivery remain unverified. [BudgetBakers support](https://support.budgetbakers.com/hc/en-us/articles/27357560590098-Notification-Access-Permission) · [Expense Notification Helper](https://github.com/fanis/expense-notification)

## Real purchase pilot

1. On a device you own, leave synthetic capture off and open **Real purchase pilot**. Select Google Wallet, Revolut, or both, then start the 15-minute window. The Android notification-access grant and listener connection are separate requirements. A restart, disconnect, or window expiry ends real capture.
2. Use this only during a purchase you already plan to make. Check each selected source independently. Unknown posts contribute diagnostics with reason counts. Supported payment formats require sanitized verification before they can produce normalized rows. Keep personal values on the device.
3. Stop the pilot when finished. Confirm **Clear both pilot caches**, or clear the relevant source from its own section. Android's notification-access setting is separate. The [milestone report](MILESTONE-2-TEST.md) describes the implementation, tests and remaining source validation.

## Next phase

Compare an actual callback from each app with the notification visible to the device owner. Record a sanitized grammar with invented values, field-presence and match results. Once available, use Revolut CSV statements for retrospective reconciliation in a separate milestone. Keep provisional notification provenance available for review when statements arrive.

The spike does not attempt production distribution. A release must independently review platform and Play policy, app disclosures, process reliability and private data flows. [Play User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311) [Staging contract](FINANCE-NOTIFICATION-CONTRACT.md)
