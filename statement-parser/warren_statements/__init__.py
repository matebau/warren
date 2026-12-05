"""Warren bank-statement (számlakivonat) parser.

    from warren_statements import parse_statement
    result = parse_statement("kivonat.pdf")
    for tx in result.transactions:
        print(tx.date, tx.direction, tx.amount, tx.currency, tx.merchant)

Only redacted rows come out: date, amount, currency, direction, merchant, kind.
"""

from .models import Transaction
from .pipeline import ParseResult, parse_document, parse_statement

__all__ = ["parse_statement", "parse_document", "ParseResult", "Transaction"]
