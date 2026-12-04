> **This is a living document. If you have an idea, change it and update this file.** This applies to every team member (M, A, L, ZS) and their AI agents. Edit freely, and follow [AGENTS.md](../AGENTS.md) when you commit: add a `Team-Member` trailer and a `docs/changes/` entry, so we know who changed what.

# Warren: the idea

A finance app that tracks your **spending habits** and links them to your **real-life and health habits**, then nudges you when a pattern shows up.

## Platforms
- **Apps:** iOS, Android, macOS, Windows, Linux (subject to change)
- **Website:** mainly for promotion and download links

## Inputs
1. **Hungarian receipts**
   - From a **photo** (OCR / AI extraction)
   - From **eNyugta**, NAV's electronic receipt system
   - From each receipt: *what* was bought, *how much* was spent and *where* (the merchant)
2. **Health apps:** Apple Health, Google Health Connect / Fit, Huawei Health and others
   - Workouts, step count, possibly medications, and whatever else these apps expose
3. **Manual work schedule:** the user sets work days and working hours

## Core logic
- Detect habits and context, for example:
  - a long work day
  - sedentary work (low step count)
  - a workout or other health event
- Correlate **how the user spends money after** those kinds of days or events

## Output
- **Notifications** that make the user aware of the pattern, so they might spend less or choose healthier alternatives

## Price comparison and smart shopping routes
- **Receipt price check:** take a receipt (photo or eNyugta) and compare its items with **Árfigyelő**, the official price monitor of the Hungarian Competition Authority (GVH) at <https://arfigyelo.gvh.hu>.
  - It checks the store the user bought from and shows where the same items are cheaper (for example, "buy these at Tesco instead of Aldi").
- **Shopping lists**
  - Add a shopping list manually
  - Save premade lists that stay editable
- **Optimal route for an average shopping trip**
  - Uses the user's location and map access to plan the trip
  - A **rational decision layer** (rules, a decision tree or an ML model, whichever works best) weighs the savings against the extra distance and time, so the user never walks an extra 500 m to save a couple hundred forints
  - When the savings are real, it suggests the best route through **one or more stores**
  - It can offer several options side by side, Uber-style: **fastest**, **optimal** and **cheapest**

## Tech decisions
- **Standard stack: Python + Flet + SQLite** for initial development (decided by ZS).
- **FastAPI and PostgreSQL** come in only when the project actually needs them, such as phone-to-desktop sync or shared server-side data.
- Details are in [AGENTS.md](../AGENTS.md) §0.

## Open questions and early considerations
- **Health data only lives on phones.** HealthKit is iOS-only, Health Connect is Android-only and Huawei Health Kit runs on Huawei phones. The desktop apps can't read health data directly, so they'll need data synced from the phone (a backend or sync layer).
- **eNyugta access:** how can a third-party app get a user's receipts? Is there an official API, a user-granted export, or do we scan the receipt's QR code? If none of these works, photo capture becomes the main input for the demo.
- **Árfigyelő data access:** no documented public API turned up. GVH's retailer-facing docs mention `api.arfigyelo.gvh.hu`, but it's unclear whether third parties may use it. Ask GVH (contact on the site), and check the terms of use before scraping anything.
- **Health-app bridges in Flet:** reading Apple HealthKit, Health Connect or Huawei Health from a Flet app may need small native pieces. Check this early.
- **Privacy:** health data is special-category personal data under GDPR. On-device processing where possible is both a strong selling point and less legal risk.
