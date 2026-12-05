"""Chart generator for Warren (Flet 1.1.4 compatible, v004).

Provides crisp 2x supersampled Pillow PNG charts (``build_*_png``) for Flet
``ft.Image(src=png_bytes, fit=ft.BoxFit.CONTAIN)`` alongside backward-compatible
pure-Python SVG builders (``build_*_svg``). Zero external CDNs or network calls.
"""

from __future__ import annotations

import hashlib
import io
import math
import re
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Sequence

from PIL import Image, ImageDraw, ImageFont

from Attila.shared.models import DealRecommendation

from .adapters import MatchedPublicEvent
from .state import DayRecord, compute_daily_savings_series
from .theme import WarrenTheme

_CHART_CACHE_DIR = Path(tempfile.gettempdir()) / "warren_charts"


def write_chart_png_file(png_bytes: bytes, prefix: str = "chart") -> str:
    """Persist PNG bytes to a local temp cache file and return its path string.

    Flet 1.1.4 renders local file paths with explicit width/height identically to
    ``warren-logo.png`` across Windows, macOS, Linux, and mobile platforms.
    """
    _CHART_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha1(png_bytes).hexdigest()[:12]
    out_path = _CHART_CACHE_DIR / f"{prefix}_{digest}.png"
    if not out_path.exists():
        out_path.write_bytes(png_bytes)
    return str(out_path)


def _esc(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _format_huf_short(val: float) -> str:
    if val >= 1000:
        return f"{val / 1000:.1f}k" if (val % 1000) >= 100 else f"{int(val // 1000)}k"
    return f"{int(val)}"


def _nice_max(raw_max: float, floor_val: float) -> float:
    target = max(raw_max, floor_val)
    magnitude = 10 ** max(0, int(math.floor(math.log10(target))))
    norm = target / magnitude
    if norm <= 1.2:
        step = 1.2
    elif norm <= 1.5:
        step = 1.5
    elif norm <= 2.0:
        step = 2.0
    elif norm <= 3.0:
        step = 3.0
    elif norm <= 5.0:
        step = 5.0
    elif norm <= 8.0:
        step = 8.0
    else:
        step = 10.0
    return step * magnitude


def _empty_svg(message: str, theme: WarrenTheme, width: int, height: int) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">'
        f'<rect width="{width}" height="{height}" rx="12" fill="{theme.surface}"/>'
        f'<text x="{width // 2}" y="{height // 2}" text-anchor="middle" '
        f'fill="{theme.text_muted}" font-family="Segoe UI, sans-serif" font-size="13">'
        f"{_esc(message)}</text></svg>"
    )


