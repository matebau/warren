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
    estimated_savings_huf: int = 0
    monthly_income_huf: int = 320000
    total_fixed_bills_huf: int = 146000
    monthly_savings_goal_huf: int = 50000
    disposable_income_huf: int = 124000
    daily_safe_spend_huf: int = 4133
    coach_tone: str = "Friendly Check-In"
    top_deals: list[str] = field(default_factory=list)
    upcoming_events: list[str] = field(default_factory=list)
    stress_period_notes: list[str] = field(default_factory=list)


@dataclass
class CoachReply:
    """Structured response returned by ``CoachProvider``."""

    verdict: str  # "PAUSE" | "SWAP" | "GO AHEAD" | "INSIGHT" | "CHECK-IN"
    headline: str
    message: str
    alternative: str = ""
    cited_metrics: list[str] = field(default_factory=list)


@runtime_checkable
class CoachProvider(Protocol):
    """Wall-socket protocol for Warren's everyday spending-awareness coach."""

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
        f"(busy peak {sp.peak_stress_score}/100)"
        for sp in (getattr(state, "stress_periods", []) or [])[:3]
    ]

    plan = getattr(state, "financial_plan", None)
    monthly_income_huf = getattr(plan, "monthly_income_huf", 320000)
    total_fixed_bills_huf = getattr(plan, "total_fixed_bills_huf", 146000)
    monthly_savings_goal_huf = getattr(plan, "monthly_savings_goal_huf", 50000)
    disposable_income_huf = getattr(plan, "disposable_income_huf", 124000)
    daily_safe_spend_huf = getattr(plan, "daily_safe_spend_huf", 4133)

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
        estimated_savings_huf=getattr(state, "estimated_savings_huf", 0),
        monthly_income_huf=monthly_income_huf,
        total_fixed_bills_huf=total_fixed_bills_huf,
        monthly_savings_goal_huf=monthly_savings_goal_huf,
        disposable_income_huf=disposable_income_huf,
        daily_safe_spend_huf=daily_safe_spend_huf,
        coach_tone=getattr(state, "coach_tone", "Friendly Check-In"),
        top_deals=top_deals,
        upcoming_events=upcoming_events,
        stress_period_notes=stress_notes,
    )


