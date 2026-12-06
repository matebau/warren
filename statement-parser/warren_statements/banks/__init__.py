"""Registry of bank adapters. ``detect`` picks the adapter with the highest confidence."""

from __future__ import annotations

import importlib

from ..models import ExtractedDocument
from .base import BankAdapter

# Module name -> class name. Modules are imported lazily so one broken adapter
# cannot take the whole parser down.
_ADAPTERS = {
    "otp": "OtpAdapter",
    "kh": "KhAdapter",
    "erste": "ErsteAdapter",
    "mbh": "MbhAdapter",
    "revolut": "RevolutAdapter",
    "wise": "WiseAdapter",
    "generic": "GenericAdapter",
}


def all_adapters() -> list[BankAdapter]:
    adapters: list[BankAdapter] = []
    for module, cls in _ADAPTERS.items():
        try:
            mod = importlib.import_module(f"{__name__}.{module}")
        except ModuleNotFoundError:
            continue  # adapter not written yet
        adapters.append(getattr(mod, cls)())
    return adapters


def get_adapter(bank_id: str) -> BankAdapter:
    for a in all_adapters():
        if a.bank_id == bank_id:
            return a
    raise KeyError(f"unknown bank: {bank_id!r} (known: {', '.join(_ADAPTERS)})")


# A bank-specific adapter must be at least this sure (bank name / BIC found). Weak hints
# such as a bank code inside an account number alone must not beat the generic fallback.
MIN_BANK_CONFIDENCE = 0.5


def detect(doc: ExtractedDocument) -> BankAdapter:
    scored = sorted(((a.matches(doc), a) for a in all_adapters()), key=lambda t: t[0], reverse=True)
    specific = [(s, a) for s, a in scored if a.bank_id != "generic" and s >= MIN_BANK_CONFIDENCE]
    if specific:
        return specific[0][1]
    generic = [(s, a) for s, a in scored if a.bank_id == "generic" and s > 0]
    if generic:
        return generic[0][1]
    raise ValueError("no adapter recognises this statement")