def build_overlay_chart_svg(
    days_data: Sequence[DayRecord],
    theme: WarrenTheme,
    width: int | None = None,
    height: int | None = None,
    compact: bool = False,
) -> str:
    """Unified multi-signal timeline: Busy stretches + Steps line + Spending bars."""
    w = width or (400 if compact else 940)
    h = height or (270 if compact else 340)
    if not days_data:
        return _empty_svg("No pattern data in selected window.", theme, w, h)

    pad_l = 42 if compact else 58
    pad_r = 46 if compact else 62
    pad_t = 48 if compact else 46
    pad_b = 34 if compact else 42
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    n = len(days_data)
    slot_w = plot_w / max(1, n)

    max_steps = _nice_max(max((d.steps for d in days_data), default=10000) * 1.08, 6000)
    max_spend = _nice_max(max((d.total_spend_huf for d in days_data), default=8000) * 1.15, 4000)

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">',
        f'<rect width="{w}" height="{h}" rx="12" fill="{theme.surface}"/>',
    ]

    # Top Legend (2-row compact legend on Phone, single row on Laptop)
    if compact:
        legend_items = [
            (16, 17, theme.stress_moderate, "Busy Stretch", "rect", 0.30),
            (130, 17, theme.blue_primary, "Steps (L)", "line", 1.0),
            (16, 34, theme.chart_bar_normal, "Planned (R)", "rect", 0.85),
            (130, 34, theme.chart_bar_impulse, "Unplanned (R)", "rect", 0.95),
        ]
        font_leg = "10"
    else:
        legend_items = [
            (pad_l, 22, theme.stress_moderate, "Busy Stretch", "rect", 0.28),
            (pad_l + 135, 22, theme.blue_primary, "Daily Steps (left)", "line", 1.0),
            (pad_l + 295, 22, theme.chart_bar_normal, "Planned Spend (HUF)", "rect", 0.85),
            (pad_l + 475, 22, theme.chart_bar_impulse, "Unplanned / Impulse (HUF)", "rect", 0.95),
        ]
        font_leg = "11.5"

    for lx, ly, col, label, kind, op in legend_items:
        if kind == "line":
            parts.append(
                f'<line x1="{lx}" y1="{ly - 3}" x2="{lx + 14}" y2="{ly - 3}" '
                f'stroke="{col}" stroke-width="2.8" stroke-linecap="round"/>'
            )
        else:
            parts.append(
                f'<rect x="{lx}" y="{ly - 9}" width="10" height="10" rx="2.5" '
                f'fill="{col}" fill-opacity="{op}"/>'
            )
        parts.append(
            f'<text x="{lx + 17}" y="{ly}" fill="{theme.text_secondary}" '
            f'font-family="Segoe UI, sans-serif" font-size="{font_leg}" font-weight="600">{_esc(label)}</text>'
        )

    # Shaded busy-stretch bands in background
    for i, d in enumerate(days_data):
        lvl = d.summary.stress_level
        if lvl in ("high", "critical") or d.is_in_stress_period:
            band_fill = theme.stress_band_mod
        elif lvl == "moderate":
            band_fill = theme.stress_band_mod
        else:
            continue
        bx = pad_l + i * slot_w
        parts.append(
            f'<rect x="{bx:.2f}" y="{pad_t}" width="{slot_w + 0.6:.2f}" height="{plot_h}" '
            f'fill="{band_fill}"/>'
        )

    # Horizontal gridlines & dual Y-axes labels
    ticks = 3 if compact else 4
    axis_fs = "9.5" if compact else "10.5"
    for t_idx in range(ticks + 1):
        frac = t_idx / ticks
        y = pad_t + plot_h - frac * plot_h
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.2f}" x2="{w - pad_r}" y2="{y:.2f}" '
            f'stroke="{theme.chart_grid}" stroke-width="1" stroke-dasharray="3,3"/>'
        )
        step_val = int(round(max_steps * frac))
        spend_val = max_spend * frac
        parts.append(
            f'<text x="{pad_l - 6}" y="{y + 3.5:.2f}" text-anchor="end" fill="{theme.blue_primary}" '
            f'font-family="Segoe UI, sans-serif" font-size="{axis_fs}">{_format_huf_short(step_val)}</text>'
        )
        parts.append(
            f'<text x="{w - pad_r + 6}" y="{y + 3.5:.2f}" text-anchor="start" fill="{theme.chart_axis}" '
            f'font-family="Segoe UI, sans-serif" font-size="{axis_fs}">{_format_huf_short(spend_val)}</text>'
        )

    # Spending bars (planned + impulse stacked)
    bar_w = max(2.2, min(14.0 if compact else 18.0, slot_w * 0.62))
    for i, d in enumerate(days_data):
        if d.total_spend_huf <= 0:
            continue
        cx = pad_l + (i + 0.5) * slot_w
        bx = cx - bar_w / 2.0
        total_h = (d.total_spend_huf / max_spend) * plot_h
        imp_h = (d.impulse_spend_huf / max_spend) * plot_h
        norm_h = max(0.0, total_h - imp_h)

        base_y = pad_t + plot_h
        if norm_h > 0.5:
            parts.append(
                f'<rect x="{bx:.2f}" y="{base_y - norm_h:.2f}" width="{bar_w:.2f}" '
                f'height="{norm_h:.2f}" rx="2" fill="{theme.chart_bar_normal}" fill-opacity="0.72"/>'
            )
        if imp_h > 0.5:
            parts.append(
                f'<rect x="{bx:.2f}" y="{base_y - norm_h - imp_h:.2f}" width="{bar_w:.2f}" '
                f'height="{imp_h:.2f}" rx="2" fill="{theme.chart_bar_impulse}" fill-opacity="0.92"/>'
            )

    # Steps polyline
    pts: list[str] = []
    dot_coords: list[tuple[float, float]] = []
    for i, d in enumerate(days_data):
        cx = pad_l + (i + 0.5) * slot_w
        cy = pad_t + plot_h - (d.steps / max_steps) * plot_h
        pts.append(f"{cx:.2f},{cy:.2f}")
        dot_coords.append((cx, cy))

    if len(pts) >= 2:
        parts.append(
            f'<polyline fill="none" stroke="{theme.blue_primary}" stroke-width="2.4" '
            f'stroke-linejoin="round" stroke-linecap="round" points="{" ".join(pts)}"/>'
        )
    dot_stride = 1 if n <= 10 else (3 if compact else (2 if n <= 35 else 4))
    for idx, (cx, cy) in enumerate(dot_coords):
        if idx % dot_stride == 0 or idx == len(dot_coords) - 1:
            parts.append(
                f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="2.8" fill="{theme.bg}" '
                f'stroke="{theme.blue_primary}" stroke-width="1.8"/>'
            )

    # X-axis baseline + date ticks
    parts.append(
        f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{w - pad_r}" y2="{pad_t + plot_h}" '
        f'stroke="{theme.border}" stroke-width="1.2"/>'
    )
    tick_count = min(n, 4 if compact else 8)
    step_idx = max(1, (n - 1) // max(1, tick_count - 1)) if n > 1 else 1
    shown_indices = list(range(0, n, step_idx))
    if (n - 1) not in shown_indices:
        shown_indices.append(n - 1)

    for idx in shown_indices:
        d = days_data[idx]
        cx = pad_l + (idx + 0.5) * slot_w
        parts.append(
            f'<text x="{cx:.2f}" y="{h - 11}" text-anchor="middle" fill="{theme.chart_axis}" '
            f'font-family="Segoe UI, sans-serif" font-size="{axis_fs}">{d.date.strftime("%b %d")}</text>'
        )

    parts.append("</svg>")
    return "".join(parts)


def build_stacked_subplots_svg(
    days_data: Sequence[DayRecord],
    theme: WarrenTheme,
    width: int | None = None,
    height: int | None = None,
    compact: bool = False,
) -> str:
    """3 synchronized subplots sharing the same X time axis."""
    w = width or (400 if compact else 940)
    h = height or (370 if compact else 440)
    if not days_data:
        return _empty_svg("No pattern data in selected window.", theme, w, h)

    pad_l = 42 if compact else 58
    pad_r = 16 if compact else 26
    plot_w = w - pad_l - pad_r
    n = len(days_data)
    slot_w = plot_w / max(1, n)

    if compact:
        panel_specs = [
            ("1. Schedule Busyness (0–100)", 18, 92),
            ("2. Daily Steps", 126, 92),
            ("3. Daily Spending (HUF)", 234, 98),
        ]
        title_fs = "10.5"
        axis_fs = "9"
    else:
        panel_specs = [
            ("1. Schedule Busyness (0–100)", 22, 112),
            ("2. Daily Steps (Movement)", 152, 112),
            ("3. Daily Spending (HUF · Unplanned Highlighted)", 282, 118),
        ]
        title_fs = "11.5"
        axis_fs = "10"

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">',
        f'<rect width="{w}" height="{h}" rx="12" fill="{theme.surface}"/>',
    ]

    # Shared busy-stretch vertical guides across all 3 panels
    for i, d in enumerate(days_data):
        if d.summary.stress_level in ("high", "critical") or d.is_in_stress_period:
            bx = pad_l + i * slot_w
            for _, py, ph in panel_specs:
                parts.append(
                    f'<rect x="{bx:.2f}" y="{py + 12}" width="{slot_w + 0.6:.2f}" '
                    f'height="{ph - 12}" fill="{theme.stress_band_mod}"/>'
                )

    # Panel 1: Schedule Busyness (0-100)
    title1, py1, ph1 = panel_specs[0]
    p1_top, p1_bot = py1 + 14, py1 + ph1
    p1_h = p1_bot - p1_top
    parts.append(
        f'<text x="{pad_l}" y="{py1 + 6}" fill="{theme.text_primary}" '
        f'font-family="Segoe UI, sans-serif" font-size="{title_fs}" font-weight="700">{_esc(title1)}</text>'
    )
    for val in (0, 50, 100):
        y = p1_bot - (val / 100.0) * p1_h
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.2f}" x2="{w - pad_r}" y2="{y:.2f}" '
            f'stroke="{theme.chart_grid}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{pad_l - 6}" y="{y + 3.5:.2f}" text-anchor="end" fill="{theme.chart_axis}" '
            f'font-family="Segoe UI, sans-serif" font-size="{axis_fs}">{val}</text>'
        )
    th_y = p1_bot - 0.55 * p1_h
    parts.append(
        f'<line x1="{pad_l}" y1="{th_y:.2f}" x2="{w - pad_r}" y2="{th_y:.2f}" '
        f'stroke="{theme.stress_moderate}" stroke-width="1.2" stroke-dasharray="4,3"/>'
    )
    s_pts: list[str] = []
    for i, d in enumerate(days_data):
        cx = pad_l + (i + 0.5) * slot_w
        cy = p1_bot - (min(100, max(0, d.summary.stress_score)) / 100.0) * p1_h
        s_pts.append(f"{cx:.2f},{cy:.2f}")
    if len(s_pts) >= 2:
        area_pts = (
            f"{pad_l + 0.5 * slot_w:.2f},{p1_bot:.2f} "
            + " ".join(s_pts)
            + f" {pad_l + (n - 0.5) * slot_w:.2f},{p1_bot:.2f}"
        )
        parts.append(
            f'<polygon points="{area_pts}" fill="{theme.stress_moderate}" fill-opacity="0.18"/>'
        )
        parts.append(
            f'<polyline fill="none" stroke="{theme.stress_moderate}" stroke-width="2.2" '
            f'stroke-linejoin="round" points="{" ".join(s_pts)}"/>'
        )

    # Panel 2: Daily Steps
    title2, py2, ph2 = panel_specs[1]
    p2_top, p2_bot = py2 + 14, py2 + ph2
    p2_h = p2_bot - p2_top
    max_steps = _nice_max(max((d.steps for d in days_data), default=10000) * 1.1, 6000)
    parts.append(
        f'<text x="{pad_l}" y="{py2 + 6}" fill="{theme.text_primary}" '
        f'font-family="Segoe UI, sans-serif" font-size="{title_fs}" font-weight="700">{_esc(title2)}</text>'
    )
    for frac in (0.0, 0.5, 1.0):
        y = p2_bot - frac * p2_h
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.2f}" x2="{w - pad_r}" y2="{y:.2f}" '
            f'stroke="{theme.chart_grid}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{pad_l - 6}" y="{y + 3.5:.2f}" text-anchor="end" fill="{theme.chart_axis}" '
            f'font-family="Segoe UI, sans-serif" font-size="{axis_fs}">{_format_huf_short(max_steps * frac)}</text>'
        )
    st_pts: list[str] = []
    for i, d in enumerate(days_data):
        cx = pad_l + (i + 0.5) * slot_w
        cy = p2_bot - (d.steps / max_steps) * p2_h
        st_pts.append(f"{cx:.2f},{cy:.2f}")
    if len(st_pts) >= 2:
        area_pts = (
            f"{pad_l + 0.5 * slot_w:.2f},{p2_bot:.2f} "
            + " ".join(st_pts)
            + f" {pad_l + (n - 0.5) * slot_w:.2f},{p2_bot:.2f}"
        )
        parts.append(
            f'<polygon points="{area_pts}" fill="{theme.blue_primary}" fill-opacity="0.14"/>'
        )
        parts.append(
            f'<polyline fill="none" stroke="{theme.blue_primary}" stroke-width="2.2" '
            f'stroke-linejoin="round" points="{" ".join(st_pts)}"/>'
        )

    # Panel 3: Daily Spending (HUF)
    title3, py3, ph3 = panel_specs[2]
    p3_top, p3_bot = py3 + 14, py3 + ph3
    p3_h = p3_bot - p3_top
    max_spend = _nice_max(max((d.total_spend_huf for d in days_data), default=8000) * 1.15, 4000)
    parts.append(
        f'<text x="{pad_l}" y="{py3 + 6}" fill="{theme.text_primary}" '
        f'font-family="Segoe UI, sans-serif" font-size="{title_fs}" font-weight="700">{_esc(title3)}</text>'
    )
    for frac in (0.0, 0.5, 1.0):
        y = p3_bot - frac * p3_h
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.2f}" x2="{w - pad_r}" y2="{y:.2f}" '
            f'stroke="{theme.chart_grid}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{pad_l - 6}" y="{y + 3.5:.2f}" text-anchor="end" fill="{theme.chart_axis}" '
            f'font-family="Segoe UI, sans-serif" font-size="{axis_fs}">{_format_huf_short(max_spend * frac)}</text>'
        )
    bar_w = max(2.2, min(14.0 if compact else 16.0, slot_w * 0.65))
    for i, d in enumerate(days_data):
        if d.total_spend_huf <= 0:
            continue
        cx = pad_l + (i + 0.5) * slot_w
        bx = cx - bar_w / 2.0
        total_h = (d.total_spend_huf / max_spend) * p3_h
        imp_h = (d.impulse_spend_huf / max_spend) * p3_h
        norm_h = max(0.0, total_h - imp_h)
        if norm_h > 0.5:
            parts.append(
                f'<rect x="{bx:.2f}" y="{p3_bot - norm_h:.2f}" width="{bar_w:.2f}" '
                f'height="{norm_h:.2f}" rx="2" fill="{theme.chart_bar_normal}" fill-opacity="0.78"/>'
            )
        if imp_h > 0.5:
            imp_fill = theme.lime if theme.is_dark else theme.stress_moderate
            parts.append(
                f'<rect x="{bx:.2f}" y="{p3_bot - norm_h - imp_h:.2f}" width="{bar_w:.2f}" '
                f'height="{imp_h:.2f}" rx="2" fill="{imp_fill}" stroke="{theme.navy}" stroke-width="0.4"/>'
            )

    # Shared X-axis date ticks
    tick_count = min(n, 4 if compact else 8)
    step_idx = max(1, (n - 1) // max(1, tick_count - 1)) if n > 1 else 1
    shown_indices = list(range(0, n, step_idx))
    if (n - 1) not in shown_indices:
        shown_indices.append(n - 1)

    for idx in shown_indices:
        d = days_data[idx]
        cx = pad_l + (idx + 0.5) * slot_w
        parts.append(
            f'<text x="{cx:.2f}" y="{h - 10}" text-anchor="middle" fill="{theme.chart_axis}" '
            f'font-family="Segoe UI, sans-serif" font-size="{axis_fs}">{d.date.strftime("%b %d")}</text>'
        )

    parts.append("</svg>")
    return "".join(parts)


def build_brand_wave_svg(
    theme: WarrenTheme,
    width: int | None = None,
    height: int = 30,
    compact: bool = False,
) -> str:
    """Subtle Warren wave & dot motif divider inspired by the brand guide."""
    w = width or (380 if compact else 940)
    pts1: list[str] = []
    pts2: list[str] = []
    dots: list[str] = []
    mid = height / 2.0
    steps = 90 if compact else 120
    for i in range(steps + 1):
        x = (i / steps) * w
        t = (i / steps) * math.pi * (4.0 if compact else 6.0)
        y1 = mid + math.sin(t) * (height * 0.28)
        y2 = mid + math.sin(t * 1.15 + 0.9) * (height * 0.22)
        pts1.append(f"{x:.1f},{y1:.1f}")
        pts2.append(f"{x:.1f},{y2:.1f}")
        if i % (15 if compact else 20) == 0 and 0 < i < steps:
            dots.append(
                f'<circle cx="{x:.1f}" cy="{y2:.1f}" r="2.2" fill="{theme.blue_bright}" fill-opacity="0.55"/>'
            )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {height}">'
        f'<polyline fill="none" stroke="{theme.blue_primary}" stroke-opacity="0.35" '
        f'stroke-width="1.7" points="{" ".join(pts1)}"/>'
        f'<polyline fill="none" stroke="{theme.lime}" stroke-opacity="0.78" '
        f'stroke-width="2.0" points="{" ".join(pts2)}"/>'
        f'{"".join(dots)}'
        "</svg>"
    )


