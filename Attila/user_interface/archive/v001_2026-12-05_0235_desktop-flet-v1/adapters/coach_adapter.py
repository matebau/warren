"""Warren Coach adapter socket (`CoachProvider` + `MockCoachProvider`).

Uses compact context packing (~500 tokens) as documented in
``Tutorials for Attila/how_to_plug_in_ai_coach_agent.txt`` so swapping in
Google Gemini (``google-genai``) later requires zero changes to any Flet view.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass
class CoachContext:
    """Compact ~350-500 token summary of the user's patterns, schedule, & deals."""

    today_iso: str
    phase: str
    stress_score: int
    stress_level: str
    busy_hours_today: float
    free_slots_today: list[str]
    avg_steps_7d: int
    avg_sleep_7d: float
    total_spend_7d_huf: int
    impulse_spend_7d_huf: int
    impulse_count_7d: int
    normal_avg_steps: int
    stress_avg_steps: int
    steps_drop_pct: float
    normal_daily_treat_huf: int
    stress_daily_treat_huf: int
    treat_increase_pct: float
    weekly_budget_huf: int
    treat_cap_huf: int
    coach_tone: str = "Supportive Buddy"
    top_deals: list[str] = field(default_factory=list)
    upcoming_events: list[str] = field(default_factory=list)
    stress_period_notes: list[str] = field(default_factory=list)


@dataclass
class CoachReply:
    """Structured response returned by ``CoachProvider``."""

    verdict: str  # "PAUSE" | "SWAP" | "GO AHEAD" | "INSIGHT"
    headline: str
    message: str
    alternative: str = ""
    cited_metrics: list[str] = field(default_factory=list)


@runtime_checkable
class CoachProvider(Protocol):
    """Wall-socket protocol for Warren's behavioral finance coach."""

    def check_purchase(
        self,
        item: str,
        price_huf: int,
        mood: str,
        context: CoachContext,
    ) -> CoachReply:
        ...

    def ask(self, question: str, context: CoachContext) -> CoachReply:
        ...

    def generate_daily_nudge(self, context: CoachContext) -> str:
        ...

    def reply(self, user_message: str, context: CoachContext) -> str:
        ...


def build_compact_context(state: Any) -> CoachContext:
    """Pre-aggregate ``AppState`` into a compact ~500-token ``CoachContext``."""
    days = getattr(state, "days", []) or []
    stats = getattr(state, "correlation", None)
    recent_7 = days[-7:] if len(days) >= 7 else days
    focus_day = days[-1] if days else None

    if focus_day is not None:
        today_iso = focus_day.date.isoformat()
        phase = focus_day.summary.phase_hint
        stress_score = focus_day.summary.stress_score
        stress_level = focus_day.summary.stress_level
        busy_hours_today = focus_day.summary.total_busy_hours
        free_slots_today = [
            f"{slot.start.strftime('%H:%M')}-{slot.end.strftime('%H:%M')} ({slot.duration_minutes}m)"
            for slot in focus_day.summary.free_slots[:3]
        ]
    else:
        today_iso = "2026-12-14"
        phase = "normal"
        stress_score = 35
        stress_level = "low"
        busy_hours_today = 5.0
        free_slots_today = ["16:00-18:00 (120m)"]

    avg_steps_7d = (
        int(round(sum(d.steps for d in recent_7) / len(recent_7))) if recent_7 else 6500
    )
    avg_sleep_7d = (
        round(sum(d.sleep_hours for d in recent_7) / len(recent_7), 1) if recent_7 else 7.2
    )
    total_spend_7d_huf = sum(d.total_spend_huf for d in recent_7)
    impulse_spend_7d_huf = sum(d.impulse_spend_huf for d in recent_7)
    impulse_count_7d = sum(d.impulse_count for d in recent_7)

    top_deals = [
        f"{r.deal.item_name}: {r.deal.store} {r.deal.price_huf:,} Ft vs {r.usual_store} "
        f"{r.deal.original_price_huf or r.deal.price_huf:,} Ft (save {r.savings_huf:,} Ft, +{r.extra_walk_m}m)"
        for r in (getattr(state, "deal_routes", []) or [])[:3]
    ]

    matched_events = getattr(state, "matched_events", []) or []
    fitting = [m for m in matched_events if m.fits_free_slot]
    event_pool = fitting[:2] if fitting else matched_events[:2]
    upcoming_events = [
        f"{m.event.start.strftime('%Y-%m-%d %H:%M')} {m.event.title} ({m.perk or 'Free'})"
        for m in event_pool
    ]

    stress_notes = [
        f"{sp.start_date.isoformat()}..{sp.end_date.isoformat()} "
        f"(peak {sp.peak_stress_score}/100, {sp.exam_count} exams)"
        for sp in (getattr(state, "stress_periods", []) or [])[:3]
    ]

    return CoachContext(
        today_iso=today_iso,
        phase=phase,
        stress_score=stress_score,
        stress_level=stress_level,
        busy_hours_today=busy_hours_today,
        free_slots_today=free_slots_today,
        avg_steps_7d=avg_steps_7d,
        avg_sleep_7d=avg_sleep_7d,
        total_spend_7d_huf=total_spend_7d_huf,
        impulse_spend_7d_huf=impulse_spend_7d_huf,
        impulse_count_7d=impulse_count_7d,
        normal_avg_steps=getattr(stats, "normal_avg_steps", 8000),
        stress_avg_steps=getattr(stats, "stress_avg_steps", 3500),
        steps_drop_pct=getattr(stats, "steps_drop_pct", 50.0),
        normal_daily_treat_huf=getattr(stats, "normal_daily_impulse_huf", 900),
        stress_daily_treat_huf=getattr(stats, "stress_daily_impulse_huf", 3600),
        treat_increase_pct=getattr(stats, "impulse_increase_pct", 250.0),
        weekly_budget_huf=getattr(state, "weekly_budget_huf", 35000),
        treat_cap_huf=getattr(state, "treat_cap_huf", 8000),
        coach_tone=getattr(state, "coach_tone", "Supportive Buddy"),
        top_deals=top_deals,
        upcoming_events=upcoming_events,
        stress_period_notes=stress_notes,
    )


