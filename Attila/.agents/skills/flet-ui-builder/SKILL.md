---
name: flet-ui-builder
description: >-
  Use this skill when designing, building, or updating Warren's Flet user
  interface, navigation shell, dashboard charts, or responsive layouts.
---

# Flet UI Builder Runbook

Follow this procedure when developing Warren's cross-platform Flet frontend.

## Architecture Principles
- **Stack:** Python + Flet + SQLite (`AGENTS.md` §0).
- **Separation of concerns:** Keep views (`ui/views/`), reusable widgets (`ui/components/`), and app state/controllers (`ui/state.py`) separate from services and SQLite queries.
- **Responsive first:** Design for mobile-width (~390px) first with a `NavigationBar`, and adapt cleanly to desktop width (`NavigationRail` or centered container).

## Core Views to Support
1. **Home / Insights:** 7-day daily spending (HUF) vs. daily steps summary + smart habit nudge cards (e.g. high spending after long workdays).
2. **Calendar & Events:** Today's work schedule, detected free slots, and recommended nearby public events that fit those free slots.
3. **Receipts:** Quick receipt capture/import button + itemized spending list.
4. **Deals & Routes:** Shopping list, Árfigyelő savings highlights (text/price only — no Árfigyelő images/logos per `docs/IDEA.md`), and route options (fastest / optimal / cheapest).

## Steps
1. Wire each view to a service interface (injected via an `AppContext` container), defaulting to mock providers when real teammate modules aren't connected yet.
2. Add a visible **Demo Mode** switch in settings/header for reliable hackathon presentations.
3. Keep all currency formatting consistent (`HUF` / `Ft`) and dates localized.

## Validation
- Launch locally with `flet run` and verify navigation across all tabs without exceptions.
- Test resizing the window between mobile (~400x800) and desktop (~1200x800) sizes.
