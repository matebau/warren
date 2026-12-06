"""Saved Gemini mode and the default for paid requests."""

import json
from dataclasses import dataclass

from gemini_models import DEFAULT_PAID_MODEL, PAID_MODELS


@dataclass(frozen=True)
class GeminiPreferences:
    paid_mode: bool = False
    base_model: str = DEFAULT_PAID_MODEL

    @classmethod
    def from_storage(cls, value: str | None) -> "GeminiPreferences":
        try:
            data = json.loads(value or "{}")
        except ValueError:
            return cls()
        if not isinstance(data, dict):
            return cls()
        model_id = data.get("base_model")
        if not any(model.receipt and model.id == model_id for model in PAID_MODELS):
            model_id = DEFAULT_PAID_MODEL
        return cls(paid_mode=data.get("paid_mode") is True, base_model=model_id)

    def to_storage(self) -> str:
        return json.dumps({"paid_mode": self.paid_mode, "base_model": self.base_model})

    @property
    def receipt_model(self) -> str | None:
        return self.base_model if self.paid_mode else None
