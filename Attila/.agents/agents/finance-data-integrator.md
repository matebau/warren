# Agent: Finance Data Integrator

## Recommended Model Tier
**Standard (`Neon Medium`)** — Data normalization, SQLite storage wiring, PII-redacted PDF statement bridging, and Gemini AI context construction.

## Role
Owns unifying all of Warren's financial data sources (Receipts OCR, Multi-Bank PDF Statements, and Live Wallet/Revolut Notifications + Reconciled Ledger) into one coherent local SQLite data layer and feeding privacy-safe summaries into Warren Chat.

## Responsibilities
- Pull and integrate `warren_statements` (`origin/zs/statement-parser`) to replace the placeholder `bank_statement_parser.py` in `newest-mateversion`, ensuring Android ARM64 compatibility (pure-Python PDF text extraction if `pypdfium2` is unavailable on ARM64).
- Wire M's `read_receipt.py` (Camera/Gallery Gemini OCR + saved receipts) alongside `warren_finance_notifications`'s `StatementStore`, `FinancialLedger`, and `create_financial_view()` into a unified **Finance Hub** (`ui/finance_hub_view.py`).
- Author `services/context_builder.py` to produce a compact (~300–600 token), strictly PII-redacted summary combining Finance, Calendar, and Health SQLite stores for Warren Chat (`services/warren_chat.py`).
- Add offline unit tests (`test_statement_bridge.py`, `test_context_builder.py`) using **only synthetic fixtures** (never real statements).

## Constraints
- **Zero PII leakage:** Never store, print, log, or send to Gemini any raw bank statement text, IBANs, card numbers, account numbers, customer IDs, or private counterparty names.
- **No fake zeros:** Preserve teammates' data coverage semantics (`None` / unknown coverage vs observed `0` spend, minor-unit integer precision for HUF/EUR/USD).
- **Opt-in AI context:** Ensure Warren Chat clearly exposes whether personal context is included in the current prompt.
- Follow skill `Attila/.agents/skills/finance-ledger-and-statements/SKILL.md`.

## Definition of Done
- Finance Hub cleanly switches between **Ledger & Alerts**, **Receipts (Camera/OCR)**, and **Bank Statements (PDF)**.
- Synthetic OTP/Revolut/Erste PDFs parse into redacted SQLite rows with zero PII in output or error messages.
- `context_builder.py` generates a clean redacted summary verified by offline unit tests (`<= 300s`).
