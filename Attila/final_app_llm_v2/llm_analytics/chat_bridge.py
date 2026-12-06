"""Drop-in bridge connecting Warren's local analytics briefing to warren_chat.ask_gemini."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from .analytics_engine import build_analytics_snapshot
from .llm_context import build_llm_briefing

PERSONAL_ASSISTANT_PREAMBLE = (
    "You are Warren, the user's personal finance, schedule, and well-being assistant. "
    "Reply concisely in the user's language. "
    "When the user asks about their own spending, habits, receipts, calendar, or health, "
    "answer strictly from the [WARREN LOCAL ANALYTICS] block below and mention the sample/coverage honestly. "
    "You may also use Google Search for current store prices, cheaper alternatives, or local events."
)


def build_personal_context_for_prompt(
    storage_root: Path,
    user_prompt: str,
    *,
    as_of: date | None = None,
    include_personal_data: bool = True,
    persist_cache: bool = True,
    include_sample: bool = True,
) -> str:
    """Build the opt-in personal briefing string for a single chat prompt."""
    if not include_personal_data:
        return ""
    snapshot = build_analytics_snapshot(
        storage_root,
        as_of=as_of,
        persist_cache=persist_cache,
        include_sample=include_sample,
    )
    return build_llm_briefing(
        snapshot,
        user_prompt=user_prompt,
        storage_root=storage_root,
        include_sample=include_sample,
    )


def build_augmented_instruction(base_instruction: str, personal_context: str) -> str:
    """Attach a personal analytics briefing cleanly to an existing Gemini system_instruction."""
    cleaned = personal_context.strip()
    if not cleaned:
        return base_instruction
    return f"{PERSONAL_ASSISTANT_PREAMBLE}\n\n{base_instruction}\n\n{cleaned}"


def ask_warren_with_data(
    prompt: str,
    history: list[Any],
    *,
    storage_root: Path,
    api_key: str,
    location: str | None = None,
    model: str | None = None,
    include_personal_data: bool = True,
    ask_gemini_fn=None,
) -> Any:
    """Convenience wrapper that prepares personal_context and delegates to ask_gemini."""
    context = build_personal_context_for_prompt(
        storage_root, prompt, include_personal_data=include_personal_data
    )
    if ask_gemini_fn is None:
        raise RuntimeError(
            "Pass warren_chat.ask_gemini as ask_gemini_fn (or wire personal_context directly in warren_chat.py)."
        )
    kwargs: dict[str, Any] = {
        "api_key": api_key,
        "location": location,
        "personal_context": context,
    }
    if model is not None:
        kwargs["model"] = model
    return ask_gemini_fn(prompt, history, **kwargs)
