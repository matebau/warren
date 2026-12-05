# Warren website: build plan

- **Owner:** ZS
- **Drafted:** 2026-12-04, by the orchestrator (claude-opus-5-5, effort high) using the Impeccable skill (init + shape)
- **Status:** plan only. No code yet. **Local only:** nothing under `website/` is pushed until ZS approves (see [§12](#12-git-deploy-and-attribution)).
- **Product truth:** [../PRODUCT.md](../PRODUCT.md). **Agent roster:** [§11](#11-agent-roster-and-execution-waves) and `.claude/agents/warren-web-*.md`.

---

## 1. Decisions so far

| Topic | Decision | Who / when |
|---|---|---|
| Hosting | Vercel (Hobby; a non-commercial hackathon demo fits) | ZS, 2026-12-04 |
| Stack | Next.js (App Router) + TypeScript + Tailwind CSS v4 + Motion (`motion/react`) | ZS, 2026-12-04 |
| Languages | English + Hungarian, switch in the top bar; privacy notice in both | ZS, 2026-12-04 |
| Test feature | In-browser interactive demo, synthetic data, nothing uploaded | ZS, 2026-12-04 |
| Phone image | Apple's official iPhone product bezel, **static** (licence limits in §5) | ZS, 2026-12-04 |
| Palette | Blue + white main, lime/teal accents | ZS, 2026-12-04 |
| Logo | Blue app tile with light-cyan "W" (`public/brand/warren-icon.png`; favicon/apple-icon generated); also heads the GitHub README (aa77bed) | ZS, 2026-12-04 |
| Look | Clean, modern; Apple-style scroll reveals; references: Grow Hero, AutoRouter, Privy | ZS, 2026-12-04 |
| Build path | **Code-first.** No image generation is available, so no comps; the ambition goes into the direction contract (§3) | Impeccable rule |
| Contact | `mailto:` link only (no form), so the site processes no personal data | Proposed, confirm |

### Still open (ZS or team must supply; agents must not invent)

1. Team contact email (used in Contact, privacy notice, impresszum).
2. Data-controller identity for the privacy notice: name(s) of the responsible person(s) or "Warren team (AI Hackathon 2026)", plus a postal address or at least the email.
3. Whether the About page names M, A, L and ZS by full name or by initials.
4. Download targets: Android APK (GitHub Releases?), iOS/desktop "coming soon".
5. App screenshot(s) for the phone screen (PNG, 1320×2868 or the bezel's screen size).
6. Custom domain, or just `*.vercel.app`.
7. Whether the Apple bezel PNG may be committed to the repo (see §5.3).

---

## 2. What we took from the references

| Reference | Keep | Leave |
|---|---|---|
| **Grow Hero** (usegrowhero.com) | One question-style H1 with **one** primary action plus a reassurance line ("No sign-up. Runs in your browser."); numbered 01–04 process strip; mid-page CTA band; plain FAQ accordion; footer with legal row | Testimonials (we have none and won't invent any); heavy mega-menus |
| **AutoRouter** (autorouter.com) | Huge two-line, high-contrast headline with a punchline rhythm ("More tokens, less money."); pill buttons; one big atmospheric light field behind the hero | Black ground: our ground is white/blue |
| **Privy** (privy.io) | Split hero: copy left, **phone in front of a soft gradient panel** on the right; two-tone headline (ink + muted second line); bento grid of soft-tinted cards, each carrying a **real UI fragment** (chart, balance, list), not an icon | Purple palette; customer-logo strip (we have no customers; use a "works with" text strip instead) |

The common thread: every section proves something with a fragment of product UI, motion is calm, and there's lots of white space.

---

## 3. Design direction (LOCKED 2026-12-04: Security Print)

> **Locked by ZS on Impeccable's decision page: Security Print** (banknote/bond security engraving: intaglio linework, data-generated guilloché rosettes, microtext, teal→lime foil stripe). The binding direction contract lives in the surface brief (`impeccable surface-brief read "website/src/app/[locale]/page.tsx"`); the chosen first-viewport sketch is `.impeccable/sketches/assigned.html`. Final tokens are in `src/app/globals.css`; the font is **Archivo** (variable, width axis) via `src/app/fonts.ts`. Craft-floor bans apply: **no eyebrow/kicker above headings** (serial numbers sit in panel/rosette corners instead), no gradient text, no same-size icon-card grids. Motion easing is exponential ease-out (`--ease-out-expo`). The text below §3.1–3.4 was the pre-roll brief and is superseded where it conflicts.


Impeccable requires the visual world to be chosen **with ZS** on its decision page before any code (`concept-seed --scope world --mode persuade`, then a surface roll). The palette is pinned, so the roll varies structure, type and component language, not colour. What follows is the brief the roll starts from, not the final choice.

### 3.1 Visitor mode and thesis
- **Mode:** Persuade (landing page). `/test` is Experience; `/privacy`, `/legal` and `/about` are Read.
- **Thesis candidate:** *"Your spending has a story, and Warren reads it."* The first viewport shows the mechanism: a day's context (shift length, steps) sits next to a receipt, joined into one nudge. It is not a generic "save money" hero.
- **Memory test:** an hour later, a judge should remember "the app that knows I order takeaway after long, lazy days and tells me where it's cheaper."

### 3.2 Colour strategy: Committed blue
- Blue owns whole regions (30–60% of the page): the hero light field, the pinned story section and the download band are full-bleed blue. White sections alternate as breathing space.
- **Proposed tokens** (final values are set in the world step and checked for contrast):

| Token | Proposed | Role |
|---|---|---|
| `--ink` | `#0A1A3A` | Body text on white, headlines |
| `--blue-700` | `#1238C9` | Primary actions, blue fields (white text on it is AA) |
| `--blue-500` | `#2F6BFF` | Gradients, links on dark |
| `--blue-100` | `#E7EEFF` | Tinted cards, section washes |
| `--white` | `#FFFFFF` | Ground |
| `--mist` | `#F5F7FC` | Alternate ground |
| `--teal` | `#12C9B2` | Accent fill: positive deltas, "saved" chips, chart lines |
| `--lime` | `#C8F35A` | Pop accent: highlight marker behind words, the primary CTA on blue fields, the "best option" badge |

- **Hard rule:** lime and teal are **fills behind ink text**, or text on deep blue. Never lime/teal text on white (it fails contrast).

### 3.3 Typography
- One display face with a point of view plus one workhorse text face, **both with full Latin Extended-A** (Hungarian ő/ű/Ő/Ű). Check every candidate against "Ő Ű ő ű" before choosing.
- Impeccable's overused-faces list is off-limits unless there's a specific reason: Inter as display, DM Sans, Space Grotesk, Plus Jakarta Sans, Outfit, Instrument Sans, IBM Plex and others.
- Self-host through `next/font` so visitors never request fonts from Google at runtime. This matters under GDPR: there is German case law on Google Fonts.
- Tabular numbers (`font-variant-numeric: tabular-nums`) for every HUF amount.

### 3.4 Component language
- Rounded-2xl cards on tinted grounds; hairline 1px borders in a blue-tinted grey; no drop-shadow stacks.
- Pill buttons: primary is solid blue (lime on blue fields); secondary is outlined.
- **UI fragments drawn in code** (HTML/SVG, not images): receipt lines, a step-count sparkline, a nudge card, store price rows, route option chips. They make the page feel like the product and stay sharp at every size.
- Formats: HUF as `6 890 Ft` with a thin space, and Hungarian dates, in both languages.

### 3.5 Direction contract
After the roll, the orchestrator writes THESIS / OWN-WORLD / STORY / FIRST VIEWPORT / FORM / FINISH into the surface brief (`impeccable surface-brief write website/src/app/[locale]/page.tsx …`). Builders and reviewers receive the contract from that brief. **It is never copied into source code or comments.**

---

## 4. Information architecture

### 4.1 Routes (all statically generated per locale)

| Route | Content | Mode |
|---|---|---|
| `/` | Redirects to `/en` or `/hu` (Accept-Language via `proxy.ts`/middleware, defaulting to `/en`) | n/a |
| `/[locale]` | Home: the long scroll page (§4.2) | Persuade |
| `/[locale]/test` | Interactive demo (§7) | Experience |
| `/[locale]/about` | What Warren is, why we built it, team, AI Hackathon 2026 | Read |
| `/[locale]/contact` | Email (mailto), GitHub repo link, response expectations | Read |
| `/[locale]/privacy` | Privacy notice / Adatkezelési tájékoztató (§8) | Read |
| `/[locale]/legal` | Impresszum / legal notice + Apple trademark attribution | Read |
| `not-found` | Branded 404 in both languages | n/a |
| `sitemap.xml`, `robots.txt`, `opengraph-image` | SEO and link previews (OG image generated with `next/og`) | n/a |

**Top bar:** Logo (the official app-tile icon from `public/brand/warren-icon.png` + WARREN wordmark) · About · Test · Download · Contact · EN/HU switch · primary pill "Try the demo". "Download" scrolls to `#download` on the home page; from other pages it goes to `/[locale]#download`.

### 4.2 Home page sequence

| # | Section | Content | Proof shown | Motion |
|---|---|---|---|---|
| 0 | **Nav** | Sticky, translucent white with backdrop blur; compacts after 40 px of scroll; hamburger sheet on mobile | n/a | Height/blur transition; sheet slides down |
| 1 | **Hero** | Two-tone H1, one-line sub, primary "Try the demo" + secondary "Download", reassurance microcopy. The bezel sits right (desktop) or below (mobile) on a blue light field with a soft teal/lime glow | Phone screen: placeholder colour + small app screenshot; 2 floating UI chips beside it (not on it): "2 140 steps" and "−18 400 Ft / month" | Load-in stagger of copy (once); slow CSS drift of the glow; chips float in after copy |
| 2 | **Works with** | Text strip, no logos: NAV eNyugta · Árfigyelő (GVH) · Health Connect · Apple Health · Google Calendar | Real data sources | Fade in |
| 3 | **The story** (signature) | "A Tuesday, through Warren": 4 beats. ① 08:00–18:30 shift (calendar) ② 2 140 steps (health) ③ 19:45 takeaway, 6 890 Ft (receipt) ④ Warren's nudge: "Long, low-step days cost you ~18 400 Ft/month in takeaway. Sunday prep could save most of it." | Each beat is a UI fragment; the phone screen switches to the matching app state | **Desktop:** pinned section; the static phone stays in the middle while beat cards rise and settle on either side, driven by scroll progress, and the screen content cross-fades. **Mobile:** no pinning; beats stack as cards that reveal one by one |
| 4 | **How it works** | 01 Scan a receipt (photo or eNyugta) · 02 Connect health and calendar · 03 Warren spots the pattern · 04 Get a nudge and a cheaper option | Numbered strip | Stagger reveal |
| 5 | **Feature bento** | 6 cards: Receipts · Health link · Pattern insights · Price compare (Árfigyelő) · Deals · Calendar context | A synthetic UI fragment in each card, e.g. "Tejföl 20% 450 g: Lidl 389 Ft vs Spar 549 Ft" | Cards reveal in a staggered wave; subtle hover lift on pointer devices only |
| 6 | **Worth the detour?** | Route options in Uber style: **Fastest / Optimal / Cheapest**, with time, distance and saving. The decision layer in one line: "We won't send you 500 m to save 200 Ft." | 3 option cards plus a tiny map line drawn in SVG | SVG path draws on reveal; the "Optimal" card gets the lime badge |
| 7 | **Privacy band** (blue field) | "Your data stays on your phone." Local storage, no account needed, you choose what to connect, nothing sold | 3 short points | Fade/slide |
| 8 | **Test CTA band** | "See it work in 30 seconds. No sign-up. Runs in your browser." → `/test` | n/a | Button arrow nudge on hover |
| 9 | **FAQ** | 6–8 questions: Is it free? Which stores? Which health apps? Does my data leave my phone? iPhone? What is Árfigyelő? Is this a finished product? (No, it's a hackathon build) | n/a | Accessible accordion (`<details>` or Radix), height animation |
| 10 | **Download** (`#download`, blue field) | Android (APK, or "coming soon" until a build exists), iOS "coming soon", desktop (macOS/Windows/Linux via Flet) "coming soon"; a QR code to the site on desktop screens | Honest status labels | Reveal |
| 11 | **Footer** | Wordmark + one-line tagline; columns Product (Test, Download, About), Company (Contact, GitHub), Legal (Privacy, Legal notice); language switch; "Made for the AI Hackathon 2026" in small text; © 2026 Warren team; Apple trademark line | n/a | None |

**Pacing:** dense sections (Story, Bento) are followed by quiet ones (How it works, Privacy band). One spacing rhythm throughout, with more space above headings than below.

### 4.3 Copy starting points (the content agent polishes these; HU is not a literal translation)

| | EN | HU |
|---|---|---|
| H1 | Your spending has a story. / **Warren reads it.** | A költéseidnek története van. / **A Warren elolvassa.** |
| Sub | Warren connects your receipts to the day you had (steps, workouts, long shifts) and shows you where the same basket is cheaper. | A Warren összeköti a blokkjaidat a napoddal (lépések, edzés, hosszú műszak), és megmutatja, hol olcsóbb ugyanaz a kosár. |
| Primary CTA | Try the demo | Próbáld ki |
| Reassurance | No sign-up. Runs in your browser. | Regisztráció nélkül, a böngésződben fut. |

---

## 5. The phone frame (Apple bezel, static)

### 5.1 What Apple's licence says (researched 2026-12-04; not legal advice)
- The source is developer.apple.com/design/resources → **Product Bezels** (Photoshop + PNG, `.dmg`). The current models listed are iPhone 18, iPhone Duo, iPhone 17 and iPhone 16. Apple asks for the **latest generation** the app supports, so use **iPhone 18**.
- The bezels fall under the App Store Marketing Artwork License, which **ZS must accept personally** when downloading. Agents won't accept it on anyone's behalf.
- The licence covers apps **available on the App Store**. Warren isn't there yet, so the use isn't clearly licensed until it is. ZS accepted this risk for the demo.
- Usage rules the build **must** follow:
  - Use the image **as is**: no tilt, rotation, crop, flip, reflections, added shadows or highlights, cases, or recolouring. Keep correct proportions and a minimum on-screen size of **200 px**.
  - **No animating the device image itself.** It may scroll with the page and sit in a `position: sticky` container (normal layout). It never scales, rotates, parallaxes or fades as an object.
  - The screen must show the app **as it appears when running**. A blank screen is prohibited. A placeholder colour plus a small screenshot is acceptable **during development only**; before the public demo link is shared, put in a full real Warren screenshot.
  - Promotional copy and UI chips go **beside** the device, never on top of it.
  - Use fictional data in screenshots and show a full status bar (signal, Wi-Fi, battery).
  - Put the trademark credit once in the footer/legal area: *"iPhone is a trademark of Apple Inc., registered in the U.S. and other countries."* Don't imply that Apple endorses Warren, and don't use the Apple logo.

### 5.2 Implementation
- `DeviceFrame` component: the bezel PNG on top, with the screen content positioned underneath inside a mask that matches the bezel's screen rect and corner radius (measured from the PNG once and stored as constants).
- The screen content is a slot: a placeholder colour plus an inset `<Image>` screenshot now, and swappable states for the Story section. Swapping the **screen contents** is showing app UI, not animating the device.
- **Mobile:** the phone is sized by height so it is always shown whole (no cropping), at `min(62svh, 420px)` tall and at least 200 px wide.
- **Fallback built in from day one:** `DeviceFrame variant="drawn"`, our own SVG frame, swappable with one prop. If the licence becomes a problem, or ZS later wants the frame itself to move (tilt or parallax), we flip one prop.
- Performance: the bezel PNG is large, so serve it through `next/image` (AVIF/WebP, correct `sizes`). Format conversion and resizing don't change the image's appearance; it stays the same artwork. Mark it `priority` in the hero (it's the likely LCP element).

### 5.3 Asset handling
- ZS downloads `Bezel-iPhone-18.dmg` and copies the chosen colour's PNG to `website/public/device/iphone-18.png`.
- **Open question 7:** committing Apple's artwork to a public repo is redistribution. Options: (a) keep it git-ignored and deploy with the Vercel CLI from ZS's machine; (b) commit it if the repo is private. Decide before the first push.

---

## 6. Motion system

**Principle:** motion explains the story (cause → effect → nudge) and never blocks reading. It's native scroll with **no scroll-jacking or smooth-scroll libraries** (no Lenis): they hurt mobile, accessibility and the UX ZS asked us to protect.

| Primitive | Behaviour | Spec |
|---|---|---|
| `Reveal` | Fades and rises once when 25% visible | opacity 0→1, `y` 24→0 px, 0.6 s, ease `cubic-bezier(0.22, 1, 0.36, 1)`, `once: true` |
| `Stagger` | Children reveal in sequence | 70 ms step, max 6 items (then batch) |
| `ScrollStory` | Pinned scene, progress 0→1 mapped to beats | `useScroll({ target, offset: ["start start", "end end"] })` + `useTransform`; section height `400svh` on desktop; beats cross-fade at 0.25 intervals; **≥ 1024 px only** |
| `DrawPath` | SVG route line draws on reveal | `pathLength` 0→1, 1.2 s |
| `Count` | HUF and step numbers count up once | 0.8 s, tabular numbers, final value in the HTML for no-JS readers |
| Hero glow | Slow ambient drift | Pure CSS `@keyframes` on `transform`, 18 s loop; paused off-screen and under reduced motion |

**Rules**
- Animate only `transform` and `opacity`. No animated `filter: blur`, `box-shadow` or layout properties; blur is expensive on mobile GPUs.
- Use `LazyMotion` + `domAnimation` + `m.*` components to keep Motion's client JS small. Sections are Server Components; only motion leaves are client components.
- **Content is visible by default.** Initial hidden states apply only once JS has hydrated: a `data-motion="ready"` flag on `<html>` set by a tiny inline script, with CSS gating it. If JS fails, the page still reads.
- `prefers-reduced-motion: reduce` turns reveals into simple opacity changes (or none), switches off pinning and parallax, and stops the glow and count-ups. Test with the OS setting on.
- **Mobile:** no pinned scenes; shorter distances (`y` 16 px); `once: true` everywhere; no hover-only affordances.
- **Budget:** 60 fps on a mid-range Android (test on Chrome with 4× CPU throttling); no long tasks over 50 ms caused by animation.

---

## 7. Test: the in-browser demo (`/[locale]/test`)

**Goal:** a judge on a phone gets "aha" in 30 seconds without typing anything.

**Flow (3 steps, one screen each on mobile, side by side on desktop):**
1. **Pick a day:** 3 tappable cards: *Long shift + low steps* · *Gym day* · *Weekend*. Each shows its synthetic context (hours worked, steps, workout).
2. **Pick a receipt:** 3 sample receipts drawn as receipt UI (Lidl, Tesco, a takeaway order) with Hungarian line items and HUF totals. A disabled "Scan your own (in the app)" option states the scope honestly.
3. **See Warren's insight:**
   - Pattern card: "On days like this you spend 2.3× more on takeaway."
   - Nudge card in Warren's voice, never shaming.
   - Price comparison table: the same basket at 3 stores (Árfigyelő-style data), cheapest highlighted in lime.
   - Route options: Fastest / Optimal / Cheapest cards with time, distance and saving; the decision layer explains why "Optimal" wins, or why the detour isn't worth it.
   - "Try another day" resets.

**Engineering**
- Pure client component, with no network calls, cookies or storage. State lives in React (`useReducer`) and is reflected in the URL hash so a state can be shared (`#day=long&receipt=lidl`).
- Data comes from `src/data/demo/` as typed TS modules: days, receipts, stores, prices, routes, and insight rules as **pure functions** (`computeInsight(day, receipt)`) with a handful of unit tests (Vitest).
- Synthetic but plausible: real store names and realistic 2026 HUF prices, with a persistent label "Demo data. Prices are illustrative." in both languages.
- Accessibility: options are radio groups (keyboard and screen reader friendly); results are announced with `aria-live="polite"`.
- If the team later wants a real backend (OCR upload), it becomes a Vercel Function. That's out of scope now because it changes the privacy notice.

---

## 8. Legal pages (EU / GDPR / Hungary)

Written by the legal/content agent, reviewed by the orchestrator, and **flagged to ZS as "not legal advice; have a human check before real launch."**

### 8.1 Privacy notice: `/privacy` (EN) and `/hu/privacy` (Adatkezelési tájékoztató)
Structured to GDPR Art. 13 and the Hungarian Infotv. (2011. évi CXII. törvény):
1. **Controller:** Warren team (AI Hackathon 2026). Contact email and name are **open items 1–2**; until supplied, the agent writes a visible `[TODO]` that blocks deploy.
2. **Scope:** this website. One short section on the Warren app preview: data is processed on the device; health data is special-category (Art. 9) and only used with explicit consent (Art. 9(2)(a)); the app will get its own notice before release.
3. **Processing on the website:**
   - **Hosting logs** (IP address, user agent, timestamps, requested URL) by Vercel. Legal basis: legitimate interest (Art. 6(1)(f)) in secure operation. Retention follows Vercel's log retention. Processor: Vercel Inc. (USA); transfer basis: EU–US Data Privacy Framework and SCCs.
   - **Emails you send us:** basis Art. 6(1)(f) (answering you); deleted within 12 months or when the hackathon project ends.
   - **Test demo:** runs entirely in your browser; nothing is sent or stored.
   - **No cookies or similar storage.** So no consent banner is needed under ePrivacy Art. 5(3) and the Hungarian Eht. (2003. évi C. törvény) 155. § (4). If analytics are ever added, use cookieless Vercel Web Analytics, update the notice and re-check this point.
   - **Fonts are self-hosted:** no third-party requests.
4. **Your rights** (Art. 15–22): access, rectification, erasure, restriction, portability, objection; how to exercise them (email); 1-month response time.
5. **Remedies:** complaint to **NAIH** (Nemzeti Adatvédelmi és Információszabadság Hatóság; the agent verifies its current address, phone and website at naih.hu), or court action (Hungarian *törvényszék*), as guaranteed by Art. 77–79 and Infotv.
6. **Changes to the notice**, effective date and version.

### 8.2 Legal notice: `/legal` (Impresszum)
Operator, contact email, hosting provider (Vercel Inc., address), statement that this is a non-commercial hackathon project, the Apple trademark attribution, and other marks (Árfigyelő and NAV are named as data sources; no endorsement implied).

### 8.3 Other compliance details
- `lang` attribute per locale; `hreflang` alternates in metadata.
- Hungarian text uses proper Hungarian typography: „…” quotes, thin-space thousands separators, `Ft`.
- Footer links to Privacy and Legal on every page.

---

## 9. Technical architecture

```
website/
├── package.json             # next, react, motion, tailwindcss v4, typescript, vitest, eslint
├── next.config.ts           # images: AVIF/WebP; headers (security, see below)
├── proxy.ts                 # "/" → /en or /hu via Accept-Language (or middleware.ts on older Next)
├── public/
│   ├── device/iphone-18.png # Apple bezel (supplied by ZS; see §5.3)
│   ├── screens/             # app screenshots (supplied by team)
│   └── favicon / icons
└── src/
    ├── app/
    │   ├── layout.tsx                 # html/body, fonts, motion-ready script
    │   ├── globals.css                # Tailwind v4 @theme tokens (§3.2)
    │   ├── sitemap.ts, robots.ts, not-found.tsx
    │   └── [locale]/
    │       ├── layout.tsx             # Nav + Footer, generateStaticParams(en, hu), metadata + hreflang
    │       ├── page.tsx               # Home: composes components/home/*
    │       ├── opengraph-image.tsx
    │       ├── test/page.tsx
    │       ├── about/page.tsx, contact/page.tsx
    │       └── privacy/page.tsx, legal/page.tsx
    ├── i18n/
    │   ├── config.ts                  # locales, default, formatters (HUF, dates)
    │   ├── en.ts                      # source dictionary (typed)
    │   └── hu.ts                      # `satisfies Dictionary`, so a missing key fails the build
    ├── components/
    │   ├── shell/       Nav, MobileMenu, Footer, LocaleSwitch, Container, Button, Section
    │   ├── device/      DeviceFrame (variant: "apple" | "drawn"), ScreenPlaceholder
    │   ├── motion/      MotionProvider (LazyMotion), Reveal, Stagger, ScrollStory, DrawPath, Count
    │   ├── fragments/   ReceiptCard, StepsSpark, NudgeCard, PriceRow, RouteOption, ShiftBar
    │   ├── home/        Hero, WorksWith, Story, HowItWorks, Bento, Routes, PrivacyBand, TestCta, Faq, Download
    │   └── demo/        DemoShell, DayPicker, ReceiptPicker, InsightPanel
    ├── content/legal/   privacy.en.tsx, privacy.hu.tsx, legal.en.tsx, legal.hu.tsx
    ├── data/demo/       days.ts, receipts.ts, stores.ts, routes.ts, insight.ts (+ insight.test.ts)
    └── lib/             motion.ts (easings, durations), format.ts (HUF, dates)
```

- **No i18n library:** two locales and typed dictionaries are enough, and that means fewer dependencies and less client JS.
- **Server Components by default.** Client components only for motion leaves, nav sheet, FAQ and the demo.
- **Security headers** via `next.config.ts`: CSP (self plus inline-script hash for the motion flag), `Referrer-Policy: strict-origin-when-cross-origin`, `X-Content-Type-Options`, `Permissions-Policy` (camera/mic/geolocation off).
- **SEO:** per-locale title and description, OG image, canonical, hreflang, sitemap.

### 9.1 Quality budgets (the QA agent checks these)

| Metric | Target |
|---|---|
| Lighthouse (mobile) Performance / A11y / Best Practices / SEO | ≥ 95 / 100 / 100 / 100 |
| LCP (Moto G-class device, 4G) | < 2.0 s |
| CLS | < 0.05 |
| INP | < 150 ms |
| Client JS (gzip) | Framework baseline is ~187 KB (Next 16 + React 19, measured on /about); **page-specific JS ≤ 30 KB** on top of it (home measured ~12 KB). The original 120 KB total was unreachable with this stack. |
| Contrast | WCAG 2.2 AA everywhere |
| Breakpoints checked | 360, 390, 768, 1024, 1280, 1440, 1920 px |

---

## 10. Phases

| Phase | What | Who | Exit check |
|---|---|---|---|
| **0. Plan** (done) | PRODUCT.md, this plan, agent roster | Orchestrator | ZS approves the plan |
| **1. World** | Impeccable world roll with ZS (decision page); lock fonts and final tokens; write the direction contract into the surface brief | Orchestrator + ZS | Contract has all 6 blocks |
| **2. Foundation** | Scaffold Next app, Tailwind, Motion, Vitest, ESLint, i18n skeleton, routes as stubs | `warren-web-scaffold` | `npm run build` passes, all routes 200 in both locales |
| **3. Build** (parallel) | 3a Shell + tokens + DeviceFrame + fragments · 3b Legal + About/Contact + HU copy · 3c Test demo | `warren-web-shell` ‖ `warren-web-content` ‖ `warren-web-demo` | Each agent's own checks (in its definition) |
| **4. Signature** | Home sections + motion system + ScrollStory | `warren-web-motion` (after 3a) | Home renders fully; reduced-motion path works |
| **5. Review** | Detector + audit (perf, a11y, responsive, i18n parity) → fixes → finish review (fresh context) → DESIGN.md | `warren-web-qa`, then `warren-web-finish-reviewer`; orchestrator fixes | Reviewer disposition **ship**; budgets in §9.1 met |
| **6. Preview** | `vercel` CLI preview deploy from ZS's machine (private URL), check on real phones | ZS + orchestrator | ZS says "adequate" |
| **7. Publish** | Fill open items, push to `matebau/warren` with change-log + trailers, connect Vercel production | Orchestrator | Public URL works; QR code for the pitch |

---

## 11. Agent roster and execution waves

Definitions live in `.claude/agents/warren-web-*.md`. Each has its model, effort, tools, **the files it owns** and its done-checks. Every agent reads this plan, PRODUCT.md and the surface brief, and touches only its own files.

| Agent | Model | Effort | Why this size | Owns |
|---|---|---|---|---|
| **Orchestrator** (main session) | `claude-opus-5-5` | high | Planning, Impeccable world decisions with ZS, integration, review, commits (ZS's convention) | PLAN.md, surface brief, `globals.css` tokens (after Phase 1), merges |
| `warren-web-scaffold` | `claude-haiku-5-5` | medium | Mechanical setup from a precise spec | `package.json`, configs, `proxy.ts`, route stubs, `i18n/config.ts` |
| `warren-web-shell` | `claude-sonnet-5-5` | medium | Standard UI components from a fixed design contract | `components/shell`, `components/device`, `components/fragments` (incl. `Rosette`), `lib/guilloche.ts`, `app/[locale]/layout.tsx` |
| `warren-web-motion` | `claude-opus-5-5` | high | The signature scroll experience: choreography, performance, reduced-motion fallbacks and the Apple licence constraints. Quality-critical and easy to get wrong | `components/motion`, `components/home`, `app/[locale]/page.tsx`, `lib/motion.ts` |
| `warren-web-demo` | `claude-sonnet-5-5` | medium | Self-contained interactive feature with pure logic and tests | `components/demo`, `data/demo`, `app/[locale]/test` |
| `warren-web-content` | `claude-opus-5-5` | high | GDPR/Hungarian-law accuracy and natural Hungarian copy; mistakes here are costly | `content/legal`, `app/[locale]/{privacy,legal,about,contact}`, `i18n/en.ts`, `i18n/hu.ts` |
| `warren-web-qa` | `claude-sonnet-5-5` | medium | Runs tools and reports; fixes only mechanical issues | Report at `.impeccable/review/qa.md`; trivial fixes only |
| `warren-web-finish-reviewer` | `claude-opus-5-5` | high | Impeccable finish review in a fresh context (the shipped reviewer agent isn't installed, so it follows `reference/degraded/finish-reviewer.md`) | Read-only; returns a disposition |

**Waves (at most 3 agents at once):**
```
Wave A  Orchestrator: Phase 1 world roll with ZS   ‖  warren-web-scaffold        (done)
Wave B  warren-web-shell  ‖  warren-web-content
Wave C  warren-web-motion  ‖  warren-web-demo     (both need shell's DeviceFrame, fragments and Rosette)
Wave D  warren-web-qa → orchestrator fixes → warren-web-finish-reviewer → DESIGN.md
```
6 coding runs plus 1 review, which matches AGENTS.md §3 ("2–5 per task, never ~20"; this is 3 waves of 1–3).

**Shared-file rule:** `i18n/en.ts` and `hu.ts` belong to the content agent. Other agents add keys only in their **own namespace file** (`i18n/en/home.ts`, `demo.ts`, …) that the dictionaries import, so parallel agents never edit the same file.

---

## 12. Git, deploy and attribution

- **Nothing in `website/`, `PRODUCT.md` or `.claude/agents/` is committed** until ZS approves (memory rule: stage files explicitly; `docs/ARCHITECTURE.md` also stays local).
- On approval: one feature branch `zs/website`, commits with the AGENTS.md trailers (`Team-Member: ZS`, `Orchestrator`, `Subagents` with the models and efforts that **actually ran**), and a change-log entry `docs/changes/YYYY-MM-DD-zs-website.md` with the steps table.
- **Vercel:** ZS creates or links the Vercel account (agents don't create accounts or accept terms). Project root directory is `website/`, framework Next.js. Preview deploys via the `vercel` CLI before any push. Production comes from `main` once the team agrees; if the repo is under the `matebau` account, M may need to authorise the Vercel GitHub app.
- Run `vercel` through `npx vercel` (no global install needed).

## 13. Risks

| Risk | Mitigation |
|---|---|
| Apple bezel licence (app not on App Store, placeholder screen) | Static use, rules in §5.1, real screenshot before public sharing, one-prop switch to the drawn frame |
| Scroll scene janky on low-end phones | No pinning under 1024 px, transform/opacity only, throttled-CPU testing |
| Hungarian copy sounds machine-translated | The content agent writes HU natively; a teammate reads it before launch |
| Legal text wrong | Structured to GDPR Art. 13; explicit "not legal advice"; human check before launch |
| Invented claims (savings, users) | PRODUCT.md "Evidence" rules; all numbers labelled synthetic |
| Parallel agents colliding | File ownership per agent; namespaced dictionaries |
