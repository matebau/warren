"""Pure-Python SVG chart generator for Warren (Flet 1.1.4 compatible).

Zero external dependencies — renders crisp vector SVGs that adapt to both
Warren Light Mode and Dark Mode and display via ``ft.Image(src=svg.encode())``.
"""

from __future__ import annotations

import math
from typing import Sequence

from .state import DayRecord
from .theme import WarrenTheme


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


def build_overlay_chart_svg(
    days_data: Sequence[DayRecord],
    theme: WarrenTheme,
    width: int = 940,
    height: int = 340,
) -> str:
    """Unified multi-signal time-series: Stress bands + Steps line + Spending bars."""
    if not days_data:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">'
            f'<rect width="{width}" height="{height}" rx="12" fill="{theme.surface}"/>'
            f'<text x="{width // 2}" y="{height // 2}" text-anchor="middle" '
            f'fill="{theme.text_muted}" font-family="Segoe UI, sans-serif" font-size="14">'
            "No telemetry data in selected window.</text></svg>"
        )

    pad_l, pad_r, pad_t, pad_b = 58, 62, 46, 42
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    n = len(days_data)
    slot_w = plot_w / max(1, n)

    max_steps = _nice_max(max((d.steps for d in days_data), default=10000) * 1.08, 6000)
    max_spend = _nice_max(max((d.total_spend_huf for d in days_data), default=8000) * 1.15, 4000)

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">',
        f'<rect width="{width}" height="{height}" rx="12" fill="{theme.surface}"/>',
    ]

    # Top Legend
    legend_y = 22
    legend_items = [
        (pad_l, theme.stress_high, "Stress Band (High/Crit)", "rect", 0.25),
        (pad_l + 178, theme.blue_primary, "Daily Steps (left axis)", "line", 1.0),
        (pad_l + 355, theme.chart_bar_normal, "Normal Spend (HUF)", "rect", 0.85),
        (pad_l + 520, theme.chart_bar_impulse, "Impulse Spend (HUF)", "rect", 0.95),
    ]
    for lx, col, label, kind, op in legend_items:
        if kind == "line":
            parts.append(
                f'<line x1="{lx}" y1="{legend_y - 4}" x2="{lx + 16}" y2="{legend_y - 4}" '
                f'stroke="{col}" stroke-width="3" stroke-linecap="round"/>'
            )
        else:
            parts.append(
                f'<rect x="{lx}" y="{legend_y - 10}" width="12" height="12" rx="3" '
                f'fill="{col}" fill-opacity="{op}"/>'
            )
        parts.append(
            f'<text x="{lx + 20}" y="{legend_y}" fill="{theme.text_secondary}" '
            f'font-family="Segoe UI, sans-serif" font-size="11.5" font-weight="600">{_esc(label)}</text>'
        )

    # Shaded stress bands in background
    for i, d in enumerate(days_data):
        lvl = d.summary.stress_level
        if lvl in ("high", "critical") or d.is_in_stress_period:
            band_fill = theme.stress_band_high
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
    ticks = 4
    for t in range(ticks + 1):
        frac = t / ticks
        y = pad_t + plot_h - frac * plot_h
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.2f}" x2="{width - pad_r}" y2="{y:.2f}" '
            f'stroke="{theme.chart_grid}" stroke-width="1" stroke-dasharray="3,3"/>'
        )
        step_val = int(round(max_steps * frac))
        spend_val = max_spend * frac
        parts.append(
            f'<text x="{pad_l - 8}" y="{y + 4:.2f}" text-anchor="end" fill="{theme.blue_primary}" '
            f'font-family="Segoe UI, sans-serif" font-size="10.5">{_format_huf_short(step_val)}</text>'
        )
        parts.append(
            f'<text x="{width - pad_r + 8}" y="{y + 4:.2f}" text-anchor="start" fill="{theme.chart_axis}" '
            f'font-family="Segoe UI, sans-serif" font-size="10.5">{_format_huf_short(spend_val)} Ft</text>'
        )

    # Spending bars (normal + impulse stacked)
    bar_w = max(3.0, min(18.0, slot_w * 0.62))
    for i, d in enumerate(days_data):
        if d.total_spend_huf <= 0:
            continue
        cx = pad_l + (i + 0.5) * slot_w
        bx = cx - bar_w / 2.0
        normal_huf = max(0, d.total_spend_huf - d.impulse_spend_huf)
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
            f'<polyline fill="none" stroke="{theme.blue_primary}" stroke-width="2.6" '
            f'stroke-linejoin="round" stroke-linecap="round" points="{" ".join(pts)}"/>'
        )
    dot_stride = 1 if n <= 14 else (2 if n <= 35 else 4)
    for idx, (cx, cy) in enumerate(dot_coords):
        if idx % dot_stride == 0 or idx == len(dot_coords) - 1:
            parts.append(
                f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="3.2" fill="{theme.bg}" '
                f'stroke="{theme.blue_primary}" stroke-width="2"/>'
            )

    # X-axis baseline + date ticks
    parts.append(
        f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{width - pad_r}" y2="{pad_t + plot_h}" '
        f'stroke="{theme.border}" stroke-width="1.2"/>'
    )
    tick_count = min(n, 8)
    step_idx = max(1, (n - 1) // max(1, tick_count - 1)) if n > 1 else 1
    shown_indices = list(range(0, n, step_idx))
    if (n - 1) not in shown_indices:
        shown_indices.append(n - 1)

    for idx in shown_indices:
        d = days_data[idx]
        cx = pad_l + (idx + 0.5) * slot_w
        parts.append(
            f'<text x="{cx:.2f}" y="{height - 14}" text-anchor="middle" fill="{theme.chart_axis}" '
            f'font-family="Segoe UI, sans-serif" font-size="10.5">{d.date.strftime("%b %d")}</text>'
        )

    parts.append("</svg>")
    return "".join(parts)


def build_stacked_subplots_svg(
    days_data: Sequence[DayRecord],
    theme: WarrenTheme,
    width: int = 940,
    height: int = 440,
) -> str:
    """Physicist-style 3 synchronized subplots sharing the same X time axis."""
    if not days_data:
        return build_overlay_chart_svg(days_data, theme, width=width, height=height)

    pad_l, pad_r = 58, 26
    plot_w = width - pad_l - pad_r
    n = len(days_data)
    slot_w = plot_w / max(1, n)

    panel_specs = [
        ("1. Calendar Stress Score (0–100)", 22, 112),
        ("2. Daily Steps (Health Connect)", 152, 112),
        ("3. Daily Spending (HUF · Impulse Highlighted)", 282, 118),
    ]

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">',
        f'<rect width="{width}" height="{height}" rx="12" fill="{theme.surface}"/>',
    ]

    # Shared stress-band vertical guides across all 3 panels
    for i, d in enumerate(days_data):
        if d.summary.stress_level in ("high", "critical") or d.is_in_stress_period:
            bx = pad_l + i * slot_w
            for _, py, ph in panel_specs:
                parts.append(
                    f'<rect x="{bx:.2f}" y="{py + 12}" width="{slot_w + 0.6:.2f}" '
                    f'height="{ph - 12}" fill="{theme.stress_band_high}"/>'
                )

    # Panel 1: Stress Score (0-100)
    title1, py1, ph1 = panel_specs[0]
    p1_top, p1_bot = py1 + 14, py1 + ph1
    p1_h = p1_bot - p1_top
    parts.append(
        f'<text x="{pad_l}" y="{py1 + 6}" fill="{theme.text_primary}" '
        f'font-family="Segoe UI, sans-serif" font-size="11.5" font-weight="700">{_esc(title1)}</text>'
    )
    for val in (0, 50, 100):
        y = p1_bot - (val / 100.0) * p1_h
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.2f}" x2="{width - pad_r}" y2="{y:.2f}" '
            f'stroke="{theme.chart_grid}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{y + 3.5:.2f}" text-anchor="end" fill="{theme.chart_axis}" '
            f'font-family="Segoe UI, sans-serif" font-size="10">{val}</text>'
        )
    # Threshold line at 55
    th_y = p1_bot - 0.55 * p1_h
    parts.append(
        f'<line x1="{pad_l}" y1="{th_y:.2f}" x2="{width - pad_r}" y2="{th_y:.2f}" '
        f'stroke="{theme.stress_high}" stroke-width="1.2" stroke-dasharray="4,3"/>'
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
            f'<polygon points="{area_pts}" fill="{theme.stress_high}" fill-opacity="0.16"/>'
        )
        parts.append(
            f'<polyline fill="none" stroke="{theme.stress_high}" stroke-width="2.2" '
            f'stroke-linejoin="round" points="{" ".join(s_pts)}"/>'
        )

    # Panel 2: Daily Steps
    title2, py2, ph2 = panel_specs[1]
    p2_top, p2_bot = py2 + 14, py2 + ph2
    p2_h = p2_bot - p2_top
    max_steps = _nice_max(max((d.steps for d in days_data), default=10000) * 1.1, 6000)
    parts.append(
        f'<text x="{pad_l}" y="{py2 + 6}" fill="{theme.text_primary}" '
        f'font-family="Segoe UI, sans-serif" font-size="11.5" font-weight="700">{_esc(title2)}</text>'
    )
    for frac in (0.0, 0.5, 1.0):
        y = p2_bot - frac * p2_h
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.2f}" x2="{width - pad_r}" y2="{y:.2f}" '
            f'stroke="{theme.chart_grid}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{y + 3.5:.2f}" text-anchor="end" fill="{theme.chart_axis}" '
            f'font-family="Segoe UI, sans-serif" font-size="10">{_format_huf_short(max_steps * frac)}</text>'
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
        f'font-family="Segoe UI, sans-serif" font-size="11.5" font-weight="700">{_esc(title3)}</text>'
    )
    for frac in (0.0, 0.5, 1.0):
        y = p3_bot - frac * p3_h
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.2f}" x2="{width - pad_r}" y2="{y:.2f}" '
            f'stroke="{theme.chart_grid}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{y + 3.5:.2f}" text-anchor="end" fill="{theme.chart_axis}" '
            f'font-family="Segoe UI, sans-serif" font-size="10">{_format_huf_short(max_spend * frac)}</text>'
        )
    bar_w = max(3.0, min(16.0, slot_w * 0.65))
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
    tick_count = min(n, 8)
    step_idx = max(1, (n - 1) // max(1, tick_count - 1)) if n > 1 else 1
    shown_indices = list(range(0, n, step_idx))
    if (n - 1) not in shown_indices:
        shown_indices.append(n - 1)

    for idx in shown_indices:
        d = days_data[idx]
        cx = pad_l + (idx + 0.5) * slot_w
        parts.append(
            f'<text x="{cx:.2f}" y="{height - 12}" text-anchor="middle" fill="{theme.chart_axis}" '
            f'font-family="Segoe UI, sans-serif" font-size="10.5">{d.date.strftime("%b %d")}</text>'
        )

    parts.append("</svg>")
    return "".join(parts)


def build_brand_wave_svg(
    theme: WarrenTheme,
    width: int = 940,
    height: int = 34,
) -> str:
    """Subtle Warren sine/wave-interference divider inspired by the brand preview."""
    pts1: list[str] = []
    pts2: list[str] = []
    mid = height / 2.0
    steps = 120
    for i in range(steps + 1):
        x = (i / steps) * width
        t = (i / steps) * math.pi * 6.0
        y1 = mid + math.sin(t) * (height * 0.28)
        y2 = mid + math.sin(t * 1.15 + 0.9) * (height * 0.22)
        pts1.append(f"{x:.1f},{y1:.1f}")
        pts2.append(f"{x:.1f},{y2:.1f}")

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">'
        f'<polyline fill="none" stroke="{theme.blue_primary}" stroke-opacity="0.38" '
        f'stroke-width="1.8" points="{" ".join(pts1)}"/>'
        f'<polyline fill="none" stroke="{theme.lime}" stroke-opacity="0.72" '
        f'stroke-width="2.0" points="{" ".join(pts2)}"/>'
        "</svg>"
    )
