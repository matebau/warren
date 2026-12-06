"""Command-line interface: ``python -m warren_statements parse FILE.pdf ...``.

Privacy: this module never prints exception messages (they could contain raw
statement text). Errors are reported only by exception class name.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from . import banks
from .models import Transaction
from .pipeline import ParseResult, parse_statement
from .storage import TransactionStore

BANK_CHOICES = ["otp", "kh", "erste", "mbh", "revolut", "wise", "generic"]
FORMAT_CHOICES = ["json", "csv", "table"]
CSV_FIELDS = ["date", "amount", "currency", "direction", "merchant", "kind"]
TABLE_FIELDS = ["date", "direction", "amount", "currency", "merchant", "kind"]


def _render_json(txs: list[Transaction]) -> str:
    return json.dumps([t.to_dict() for t in txs], ensure_ascii=False, indent=2) + "\n"


def _render_csv(txs: list[Transaction]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_FIELDS, lineterminator="\n")
    writer.writeheader()
    for t in txs:
        writer.writerow(t.to_dict())
    return buf.getvalue()


def _render_table(txs: list[Transaction]) -> str:
    rows = [[t.to_dict()[f] for f in TABLE_FIELDS] for t in txs]
    header = [f for f in TABLE_FIELDS]
    widths = [max(len(str(r[i])) for r in [header, *rows]) for i in range(len(header))]
    lines = ["  ".join(str(c).ljust(w) for c, w in zip(header, widths)).rstrip()]
    lines += ["  ".join(str(c).ljust(w) for c, w in zip(r, widths)).rstrip() for r in rows]
    return "\n".join(lines) + "\n"


RENDERERS = {"json": _render_json, "csv": _render_csv, "table": _render_table}


def _fmt_totals(totals: dict[str, Decimal]) -> str:
    if not totals:
        return "0"
    return ", ".join(f"{amount} {cur}" for cur, amount in sorted(totals.items()))


def _summary_line(name: str, result: ParseResult) -> str:
    out_totals: dict[str, Decimal] = defaultdict(Decimal)
    in_totals: dict[str, Decimal] = defaultdict(Decimal)
    for t in result.transactions:
        (out_totals if t.direction == "out" else in_totals)[t.currency] += t.amount
    return (
        f"{name}: {result.bank} — {len(result.transactions)} transactions "
        f"(out: {_fmt_totals(out_totals)}, in: {_fmt_totals(in_totals)})"
    )


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="warren_statements", description="Redacted bank-statement parser.")
    sub = p.add_subparsers(dest="command", required=True)

    parse_p = sub.add_parser("parse", help="parse statement PDFs into redacted rows")
    parse_p.add_argument("files", nargs="+", metavar="FILE.pdf", help="statement PDF(s)")
    parse_p.add_argument("--bank", choices=BANK_CHOICES, default=None, help="force an adapter (default: auto-detect)")
    parse_p.add_argument("--password", default=None, help="PDF password, if the file is encrypted")
    parse_p.add_argument("--format", dest="fmt", choices=FORMAT_CHOICES, default="table", help="output format")
    parse_p.add_argument("--out", default=None, metavar="PATH", help="write output to PATH instead of stdout")
    parse_p.add_argument("--db", default=None, metavar="PATH", help="also save rows to this SQLite database")

    sub.add_parser("banks", help="list available bank adapter ids")
    return p


def _cmd_banks() -> int:
    for adapter in banks.all_adapters():
        print(f"{adapter.bank_id}\t{adapter.display_name}")
    return 0


def _cmd_parse(args: argparse.Namespace) -> int:
    all_txs: list[Transaction] = []
    saved_by_bank: list[tuple[str, list[Transaction]]] = []
    failed = False

    for file in args.files:
        name = Path(file).name
        try:
            result = parse_statement(file, bank=args.bank, password=args.password)
        except Exception as exc:  # message deliberately not printed: it may contain raw text
            print(f"{name}: could not parse ({type(exc).__name__})", file=sys.stderr)
            failed = True
            continue
        print(_summary_line(name, result), file=sys.stderr)
        all_txs.extend(result.transactions)
        saved_by_bank.append((result.bank, result.transactions))

    if args.db:
        new_rows = 0
        with TransactionStore(args.db) as store:
            for bank_id, txs in saved_by_bank:
                new_rows += store.add_many(txs, source_bank=bank_id)
        print(f"Saved {new_rows} new rows to DB", file=sys.stderr)

    text = RENDERERS[args.fmt](all_txs)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)

    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "banks":
        return _cmd_banks()
    return _cmd_parse(args)
