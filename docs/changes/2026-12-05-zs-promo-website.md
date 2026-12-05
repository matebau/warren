# Promo website (Next.js, EN/HU, in-browser demo)

- **Team member:** ZS
- **Date:** 2026-12-05
- **Commit(s):** see git log for this file
- **Orchestrator:** claude-opus-5-5, effort high

## What and why
A promo site for Warren to show at the AI Hackathon 2026 and deploy on Vercel. It lives in `website/` (Next.js 16.5 App Router, React 19, Tailwind CSS 4, Motion, Vitest), in English and Hungarian. It has the home page with scroll reveals, About, Contact, a GDPR/Hungary-compliant privacy notice and legal notice, and an in-browser Test demo with synthetic data. Website markup is the agreed non-Python exception (AGENTS.md §0). The visual world is "Security Print", chosen by ZS with the Impeccable design skill; `website/DESIGN.md` records the system.

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Plan, PRODUCT.md, agent roster | Orchestrator | claude-opus-5-5 | high |
| 2 | Scaffold (Next 16.5, React 19.3, Tailwind 4.3, Motion 15, Vitest 5) | Subagent "warren-web-scaffold" (general-purpose + definition file) | claude-haiku-5-5 | medium |
| 3 | Impeccable direction roll + decision page | Orchestrator | claude-opus-5-5 | high |
| 4 | ZS chose Security Print; direction contract (surface brief), tokens, Archivo font | Orchestrator | claude-opus-5-5 | high |
| 5 | Legal pages, About/Contact, HU copy (Wave B) | Subagent "warren-web-content" (general-purpose + definition file) | claude-opus-5-5 | high |
| 6 | Shell, DeviceFrame, fragments, guilloché (Wave B) | Subagent "warren-web-shell" (general-purpose + definition file) | claude-sonnet-5-5 | medium |
| 7 | Logo: cropped tile, favicon/icon/apple-icon, public/brand; README logo pushed (aa77bed) | Orchestrator | claude-opus-5-5 | high |
| 9 | Test demo (Wave C) | Subagent "warren-web-demo" (general-purpose + definition file) | claude-sonnet-5-5 | medium |
| 10 | HU legal pages → formal "Ön" (ZS decision) | Subagent "warren-web-content" (resumed) | claude-opus-5-5 | high |
| 11 | Home page, motion system, dense engraving rosette (Wave C) | Subagent "warren-web-motion" (general-purpose + definition file) | claude-opus-5-5 | high |
| 12 | Integration: demo rosette switched to the shared dense engraving; JS budget corrected in PLAN §9.1 | Orchestrator | claude-opus-5-5 | high |
| 13 | QA audit (Wave D) | Subagent "warren-web-qa" (general-purpose + definition file) | claude-sonnet-5-5 | medium |
| 14 | QA fixes: demo rosette clip, H1 LCP (transform-only entrance), 360px bento overflow, phone ≥200px, SITE_ORIGIN from Vercel env, production CSP + X-Frame-Options | Orchestrator | claude-opus-5-5 | high |
| 15 | QA fixes: legal/about/contact styling, 404, x-default, no-JS menu + /test notice, aria-modal | Subagent "warren-web-shell" (resumed) | claude-sonnet-5-5 | medium |
| 16 | Global 404 (experimental.globalNotFound, own <html lang>), privacy link ≥24px, About meta title, locale switch name (WCAG 2.5.3), shell-preview deleted; clean rebuild + recheck | Orchestrator | claude-opus-5-5 | high |
| 17 | Finish review (fresh context, Impeccable degraded/finish-reviewer.md) | Subagent "warren-web-finish-reviewer" (general-purpose + definition file) | claude-opus-5-5 | high |
| 18 | Finish-review fix #3: localized 404 via [locale]/[...missing] tried and reverted (Next 16.5 serves a client-only error shell for notFound() under the [locale] root layout); global 404 keeps SSR, gains the wordmark | Orchestrator | claude-opus-5-5 | high |
| 19 | Finish-review fixes, home: corner rosettes, microtext dividers, eyebrows, sample date → Tue 1 Dec, story rosette under text, EN decimal point; mobile beat rosettes | Subagent "warren-web-motion" (general-purpose + definition file) | claude-opus-5-5 | high |
| 20 | Finish-review fixes, demo: default receipt, sticky rosette + pickers, mobile rosette strip, route dedupe | Subagent "warren-web-demo" (general-purpose + definition file) | claude-sonnet-5-5 | medium |
| 21 | Clean rebuild + recheck after steps 18–20 | Orchestrator | claude-opus-5-5 | high |
| 22 | Finish re-review (fresh context) | Subagent "warren-web-finish-reviewer" (general-purpose + definition file) | claude-opus-5-5 | high |
| 23 | DESIGN.md (Impeccable documenter) | Subagent "documenter" (general-purpose + degraded/documenter.md) | claude-sonnet-5-5 | high |
| 24 | HU strings: non-breaking hyphen (U+2011) in number suffixes (Ft‑tal, 2026‑ra, 08:00‑tól) | Orchestrator | claude-opus-5-5 | high |
| 25 | Demo re-review fixes: solid sticky panel + day switch, receipt dates follow selected day, HU breaks | Subagent "warren-web-demo" (resumed) | claude-sonnet-5-5 | medium |
| 26 | Final clean rebuild + recheck | Orchestrator | claude-opus-5-5 | high |
| 27 | ZS data filled: contact email, address 1000 Budapest, Gmail (Google Ireland Ltd + DPF, checked on Google’s pages), download rows → GitHub repo, bezel PNG git-ignored (public repo) | Orchestrator | claude-opus-5-5 | high |
| 28 | Controller/operator named "The Warren team" / "A Warren csapat" (ZS); no TODO markers left on legal pages | Orchestrator | claude-opus-5-5 | high |
| 29 | Address set to Create26 coworking, Király utca 26, 1061 Budapest (ZS; address checked against public listings) | Orchestrator | claude-opus-5-5 | high |
| 30 | Verify Google/Gmail facts for the privacy notice | Subagent "web-fetch" | per agent definition (not recorded) | — |

## Notes for other agents
- Run it: `cd website && npm install && npm run dev` (checks: `npm run typecheck`, `npm run lint`, `npx vitest run`, `npm run build`).
- Plan and agent roster: `website/PLAN.md`, `.claude/agents/warren-web-*.md`. Design system: `website/DESIGN.md` (+ `website/.impeccable/design.json`). Product record: `PRODUCT.md`.
- Strings live in `website/src/i18n/{en,hu}/`. Hungarian uses informal "te" except the legal pages, which use formal "Ön".
- Contact email, operator ("The Warren team") and address (c/o Create26, Király utca 26, 1061 Budapest) are in `website/src/lib/site.ts`; the legal texts are in `website/src/content/legal/`.
- Download rows link to this GitHub repo until real builds exist; change them in `website/src/components/home/Download.tsx`.
- The repo is public, so Apple's iPhone bezel PNG (`website/public/device/iphone-18.png`) is git-ignored; without it the site draws its own phone frame.
- Next 16.5 can't server-render a localized 404 under the `app/[locale]` root layout (notFound() gives a client-only error shell), so unmatched URLs use the bilingual `app/global-not-found.tsx` (experimental.globalNotFound). Don't retry the catch-all route.
- Not yet tested: Safari, real phones, screen readers. Vercel deploy not done yet (ZS creates the account).
- Local-only, deliberately not pushed: `docs/ARCHITECTURE.md`, `.impeccable/` (design review artifacts), the Impeccable skill itself.
