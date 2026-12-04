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

### Data source: Árfigyelő (checked 2026-12-04)
**How the site works.** <https://arfigyelo.gvh.hu> is a single-page app. Its frontend loads everything from an **undocumented JSON API on the same domain**, so we don't need to scrape HTML:

| Endpoint | Returns |
|---|---|
| `GET /api/chain-stores` | `{chainStores: [{uuid, name, imageUrl}]}` with Spar, Penny, Aldi, Tesco, dm, Rossmann and others |
| `GET /api/shops` | individual stores (locations), which we need for route planning |
| `GET /api/categories` | the product category tree |
| `GET /api/products-by-category/{id}` | `{products: [...], count}`. Each product has `id`, `name`, `unit`, `packaging`, `categoryPath`, `minUnitPrice`, and `pricesOfChainStores[]`, which holds `priceSameEverywhere` and `prices[]` with `type` (e.g. `NORMAL`), `amount` and `unitAmount` |

- Prices are refreshed **daily**, because retailers have a legal daily reporting obligation.
- There's no `robots.txt` (the path just returns the app's HTML).
- The API is unofficial and can change without notice, so keep all Árfigyelő code in **one isolated module** that validates the data it receives.

**Tools** (they fit our Python + SQLite stack):

| Need | Tool |
|---|---|
| Fetch the JSON | **httpx** (or requests) |
| Validate the data's shape, so schema changes surface early | **pydantic** |
| Store a daily snapshot | **SQLite** (`sqlite3` or SQLModel) |
| Retries and polite rate limiting | **tenacity** plus a small delay between requests |
| Fallback if the API gets locked down | **Playwright (Python)**, which runs a headless browser and captures the JSON responses |

We don't need Scrapy (overkill for four endpoints), BeautifulSoup (the data isn't in the HTML) or the paid Apify actor.

**Architecture.** Every user's app should **not** call GVH directly. One scheduled job fetches the data **once a day** into SQLite, and the apps read that snapshot. If this job ever needs a server, that's a valid reason to introduce FastAPI (see AGENTS.md §0). Use a generic User-Agent and keep the request rate low.

**Terms of use** ([visitor terms PDF](https://arfigyelo.gvh.hu/docs/arfigyelo_rendszer_AFF_latogato.pdf)):
- They say **nothing explicit about scraping, bots or API use**, either allowing or forbidding it.
- **§XIV.1:** the system and website (structure, appearance, software) are protected by copyright.
- **§XIV.2:** trademarked brand names and content, including **product images**, may only be used in line with the site's purpose (informing consumers). Any other use needs the rights holder's (the retailer's) prior consent. **So use the price data, but don't reuse Árfigyelő's product images or chain logos in Warren.**
- **§XII.7:** GVH takes no responsibility for the data being correct, so show prices as indicative.
- Contact: arfigyelo@gvh.hu

## Planned features v1 (proposed by M, 2026-12-04)
1. **Receipt photo and data import:** read the store name, date, line items and prices from a receipt photo and log them in the spending journal.
2. **At least one health tracker integration:** for example, read step count and workouts from **Health Connect** on Android and compare them with spending.
3. **Deal finder:** collect promotions from a chosen store (e.g. Lidl) or search online offers, and highlight the ones that match the user's shopping list.
   - Árfigyelő already records loyalty-card prices, and a "previous price" whenever a retailer announces a price cut (both are defined in its terms of use), so deals at the six Árfigyelő chains come with the price data we already fetch. Store flyers and online offers are an extension on top.
4. **Google Calendar integration:** take the user's work schedule and free time from calendar events. This can replace or support the manual work schedule.
5. **Public event suggestions (the playful part):** if, say, an event nearby is giving out free pizza and the user is free, the app suggests it.

### Health data for the first demo (M's recommendation)
- **Android Health Connect first**, if we demo on Android.
  - Daily steps and workouts are enough to show how spending differs on more and less active days.
  - The data stays on the device.
  - Google's [Health Connect Toolbox](https://developer.android.com/health-and-fitness/health-connect/test/health-connect-toolbox) lets us test without a wearable.
  - Flet needs a small Flutter extension for this ([Flet extensions](https://flet.dev/docs/extend/user-extensions/)).
- **Oura API:** only worth it if someone on the team has an Oura ring and its recovery metrics matter. Part of Oura's data (steps, workouts, some sleep) can sync into Health Connect anyway. Links: [Oura API](https://cloud.ouraring.com/docs/), [Oura and Health Connect](https://support.ouraring.com/hc/en-us/articles/10786105824531-Health-Connect-by-Android-Integration).
- **Google Health API:** the first choice if the demo must reach the same Fitbit or Pixel Watch data from an iPhone or desktop.
  - It's the cloud successor of the Fitbit Web API and can be called from Python over REST.
  - Testing needs a Google Cloud project and OAuth setup; a public release also needs verification.
  - Links: [about](https://developers.google.com/health/about), [setup](https://developers.google.com/health/setup), [verification](https://developers.google.com/health/app-verification).
- **Start of the demo:** the **last 7 days' daily step count** shown next to the daily spending calculated from receipts.
- **Before a public release:** check that Warren's specific use fits Google's approved health and fitness use cases ([Google Play policy](https://support.google.com/googleplay/android-developer/answer/12991134)).

## Tech decisions
- **Standard stack: Python + Flet + SQLite** for initial development (decided by ZS).
- **FastAPI and PostgreSQL** come in only when the project actually needs them, such as phone-to-desktop sync or shared server-side data.
- Details are in [AGENTS.md](../AGENTS.md) §0.

## Open questions and early considerations
- **Health data only lives on phones.** HealthKit is iOS-only, Health Connect is Android-only and Huawei Health Kit runs on Huawei phones. The desktop apps can't read health data directly, so they'll need data synced from the phone (a backend or sync layer).
- **eNyugta access:** how can a third-party app get a user's receipts? Is there an official API, a user-granted export, or do we scan the receipt's QR code? If none of these works, photo capture becomes the main input for the demo.
- **Árfigyelő:** we've found how to get the data (see "Data source: Árfigyelő" below). It's still worth emailing GVH (arfigyelo@gvh.hu) to confirm that a third-party app may use it.
- **Health-app bridges in Flet:** reading Apple HealthKit, Health Connect or Huawei Health from a Flet app may need small native pieces. Check this early.
- **Google Calendar access:** either full OAuth through the Calendar API (more setup, and a public release needs Google verification for calendar scopes), or, for the demo, reading the calendar's private iCal (.ics) address with Python's `icalendar`. That needs no OAuth and works on every platform.
- **Public events data source:** there's no obvious free, open feed of local events like "free pizza nearby". This needs a spike: pick one feasible source, or use curated sample events for the demo.
- **Privacy:** health data is special-category personal data under GDPR. On-device processing where possible is both a strong selling point and less legal risk.
