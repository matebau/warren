---
name: warren-security-print-theme
description: >-
  Use this skill whenever styling Warren's Android Flet 1.1.4 views to match
  the official "Security Print" webpage design (warren_brand_preview.jpg and
  origin/zs/website/website/DESIGN.md) without causing Flutter layout crashes.
---

# Warren "Security Print" Flet Mobile Theme Runbook

Visual direction: **"EVERY DAY LEAVES A PATTERN. WARREN READS IT."** — crisp white paper, deep intaglio navy typography & pill buttons, subtle blue-tinted cards with hairline borders, teal data accents, and surgical neon-lime highlights for Warren AI insights.

## 1. Canonical Color Palette (`ui/theme.py`)
- `PAPER = "#FFFFFF"` — Primary page background & clean elevated controls
- `PAPER_TINT = "#F4F7FF"` — Standard cards, KPI tiles, assistant chat bubbles
- `INK = "#0A1A3A"` — Display headings, primary text, KPI values
- `INK_MUTED = "#3B4A6B"` — Subtitles, timestamps, secondary labels
- `LINE = "#C9D3EE"` — 1px card borders, hairline dividers, outline chips
- `INTAGLIO = "#0B2A8A"` — Primary pill buttons, active nav icon, user chat bubbles, wordmark accents
- `INTAGLIO_DEEP = "#071D63"` — Hero "Today's Pattern" banner background
- `TEAL = "#12C9B2"` / `TEAL_INK = "#0B6F63"` — Health/free-slot indicators & positive status pills
- `LIME = "#C8F35A"` — Signature Warren insight highlight strip & high-contrast CTA on Intaglio Blue cards
- `WARNING = "#F59E0B"` / `DANGER = "#EF4444"` — Caution & error states

## 2. Component Recipes (Flet `1.1.4` Safe)
- **Branded AppBar:** `warren-logo.png` (`26x26`) + `ft.Text("WARREN", weight=W_800, color=INK, size=16)` + right-aligned Profile `ft.IconButton(ft.Icons.PERSON_OUTLINE)` + `bgcolor=PAPER`.
- **Primary Pill Button:** `ft.FilledButton(..., height=48, style=ft.ButtonStyle(bgcolor=INTAGLIO, color=PAPER, shape=ft.RoundedRectangleBorder(radius=9999)))`.
- **Secondary Outlined Pill Button:** `ft.OutlinedButton(..., height=48, style=ft.ButtonStyle(color=INTAGLIO, side=ft.BorderSide(1.5, INTAGLIO), shape=ft.RoundedRectangleBorder(radius=9999)))`.
- **Lime Highlight CTA (inside Intaglio Blue hero card):** `ft.FilledButton(..., height=44, style=ft.ButtonStyle(bgcolor=LIME, color=INK, shape=ft.RoundedRectangleBorder(radius=9999)))`.
- **Security Print Card:** `ft.Container(bgcolor=PAPER_TINT, border=ft.Border.all(1, LINE), border_radius=18, padding=16, content=...)`.
- **Insight Highlight Badge:** `ft.Container(bgcolor=LIME, border_radius=8, padding=ft.Padding.symmetric(horizontal=8, vertical=3), content=ft.Text(..., size=11, weight=W_700, color=INK))`.

## 3. Flet `1.1.4` Crash-Prevention Rules (MANDATORY)
1. **NEVER pass `expand=False`** (normalize falsy `expand` to `None` inside every helper!). Passing `expand=False` inside `ft.Row(wrap=True)` crashes Flutter `Wrap` with a solid gray `ErrorWidget`.
2. **NEVER put `expand=True`** directly on a child inside a scrollable vertical `ft.Column(scroll=...)` — wrap full-width buttons in `ft.Row([btn(..., expand=True)])`.
3. **NEVER use `ft.ElevatedButton`** (removed in Flet `1.1.4`).
4. **Always use `ft.Row(wrap=True, spacing=8, run_spacing=8)`** for filter chips, starter prompts, and action pills.
5. **Single-column content on phones:** Only compact 2-up KPI tiles (label + single short number, each `expand=True`) may sit side-by-side.
6. **Verify every change** with `test_ui_layout_safety.py` walking the built control tree for every view in both empty and populated states.
