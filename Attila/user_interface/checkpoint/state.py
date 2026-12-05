"""Centralized application state and dynamic pattern analytics for Warren."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Literal, Optional, Sequence

from ._paths import ensure_attila_on_path

ensure_attila_on_path()

from Attila.calendar_integration.tz_utils import get_budapest_tz
from Attila.shared.models import (
    DailyHealthMetrics,
    DealRecommendation,
    PublicEvent,
    SpendingEntry,
    StressPeriod,
    WorkDaySummary,
)
from .adapters import (
    CalendarAdapter,
    CalendarLoadResult,
    CoachProvider,
    CoachReply,
    CsvDealsAdapter,
    CsvEventsAdapter,
    CsvHealthAdapter,
    CsvReceiptsAdapter,
    DealRouteInfo,
    FinancialPlan,
    MatchedPublicEvent,
    MockCoachProvider,
    PlannerStore,
    ProfileStore,
    UserProfile,
    build_compact_context,
)
from .adapters.calendar_adapter import CalendarMode, DEFAULT_MOCK_DAYS, DEFAULT_MOCK_START
from .theme import WarrenTheme, get_theme


@dataclass
class DayRecord:
    """Unified daily telemetry combining Calendar, Health, and Spending."""

    date: date
    summary: WorkDaySummary
    health: Optional[DailyHealthMetrics]
    steps: int
    sleep_hours: float
    active_minutes: int
    workout_count: int
    spending_entries: list[SpendingEntry] = field(default_factory=list)
    total_spend_huf: int = 0
    impulse_spend_huf: int = 0
    impulse_count: int = 0
    is_in_stress_period: bool = False


@dataclass
class CorrelationStats:
    """Dynamically computed busy-stretch vs calmer-day habit metrics."""

    normal_days: int
    stress_days: int
    normal_avg_steps: int
    stress_avg_steps: int
    steps_drop_pct: float
    normal_daily_spend_huf: int
    stress_daily_spend_huf: int
    spend_increase_pct: float
    normal_daily_impulse_huf: int
    stress_daily_impulse_huf: int
    impulse_increase_pct: float
    total_spend_huf: int
    total_impulse_huf: int
    impulse_share_pct: float
    peak_stress_period: Optional[StressPeriod] = None


def compute_daily_savings_series(
    days_data: Sequence[DayRecord],
    deals: Sequence[DealRecommendation],
    events: Sequence[MatchedPublicEvent],
) -> tuple[list[int], dict[str, int]]:
    """Compute cumulative daily Money Saved (HUF) & category breakdown.

    Combines three transparent everyday savings sources:
      1. Árfigyelő deal swaps on grocery-shopping days.
      2. Free community events that fit a detected Free Window (e.g. free pizza/meetup).
      3. Calmer, low-impulse days where unplanned spending stays low.
    """
    if not days_data:
        return [], {"deals": 0, "events": 0, "habits": 0}

    # Average savings per indicative deal swap (fallback 420 Ft)
    deal_diffs = [
        max(0, (d.original_price_huf - d.price_huf))
        for d in deals
        if d.original_price_huf is not None and d.original_price_huf > d.price_huf
    ]
    avg_deal_swap = int(round(sum(deal_diffs) / len(deal_diffs))) if deal_diffs else 420

    # Map dates that have fitting free community events
    fitting_event_dates: dict[date, int] = {}
    for m in events:
        if m.fits_free_slot and m.event.is_free:
            ev_date = m.event.start.date()
            val = 3200 if m.is_free_pizza else 2200
            fitting_event_dates[ev_date] = fitting_event_dates.get(ev_date, 0) + val

    cumulative: list[int] = []
    running_total = 0
    deals_total = 0
    events_total = 0
    habits_total = 0

    for idx, d in enumerate(days_data):
        day_saved = 0

        # 1. Grocery deal swap savings on grocery days
        has_groceries = any(e.category.lower() == "groceries" for e in d.spending_entries)
        if has_groceries:
            # Assume 2 indicative item swaps per grocery trip
            d_save = avg_deal_swap * 2
            deals_total += d_save
            day_saved += d_save

        # 2. Free community event fitting a free window
        if d.date in fitting_event_dates:
            e_save = fitting_event_dates[d.date]
            events_total += e_save
            day_saved += e_save

        # 3. Calmer low-impulse day habit awareness saving
        if d.impulse_spend_huf == 0 and d.summary.stress_score < 55:
            h_save = 450 if (idx % 2 == 0) else 350
            habits_total += h_save
            day_saved += h_save
        elif d.impulse_spend_huf > 0 and d.impulse_spend_huf <= 1000 and d.summary.stress_score < 55:
            h_save = 200
            habits_total += h_save
            day_saved += h_save

        running_total += day_saved
        cumulative.append(running_total)

    return cumulative, {
        "deals": deals_total,
        "events": events_total,
        "habits": habits_total,
    }


class AppState:
    """Holds UI preferences, plug-in adapters, and loaded 60-day Warren data."""

    def __init__(
        self,
        calendar_adapter: Optional[CalendarAdapter] = None,
        health_adapter: Optional[CsvHealthAdapter] = None,
        receipts_adapter: Optional[CsvReceiptsAdapter] = None,
        deals_adapter: Optional[CsvDealsAdapter] = None,
        events_adapter: Optional[CsvEventsAdapter] = None,
        coach_provider: Optional[CoachProvider] = None,
        profile_store: Optional[ProfileStore] = None,
        planner_store: Optional[PlannerStore] = None,
    ) -> None:
        # UI preferences (Phone Mode default!)
        self.layout_mode: Literal["phone", "laptop"] = "phone"
        self.dashboard_mode: Literal["dashboard", "graphs"] = "dashboard"
        self.schedule_tab: Literal["schedule", "events"] = "schedule"
        self.spending_tab: Literal["spending", "planner", "deals"] = "spending"
        self.spending_mode: Literal["overview", "graphs"] = "overview"
        self.theme_mode: Literal["light", "dark"] = "light"
        self.calendar_mode: CalendarMode = "mock"
        self.window_days: Literal[7, 30, 60] = 60
        self.chart_mode: Literal["overlay", "stacked"] = "overlay"
        self.selected_week: int = 7
        self.selected_date: Optional[date] = None
        self.active_nav_index: int = 0

        # Profile & Financial Planner (Guest Mode default)
        self.profile_store = profile_store or ProfileStore()
        self.planner_store = planner_store or PlannerStore()
        self.current_profile: UserProfile = self.profile_store.get_guest_profile()
        self.financial_plan: FinancialPlan = self.planner_store.load_plan(self.current_profile.id)
        self.show_profile_view: bool = False
        self.profile_auth_mode: Literal["signin", "register"] = "signin"
        self.profile_feedback: str = ""
        self.profile_feedback_is_error: bool = False
        self.planner_feedback: str = ""

        # Guardrails & settings
        self.weekly_budget_huf: int = 35000
        self.treat_cap_huf: int = 8000
        self.waking_start_hour: int = 8
        self.waking_end_hour: int = 22
        self.long_day_hours: float = 8.0
        self.stress_sensitivity: int = 55
        self.coach_tone: str = "Friendly Check-In"
        self.language: str = "EN"

        # View-specific UI state
        self.spending_category_filter: str = "all"
        self.deal_route_filter: str = "all"
        self.show_receipt_plugin_notice: bool = False
        self.coach_checkin_dismissed: bool = False
        self.last_check_reply: Optional[CoachReply] = None
        self.chat_history: list[tuple[str, CoachReply]] = []

        # Adapters ("loose-end" sockets)
        self.calendar_adapter = calendar_adapter or CalendarAdapter()
        self.health_adapter = health_adapter or CsvHealthAdapter()
        self.receipts_adapter = receipts_adapter or CsvReceiptsAdapter()
        self.deals_adapter = deals_adapter or CsvDealsAdapter()
        self.events_adapter = events_adapter or CsvEventsAdapter()
        self.coach_provider: CoachProvider = coach_provider or MockCoachProvider()

        # Loaded data bundle
        self.start_date: date = DEFAULT_MOCK_START
        self.total_days: int = DEFAULT_MOCK_DAYS
        self.calendar_result: Optional[CalendarLoadResult] = None
        self.summaries: list[WorkDaySummary] = []
        self.stress_periods: list[StressPeriod] = []
        self.health_metrics: list[DailyHealthMetrics] = []
        self.spending_entries: list[SpendingEntry] = []
        self.deals: list[DealRecommendation] = []
        self.deal_routes: list[DealRouteInfo] = []
        self.public_events: list[PublicEvent] = []
        self.matched_events: list[MatchedPublicEvent] = []
        self.days: list[DayRecord] = []
        self.correlation: CorrelationStats = CorrelationStats(
            normal_days=0,
            stress_days=0,
            normal_avg_steps=0,
            stress_avg_steps=0,
            steps_drop_pct=0.0,
            normal_daily_spend_huf=0,
            stress_daily_spend_huf=0,
            spend_increase_pct=0.0,
            normal_daily_impulse_huf=0,
            stress_daily_impulse_huf=0,
            impulse_increase_pct=0.0,
            total_spend_huf=0,
            total_impulse_huf=0,
            impulse_share_pct=0.0,
        )
        self.estimated_savings_huf: int = 0
        self.savings_breakdown: dict[str, int] = {"deals": 0, "events": 0, "habits": 0}
        self.daily_nudge: str = ""
        self.proactive_checkin_text: str = ""

        self.reload_data()

    @property
    def theme(self) -> WarrenTheme:
        return get_theme(self.theme_mode)

    @property
    def is_phone(self) -> bool:
        return self.layout_mode == "phone"

    def toggle_theme(self) -> None:
        self.theme_mode = "dark" if self.theme_mode == "light" else "light"

    def toggle_layout_mode(self) -> None:
        self.layout_mode = "laptop" if self.layout_mode == "phone" else "phone"

    def set_profile(self, profile: UserProfile) -> None:
        """Switch active profile (Guest or signed-in user) and reload its Financial Plan."""
        self.current_profile = profile
        self.financial_plan = self.planner_store.load_plan(profile.id)
        self.refresh_coach_messages()

    def sign_out_to_guest(self) -> None:
        """Return to Guest Mode and load the guest Financial Plan."""
        self.set_profile(self.profile_store.get_guest_profile())

    def refresh_coach_messages(self) -> None:
        """Regenerate daily nudge & proactive check-in from current state & planner."""
        ctx = build_compact_context(self)
        self.daily_nudge = self.coach_provider.generate_daily_nudge(ctx)
        if hasattr(self.coach_provider, "generate_proactive_checkin"):
            self.proactive_checkin_text = self.coach_provider.generate_proactive_checkin(ctx)  # type: ignore[attr-defined]
        else:
            self.proactive_checkin_text = (
                "Hey, just checking in — you've had a packed few days and fewer walks, "
                "which is when impulse spending tends to sneak up. Everything going okay? "
                "Want to look at your trends together?"
            )

    def get_recent_30d_spending(self) -> tuple[int, dict[str, int]]:
        """Return (total_30d_spend_huf, category_totals_huf) for Planner progress bars."""
        recent = self.days[-30:] if len(self.days) >= 30 else self.days
        total = 0
        by_cat: dict[str, int] = {}
        for d in recent:
            for e in d.spending_entries:
                total += e.amount_huf
                cat = e.category.lower()
                by_cat[cat] = by_cat.get(cat, 0) + e.amount_huf
        return total, by_cat

    def open_coach_from_bubble(self) -> None:
        """Jump straight to Coach tab with a fresh contextual greeting."""
        self.active_nav_index = 3
        self.coach_checkin_dismissed = False
        ctx = build_compact_context(self)
        if not self.chat_history:
            greeting_reply = self.coach_provider.ask("Review my last 7 days", ctx)
            self.chat_history.append(("Let's check my recent pattern", greeting_reply))

    def get_window_savings(self, days_slice: Optional[Sequence[DayRecord]] = None) -> tuple[int, dict[str, int]]:
        """Return (total_saved_huf, breakdown) for ``days_slice`` (default current window)."""
        target = list(days_slice) if days_slice is not None else self.get_window_days()
        cum, breakdown = compute_daily_savings_series(target, self.deals, self.matched_events)
        return (cum[-1] if cum else 0), breakdown

    def reload_data(self) -> None:
        """Load CalendarService, Health, Spending, Deals, and Events into state."""
        end_date = self.start_date + timedelta(days=self.total_days - 1)

        self.calendar_result = self.calendar_adapter.load_schedule(
            mode=self.calendar_mode,
            start_date=self.start_date,
            days=self.total_days,
            waking_start_hour=self.waking_start_hour,
            waking_end_hour=self.waking_end_hour,
            long_day_threshold_minutes=int(round(self.long_day_hours * 60)),
            stress_min_score=self.stress_sensitivity,
        )
        self.summaries = self.calendar_result.summaries
        self.stress_periods = self.calendar_result.stress_periods

        self.health_metrics = self.health_adapter.fetch_daily_metrics(
            start=self.start_date, end=end_date
        )
        self.spending_entries = self.receipts_adapter.fetch_spending(
            start=self.start_date, end=end_date
        )
        self.deals = self.deals_adapter.fetch_deals()
        self.deal_routes = self.deals_adapter.fetch_deal_routes()

        tz = get_budapest_tz()
        evt_start = datetime(
            self.start_date.year, self.start_date.month, self.start_date.day, 0, 0, tzinfo=tz
        )
        evt_end = datetime(end_date.year, end_date.month, end_date.day, 23, 59, tzinfo=tz)
        self.public_events = self.events_adapter.fetch_public_events(
            start=evt_start, end=evt_end
        )
        self.matched_events = self.events_adapter.match_events_to_free_slots(
            events=self.public_events, summaries=self.summaries
        )

        # Assemble unified DayRecord list
        health_by_date = {m.date: m for m in self.health_metrics}
        spending_by_date: dict[date, list[SpendingEntry]] = {}
        for entry in self.spending_entries:
            spending_by_date.setdefault(entry.timestamp.date(), []).append(entry)

        stress_dates: set[date] = set()
        for sp in self.stress_periods:
            cur = sp.start_date
            while cur <= sp.end_date:
                stress_dates.add(cur)
                cur += timedelta(days=1)

        days: list[DayRecord] = []
        for summary in self.summaries:
            h = health_by_date.get(summary.date)
            extra = self.health_adapter.extra_by_date.get(summary.date, {})
            entries = spending_by_date.get(summary.date, [])
            total_spend = sum(e.amount_huf for e in entries)
            impulse_entries = [e for e in entries if self.receipts_adapter.is_impulse(e)]
            impulse_spend = sum(e.amount_huf for e in impulse_entries)

            days.append(
                DayRecord(
                    date=summary.date,
                    summary=summary,
                    health=h,
                    steps=h.steps if h else 0,
                    sleep_hours=h.sleep_hours if h else 0.0,
                    active_minutes=int(extra.get("active_minutes", 0)),
                    workout_count=int(extra.get("workout_count", 0)),
                    spending_entries=entries,
                    total_spend_huf=total_spend,
                    impulse_spend_huf=impulse_spend,
                    impulse_count=len(impulse_entries),
                    is_in_stress_period=(summary.date in stress_dates),
                )
            )
        self.days = days
        self.correlation = self._compute_correlation(days)

        cum_all, brk_all = compute_daily_savings_series(days, self.deals, self.matched_events)
        self.estimated_savings_huf = cum_all[-1] if cum_all else 0
        self.savings_breakdown = brk_all

        if self.selected_date is None and days:
            if self.correlation.peak_stress_period is not None:
                self.selected_date = self.correlation.peak_stress_period.start_date
                day_offset = (self.selected_date - self.start_date).days
                self.selected_week = max(1, min(9, (day_offset // 7) + 1))
            else:
                self.selected_date = days[0].date
                self.selected_week = 1

        self.refresh_coach_messages()

    def _compute_correlation(self, days: list[DayRecord]) -> CorrelationStats:
        if not days:
            return self.correlation

        stress_group = [
            d for d in days if d.is_in_stress_period or d.summary.stress_score >= self.stress_sensitivity
        ]
        normal_group = [d for d in days if d not in stress_group]

        if not stress_group:
            stress_group = [d for d in days if d.summary.stress_score >= 45]
            normal_group = [d for d in days if d not in stress_group]

        def _avg(values: list[int | float]) -> float:
            return (sum(values) / len(values)) if values else 0.0

        normal_steps = _avg([d.steps for d in normal_group])
        stress_steps = _avg([d.steps for d in stress_group])
        steps_drop_pct = (
            ((normal_steps - stress_steps) / normal_steps) * 100.0
            if normal_steps > 0
            else 0.0
        )

        normal_spend = _avg([d.total_spend_huf for d in normal_group])
        stress_spend = _avg([d.total_spend_huf for d in stress_group])
        spend_inc_pct = (
            ((stress_spend - normal_spend) / normal_spend) * 100.0
            if normal_spend > 0
            else 0.0
        )

        normal_imp = _avg([d.impulse_spend_huf for d in normal_group])
        stress_imp = _avg([d.impulse_spend_huf for d in stress_group])
        imp_inc_pct = (
            ((stress_imp - normal_imp) / normal_imp) * 100.0
            if normal_imp > 0
            else 0.0
        )

        total_spend = sum(d.total_spend_huf for d in days)
        total_imp = sum(d.impulse_spend_huf for d in days)
        imp_share = (total_imp / total_spend) * 100.0 if total_spend > 0 else 0.0

        peak_sp: Optional[StressPeriod] = None
        if self.stress_periods:
            peak_sp = max(
                self.stress_periods,
                key=lambda sp: (sp.peak_stress_score, sp.duration_days),
            )

        return CorrelationStats(
            normal_days=len(normal_group),
            stress_days=len(stress_group),
            normal_avg_steps=int(round(normal_steps)),
            stress_avg_steps=int(round(stress_steps)),
            steps_drop_pct=round(max(0.0, steps_drop_pct), 1),
            normal_daily_spend_huf=int(round(normal_spend)),
            stress_daily_spend_huf=int(round(stress_spend)),
            spend_increase_pct=round(spend_inc_pct, 1),
            normal_daily_impulse_huf=int(round(normal_imp)),
            stress_daily_impulse_huf=int(round(stress_imp)),
            impulse_increase_pct=round(imp_inc_pct, 1),
            total_spend_huf=total_spend,
            total_impulse_huf=total_imp,
            impulse_share_pct=round(imp_share, 1),
            peak_stress_period=peak_sp,
        )

    def get_window_days(self) -> list[DayRecord]:
        """Return the trailing ``window_days`` slice of ``self.days``."""
        if not self.days:
            return []
        if self.window_days >= len(self.days):
            return list(self.days)
        return self.days[-self.window_days :]

    def get_week_days(self, week_num: Optional[int] = None) -> list[DayRecord]:
        """Return the 7-day slice for ``week_num`` (1-indexed, 1..9)."""
        wk = week_num if week_num is not None else self.selected_week
        start_idx = max(0, (wk - 1) * 7)
        return self.days[start_idx : start_idx + 7]

    def get_plugin_statuses(self) -> list[dict[str, Any]]:
        """Return status metadata for the Settings Data Source Plug-in Board."""
        cal_res = self.calendar_result
        return [
            {
                "name": "Google Calendar & Schedule",
                "status": "Live API" if (cal_res and cal_res.active_mode == "google") else "Mock 60-Day",
                "detail": cal_res.status_message if cal_res else "CalendarService ready",
                "count": f"{len(self.summaries)} days · {len(self.stress_periods)} busy stretches",
                "live": bool(cal_res and cal_res.active_mode == "google"),
            },
            {
                "name": "Health Connect (Steps & Sleep)",
                "status": "Mock CSV Ready",
                "detail": self.health_adapter.source_label,
                "count": f"{len(self.health_metrics)} daily records",
                "live": False,
            },
            {
                "name": "Receipts & Spending OCR",
                "status": "Mock CSV Ready",
                "detail": self.receipts_adapter.source_label,
                "count": f"{len(self.spending_entries)} transactions",
                "live": False,
            },
            {
                "name": "Árfigyelő Indicative Deals",
                "status": "Mock CSV (Text-Only)",
                "detail": self.deals_adapter.source_label,
                "count": f"{len(self.deals)} indicative deals",
                "live": False,
            },
            {
                "name": "Local Community & Free Events",
                "status": "Mock CSV Ready",
                "detail": self.events_adapter.source_label,
                "count": f"{len(self.public_events)} events ({sum(1 for m in self.matched_events if m.fits_free_slot)} fit Free Windows)",
                "live": False,
            },
        ]
