import csv
import io
import json
from datetime import date
from decimal import Decimal

import pytest

from warren_statements import cli
from warren_statements.models import Transaction
from warren_statements.pipeline import ParseResult
from warren_statements.storage import TransactionStore


def _fake_txs() -> list[Transaction]:
    return [
        Transaction(date(2026, 1, 5), Decimal("1234.50"), "HUF", "out", "Tesco", "card"),
        Transaction(date(2026, 1, 6), Decimal("500"), "HUF", "in", "Example Employer Kft", "other"),
    ]


@pytest.fixture
def pdf(tmp_path):
    path = tmp_path / "kivonat.pdf"
    path.write_bytes(b"%PDF-fake")  # the fake parser never reads it
    return str(path)


@pytest.fixture
def fake_parse(monkeypatch):
    calls = []

    def fake(path, bank=None, password=None):
        calls.append({"path": path, "bank": bank, "password": password})
        return ParseResult(bank="otp", transactions=_fake_txs())

    monkeypatch.setattr(cli, "parse_statement", fake)
    return calls


def test_default_table_output(pdf, fake_parse, capsys):
    assert cli.main(["parse", pdf]) == 0
    out, err = capsys.readouterr()
    lines = out.splitlines()
    assert lines[0].split() == ["date", "direction", "amount", "currency", "merchant", "kind"]
    assert "2026-01-05" in lines[1] and "Tesco" in lines[1]
    assert len(lines) == 3
    assert "kivonat.pdf: otp" in err and "2 transactions" in err
    assert "out: 1234.50 HUF" in err and "in: 500 HUF" in err


def test_json_output(pdf, fake_parse, capsys):
    assert cli.main(["parse", pdf, "--format", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data[0] == {
        "date": "2026-01-05",
        "amount": "1234.50",
        "currency": "HUF",
        "direction": "out",
        "merchant": "Tesco",
        "kind": "card",
    }
    assert len(data) == 2


def test_json_keeps_unicode_unescaped(pdf, monkeypatch, capsys):
    def fake(path, bank=None, password=None):
        tx = Transaction(date(2026, 2, 1), Decimal("10"), "HUF", "out", "Árfolyam Bolt", "card")
        return ParseResult(bank="kh", transactions=[tx])

    monkeypatch.setattr(cli, "parse_statement", fake)
    cli.main(["parse", pdf, "--format", "json"])
    assert "Árfolyam Bolt" in capsys.readouterr().out


def test_csv_output_with_header(pdf, fake_parse, capsys):
    assert cli.main(["parse", pdf, "--format", "csv"]) == 0
    rows = list(csv.reader(io.StringIO(capsys.readouterr().out)))
    assert rows[0] == ["date", "amount", "currency", "direction", "merchant", "kind"]
    assert rows[1] == ["2026-01-05", "1234.50", "HUF", "out", "Tesco", "card"]
    assert len(rows) == 3


def test_out_writes_file_not_stdout(pdf, fake_parse, tmp_path, capsys):
    target = tmp_path / "result.json"
    assert cli.main(["parse", pdf, "--format", "json", "--out", str(target)]) == 0
    assert capsys.readouterr().out == ""
    assert len(json.loads(target.read_text(encoding="utf-8"))) == 2


def test_passes_bank_and_password_through(pdf, fake_parse, capsys):
    cli.main(["parse", pdf, "--bank", "wise", "--password", "pw"])
    assert fake_parse[0]["bank"] == "wise"
    assert fake_parse[0]["password"] == "pw"


def test_db_saves_rows_and_reports_count(pdf, fake_parse, tmp_path, capsys):
    db = tmp_path / "w.db"
    assert cli.main(["parse", pdf, "--db", str(db)]) == 0
    err = capsys.readouterr().err
    assert "Saved 2 new rows to DB" in err
    with TransactionStore(db) as store:
        assert len(store.all()) == 2

    # Second import of the same statement adds nothing.
    cli.main(["parse", pdf, "--db", str(db)])
    assert "Saved 0 new rows to DB" in capsys.readouterr().err


def test_error_path_exit_code_and_no_raw_text(pdf, tmp_path, monkeypatch, capsys):
    good = str(tmp_path / "good.pdf")
    (tmp_path / "good.pdf").write_bytes(b"x")

    def fake(path, bank=None, password=None):
        if path == pdf:
            raise ValueError("SECRET PERSON NAME 12345678")
        return ParseResult(bank="generic", transactions=_fake_txs())

    monkeypatch.setattr(cli, "parse_statement", fake)
    code = cli.main(["parse", pdf, good, "--format", "json"])
    out, err = capsys.readouterr()
    assert code == 1
    assert "kivonat.pdf: could not parse (ValueError)" in err
    assert "SECRET" not in out + err and "12345678" not in out + err
    # the other file was still processed
    assert len(json.loads(out)) == 2

