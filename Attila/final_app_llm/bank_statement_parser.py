"""Temporary input adapter for the local bank statement parser."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ParsedStatement:
    text: str
    is_sample: bool


def parse_statement_pdf(pdf: bytes) -> ParsedStatement:
    if b"%PDF-" not in pdf[:1024]:
        raise ValueError("Choose a valid PDF bank statement.")

    # Replace the sample with text from the local parser when it is ready.
    return ParsedStatement(
        text=(
            "Minta bankszámlakivonat · HUF\n"
            "2026-11-02 | Élelmiszerbolt | -4 590 Ft\n"
            "2026-11-03 | Beérkező átutalás | +12 000 Ft\n"
        ),
        is_sample=True,
    )
