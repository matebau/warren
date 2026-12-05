# warren-statements

Turns a bank statement PDF (Hungarian *számlakivonat*, or a neobank statement) into a list of
**redacted** spending rows.

Each row has: `date`, `amount`, `currency`, `direction` (`in` / `out`), `merchant`, `kind`.

Personal data is removed before anything is returned or printed:

- names, account numbers, IBANs, card numbers, addresses, customer IDs, e-mail and phone numbers
- counterparties that are private people become `Private transfer`
- the raw statement text is never printed or stored

## Supported banks

- OTP
- K&H
- Erste
- MBH
- Revolut
- Wise
- Generic fallback (used when no bank-specific adapter recognises the file)

Run `python -m warren_statements banks` to see the adapter ids.

## Setup

Requires Python 3.12+. We use [uv](https://docs.astral.sh/uv/):

```bash
uv venv -p 3.12 .venv
uv pip install -p .venv/bin/python -e . pytest reportlab
```

Run the tests:

```bash
.venv/bin/python -m pytest -q
```

## CLI

```bash
# Table on screen (default)
.venv/bin/python -m warren_statements parse kivonat.pdf

# Several files, JSON to a file, force the OTP adapter
.venv/bin/python -m warren_statements parse a.pdf b.pdf --bank otp --format json --out rows.json

# CSV, with a password for an encrypted PDF
.venv/bin/python -m warren_statements parse kivonat.pdf --format csv --password "..."

# Save rows to a local SQLite database (duplicates are skipped)
.venv/bin/python -m warren_statements parse kivonat.pdf --db warren.db

# List adapters
.venv/bin/python -m warren_statements banks
```

Options for `parse`: `--bank {otp,kh,erste,mbh,revolut,wise,generic}`, `--password`,
`--format {json,csv,table}`, `--out PATH`, `--db PATH`.

A one-line summary per file goes to stderr. If a file cannot be parsed, stderr shows only the
exception class name, the other files are still processed, and the exit code is 1.

## Python API

```python
from warren_statements import parse_statement
from warren_statements.storage import TransactionStore

result = parse_statement("kivonat.pdf")          # or bank="otp", password="..."
print(result.bank)
for tx in result.transactions:
    print(tx.date, tx.direction, tx.amount, tx.currency, tx.merchant, tx.kind)

with TransactionStore("warren.db") as store:
    store.add_many(result.transactions, source_bank=result.bank)
    rows = store.all(start=None, end=None)
```

## Privacy rules

- Real statements must never be committed. `.gitignore` excludes `*.pdf` except files in
  `tests/fixtures/`, and those must be synthetic.
- Only synthetic fixtures go in `tests/fixtures/`. Generators live in `tests/synth/`.
- Output (stdout, `--out` files, the database) contains only the redacted columns. No file names,
  no raw text, no account data.
- Errors never print exception messages, because they may contain statement text.

## Adding a new bank adapter

1. Create `warren_statements/banks/<id>.py` with a class that implements `BankAdapter`:
   `bank_id`, `display_name`, `matches(doc) -> float` and `parse(doc) -> (StatementContext, [RawTransaction])`.
   Fill in the `StatementContext` with every personal value you find in the header, so redaction can remove it.
2. Register it in `_ADAPTERS` in `warren_statements/banks/__init__.py`, and add the id to `BANK_CHOICES` in `warren_statements/cli.py`.
3. Add a synthetic generator in `tests/synth/` that produces a fake statement with the same layout
   (use the fake data in `tests/synth/common.py`).
4. Add a test that parses the synthetic PDF and checks the rows and that no fake personal data appears in the output.

## Limitations

- Text-based PDFs only. Scanned PDFs need OCR, which is not implemented yet.
- Layouts are based on public information and synthetic samples. Check them against real statements
  locally (never commit those) before relying on the output.
- The `generic` fallback is best-effort and may miss or misread rows.