def build_spending_trend_svg(
    days_data: Sequence[DayRecord],
    theme: WarrenTheme,
    compact: bool = False,
) -> str:
    """Spending over time (Planned vs Unplanned bars) + Category totals breakdown."""
    w = 400 if compact else 880
    h = 310 if compact else 330
    if not days_data:
        return _empty_svg("No spending entries in selected window.", theme, w, h)

    pad_l = 44 if compact else 58
    pad_r = 18 if compact else 28
    pad_t = 40
    bar_area_h = 148 if compact else 164
    plot_w = w - pad_l - pad_r
    n = len(days_data)
    slot_w = plot_w / max(1, n)
    max_spend = _nice_max(max((d.total_spend_huf for d in days_data), default=6000) * 1.15, 4000)

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">',
        f'<rect width="{w}" height="{h}" rx="12" fill="{theme.surface}"/>',
    ]

    # Header legend
    fs_leg = "10" if compact else "11.5"
    parts.append(
        f'<rect x="{pad_l}" y="14" width="11" height="11" rx="2.5" fill="{theme.blue_primary}" fill-opacity="0.82"/>'
        f'<text x="{pad_l + 16}" y="23" fill="{theme.text_secondary}" font-family="Segoe UI, sans-serif" '
        f'font-size="{fs_leg}" font-weight="600">Planned Spend</text>'
        f'<rect x="{pad_l + (112 if compact else 132)}" y="14" width="11" height="11" rx="2.5" fill="{theme.stress_moderate}"/>'
        f'<text x="{pad_l + (128 if compact else 148)}" y="23" fill="{theme.text_secondary}" font-family="Segoe UI, sans-serif" '
        f'font-size="{fs_leg}" font-weight="600">Unplanned / Impulse</text>'
    )

    # Gridlines
    axis_fs = "9.5" if compact else "10.5"
    for frac in (0.0, 0.5, 1.0):
        y = pad_t + bar_area_h - frac * bar_area_h
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.2f}" x2="{w - pad_r}" y2="{y:.2f}" '
            f'stroke="{theme.chart_grid}" stroke-width="1" stroke-dasharray="3,3"/>'
        )
        parts.append(
            f'<text x="{pad_l - 6}" y="{y + 3.5:.2f}" text-anchor="end" fill="{theme.chart_axis}" '
            f'font-family="Segoe UI, sans-serif" font-size="{axis_fs}">{_format_huf_short(max_spend * frac)}</text>'
        )

    # Daily bars
    bar_w = max(2.4, min(14.0 if compact else 18.0, slot_w * 0.64))
    base_y = pad_t + bar_area_h
    for i, d in enumerate(days_data):
        if d.total_spend_huf <= 0:
            continue
        cx = pad_l + (i + 0.5) * slot_w
        bx = cx - bar_w / 2.0
        total_h = (d.total_spend_huf / max_spend) * bar_area_h
        imp_h = (d.impulse_spend_huf / max_spend) * bar_area_h
        norm_h = max(0.0, total_h - imp_h)
        if norm_h > 0.5:
            parts.append(
                f'<rect x="{bx:.2f}" y="{base_y - norm_h:.2f}" width="{bar_w:.2f}" '
                f'height="{norm_h:.2f}" rx="2" fill="{theme.blue_primary}" fill-opacity="0.82"/>'
            )
        if imp_h > 0.5:
            parts.append(
                f'<rect x="{bx:.2f}" y="{base_y - norm_h - imp_h:.2f}" width="{bar_w:.2f}" '
                f'height="{imp_h:.2f}" rx="2" fill="{theme.stress_moderate}" fill-opacity="0.95"/>'
            )

    # Baseline + date ticks
    parts.append(
        f'<line x1="{pad_l}" y1="{base_y}" x2="{w - pad_r}" y2="{base_y}" '
        f'stroke="{theme.border}" stroke-width="1.2"/>'
    )
    tick_count = min(n, 4 if compact else 7)
    step_idx = max(1, (n - 1) // max(1, tick_count - 1)) if n > 1 else 1
    shown = list(range(0, n, step_idx))
    if (n - 1) not in shown:
        shown.append(n - 1)
    for idx in shown:
        cx = pad_l + (idx + 0.5) * slot_w
        parts.append(
            f'<text x="{cx:.2f}" y="{base_y + 16}" text-anchor="middle" fill="{theme.chart_axis}" '
            f'font-family="Segoe UI, sans-serif" font-size="{axis_fs}">{days_data[idx].date.strftime("%b %d")}</text>'
        )

    # Bottom section: Category totals stacked bar + legend
    cat_totals: dict[str, int] = {}
    for d in days_data:
        for e in d.spending_entries:
            key = e.category.capitalize()
            cat_totals[key] = cat_totals.get(key, 0) + e.amount_huf

    sorted_cats = sorted(cat_totals.items(), key=lambda kv: kv[1], reverse=True)[:5]
    grand_total = sum(v for _, v in sorted_cats) or 1
    cat_palette = [
        theme.blue_primary,
        theme.stress_moderate,
        theme.blue_bright,
        theme.stress_low,
        theme.navy if not theme.is_dark else theme.lime,
    ]

    cat_top = base_y + 34
    parts.append(
        f'<text x="{pad_l}" y="{cat_top}" fill="{theme.text_primary}" font-family="Segoe UI, sans-serif" '
        f'font-size="{"10.5" if compact else "11.5"}" font-weight="700">Category Share (HUF)</text>'
    )

    bar_y = cat_top + 9
    bar_h = 14
    cur_x = float(pad_l)
    for idx, (cat_name, cat_val) in enumerate(sorted_cats):
        seg_w = (cat_val / grand_total) * plot_w
        col = cat_palette[idx % len(cat_palette)]
        parts.append(
            f'<rect x="{cur_x:.2f}" y="{bar_y}" width="{max(2.0, seg_w - 2):.2f}" height="{bar_h}" '
            f'rx="3" fill="{col}"/>'
        )
        cur_x += seg_w

    # Category legend labels (2 rows on compact, 1 row on wide)
    leg_y_start = bar_y + 28
    if compact:
        for idx, (cat_name, cat_val) in enumerate(sorted_cats[:4]):
            col = cat_palette[idx % len(cat_palette)]
            col_i = idx % 2
            row_i = idx // 2
            lx = pad_l + col_i * 172
            ly = leg_y_start + row_i * 18
            parts.append(
                f'<circle cx="{lx + 4}" cy="{ly - 3.5}" r="4" fill="{col}"/>'
                f'<text x="{lx + 13}" y="{ly}" fill="{theme.text_secondary}" font-family="Segoe UI, sans-serif" '
                f'font-size="9.5" font-weight="600">{_esc(cat_name)}: {_format_huf_short(cat_val)} Ft</text>'
            )
    else:
        col_w = plot_w / max(1, len(sorted_cats))
        for idx, (cat_name, cat_val) in enumerate(sorted_cats):
            col = cat_palette[idx % len(cat_palette)]
            lx = pad_l + idx * col_w
            parts.append(
                f'<circle cx="{lx + 4}" cy="{leg_y_start - 3.5}" r="4.5" fill="{col}"/>'
                f'<text x="{lx + 14}" y="{leg_y_start}" fill="{theme.text_secondary}" font-family="Segoe UI, sans-serif" '
                f'font-size="11" font-weight="600">{_esc(cat_name)}: {cat_val:,} Ft</text>'
            )

    parts.append("</svg>")
    return "".join(parts)


def build_savings_trend_svg(
    days_data: Sequence[DayRecord],
    deals: Sequence[DealRecommendation],
    events: Sequence[MatchedPublicEvent],
    theme: WarrenTheme,
    compact: bool = False,
) -> str:
    """Cumulative Money Saved (HUF) curve from deals, free events & calmer weeks."""
    w = 400 if compact else 880
    h = 240 if compact else 270
    if not days_data:
        return _empty_svg("No savings history in selected window.", theme, w, h)

    cumulative, breakdown = compute_daily_savings_series(days_data, deals, events)
    total_saved = cumulative[-1] if cumulative else 0

    pad_l = 48 if compact else 62
    pad_r = 20 if compact else 30
    pad_t = 44
    pad_b = 34
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    n = len(days_data)
    slot_w = plot_w / max(1, n)
    max_y = _nice_max(max(total_saved * 1.15, 3000), 3000)

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">',
        f'<rect width="{w}" height="{h}" rx="12" fill="{theme.surface}"/>',
    ]

    # Top title + Neon-Lime total callout pill
    parts.append(
        f'<text x="{pad_l}" y="24" fill="{theme.text_primary}" font-family="Segoe UI, sans-serif" '
        f'font-size="{"11" if compact else "12.5"}" font-weight="700">Cumulative Money Saved (HUF)</text>'
    )
    pill_w = 104 if compact else 132
    pill_x = w - pad_r - pill_w
    parts.append(
        f'<rect x="{pill_x}" y="9" width="{pill_w}" height="22" rx="11" fill="{theme.lime}"/>'
        f'<text x="{pill_x + pill_w / 2:.1f}" y="23.5" text-anchor="middle" fill="{theme.lime_text}" '
        f'font-family="Segoe UI, sans-serif" font-size="{"10.5" if compact else "11.5"}" font-weight="800">'
        f"+{total_saved:,} Ft</text>"
    )

    # Horizontal gridlines
    axis_fs = "9.5" if compact else "10.5"
    for frac in (0.0, 0.5, 1.0):
        y = pad_t + plot_h - frac * plot_h
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.2f}" x2="{w - pad_r}" y2="{y:.2f}" '
            f'stroke="{theme.chart_grid}" stroke-width="1" stroke-dasharray="3,3"/>'
        )
        parts.append(
            f'<text x="{pad_l - 6}" y="{y + 3.5:.2f}" text-anchor="end" fill="{theme.chart_axis}" '
            f'font-family="Segoe UI, sans-serif" font-size="{axis_fs}">{_format_huf_short(max_y * frac)} Ft</text>'
        )

    # Area + cumulative line
    pts: list[str] = []
    coords: list[tuple[float, float]] = []
    for i, val in enumerate(cumulative):
        cx = pad_l + (i + 0.5) * slot_w
        cy = pad_t + plot_h - (val / max_y) * plot_h
        pts.append(f"{cx:.2f},{cy:.2f}")
        coords.append((cx, cy))

    line_color = theme.lime if theme.is_dark else theme.stress_low
    if len(pts) >= 2:
        area_pts = (
            f"{coords[0][0]:.2f},{pad_t + plot_h:.2f} "
            + " ".join(pts)
            + f" {coords[-1][0]:.2f},{pad_t + plot_h:.2f}"
        )
        parts.append(
            f'<polygon points="{area_pts}" fill="{line_color}" fill-opacity="0.18"/>'
        )
        parts.append(
            f'<polyline fill="none" stroke="{line_color}" stroke-width="2.8" '
            f'stroke-linejoin="round" stroke-linecap="round" points="{" ".join(pts)}"/>'
        )

    # Milestone dots
    stride = max(1, n // (5 if compact else 8))
    for idx, (cx, cy) in enumerate(coords):
        if idx % stride == 0 or idx == len(coords) - 1:
            r = 4.0 if idx == len(coords) - 1 else 2.8
            parts.append(
                f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r}" fill="{theme.bg}" '
                f'stroke="{line_color}" stroke-width="2.2"/>'
            )

    # Baseline + X-axis date ticks
    parts.append(
        f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{w - pad_r}" y2="{pad_t + plot_h}" '
        f'stroke="{theme.border}" stroke-width="1.2"/>'
    )
    tick_count = min(n, 4 if compact else 7)
    step_idx = max(1, (n - 1) // max(1, tick_count - 1)) if n > 1 else 1
    shown = list(range(0, n, step_idx))
    if (n - 1) not in shown:
        shown.append(n - 1)
    for idx in shown:
        cx = pad_l + (idx + 0.5) * slot_w
        parts.append(
            f'<text x="{cx:.2f}" y="{h - 11}" text-anchor="middle" fill="{theme.chart_axis}" '
            f'font-family="Segoe UI, sans-serif" font-size="{axis_fs}">{days_data[idx].date.strftime("%b %d")}</text>'
        )

    parts.append("</svg>")
    return "".join(parts)


# =============================================================================
# Crisp 2x Supersampled Pillow PNG Chart Builders (Flet 1.1.4 ft.Image(src=bytes))
# =============================================================================

_RGBA_RE = re.compile(
    r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*([0-9.]+))?\s*\)",
    re.IGNORECASE,
)


