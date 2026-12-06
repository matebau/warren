"""Warren local analytics & LLM personal-context bridge (pure Python + SQLite)."""

from .analytics_engine import AnalyticsSnapshot, CorrelationFinding, DailyPattern, build_analytics_snapshot
from .chat_bridge import ask_warren_with_data
from .llm_context import build_llm_briefing, find_targeted_evidence

__all__ = [
    "AnalyticsSnapshot",
    "CorrelationFinding",
    "DailyPattern",
    "ask_warren_with_data",
    "build_analytics_snapshot",
    "build_llm_briefing",
    "find_targeted_evidence",
]
