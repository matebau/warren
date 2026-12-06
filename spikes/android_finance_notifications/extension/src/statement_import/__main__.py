"""Local command-line harness for the Revolut statement importer."""

import argparse
import os
from collections import Counter
from pathlib import Path

from . import Scope, StatementError, StatementStore
from .parser import KNOWN_STATES, KNOWN_TYPES, confirmed_zone


TYPE_LABELS = {"Card Payment", *KNOWN_TYPES}
STATE_LABELS = frozenset(KNOWN_STATES)
MAX_REPORTED_ISSUES = 10


class _Parser(argparse.ArgumentParser):
    def error(self, _message):
        self.exit(2, "Invalid command or arguments. Use --help for syntax.\n")


def _default_directory() -> Path:
    if os.name == "nt":
        profile = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        profile = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return profile / "Warren" / "statements"


def _add_scope(parser):
    parser.add_argument("--dataset", choices=("synthetic", "personal"), required=True)
    parser.add_argument("--account", required=True, metavar="OPAQUE_ID", help="Local account group identifier")


def _parser():
    parser = _Parser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=_default_directory(), metavar="PRIVATE_DIR")
    commands = parser.add_subparsers(dest="command", required=True)
    import_cmd = commands.add_parser("import", help="Preview and optionally import one selected CSV")
    import_cmd.add_argument("file", type=Path, metavar="CSV_FILE")
    import_cmd.add_argument("--timezone", required=True, metavar="IANA_ZONE")
    _add_scope(import_cmd)
    _add_scope(commands.add_parser("batches", help="Show local batch metadata for a chosen scope"))
    _add_scope(commands.add_parser("clear", help="Confirm deletion of one account and dataset scope"))
    return parser


def _safe_counts(items, labels):
    counts = Counter()
    for label, count in items:
        counts[label if label in labels else "Other"] += count
    return ", ".join(f"{label} = {count}" for label, count in sorted(counts.items())) or "none"


def _report_issues(title, issues):
    for issue in issues[:MAX_REPORTED_ISSUES]:
        row = f"row {issue.row}" if issue.row is not None else "file"
        print(f"{title} at {row} ({issue.reason})")
    if len(issues) > MAX_REPORTED_ISSUES:
        print(f"Additional {title.lower()} entries {len(issues) - MAX_REPORTED_ISSUES}")


def _show_preview(preview):
    print(f"Dataset {preview.scope.dataset_scope}")
    print(f"Confirmed timezone {preview.timezone}")
    print(f"Accepted rows {preview.accepted_rows}")
    print(f"Invalid rows {preview.invalid_rows}")
    print(f"Currencies {', '.join(preview.currencies) or 'none'}")
    print(f"Types {_safe_counts(preview.type_counts, TYPE_LABELS)}")
    print(f"States {_safe_counts(preview.state_counts, STATE_LABELS)}")
    if preview.first_date is not None:
        print(f"Started dates {preview.first_date} through {preview.last_date}")
    print(f"Previously matched rows {preview.duplicate_rows}")
    print(f"Rows requiring identity review {preview.ambiguous_rows}")
    print(f"Unresolved timestamps {preview.unresolved_times}")
    print(f"Balance continuity warnings {len(preview.balance_warnings)}")
    if preview.already_imported:
        print("This exact export already has an import batch in this scope.")
    _report_issues("Invalid input", preview.issues)
    _report_issues("Balance warning", preview.balance_warnings)


def _confirm(prompt: str, expected: str) -> bool:
    try:
        confirmed = input(prompt).strip() == expected
    except (EOFError, KeyboardInterrupt):
        confirmed = False
        print()
    if not confirmed:
        print("Cancelled.")
    return confirmed


def _import_csv(store, scope, args):
    try:
        timezone = confirmed_zone(args.timezone).key
    except StatementError:
        print("Choose a valid IANA timezone available on this system.")
        return 2
    if not _confirm(f"Use {timezone} for the local statement timestamps? Type YES to confirm. ", "YES"):
        return 1
    personal = scope.dataset_scope == "personal"
    if personal and not _confirm(
        "Import only your own selected statement. The local prototype stores normalized financial data "
        "in unencrypted SQLite. Type PERSONAL to consent to processing the file. ",
        "PERSONAL",
    ):
        return 1
    preview = store.preview_statement(args.file, timezone=timezone, scope=scope, personal_consent=personal)
    _show_preview(preview)
    if preview.issues:
        print("Import blocked. Correct the reported issues and preview the file again.")
        return 2
    if not _confirm("Commit this exact preview to the selected scope? Type IMPORT to confirm. ", "IMPORT"):
        return 1
    result = store.commit_import(preview, confirmed=True)
    print(f"Inserted rows {result.inserted_rows}")
    print(f"Matched existing rows {result.matched_rows}")
    print(f"Rows requiring identity review {result.ambiguous_rows}")
    if result.already_imported:
        print("The prior batch was reused.")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        scope = Scope(dataset_scope=args.dataset, account_scope=args.account)
        store = StatementStore(args.data_dir)
        if args.command == "import":
            return _import_csv(store, scope, args)
        if args.command == "batches":
            batches = store.list_import_batches(scope)
            print(f"Batches in selected scope {len(batches)}")
            for number, batch in enumerate(batches, start=1):
                print(
                    f"Batch {number} imported {batch.imported_at.isoformat()} "
                    f"with {batch.row_count} rows using {batch.timezone}"
                )
            return 0
        if not _confirm(
            "Delete imported rows and batches for the selected scope? Type CLEAR to confirm. ",
            "CLEAR",
        ):
            return 1
        print(f"Cleared observations {store.clear_scope(scope, confirmed=True)}")
        return 0
    except StatementError as exc:
        print(f"Statement operation failed ({exc.reason}).")
        return 2
    except OSError:
        print("Could not access the selected file or local storage.")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