def _color_rgba(color: str, alpha_override: float | None = None) -> tuple[int, int, int, int]:
    """Parse ``#RRGGBB`` or ``rgba(r,g,b,a)`` into an ``(r, g, b, a)`` 0..255 tuple."""
    c = (color or "#0B1B4A").strip()
    if c.startswith("#") and len(c) == 7:
        r = int(c[1:3], 16)
        g = int(c[3:5], 16)
        b = int(c[5:7], 16)
        a = int(round((alpha_override if alpha_override is not None else 1.0) * 255))
        return (r, g, b, max(0, min(255, a)))
    m = _RGBA_RE.match(c)
    if m:
        r, g, b = int(m.group(1)), int(m.group(2)), int(m.group(3))
        base_a = float(m.group(4)) if m.group(4) is not None else 1.0
        a_val = alpha_override if alpha_override is not None else base_a
        return (r, g, b, max(0, min(255, int(round(a_val * 255)))))
    return (11, 27, 74, 255)


@lru_cache(maxsize=64)
def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a crisp TrueType font from Windows Fonts with safe default fallback."""
    fonts_dir = Path("C:/Windows/Fonts")
    candidates = (
        ["segoeuib.ttf", "arialbd.ttf", "calibrib.ttf", "segoeui.ttf", "arial.ttf"]
        if bold
        else ["segoeui.ttf", "arial.ttf", "calibri.ttf"]
    )
    for fname in candidates:
        fpath = fonts_dir / fname
        if fpath.is_file():
            try:
                return ImageFont.truetype(str(fpath), size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _text_size(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
) -> tuple[int, int]:
    bbox = draw.textbbox((0, 0), text, font=font)
    return (bbox[2] - bbox[0], bbox[3] - bbox[1])


def _draw_text_right(
    draw: ImageDraw.ImageDraw,
    x: float,
    y_center: float,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, int, int, int],
) -> None:
    tw, th = _text_size(draw, text, font)
    draw.text((x - tw, y_center - th * 0.55), text, font=font, fill=fill)


def _draw_text_center(
    draw: ImageDraw.ImageDraw,
    x_center: float,
    y_center: float,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, int, int, int],
) -> None:
    tw, th = _text_size(draw, text, font)
    draw.text((x_center - tw / 2.0, y_center - th * 0.55), text, font=font, fill=fill)


def _draw_dashed_hline(
    draw: ImageDraw.ImageDraw,
    x1: float,
    x2: float,
    y: float,
    fill: tuple[int, int, int, int],
    width: int = 2,
    dash: int = 8,
    gap: int = 6,
) -> None:
    cur = x1
    while cur < x2:
        nxt = min(x2, cur + dash)
        draw.line([(cur, y), (nxt, y)], fill=fill, width=width)
        cur += dash + gap


def _new_canvas(
    w: int,
    h: int,
    theme: WarrenTheme,
    bg_color: str | None = None,
    radius: int = 12,
) -> tuple[Image.Image, ImageDraw.ImageDraw, int]:
    """Create a 2x supersampled RGBA canvas with rounded background."""
    scale = 2
    img = Image.new("RGBA", (w * scale, h * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img, "RGBA")
    fill = _color_rgba(bg_color or theme.surface)
    draw.rounded_rectangle(
        [0, 0, w * scale - 1, h * scale - 1],
        radius=radius * scale,
        fill=fill,
    )
    return img, draw, scale


def _encode_png(img: Image.Image, target_w: int, target_h: int) -> bytes:
    """Downsample 2x supersampled image with LANCZOS and return PNG bytes."""
    out = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    out.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _empty_png(message: str, theme: WarrenTheme, w: int, h: int) -> bytes:
    img, draw, s = _new_canvas(w, h, theme)
    font = _load_font(13 * s, bold=False)
    _draw_text_center(draw, (w * s) / 2.0, (h * s) / 2.0, message, font, _color_rgba(theme.text_muted))
    return _encode_png(img, w, h)


def build_overlay_chart_png(
    days_data: Sequence[DayRecord],
    theme: WarrenTheme,
    compact: bool = False,
) -> bytes:
    """Crisp 2x HiDPI PNG: Unified timeline (Busy bands + Steps line + Spending bars)."""
    w = 460 if compact else 960
    h = 280 if compact else 350
    if not days_data:
        return _empty_png("No pattern data in selected window.", theme, w, h)

    img, draw, s = _new_canvas(w, h, theme)
    pad_l = (46 if compact else 60) * s
    pad_r = (50 if compact else 64) * s
    pad_t = (50 if compact else 48) * s
    pad_b = (36 if compact else 42) * s
    W, H = w * s, h * s
    plot_w = W - pad_l - pad_r
    plot_h = H - pad_t - pad_b
    n = len(days_data)
    slot_w = plot_w / max(1, n)

    max_steps = _nice_max(max((d.steps for d in days_data), default=10000) * 1.08, 6000)
    max_spend = _nice_max(max((d.total_spend_huf for d in days_data), default=8000) * 1.15, 4000)

    leg_font = _load_font((10 if compact else 11) * s, bold=True)
    axis_font = _load_font((9 if compact else 10) * s, bold=False)

    bar_norm_col = theme.navy if not theme.is_dark else theme.blue_primary
    bar_imp_col = theme.stress_moderate if not theme.is_dark else theme.lime

    if compact:
        legend_items = [
            (16 * s, 16 * s, theme.stress_moderate, "Busy Stretch", "rect", 0.28),
            (142 * s, 16 * s, theme.blue_primary, "Steps (L)", "line", 1.0),
            (16 * s, 33 * s, bar_norm_col, "Planned (R)", "rect", 0.85),
            (142 * s, 33 * s, bar_imp_col, "Unplanned (R)", "rect", 0.95),
        ]
    else:
        legend_items = [
            (pad_l, 22 * s, theme.stress_moderate, "Busy Stretch", "rect", 0.28),
            (pad_l + 135 * s, 22 * s, theme.blue_primary, "Daily Steps (left)", "line", 1.0),
            (pad_l + 295 * s, 22 * s, bar_norm_col, "Planned Spend (HUF)", "rect", 0.85),
            (pad_l + 475 * s, 22 * s, bar_imp_col, "Unplanned / Impulse (HUF)", "rect", 0.95),
        ]

    for lx, ly, col, label, kind, op in legend_items:
        rgba = _color_rgba(col, op)
        if kind == "line":
            draw.line([(lx, ly), (lx + 16 * s, ly)], fill=rgba, width=3 * s)
        else:
            draw.rounded_rectangle(
                [lx, ly - 5 * s, lx + 11 * s, ly + 6 * s],
                radius=3 * s,
                fill=rgba,
            )
        draw.text(
            (lx + 18 * s, ly - 6 * s),
            label,
            font=leg_font,
            fill=_color_rgba(theme.text_secondary),
        )

    # Shaded busy-stretch bands
    band_rgba = _color_rgba(theme.stress_moderate, 0.14 if not theme.is_dark else 0.16)
    for i, d in enumerate(days_data):
        if d.summary.stress_level in ("moderate", "high", "critical") or d.is_in_stress_period:
            bx1 = pad_l + i * slot_w
            bx2 = bx1 + slot_w + 1
            draw.rectangle([bx1, pad_t, bx2, pad_t + plot_h], fill=band_rgba)

    # Horizontal gridlines & dual Y-axes
    ticks = 3 if compact else 4
    grid_rgba = _color_rgba(theme.chart_grid)
    blue_rgba = _color_rgba(theme.blue_primary)
    axis_rgba = _color_rgba(theme.chart_axis)
    for t_idx in range(ticks + 1):
        frac = t_idx / ticks
        y = pad_t + plot_h - frac * plot_h
        _draw_dashed_hline(draw, pad_l, W - pad_r, y, grid_rgba, width=s, dash=4 * s, gap=4 * s)
        _draw_text_right(draw, pad_l - 7 * s, y, _format_huf_short(max_steps * frac), axis_font, blue_rgba)
        draw.text(
            (W - pad_r + 7 * s, y - 5 * s),
            _format_huf_short(max_spend * frac),
            font=axis_font,
            fill=axis_rgba,
        )

    # Spending bars (planned + unplanned stacked)
    bar_w = max(2.6 * s, min((14.0 if compact else 18.0) * s, slot_w * 0.62))
    base_y = pad_t + plot_h
    norm_rgba = _color_rgba(bar_norm_col, 0.78)
    imp_rgba = _color_rgba(bar_imp_col, 0.94)
    for i, d in enumerate(days_data):
        if d.total_spend_huf <= 0:
            continue
        cx = pad_l + (i + 0.5) * slot_w
        bx1 = cx - bar_w / 2.0
        bx2 = cx + bar_w / 2.0
        total_h = (d.total_spend_huf / max_spend) * plot_h
        imp_h = (d.impulse_spend_huf / max_spend) * plot_h
        norm_h = max(0.0, total_h - imp_h)
        if norm_h > s:
            draw.rounded_rectangle(
                [bx1, base_y - norm_h, bx2, base_y],
                radius=2 * s,
                fill=norm_rgba,
            )
        if imp_h > s:
            draw.rounded_rectangle(
                [bx1, base_y - norm_h - imp_h, bx2, base_y - norm_h],
                radius=2 * s,
                fill=imp_rgba,
            )

    # Smooth Electric Blue Steps polyline + dots
    pts: list[tuple[float, float]] = []
    for i, d in enumerate(days_data):
        cx = pad_l + (i + 0.5) * slot_w
        cy = pad_t + plot_h - (d.steps / max_steps) * plot_h
        pts.append((cx, cy))

    if len(pts) >= 2:
        draw.line(pts, fill=blue_rgba, width=int(round(2.6 * s)), joint="curve")

    dot_stride = 1 if n <= 10 else (4 if compact else (2 if n <= 35 else 4))
    bg_rgba = _color_rgba(theme.bg)
    r_dot = 3.2 * s
    for idx, (cx, cy) in enumerate(pts):
        if idx % dot_stride == 0 or idx == len(pts) - 1:
            draw.ellipse(
                [cx - r_dot, cy - r_dot, cx + r_dot, cy + r_dot],
                fill=bg_rgba,
                outline=blue_rgba,
                width=int(round(1.8 * s)),
            )

    # X-axis baseline & date ticks
    draw.line([(pad_l, base_y), (W - pad_r, base_y)], fill=_color_rgba(theme.border), width=s)
    tick_count = min(n, 4 if compact else 8)
    step_idx = max(1, (n - 1) // max(1, tick_count - 1)) if n > 1 else 1
    shown = list(range(0, n, step_idx))
    if (n - 1) not in shown:
        shown.append(n - 1)
    for idx in shown:
        cx = pad_l + (idx + 0.5) * slot_w
        _draw_text_center(
            draw,
            cx,
            H - 15 * s,
            days_data[idx].date.strftime("%b %d"),
            axis_font,
            axis_rgba,
        )

    return _encode_png(img, w, h)


def build_stacked_subplots_png(
    days_data: Sequence[DayRecord],
    theme: WarrenTheme,
    compact: bool = False,
) -> bytes:
    """Crisp 2x HiDPI PNG: 3 synchronized vertical subplots sharing the X time axis."""
    w = 460 if compact else 960
    h = 390 if compact else 450
    if not days_data:
        return _empty_png("No pattern data in selected window.", theme, w, h)

    img, draw, s = _new_canvas(w, h, theme)
    W, H = w * s, h * s
    pad_l = (46 if compact else 60) * s
    pad_r = (18 if compact else 28) * s
    plot_w = W - pad_l - pad_r
    n = len(days_data)
    slot_w = plot_w / max(1, n)

    if compact:
        panel_specs = [
            ("1. Schedule Busyness (0–100)", 16 * s, 96 * s),
            ("2. Daily Steps", 130 * s, 96 * s),
            ("3. Daily Spending (HUF)", 244 * s, 102 * s),
        ]
    else:
        panel_specs = [
            ("1. Schedule Busyness (0–100)", 20 * s, 114 * s),
            ("2. Daily Steps (Movement)", 152 * s, 114 * s),
            ("3. Daily Spending (HUF · Unplanned Highlighted)", 284 * s, 120 * s),
        ]

    title_font = _load_font((10 if compact else 11) * s, bold=True)
    axis_font = _load_font((9 if compact else 10) * s, bold=False)
    grid_rgba = _color_rgba(theme.chart_grid)
    axis_rgba = _color_rgba(theme.chart_axis)
    title_rgba = _color_rgba(theme.text_primary)
    band_rgba = _color_rgba(theme.stress_moderate, 0.13 if not theme.is_dark else 0.16)

    for i, d in enumerate(days_data):
        if d.summary.stress_level in ("high", "critical") or d.is_in_stress_period:
            bx1 = pad_l + i * slot_w
            bx2 = bx1 + slot_w + 1
            for _, py, ph in panel_specs:
                draw.rectangle([bx1, py + 15 * s, bx2, py + ph], fill=band_rgba)

    # Panel 1: Busyness (0-100)
    title1, py1, ph1 = panel_specs[0]
    p1_top, p1_bot = py1 + 16 * s, py1 + ph1
    p1_h = p1_bot - p1_top
    draw.text((pad_l, py1), title1, font=title_font, fill=title_rgba)
    for val in (0, 50, 100):
        y = p1_bot - (val / 100.0) * p1_h
        draw.line([(pad_l, y), (W - pad_r, y)], fill=grid_rgba, width=s)
        _draw_text_right(draw, pad_l - 6 * s, y, str(val), axis_font, axis_rgba)
    th_y = p1_bot - 0.55 * p1_h
    _draw_dashed_hline(draw, pad_l, W - pad_r, th_y, _color_rgba(theme.stress_moderate, 0.8), width=s)

    s_pts = [
        (pad_l + (i + 0.5) * slot_w, p1_bot - (min(100, max(0, d.summary.stress_score)) / 100.0) * p1_h)
        for i, d in enumerate(days_data)
    ]
    if len(s_pts) >= 2:
        poly = [(s_pts[0][0], p1_bot), *s_pts, (s_pts[-1][0], p1_bot)]
        draw.polygon(poly, fill=_color_rgba(theme.stress_moderate, 0.18))
        draw.line(s_pts, fill=_color_rgba(theme.stress_moderate), width=int(round(2.2 * s)), joint="curve")

    # Panel 2: Daily Steps
    title2, py2, ph2 = panel_specs[1]
    p2_top, p2_bot = py2 + 16 * s, py2 + ph2
    p2_h = p2_bot - p2_top
    max_steps = _nice_max(max((d.steps for d in days_data), default=10000) * 1.1, 6000)
    draw.text((pad_l, py2), title2, font=title_font, fill=title_rgba)
    for frac in (0.0, 0.5, 1.0):
        y = p2_bot - frac * p2_h
        draw.line([(pad_l, y), (W - pad_r, y)], fill=grid_rgba, width=s)
        _draw_text_right(draw, pad_l - 6 * s, y, _format_huf_short(max_steps * frac), axis_font, axis_rgba)

    st_pts = [
        (pad_l + (i + 0.5) * slot_w, p2_bot - (d.steps / max_steps) * p2_h)
        for i, d in enumerate(days_data)
    ]
    if len(st_pts) >= 2:
        poly = [(st_pts[0][0], p2_bot), *st_pts, (st_pts[-1][0], p2_bot)]
        draw.polygon(poly, fill=_color_rgba(theme.blue_primary, 0.15))
        draw.line(st_pts, fill=_color_rgba(theme.blue_primary), width=int(round(2.3 * s)), joint="curve")

    # Panel 3: Daily Spending (HUF)
    title3, py3, ph3 = panel_specs[2]
    p3_top, p3_bot = py3 + 16 * s, py3 + ph3
    p3_h = p3_bot - p3_top
    max_spend = _nice_max(max((d.total_spend_huf for d in days_data), default=8000) * 1.15, 4000)
    draw.text((pad_l, py3), title3, font=title_font, fill=title_rgba)
    for frac in (0.0, 0.5, 1.0):
        y = p3_bot - frac * p3_h
        draw.line([(pad_l, y), (W - pad_r, y)], fill=grid_rgba, width=s)
        _draw_text_right(draw, pad_l - 6 * s, y, _format_huf_short(max_spend * frac), axis_font, axis_rgba)

    bar_w = max(2.6 * s, min((14.0 if compact else 16.0) * s, slot_w * 0.64))
    norm_rgba = _color_rgba(theme.navy if not theme.is_dark else theme.blue_primary, 0.80)
    imp_rgba = _color_rgba(theme.lime if theme.is_dark else theme.stress_moderate, 0.96)
    for i, d in enumerate(days_data):
        if d.total_spend_huf <= 0:
            continue
        cx = pad_l + (i + 0.5) * slot_w
        bx1 = cx - bar_w / 2.0
        bx2 = cx + bar_w / 2.0
        total_h = (d.total_spend_huf / max_spend) * p3_h
        imp_h = (d.impulse_spend_huf / max_spend) * p3_h
        norm_h = max(0.0, total_h - imp_h)
        if norm_h > s:
            draw.rounded_rectangle([bx1, p3_bot - norm_h, bx2, p3_bot], radius=2 * s, fill=norm_rgba)
        if imp_h > s:
            draw.rounded_rectangle(
                [bx1, p3_bot - norm_h - imp_h, bx2, p3_bot - norm_h],
                radius=2 * s,
                fill=imp_rgba,
            )

    # Shared X-axis date ticks
    tick_count = min(n, 4 if compact else 8)
    step_idx = max(1, (n - 1) // max(1, tick_count - 1)) if n > 1 else 1
    shown = list(range(0, n, step_idx))
    if (n - 1) not in shown:
        shown.append(n - 1)
    for idx in shown:
        cx = pad_l + (idx + 0.5) * slot_w
        _draw_text_center(
            draw,
            cx,
            H - 14 * s,
            days_data[idx].date.strftime("%b %d"),
            axis_font,
            axis_rgba,
        )

    return _encode_png(img, w, h)


def build_spending_trend_png(
    days_data: Sequence[DayRecord],
    theme: WarrenTheme,
    compact: bool = False,
) -> bytes:
    """Crisp 2x HiDPI PNG: Planned vs. Unplanned spending bars + Category breakdown."""
    w = 460 if compact else 900
    h = 325 if compact else 340
    if not days_data:
        return _empty_png("No spending entries in selected window.", theme, w, h)

    img, draw, s = _new_canvas(w, h, theme)
    W, H = w * s, h * s
    pad_l = (48 if compact else 60) * s
    pad_r = (18 if compact else 28) * s
    pad_t = 42 * s
    bar_area_h = (150 if compact else 166) * s
    plot_w = W - pad_l - pad_r
    n = len(days_data)
    slot_w = plot_w / max(1, n)
    max_spend = _nice_max(max((d.total_spend_huf for d in days_data), default=6000) * 1.15, 4000)

    leg_font = _load_font((10 if compact else 11) * s, bold=True)
    axis_font = _load_font((9 if compact else 10) * s, bold=False)

    draw.rounded_rectangle([pad_l, 14 * s, pad_l + 11 * s, 25 * s], radius=3 * s, fill=_color_rgba(theme.blue_primary, 0.85))
    draw.text((pad_l + 16 * s, 13 * s), "Planned Spend", font=leg_font, fill=_color_rgba(theme.text_secondary))
    ux = pad_l + (125 if compact else 140) * s
    draw.rounded_rectangle([ux, 14 * s, ux + 11 * s, 25 * s], radius=3 * s, fill=_color_rgba(theme.stress_moderate))
    draw.text((ux + 16 * s, 13 * s), "Unplanned / Impulse", font=leg_font, fill=_color_rgba(theme.text_secondary))

    grid_rgba = _color_rgba(theme.chart_grid)
    axis_rgba = _color_rgba(theme.chart_axis)
    base_y = pad_t + bar_area_h
    for frac in (0.0, 0.5, 1.0):
        y = base_y - frac * bar_area_h
        _draw_dashed_hline(draw, pad_l, W - pad_r, y, grid_rgba, width=s, dash=4 * s, gap=4 * s)
        _draw_text_right(draw, pad_l - 7 * s, y, _format_huf_short(max_spend * frac), axis_font, axis_rgba)

    bar_w = max(2.6 * s, min((14.0 if compact else 18.0) * s, slot_w * 0.64))
    norm_rgba = _color_rgba(theme.blue_primary, 0.84)
    imp_rgba = _color_rgba(theme.stress_moderate, 0.95)
    for i, d in enumerate(days_data):
        if d.total_spend_huf <= 0:
            continue
        cx = pad_l + (i + 0.5) * slot_w
        bx1 = cx - bar_w / 2.0
        bx2 = cx + bar_w / 2.0
        total_h = (d.total_spend_huf / max_spend) * bar_area_h
        imp_h = (d.impulse_spend_huf / max_spend) * bar_area_h
        norm_h = max(0.0, total_h - imp_h)
        if norm_h > s:
            draw.rounded_rectangle([bx1, base_y - norm_h, bx2, base_y], radius=2 * s, fill=norm_rgba)
        if imp_h > s:
            draw.rounded_rectangle(
                [bx1, base_y - norm_h - imp_h, bx2, base_y - norm_h],
                radius=2 * s,
                fill=imp_rgba,
            )

    draw.line([(pad_l, base_y), (W - pad_r, base_y)], fill=_color_rgba(theme.border), width=s)
    tick_count = min(n, 4 if compact else 7)
    step_idx = max(1, (n - 1) // max(1, tick_count - 1)) if n > 1 else 1
    shown = list(range(0, n, step_idx))
    if (n - 1) not in shown:
        shown.append(n - 1)
    for idx in shown:
        cx = pad_l + (idx + 0.5) * slot_w
        _draw_text_center(draw, cx, base_y + 15 * s, days_data[idx].date.strftime("%b %d"), axis_font, axis_rgba)

    cat_totals: dict[str, int] = {}
    for d in days_data:
        for e in d.spending_entries:
            key = e.category.capitalize()
            cat_totals[key] = cat_totals.get(key, 0) + e.amount_huf

    sorted_cats = sorted(cat_totals.items(), key=lambda kv: kv[1], reverse=True)[:5]
    grand_total = sum(v for _, v in sorted_cats) or 1
    cat_palette = [
        theme.blue_primary,
        theme.stress_moderate,
        theme.blue_bright,
        theme.stress_low,
        theme.navy if not theme.is_dark else theme.lime,
    ]

    cat_top = base_y + 32 * s
    draw.text((pad_l, cat_top), "Category Share (HUF)", font=leg_font, fill=_color_rgba(theme.text_primary))

    bar_y = cat_top + 18 * s
    bar_h = 14 * s
    cur_x = float(pad_l)
    for idx, (_cat_name, cat_val) in enumerate(sorted_cats):
        seg_w = (cat_val / grand_total) * plot_w
        col = _color_rgba(cat_palette[idx % len(cat_palette)])
        draw.rounded_rectangle(
            [cur_x, bar_y, cur_x + max(3 * s, seg_w - 2 * s), bar_y + bar_h],
            radius=3 * s,
            fill=col,
        )
        cur_x += seg_w

    leg_y_start = bar_y + 24 * s
    cat_font = _load_font((9.5 if compact else 10.5) * s, bold=True)
    if compact:
        for idx, (cat_name, cat_val) in enumerate(sorted_cats[:4]):
            col = _color_rgba(cat_palette[idx % len(cat_palette)])
            col_i = idx % 2
            row_i = idx // 2
            lx = pad_l + col_i * 195 * s
            ly = leg_y_start + row_i * 20 * s
            draw.ellipse([lx, ly + 1 * s, lx + 8 * s, ly + 9 * s], fill=col)
            draw.text(
                (lx + 13 * s, ly - 1 * s),
                f"{cat_name}: {_format_huf_short(cat_val)} Ft",
                font=cat_font,
                fill=_color_rgba(theme.text_secondary),
            )
    else:
        col_w = plot_w / max(1, len(sorted_cats))
        for idx, (cat_name, cat_val) in enumerate(sorted_cats):
            col = _color_rgba(cat_palette[idx % len(cat_palette)])
            lx = pad_l + idx * col_w
            draw.ellipse([lx, leg_y_start + 1 * s, lx + 9 * s, leg_y_start + 10 * s], fill=col)
            draw.text(
                (lx + 14 * s, leg_y_start - 1 * s),
                f"{cat_name}: {cat_val:,} Ft",
                font=cat_font,
                fill=_color_rgba(theme.text_secondary),
            )

    return _encode_png(img, w, h)


def build_savings_trend_png(
    days_data: Sequence[DayRecord],
    deals: Sequence[DealRecommendation],
    events: Sequence[MatchedPublicEvent],
    theme: WarrenTheme,
    compact: bool = False,
) -> bytes:
    """Crisp 2x HiDPI PNG: Cumulative Money Saved (HUF) area/line curve with callout."""
    w = 460 if compact else 900
    h = 250 if compact else 280
    if not days_data:
        return _empty_png("No savings history in selected window.", theme, w, h)

    cumulative, _breakdown = compute_daily_savings_series(days_data, deals, events)
    total_saved = cumulative[-1] if cumulative else 0

    img, draw, s = _new_canvas(w, h, theme)
    W, H = w * s, h * s
    pad_l = (54 if compact else 68) * s
    pad_r = (20 if compact else 30) * s
    pad_t = 46 * s
    pad_b = 36 * s
    plot_w = W - pad_l - pad_r
    plot_h = H - pad_t - pad_b
    n = len(days_data)
    slot_w = plot_w / max(1, n)
    max_y = _nice_max(max(total_saved * 1.15, 3000), 3000)

    title_font = _load_font((11 if compact else 12) * s, bold=True)
    pill_font = _load_font((10.5 if compact else 11.5) * s, bold=True)
    axis_font = _load_font((9 if compact else 10) * s, bold=False)

    draw.text((pad_l, 15 * s), "Cumulative Money Saved (HUF)", font=title_font, fill=_color_rgba(theme.text_primary))
    pill_w = (108 if compact else 134) * s
    pill_x = W - pad_r - pill_w
    draw.rounded_rectangle(
        [pill_x, 10 * s, pill_x + pill_w, 33 * s],
        radius=12 * s,
        fill=_color_rgba(theme.lime),
    )
    _draw_text_center(
        draw,
        pill_x + pill_w / 2.0,
        21.5 * s,
        f"+{total_saved:,} Ft",
        pill_font,
        _color_rgba(theme.lime_text),
    )

    grid_rgba = _color_rgba(theme.chart_grid)
    axis_rgba = _color_rgba(theme.chart_axis)
    base_y = pad_t + plot_h
    for frac in (0.0, 0.5, 1.0):
        y = base_y - frac * plot_h
        _draw_dashed_hline(draw, pad_l, W - pad_r, y, grid_rgba, width=s, dash=4 * s, gap=4 * s)
        _draw_text_right(draw, pad_l - 7 * s, y, f"{_format_huf_short(max_y * frac)} Ft", axis_font, axis_rgba)

    coords = [
        (pad_l + (i + 0.5) * slot_w, base_y - (val / max_y) * plot_h)
        for i, val in enumerate(cumulative)
    ]
    line_col = theme.lime if theme.is_dark else theme.stress_low
    line_rgba = _color_rgba(line_col)
    if len(coords) >= 2:
        poly = [(coords[0][0], base_y), *coords, (coords[-1][0], base_y)]
        draw.polygon(poly, fill=_color_rgba(line_col, 0.20))
        draw.line(coords, fill=line_rgba, width=int(round(2.8 * s)), joint="curve")

    stride = max(1, n // (5 if compact else 8))
    bg_rgba = _color_rgba(theme.bg)
    for idx, (cx, cy) in enumerate(coords):
        if idx % stride == 0 or idx == len(coords) - 1:
            r = (4.2 if idx == len(coords) - 1 else 2.8) * s
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=bg_rgba, outline=line_rgba, width=2 * s)

    draw.line([(pad_l, base_y), (W - pad_r, base_y)], fill=_color_rgba(theme.border), width=s)
    tick_count = min(n, 4 if compact else 7)
    step_idx = max(1, (n - 1) // max(1, tick_count - 1)) if n > 1 else 1
    shown = list(range(0, n, step_idx))
    if (n - 1) not in shown:
        shown.append(n - 1)
    for idx in shown:
        cx = pad_l + (idx + 0.5) * slot_w
        _draw_text_center(draw, cx, H - 14 * s, days_data[idx].date.strftime("%b %d"), axis_font, axis_rgba)

    return _encode_png(img, w, h)


def build_brand_wave_png(
    theme: WarrenTheme,
    compact: bool = False,
) -> bytes:
    """Crisp 2x HiDPI PNG: Delicate multi-strand blue/teal sine-wave interference banner.

    Matches the rhythmic interference wave motif in ``materials/warren_brand_preview.jpg``.
    """
    w = 420 if compact else 960
    h = 34 if compact else 42
    scale = 2
    W, H = w * scale, h * scale
    img = Image.new("RGBA", (W, H), _color_rgba(theme.surface, 0.0))
    draw = ImageDraw.Draw(img, "RGBA")

    mid = H / 2.0
    steps = 160 if compact else 240
    strands = [
        (theme.blue_primary, 0.28, 1.4, 3.6 if compact else 6.0, 0.0, 0.30),
        ("#14B8A6", 0.30, 1.3, 4.2 if compact else 6.8, 0.9, 0.26),
        (theme.blue_bright, 0.25, 1.2, 3.1 if compact else 5.2, 1.8, 0.32),
        ("#64748B" if not theme.is_dark else "#93C5FD", 0.20, 1.1, 4.7 if compact else 7.4, 2.6, 0.22),
        (theme.lime if theme.is_dark else theme.blue_primary, 0.22, 1.1, 3.9 if compact else 6.3, 3.5, 0.24),
    ]

    for col, opacity, width_px, freq, phase, amp in strands:
        pts: list[tuple[float, float]] = []
        for i in range(steps + 1):
            frac = i / steps
            x = frac * W
            angle = frac * math.pi * freq + phase
            y = mid + math.sin(angle) * (H * amp) * (0.75 + 0.25 * math.cos(frac * math.pi * 2.0 + phase))
            pts.append((x, y))
        draw.line(pts, fill=_color_rgba(col, opacity), width=max(1, int(round(width_px * scale))), joint="curve")

    return _encode_png(img, w, h)