class MockCoachProvider:
    """Offline rule-based coach citing real computed stats from ``CoachContext``."""

    def _tone_prefix(self, tone: str) -> str:
        if tone == "Data-Driven Physicist":
            return "Signal check: "
        if tone == "Strict Saver":
            return "Budget guardrail: "
        return "Hey! "

    def check_purchase(
        self,
        item: str,
        price_huf: int,
        mood: str,
        context: CoachContext,
    ) -> CoachReply:
        clean_item = (item or "this purchase").strip()
        clean_mood = (mood or "Planned").strip()
        prefix = self._tone_prefix(context.coach_tone)
        cap_pct = int(round((price_huf / max(1, context.treat_cap_huf)) * 100))
        top_deal = context.top_deals[0] if context.top_deals else "Lidl / Aldi indicative deal"
        top_event = context.upcoming_events[0] if context.upcoming_events else "a 15-minute campus walk"

        if clean_mood in ("Stressed", "Tired", "Hungry") and price_huf >= 1200:
            verdict = "PAUSE" if price_huf >= 2500 else "SWAP"
            headline = f"{verdict}: {clean_mood} impulse trigger detected ({price_huf:,} Ft)"
            message = (
                f"{prefix}Buying '{clean_item}' ({price_huf:,} Ft = {cap_pct}% of your "
                f"{context.treat_cap_huf:,} Ft weekly treat cap) while feeling {clean_mood.lower()} "
                f"matches your stress pattern: on high-stress days your steps drop {context.steps_drop_pct:.0f}% "
                f"({context.normal_avg_steps:,} -> {context.stress_avg_steps:,}/day) and comfort spending "
                f"jumps +{context.treat_increase_pct:.0f}% ({context.stress_daily_treat_huf:,} Ft/day)."
            )
            alternative = (
                f"Try a 10-minute reset first, or swap to an indicative deal: {top_deal}. "
                f"Upcoming free recharge: {top_event}."
            )
        elif clean_mood == "Planned" and price_huf <= context.weekly_budget_huf * 0.35:
            verdict = "GO AHEAD"
            headline = f"GO AHEAD: Fits your planned budget ({price_huf:,} Ft)"
            message = (
                f"{prefix}'{clean_item}' is marked Planned and stays well within your "
                f"{context.weekly_budget_huf:,} Ft weekly budget (7-day spend so far: "
                f"{context.total_spend_7d_huf:,} Ft)."
            )
            alternative = f"Tip: compare against indicative Arfigyelo prices first ({top_deal})."
        else:
            verdict = "SWAP"
            headline = f"SWAP: Worth double-checking ({price_huf:,} Ft)"
            message = (
                f"{prefix}'{clean_item}' takes {cap_pct}% of your weekly treat cap "
                f"({context.treat_cap_huf:,} Ft). Your 7-day impulse spend is already "
                f"{context.impulse_spend_7d_huf:,} Ft across {context.impulse_count_7d} purchases."
            )
            alternative = f"Cheaper indicative option: {top_deal}."

        return CoachReply(
            verdict=verdict,
            headline=headline,
            message=message,
            alternative=alternative,
            cited_metrics=[
                f"Steps drop on stress days: -{context.steps_drop_pct:.0f}%",
                f"Treat spend on stress days: {context.stress_daily_treat_huf:,} Ft/day",
                f"7d impulse spend: {context.impulse_spend_7d_huf:,} Ft",
            ],
        )

    def ask(self, question: str, context: CoachContext) -> CoachReply:
        q = (question or "").strip().lower()
        prefix = self._tone_prefix(context.coach_tone)

        if any(k in q for k in ("december", "spend", "more", "why", "exam", "impulse")):
            period_str = (
                "; ".join(context.stress_period_notes[:2])
                if context.stress_period_notes
                else "mid-December exam crunch"
            )
            return CoachReply(
                verdict="INSIGHT",
                headline="Stress-driven comfort spending spike detected",
                message=(
                    f"{prefix}During your detected stress periods ({period_str}), your daily steps "
                    f"fell {context.steps_drop_pct:.0f}% ({context.normal_avg_steps:,} -> "
                    f"{context.stress_avg_steps:,} steps/day) while impulse/treat spending surged "
                    f"+{context.treat_increase_pct:.0f}% ({context.normal_daily_treat_huf:,} -> "
                    f"{context.stress_daily_treat_huf:,} Ft/day), mostly late-evening delivery and quick snacks."
                ),
                alternative=(
                    "Pre-stock groceries on a low-stress Free Slot so exam evenings don't trigger Wolt/Foodora orders."
                ),
                cited_metrics=[
                    f"Normal vs Stress steps: {context.normal_avg_steps:,} vs {context.stress_avg_steps:,}",
                    f"Normal vs Stress impulse spend: {context.normal_daily_treat_huf:,} vs {context.stress_daily_treat_huf:,} Ft/day",
                ],
            )

        if any(k in q for k in ("free", "window", "slot", "schedule", "when", "pizza", "event")):
            slots = ", ".join(context.free_slots_today) if context.free_slots_today else "16:00-18:00"
            evts = "; ".join(context.upcoming_events) if context.upcoming_events else "Check Schedule tab"
            return CoachReply(
                verdict="INSIGHT",
                headline="Best free windows & zero-cost campus events",
                message=(
                    f"{prefix}On your latest tracked day ({context.today_iso}), your detected waking-hours "
                    f"free slots are: {slots}. Using a free slot for a quick Aldi/Lidl run avoids "
                    "late-night convenience markups."
                ),
                alternative=f"Matching free events: {evts}",
                cited_metrics=[
                    f"Busy hours: {context.busy_hours_today:.1f}h",
                    f"Free slots found: {len(context.free_slots_today)}",
                ],
            )

        if any(k in q for k in ("step", "health", "walk", "sleep", "link", "correlat")):
            return CoachReply(
                verdict="INSIGHT",
                headline="Strong inverse link between steps and impulse spending",
                message=(
                    f"{prefix}Your data shows a clear behavioral coupling: when calendar stress climbs "
                    f"into exam/crunch periods, steps drop {context.steps_drop_pct:.0f}% "
                    f"(to {context.stress_avg_steps:,}/day, 7d avg sleep {context.avg_sleep_7d:.1f}h) "
                    f"and impulse treats jump +{context.treat_increase_pct:.0f}%."
                ),
                alternative=(
                    "Even a 20-minute walk to a cheaper Lidl/Aldi (+180m-220m detour) boosts steps AND saves 200-600 Ft."
                ),
                cited_metrics=[
                    f"Steps drop: -{context.steps_drop_pct:.0f}%",
                    f"7d avg steps: {context.avg_steps_7d:,}",
                    f"7d avg sleep: {context.avg_sleep_7d:.1f}h",
                ],
            )

        top_deal = context.top_deals[0] if context.top_deals else "Lidl/Aldi indicative deals"
        return CoachReply(
            verdict="INSIGHT",
            headline="Warren Snapshot: Stress, Steps & Spending",
            message=(
                f"{prefix}Over the last 7 days you spent {context.total_spend_7d_huf:,} Ft "
                f"({context.impulse_spend_7d_huf:,} Ft across {context.impulse_count_7d} impulse-risk buys) "
                f"while averaging {context.avg_steps_7d:,} steps/day and {context.avg_sleep_7d:.1f}h sleep. "
                f"Across your 60-day history, high-stress periods raise impulse spending by +{context.treat_increase_pct:.0f}%."
            ),
            alternative=f"Quick win: {top_deal} (indicative Arfigyelo price).",
            cited_metrics=[
                f"7d spend: {context.total_spend_7d_huf:,} Ft",
                f"Weekly budget: {context.weekly_budget_huf:,} Ft",
            ],
        )

    def generate_daily_nudge(self, context: CoachContext) -> str:
        return (
            f"Steps drop {context.steps_drop_pct:.0f}% during your exam crunch while impulse treats "
            f"rise +{context.treat_increase_pct:.0f}%. Protect your {context.treat_cap_huf:,} Ft "
            "treat cap by shopping during a detected Free Slot."
        )

    def reply(self, user_message: str, context: CoachContext) -> str:
        r = self.ask(user_message, context)
        return f"{r.headline} — {r.message} {r.alternative}".strip()
