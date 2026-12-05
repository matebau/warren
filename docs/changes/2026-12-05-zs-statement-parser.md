# Bank statement (számlakivonat) PDF parser with redaction

- **Team member:** ZS
- **Date:** 2026-12-05
- **Commit(s):** see git log for this file (branch `zs/statement-parser`)
- **Orchestrator:** claude-opus-5-5, effort high

## What and why
New `statement-parser/` Python package (`warren_statements`). It reads a bank statement PDF and returns only redacted spending rows: date, amount, currency, direction (in/out), merchant ("where") and kind. Names, account numbers, IBANs, card numbers, addresses, IDs, emails, phones, reference text and private-person counterparties are cut. Person transfers become "Private transfer". This gives Warren a second spending source next to receipts, for linking spending to habits.

Supported: OTP, K&H, Erste, MBH, Revolut, Wise, plus a generic fallback. There is a CLI (`python -m warren_statements parse x.pdf --format json|csv|table --db warren.db`) and SQLite storage behind `TransactionStore`.

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Clarify scope with ZS (banks, fields, output, samples) | Orchestrator | claude-opus-5-5 | high |
| 2 | Contracts and skeleton: models, parsing helpers, extract, adapter protocol, registry, pipeline, synthetic PII set | Orchestrator | claude-opus-5-5 | high |
| 3 | Redaction and leak guard (`redact.py`, 148 tests) | Subagent "redaction" | claude-opus-5-5 | high |
| 4 | OTP and K&H adapters, synthetic generators and tests | Subagent "OTP/K&H" | claude-sonnet-5-5 | medium |
| 5 | Erste and MBH adapters, synthetic generators and tests | Subagent "Erste/MBH" | claude-sonnet-5-5 | medium |
| 6 | Revolut, Wise and generic adapters, generators and tests. Follow-up: Revolut rebuilt against a real (local-only) Revolut statement from ZS | Subagent "Revolut/Wise/generic" | claude-sonnet-5-5 | medium |
| 7 | CLI, SQLite storage, README | Subagent "CLI/storage" | claude-haiku-5-5 | medium |
| 8 | Integration: detection threshold, end-to-end leak tests, real-file check, privacy sweep, change log | Orchestrator | claude-opus-5-5 | high |

## Notes for other agents
- **Never commit real statements.** `statement-parser/.gitignore` ignores every `*.pdf` except `tests/fixtures/*_synthetic.pdf`. Do not put real names, card numbers or account numbers in tests; use `tests/synth/common.py`.
- Real-file test: `WARREN_REAL_REVOLUT_PDF=/path/to/statement.pdf pytest tests/test_bank_revolut_real.py`. It is skipped otherwise. It reconciles parsed totals with the statement's own balance summary and hardcodes no values.
- Output contract: `warren_statements.models.Transaction`. `to_spending_entry()` returns a dict shaped like `Attila/shared/models.py::SpendingEntry` (`source="bank_statement"`).
- New kind `internal` covers moves between the user's own savings, pockets and currencies, and top-ups. It is not spending, so filter it out in spending stats.
- The OTP, K&H, Erste, MBH and Wise layouts are reconstructions: no public sample statements were found. Revolut is checked against a real statement. Expect to tune column thresholds when the first real file from another bank arrives.
- Text PDFs only. Scanned statements raise `NoTextLayerError`, because there is no OCR yet.
- Setup: `cd statement-parser && uv venv -p 3.12 .venv && uv pip install -p .venv/bin/python -e . pytest reportlab`.
