---
name: finance-ledger-and-statements
description: >-
  Use this skill whenever integrating Warren's spending data sources (receipt
  OCR, zs/statement-parser Hungarian/neobank PDF statements, and
  warren_finance_notifications reconciled ledger) or building redacted AI
  context for Warren Chat.
---

# Finance Ledger, Statements & AI Context Runbook

## 1. Three Financial Sources Under One Roof
1. **Receipts (`read_receipt.py` from `newest-mateversion`):**
   - Camera / gallery image → Gemini OCR → structured `Receipt(merchant, date, total, currency, items)` saved locally.
2. **Bank Statement PDFs (`warren_statements` from `zs/statement-parser`):**
   - Supports `otp`, `kh`, `erste`, `mbh`, `revolut`, `wise`, plus `generic` fallback.
   - Public Python API:
     ```python
     from warren_statements import parse_statement
     from warren_statements.storage import TransactionStore
     result = parse_statement(pdf_path, bank=bank_id, password=password)
     ```
   - **Android ARM64 watch-out:** `pdfplumber` pulls in `pypdfium2` (no Android ARM64 wheel). Keep a pure-Python text extraction path (e.g., `pypdf` / `pdfminer.six`) ready inside `services/statement_bridge.py` so Android APKs build without native PDF binaries.
3. **Live Notifications & Reconciled Ledger (`warren_finance_notifications` from `feature/android-finance-notifications`):**
   - Exposes `FinanceNotifications`, `StatementStore`, `FinancialLedger`, `DEMO_SCOPE`, and `create_financial_view(...)`.
   - Always use typed ledger methods (`LedgerView.purchase_series()`, `spending_summary()`) rather than scraping UI text.
   - Preserve `observed zero` vs `unknown day` coverage and multi-currency minor units (for HUF legacy values, check `currency == "HUF"` and exact divisibility by 100 before integer division).

## 2. Non-Negotiable PII Redaction Rules
- Never commit real bank PDFs or real exports (only synthetic fixtures under `tests/fixtures/`).
- Every imported PDF statement MUST pass through `warren_statements` redaction before storing rows or passing summaries to Gemini:
  - Strip names, IBANs, account numbers, card numbers, addresses, customer IDs, emails, phone numbers.
  - Replace private person counterparties with `Private transfer`.
  - On parse errors, surface only the exception class name or a generic message — never raw exception strings that might contain PDF lines.

## 3. Building Opt-In Context for Warren Chat (`services/context_builder.py`)
- Aggregate from local SQLite stores only (fast, offline, `< 50ms`):
  - **Finance (last 14d):** Total outflow per currency, top 5 merchants, count of receipts/statements.
  - **Calendar (today + 7d):** Busy hours today, best free windows (`compute_free_slots`), upcoming high-load days.
  - **Health (last 7 complete days):** Steps, elapsed sleep hours, exercise minutes — explicitly label `None` as `"no reading"`, never `"0"`.
- Keep total injected context compact (`<= 600` tokens) and gated behind an explicit visible user toggle in Warren Chat.
