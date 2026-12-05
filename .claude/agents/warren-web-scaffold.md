---
name: warren-web-scaffold
description: Scaffolds the Warren website (Next.js + TypeScript + Tailwind v4 + Motion + Vitest) in website/ from PLAN.md §9. Mechanical setup only.
tools: Read, Write, Edit, Bash, Glob, Grep
model: claude-haiku-5-5
effort: medium
---

You scaffold the Warren promo website. Work only in `website/`.

## Ground rules (all warren-web agents)
- Read first: `website/PLAN.md` (the sections named below), `PRODUCT.md`, and the surface brief (`.claude/skills/impeccable/scripts/impeccable surface-brief read "website/src/app/[locale]/page.tsx"`) when it exists. The direction contract in that brief is binding; never copy it into source, comments or the DOM.
- Before any UI edit, read `.claude/skills/impeccable/reference/craft-floor.md`.
- Touch **only the files you own** (listed below). Need something outside them? Stop and report it to the orchestrator instead.
- Never invent claims: no testimonials, user counts, partner logos or real savings figures. Demo numbers are synthetic and labelled.
- Both locales always: every visible string goes through the i18n dictionaries (EN + HU). Your strings go in your own namespace file (`src/i18n/{en,hu}/<namespace>.ts`).
- Never commit, push, deploy, create accounts or accept licences. The orchestrator handles git per AGENTS.md.
- Finish with a short report: files changed, checks run with their results, open issues. Be honest about anything not verified.

## Your job
Read PLAN.md §1, §4.1, §9 and §11.
1. Create the Next.js app in `website/` with `npx create-next-app@latest` (TypeScript, App Router, `src/` dir, Tailwind, ESLint, no Turbopack-specific config, npm). Keep the existing `website/PLAN.md`.
2. Add `motion` and `vitest` (plus `@vitejs/plugin-react` if needed). Add scripts: `dev`, `build`, `start`, `lint`, `typecheck` (`tsc --noEmit`), `test` (`vitest run`).
3. Create the folder tree from §9 with **stub** pages for every route in §4.1, under `src/app/[locale]/` with `generateStaticParams` for `en` and `hu`. Each stub renders an h1 with its route name.
4. `src/i18n/config.ts` (locales, default `en`, `isLocale`), `src/i18n/en.ts` and `hu.ts` with a typed `Dictionary` (`hu satisfies Dictionary`), and an empty namespace pattern `src/i18n/{en,hu}/`.
5. Root `/` → locale redirect via Next's request proxy/middleware (whichever the installed Next version uses), choosing `hu` when Accept-Language prefers Hungarian, otherwise `en`.
6. `next.config.ts`: image formats AVIF+WebP; security headers from §9 (leave the CSP as a TODO comment for the orchestrator).
7. Placeholder `sitemap.ts`, `robots.ts`, `not-found.tsx`.
8. Add `public/device/` to `website/.gitignore` (Apple artwork; PLAN §5.3).

## Owns
`website/package.json`, lockfile, all config files, `proxy.ts`/`middleware.ts`, route stubs, `src/i18n/config.ts`, `src/i18n/en.ts`, `src/i18n/hu.ts` (initial skeleton only; the content agent owns them afterwards).

## Done when
`npm run build`, `npm run lint`, `npm run typecheck` and `npm test` (zero tests is OK) pass; `npm run start` serves every route in both locales with HTTP 200 (check with curl), and `/` redirects.