class MockCoachProvider:
    """Offline friendly coach citing real computed stats from ``CoachContext``."""

    def _tone_prefix(self, tone: str) -> str:
        if tone in ("Data-Focused", "Data-Driven Physicist"):
            return "Looking at your numbers: "
        if tone in ("Minimal Nudges", "Strict Saver"):
            return "Quick note: "
        return "Hey! "

    def generate_proactive_checkin(self, context: CoachContext) -> str:
        """Warm, everyday-human check-in citing schedule, steps, & Financial Planner safe spend."""
        return (
            "Hey, just checking in — you've had a packed few days and fewer walks "
            f"(averaging {context.avg_steps_7d:,} steps/day lately), which is when impulse "
            f"spending tends to sneak up. Your safe daily spend after fixed bills and savings "
            f"is ~{context.daily_safe_spend_huf:,} Ft/day. Everything going okay? Want to look "
            "at your trends together?"
        )

    def check_purchase(
        self,
        item: str,
        price_huf: int,
        mood: str,
        context: CoachContext,
    ) -> CoachReply:
        """Kept for CoachProvider protocol compatibility."""
        clean_item = (item or "this purchase").strip()
        clean_mood = (mood or "Planned").strip()
        prefix = self._tone_prefix(context.coach_tone)
        cap_pct = int(round((price_huf / max(1, context.treat_cap_huf)) * 100))
        top_deal = context.top_deals[0] if context.top_deals else "a nearby indicative grocery deal"
        top_event = context.upcoming_events[0] if context.upcoming_events else "a quick neighborhood walk"

        if clean_mood in ("Stressed", "Busy", "Tired", "Hungry") and price_huf >= 1200:
            verdict = "PAUSE" if price_huf >= 2500 else "SWAP"
            headline = f"{verdict}: Worth a quick pause ({price_huf:,} Ft)"
            message = (
                f"{prefix}'{clean_item}' ({price_huf:,} Ft = {cap_pct}% of your "
                f"{context.treat_cap_huf:,} Ft weekly treat target) is popping up on a busy/tired day. "
                f"On packed days your steps usually dip {context.steps_drop_pct:.0f}% "
                f"({context.normal_avg_steps:,} -> {context.stress_avg_steps:,}/day) and unplanned treats "
                f"tend to climb +{context.treat_increase_pct:.0f}% ({context.stress_daily_treat_huf:,} Ft/day)."
            )
            alternative = (
                f"Try a 10-minute breather first, or check this indicative swap: {top_deal}. "
                f"Free idea coming up: {top_event}."
            )
        elif clean_mood == "Planned" and price_huf <= context.weekly_budget_huf * 0.35:
            verdict = "GO AHEAD"
            headline = f"GO AHEAD: Fits your weekly plan ({price_huf:,} Ft)"
            message = (
                f"{prefix}'{clean_item}' is planned and stays comfortably within your "
                f"{context.weekly_budget_huf:,} Ft weekly target (7-day spend so far: "
                f"{context.total_spend_7d_huf:,} Ft)."
            )
            alternative = f"Handy tip: compare indicative Árfigyelő prices first ({top_deal})."
        else:
            verdict = "SWAP"
            headline = f"SWAP: Worth a second look ({price_huf:,} Ft)"
            message = (
                f"{prefix}'{clean_item}' is about {cap_pct}% of your weekly treat target "
                f"({context.treat_cap_huf:,} Ft). Your 7-day unplanned spend is currently "
                f"{context.impulse_spend_7d_huf:,} Ft across {context.impulse_count_7d} buys."
            )
            alternative = f"Cheaper indicative option: {top_deal}."

        return CoachReply(
            verdict=verdict,
            headline=headline,
            message=message,
            alternative=alternative,
            cited_metrics=[
                f"Busy-day steps: -{context.steps_drop_pct:.0f}%",
                f"Busy-day treats: {context.stress_daily_treat_huf:,} Ft/day",
                f"7d unplanned spend: {context.impulse_spend_7d_huf:,} Ft",
            ],
        )

    def ask(self, question: str, context: CoachContext) -> CoachReply:
        q = (question or "").strip().lower()
        prefix = self._tone_prefix(context.coach_tone)

        if any(k in q for k in ("all good", "remind me later", "later", "no thanks")):
            return CoachReply(
                verdict="CHECK-IN",
                headline="Sounds good — I'll be here whenever you want to check in",
                message=(
                    f"{prefix}Glad to hear things are feeling steady. I'll keep quietly tracking "
                    f"your schedule, steps, and spending trends in the background. You've already "
                    f"built up around {context.estimated_savings_huf:,} Ft in smart savings!"
                ),
                alternative="Tap any chip or type a question anytime you want a quick trend recap.",
                cited_metrics=[
                    f"7d spend: {context.total_spend_7d_huf:,} Ft",
                    f"Estimated savings: {context.estimated_savings_huf:,} Ft",
                ],
            )

        if any(k in q for k in ("last 7", "7 day", "review", "week", "recap", "budget", "planner", "safe")):
            budget_left = context.weekly_budget_huf - context.total_spend_7d_huf
            budget_note = (
                f"{budget_left:,} Ft left under your {context.weekly_budget_huf:,} Ft weekly target."
                if budget_left >= 0
                else f"{abs(budget_left):,} Ft above your {context.weekly_budget_huf:,} Ft weekly target."
            )
            return CoachReply(
                verdict="INSIGHT",
                headline="Your last 7 days & safe-spend pace",
                message=(
                    f"{prefix}Over the past 7 days you spent {context.total_spend_7d_huf:,} Ft "
                    f"({context.impulse_spend_7d_huf:,} Ft across {context.impulse_count_7d} unplanned buys) — "
                    f"that leaves {budget_note} Based on your Financial Planner ({context.monthly_income_huf:,} Ft income, "
                    f"{context.total_fixed_bills_huf:,} Ft fixed bills, {context.monthly_savings_goal_huf:,} Ft savings goal), "
                    f"your safe daily spend is ~{context.daily_safe_spend_huf:,} Ft/day ({context.disposable_income_huf:,} Ft/mo). "
                    f"You averaged {context.avg_steps_7d:,} steps/day and {context.avg_sleep_7d:.1f}h sleep."
                ),
                alternative=(
                    "Try grabbing groceries during one of your calmer free windows so tired evenings "
                    "don't turn into pricey delivery orders."
                ),
                cited_metrics=[
                    f"Safe daily spend: ~{context.daily_safe_spend_huf:,} Ft/day",
                    f"7d spend: {context.total_spend_7d_huf:,} Ft",
                    f"7d avg steps: {context.avg_steps_7d:,}",
                ],
            )

        if any(k in q for k in ("trigger", "december", "spend", "more", "why", "impulse", "busy")):
            period_str = (
                "; ".join(context.stress_period_notes[:2])
                if context.stress_period_notes
                else "your busiest calendar stretches"
            )
            return CoachReply(
                verdict="INSIGHT",
                headline="Where impulse spending tends to sneak up",
                message=(
                    f"{prefix}During your busiest stretches ({period_str}), your daily steps "
                    f"dip {context.steps_drop_pct:.0f}% ({context.normal_avg_steps:,} -> "
                    f"{context.stress_avg_steps:,} steps/day) while unplanned treats climb "
                    f"+{context.treat_increase_pct:.0f}% ({context.normal_daily_treat_huf:,} -> "
                    f"{context.stress_daily_treat_huf:,} Ft/day) — mostly evening delivery and quick snacks."
                ),
                alternative=(
                    "A quick grocery run during an open afternoon window keeps snacks on hand "
                    "and saves the late-night delivery markup."
                ),
                cited_metrics=[
                    f"Calm vs Busy steps: {context.normal_avg_steps:,} vs {context.stress_avg_steps:,}",
                    f"Calm vs Busy treats: {context.normal_daily_treat_huf:,} vs {context.stress_daily_treat_huf:,} Ft/day",
                ],
            )

        if any(k in q for k in ("free", "low-cost", "plan", "window", "slot", "schedule", "when", "pizza", "event")):
            slots = ", ".join(context.free_slots_today) if context.free_slots_today else "16:00-18:00"
            evts = "; ".join(context.upcoming_events) if context.upcoming_events else "Check Schedule tab"
            return CoachReply(
                verdict="INSIGHT",
                headline="Free & low-cost plans that fit your open windows",
                message=(
                    f"{prefix}On your latest tracked day ({context.today_iso}), your open waking-hours "
                    f"windows are: {slots}. Using an open window for a walk or a quick Lidl/Aldi stop "
                    "is an easy way to recharge without spending extra."
                ),
                alternative=f"Events that fit your free time: {evts}",
                cited_metrics=[
                    f"Busy hours: {context.busy_hours_today:.1f}h",
                    f"Open windows: {len(context.free_slots_today)}",
                ],
            )

        if any(k in q for k in ("step", "health", "walk", "sleep", "link", "correlat", "save", "saving")):
            return CoachReply(
                verdict="INSIGHT",
                headline="How movement, busy days & savings connect",
                message=(
                    f"{prefix}When your calendar gets packed, steps drop about {context.steps_drop_pct:.0f}% "
                    f"(to {context.stress_avg_steps:,}/day, 7d sleep {context.avg_sleep_7d:.1f}h) "
                    f"and unplanned buys rise +{context.treat_increase_pct:.0f}%. On calmer, more active "
                    f"weeks you stay well ahead — adding up to ~{context.estimated_savings_huf:,} Ft saved."
                ),
                alternative=(
                    "Even a 15-minute walk to a cheaper Lidl/Aldi (+180m–220m detour) gets your steps up "
                    "and saves 200–600 Ft on everyday staples."
                ),
                cited_metrics=[
                    f"Steps on busy days: -{context.steps_drop_pct:.0f}%",
                    f"7d avg steps: {context.avg_steps_7d:,}",
                    f"Money saved: {context.estimated_savings_huf:,} Ft",
                ],
            )

        top_deal = context.top_deals[0] if context.top_deals else "Lidl/Aldi indicative deals"
        return CoachReply(
            verdict="INSIGHT",
            headline="Your spending & habit snapshot",
            message=(
                f"{prefix}In the last 7 days you spent {context.total_spend_7d_huf:,} Ft "
                f"({context.impulse_spend_7d_huf:,} Ft unplanned across {context.impulse_count_7d} buys), "
                f"averaged {context.avg_steps_7d:,} steps/day, and built up roughly "
                f"{context.estimated_savings_huf:,} Ft in smart savings. Your safe daily spend "
                f"after fixed bills and savings is ~{context.daily_safe_spend_huf:,} Ft/day."
            ),
            alternative=f"Easy win this week: {top_deal} (indicative Árfigyelő price).",
            cited_metrics=[
                f"Safe daily spend: ~{context.daily_safe_spend_huf:,} Ft/day",
                f"7d spend: {context.total_spend_7d_huf:,} Ft",
                f"Weekly target: {context.weekly_budget_huf:,} Ft",
            ],
        )

    def generate_daily_nudge(self, context: CoachContext) -> str:
        return (
            f"On busier days your steps dip {context.steps_drop_pct:.0f}% and impulse treats "
            f"tend to climb +{context.treat_increase_pct:.0f}%. Your safe daily spend is "
            f"~{context.daily_safe_spend_huf:,} Ft/day — a quick grocery stop during an open "
            f"window helps keep your {context.treat_cap_huf:,} Ft weekly treat target comfortable."
        )

    def reply(self, user_message: str, context: CoachContext) -> str:
        r = self.ask(user_message, context)
        return f"{r.headline} — {r.message} {r.alternative}".strip()
