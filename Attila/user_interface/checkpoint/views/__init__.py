"""Warren Flet UI views."""

from __future__ import annotations

from .coach_view import build_coach_view
from .dashboard_view import build_dashboard_view
from .profile_view import build_profile_view
from .schedule_view import build_schedule_view
from .settings_view import build_settings_view
from .spending_deals_view import build_spending_deals_view

__all__ = [
    "build_coach_view",
    "build_dashboard_view",
    "build_profile_view",
    "build_schedule_view",
    "build_settings_view",
    "build_spending_deals_view",
]
