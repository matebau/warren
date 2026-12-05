# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

(This record serves the promo website, the only Impeccable surface so far. The Warren apps themselves are Python + Flet; see AGENTS.md.)

## Stack

Next.js (App Router) + TypeScript + Tailwind CSS + Motion (formerly Framer Motion), deployed on Vercel. Chosen by ZS on 2026-12-04. Lives in `website/`. This is the agreed non-Python exception for website markup (AGENTS.md §0).

## Users

- **Hackathon judges and attendees** (primary for the demo): they open the link on a phone or laptop during or after the pitch, with a minute or two of attention. They need to understand what Warren does, see it working, and believe it is real.
- **Hungarian everyday shoppers** (the product's real audience): people who shop at Aldi, Lidl, Tesco, Spar and Penny, use a health app, and want to spend less without budgeting spreadsheets. They arrive curious and skeptical of finance apps.
- **Teammates' agents and future contributors** read the site's source. It must stay simple to extend.

## Product Purpose

Warren is a personal finance app that links spending to real-life and health habits. It reads Hungarian receipts (photo OCR or NAV eNyugta) and health-app data (steps, workouts), notices patterns such as "after long, low-step workdays you spend more on takeaway", and nudges the user towards cheaper or healthier choices. It compares receipt items against Árfigyelő (GVH's official price monitor) and suggests worthwhile cheaper stores with fastest / optimal / cheapest shopping routes.

The website promotes Warren, explains it in seconds, lets visitors try it in the browser (Test), and points to downloads. Success means a judge can describe Warren's mechanism after one scroll, and the demo works on their phone.

## Positioning

Other budgeting apps categorise transactions. Warren connects money to the day you had: health and work-schedule context explain the spending, and Hungarian official price data turns the insight into a concrete cheaper action. The receipt + health + Árfigyelő combination is specific to Warren and to Hungary.

## Operating Context

- Shown live during the AI Hackathon 2026 pitch; the demo platform for the app is Android (Health Connect).
- Visitors mostly arrive on mobile via a shared link or QR code.
- Hungarian context: HUF prices, Hungarian store names, eNyugta, Árfigyelő, and Hungarian characters (ő, ű) everywhere.

## Capabilities and Constraints

- Planned app capabilities (from docs/IDEA.md): receipt import (photo, eNyugta), Health Connect / Apple Health steps and workouts, pattern detection and nudges, Árfigyelő price comparison, deal finder, shopping-route options, Google Calendar work schedule, public events (stretch).
- The app is a hackathon build: not on the App Store or Google Play yet. Download links are placeholders until a build exists.
- Data stays on the device (SQLite). No server-side user data yet.
- The website collects no personal data: no accounts, no contact form (mailto only), no tracking cookies.
- **Settled (ZS, 2026-12-05):** contact email warrendemomate@gmail.com (Gmail); address c/o Create26 coworking, Király utca 26, 1061 Budapest; no custom domain (Vercel URL); download rows point to the GitHub repo until builds exist; the repo is public, so the Apple bezel PNG stays out of git.
- Controller named as "The Warren team" / "A Warren csapat" for now (ZS, 2026-12-05).
- **Open:** final download targets.

## Brand Commitments

- Name: **Warren**.
- **Logo (ZS, 2026-12-04):** a rounded-square app tile in bright blue gradient (#48D0FD → #014AF2 → #0239EA) with an overlapping light-cyan "W". Files: `docs/assets/warren-logo.png` (512 px, transparent), `docs/assets/warren-logo-source.webp` (original); website copies in `website/public/brand/` and `website/src/app/{icon,apple-icon}.png`, `favicon.ico`. Use as is: no recolouring, cropping, outlines or shadows. The logo's bright blue is a brand mark, not a site token.
- Palette pinned by ZS: blue and white as the main colours, with lime/teal accents for pop and contrast.
- Device imagery: ZS chose Apple's official iPhone product bezel, used static and unaltered (see website/PLAN.md §5 for licence constraints).
- Footer line: "Made for the AI Hackathon 2026".
- Voice: clear, friendly and concrete; numbers in HUF; never preachy about health.
- Hungarian register (ZS, 2026-12-04): informal "te" across the site; formal "Ön" on the legal pages (privacy notice, legal notice/impresszum).

## Evidence on Hand

- No real users, testimonials, press, store partnerships or savings figures exist. Do not invent them.
- Demonstration data must be synthetic and labelled as such (the Test demo, phone screen content).
- App screenshots: none yet. The phone screen is a placeholder colour with a small app screenshot to be supplied by the team.

## Product Principles

1. Show the mechanism, not adjectives: every claim on the site should be demonstrated by a UI fragment or the demo.
2. Privacy is a feature: health and receipt data are sensitive, and the site itself models that by collecting nothing.
3. Hungarian-first specifics (HUF, local stores, Árfigyelő) beat generic fintech language.
4. Nudge, don't nag: the tone is supportive, never shaming.

## Accessibility & Inclusion

- WCAG 2.2 AA: contrast, keyboard navigation, visible focus, alt text.
- `prefers-reduced-motion` fully respected: every scroll effect has a static equivalent.
- Bilingual: English and Hungarian, with the language switch in the top bar and `lang` attributes set correctly.
