---
name: mobile-layout-audit
description: >-
  Use this skill whenever designing, updating, or auditing Warren's Flet UI
  views for Phone Mode (412x860) to prevent squished columns, vertical
  letter-by-letter text wrapping, and clipped badges.
---

# Mobile Layout Audit Runbook (`412x860` Phone Mode)

Follow these strict layout rules for every view in `Attila/user_interface/` when `state.is_phone` is `True`:

## 1. Strictly Single-Column Content Cards
- **Never** place two major cards, lists, forms, or panels side-by-side in an `ft.Row` in Phone Mode.
- Always stack major sections vertically inside `ft.Column` at full available width (~`380px` inner width after `16px` horizontal padding).
- The only allowed 2-up `ft.Row` in Phone Mode is a compact KPI pair (short label + single number like `8,340` or `52k Ft`) where each cell has `expand=True` and concise 1-line labels.

## 2. Zero Vertical-Spaghetti Text Wrapping
- Whenever a `ft.Row` contains a `ft.Text` (event title, merchant name, subtitle, nudge) next to a time stamp, icon, or badge:
  - Set `expand=True` on the `ft.Text` (or its parent `ft.Column`) so it receives all remaining horizontal width instead of collapsing to 1–2 characters wide!
  - Prefer putting time + badge on a clean compact header row *above* the title on narrow phones, with the full-width title on its own line below.

## 3. Wrap-Safe Chips, Filters & Badges
- Every group of filter pills, week buttons, starter chips, or status badges MUST use `ft.Row(wrap=True, spacing=6, run_spacing=6)`.
- Keep badge text concise (e.g. `FREE SLOT`, `FREE PIZZA`, `BUSY STRETCH`) so no pill ever overflows or clips past the right border of a `412px` screen.

## 4. Clean Inputs & Action Buttons
- Never squeeze a `ft.TextField` and a wide `ft.Button` together if it shrinks the input below ~`220px`; use a compact icon send button (`ft.IconButton`) or stack the submit button full-width underneath.

## 5. Verification
- Run the automated Phone Layout Linter inside `Attila/tests/test_user_interface.py` after promotion (`<= 300s` limit).
- Confirm zero nested folders (`views/views/`, `adapters/adapters/`) exist in `Attila/user_interface/`.
