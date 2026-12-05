"""PDF -> text lines + positioned words, using pdfplumber. Text PDFs only (no OCR)."""

from __future__ import annotations

from pathlib import Path

import pdfplumber

from .models import ExtractedDocument, ExtractedPage, Word


class NoTextLayerError(ValueError):
    """The PDF has no extractable text (probably a scan). OCR is not supported yet."""


def extract_pdf(path: str | Path, password: str | None = None) -> ExtractedDocument:
    pages: list[ExtractedPage] = []
    with pdfplumber.open(str(path), password=password) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text = page.extract_text(layout=False, x_tolerance=2, y_tolerance=3) or ""
            lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
            words = [
                Word(w["text"], float(w["x0"]), float(w["x1"]), float(w["top"]), float(w["bottom"]))
                for w in page.extract_words(x_tolerance=2, y_tolerance=3, keep_blank_chars=False)
            ]
            pages.append(ExtractedPage(i, float(page.width), float(page.height), lines, words))
    doc = ExtractedDocument(pages)
    if not doc.full_text.strip():
        raise NoTextLayerError(f"{Path(path).name}: no text layer (scanned PDF?)")
    return doc


def group_words_into_rows(words: list[Word], y_tolerance: float = 3.0) -> list[list[Word]]:
    """Group words whose ``top`` is within ``y_tolerance`` into visual rows, sorted left to right.

    Useful for column-based layouts: decide a word's column from its x position.
    """
    rows: list[list[Word]] = []
    for w in sorted(words, key=lambda w: (round(w.top, 1), w.x0)):
        if rows and abs(rows[-1][0].top - w.top) <= y_tolerance:
            rows[-1].append(w)
        else:
            rows.append([w])
    return [sorted(r, key=lambda w: w.x0) for r in rows]
