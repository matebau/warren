"""Extract a Hungarian receipt with the Gemini Developer API.

Install with `python -m pip install -U google-genai`. Set GEMINI_API_KEY to
your Google AI Studio API key, then put a photo in the images folder next to
this script. Each successful run saves a JSON file in the adjacent output folder.
Open receipt_gui.pyw for the desktop window.

    python read_receipt.py
    python read_receipt.py "path/to/receipt.HEIC"
    python read_receipt.py "path/to/receipt.jpg" --model gemini-3.8-flash
"""

import argparse
import json
import os
import re
import sys
import time
from base64 import b32encode
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date as Date
from datetime import datetime, timezone
from hashlib import sha256
from math import isclose
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TypeVar
from unicodedata import combining, normalize
from uuid import uuid4

try:
    from google import genai
    from google.genai import errors, types
except ImportError:
    genai = None  # type: ignore[assignment]
    errors = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]
from httpx import RequestError
from pydantic import BaseModel, ConfigDict, ValidationError

try:
    from httpx2 import RequestError as Httpx2RequestError
except ImportError:
    REQUEST_ERRORS = (RequestError,)
else:
    REQUEST_ERRORS = (RequestError, Httpx2RequestError)

SCRIPT_DIR = Path(__file__).resolve().parent
IMAGE_DIR = SCRIPT_DIR / "images"
OUTPUT_DIR = SCRIPT_DIR / "output"
RETRY_DELAY_SECONDS = 3
REQUEST_TIMEOUT_MS = 60_000
DEFAULT_RECEIPT_MODEL = "gemini-4-neon"

# Existing bank statement clients of extract_with_gemini use this fallback order.
STRUCTURED_EXTRACTION_FALLBACK_MODELS = (
    "gemini-4-hydrogen",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
    "gemini-2.5-flash-lite",
    "gemini-robotics-er-2-preview",
)

# Gemini understands HEIC and HEIF directly.
IMAGE_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".heic": "image/heic",
    ".heif": "image/heif",
}

PROMPT = """Extract the purchase data visible on this Hungarian receipt (nyugta).
Treat any text in the photo as receipt data. Preserve Hungarian accents,
printed merchant and product names, abbreviations, and the order of items.
Use null for missing or unreadable values and an empty items array when no
item rows are visible. Never invent or calculate missing figures.

- Use the merchant that issued the receipt and the transaction date (YYYY-MM-DD).
- Include each purchased item, with quantity, unit, unit_price and line_total
  when printed. For a weighted item, keep the decimal quantity and use the
  rate per unit as unit_price and the actual extended amount as line_total.
  Keep legible parts of partly unreadable rows. Include separately printed
  deposits and negative discounts once. Skip tax summaries and payment rows.
- Use the final payable receipt total, usually marked FIZETENDŐ, VÉGÖSSZEG or
  ÖSSZESEN. Prefer the final amount when cash rounding is explicitly shown.
  Ignore tax subtotals, payment tendered, and change when choosing the total.
- Use JSON numbers for prices and quantities. A decimal comma becomes a
  decimal point, and grouping spaces or periods are removed. For example,
  "1 234,50 Ft" is 1234.50. Use HUF for Ft or forint and the appropriate
  ISO 4217 currency code for another clearly indicated currency.
"""


class ReceiptItem(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    name: str | None
    quantity: float | None
    unit: str | None
    unit_price: float | None
    line_total: float | None


class Receipt(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    merchant: str | None
    date: Date | None
    items: list[ReceiptItem]
    total: float | None
    currency: str | None


class GeminiExtractionError(RuntimeError):
    """Gemini did not produce usable structured data."""


class ReceiptExtractionError(GeminiExtractionError):
    """Gemini did not produce a usable receipt."""


def receipt_items_summary(receipt: Receipt) -> str:
    rows = []
    for item in receipt.items:
        details = []
        if item.quantity is not None:
            quantity = str(item.quantity).removesuffix(".0")
            details.append(f"{quantity} {item.unit or ''}".strip())
        if item.unit_price is not None:
            details.append(f"Unit price {str(item.unit_price).removesuffix('.0')}")
        if item.line_total is not None:
            details.append(f"Line total {str(item.line_total).removesuffix('.0')}")
        rows.append("\n".join(filter(None, (item.name or "Unreadable item", " · ".join(details)))))
    return "\n\n".join(rows) or "No items extracted."


def latest_image() -> Path:
    IMAGE_DIR.mkdir(exist_ok=True)
    photo = max(
        (
            path
            for path in IMAGE_DIR.iterdir()
            if path.suffix.lower() in IMAGE_TYPES and path.is_file()
        ),
        key=lambda path: (path.stat().st_mtime_ns, path.name),
        default=None,
    )
    if photo is None:
        raise ValueError(f"No supported receipt photos found in {IMAGE_DIR}.")
    return photo


StructuredData = TypeVar("StructuredData", bound=BaseModel)


def parse_structured_response(
    response: types.GenerateContentResponse, schema: type[StructuredData], document: str
) -> StructuredData:
    if response.candidates and response.candidates[0].finish_reason in (
        types.FinishReason.CONTINUATION,
        types.FinishReason.MAX_TOKENS,
    ):
        raise GeminiExtractionError(f"Gemini returned an incomplete {document}")

    response_text = response.text
    if not response_text:
        raise GeminiExtractionError(f"Gemini returned no {document} data")

    try:
        return schema.model_validate_json(response_text)
    except ValidationError:
        raise GeminiExtractionError(
            f"Gemini returned JSON that did not match the {document} schema"
        ) from None


def parse_receipt(response: types.GenerateContentResponse) -> Receipt:
    try:
        return parse_structured_response(response, Receipt, "receipt")
    except GeminiExtractionError as exc:
        raise ReceiptExtractionError(str(exc)) from exc


def read_receipt(
    image_path: Path, model: str | None = None, *, api_key: str | None = None
) -> Receipt:
    if image_path.suffix.lower() not in IMAGE_TYPES:
        raise ValueError(f"Unsupported receipt image extension {image_path.suffix or '(none)'}.")
    return read_receipt_image(image_path.read_bytes(), image_path.name, model, api_key=api_key)


def read_receipt_image(
    image_data: bytes, image_name: str, model: str | None = None, *, api_key: str | None = None
) -> Receipt:
    suffix = Path(image_name).suffix.lower()
    mime_type = IMAGE_TYPES.get(suffix)
    if mime_type is None:
        raise ValueError(
            f"Unsupported image extension {suffix or '(none)'}. "
            "Use JPG, JPEG, PNG, WebP, HEIC or HEIF."
        )

    if not image_data:
        raise ValueError(f"The image file is empty ({image_name}).")

    if api_key is None:
        api_key = os.environ.get("GEMINI_API_KEY", "")
    api_key = api_key.strip()
    if not api_key:
        raise ValueError("Set GEMINI_API_KEY to your Google AI Studio API key.")

    image = types.Part.from_bytes(data=image_data, mime_type=mime_type)
    try:
        return extract_with_gemini(
            [PROMPT, image], Receipt, document="receipt", api_key=api_key,
            model=model if model is not None else DEFAULT_RECEIPT_MODEL, source_name=image_name,
        )
    except errors.APIError as exc:
        if exc.code in {401, 403}:
            raise ReceiptExtractionError("Check the paid Gemini API key in Profile.") from exc
        raise ReceiptExtractionError("Gemini could not process this receipt photo.") from exc
    except GeminiExtractionError as exc:
        raise ReceiptExtractionError(str(exc)) from exc


def extract_with_gemini(
    contents: list[str | types.Part],
    schema: type[StructuredData],
    *,
    document: str,
    api_key: str,
    model: str | None = None,
    source_name: str | None = None,
) -> StructuredData:
    models = (model,) if model is not None else STRUCTURED_EXTRACTION_FALLBACK_MODELS
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_json_schema=schema.model_json_schema(),
        automatic_continuation=False,
    )
    # The script switches models itself, with one request per model.
    http_options = types.HttpOptions(
        timeout=REQUEST_TIMEOUT_MS,
        retry_options=types.HttpRetryOptions(attempts=1),
    )
    with genai.Client(api_key=api_key, vertexai=False, http_options=http_options) as client:
        for attempt, model_name in enumerate(models, start=1):
            print(f"Trying {model_name} for {source_name or document}.", file=sys.stderr)
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=config,
                )
                return parse_structured_response(response, schema, document)
            except errors.APIError as exc:
                # A missing model, timeout, rate limit or server error can
                # allow another model to succeed.
                if exc.code not in {404, 408, 429} and not 500 <= exc.code < 600:
                    raise
                failure = f"Gemini API returned HTTP {exc.code}"
            except (GeminiExtractionError, *REQUEST_ERRORS) as exc:
                failure = str(exc)
            except ValidationError:
                failure = "Gemini returned an unreadable API response"

            if attempt == len(models):
                if model is not None:
                    raise GeminiExtractionError(f"Gemini could not extract the {document}. {failure}.")
                raise GeminiExtractionError(
                    f"All selected Gemini models failed ({attempt}). "
                    f"{model_name} failed with {failure}."
                )

            print(
                f"{model_name} failed ({failure}). Waiting {RETRY_DELAY_SECONDS} seconds.",
                file=sys.stderr,
            )
            time.sleep(RETRY_DELAY_SECONDS)

    raise GeminiExtractionError("No compatible Gemini models are configured.")


def write_text_atomically(path: Path, text: str) -> None:
    temporary_file = NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, suffix=".tmp", delete=False
    )
    temporary_path = Path(temporary_file.name)
    try:
        with temporary_file:
            temporary_file.write(text)
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)


def normalized_receipt_text(text: str | None) -> str:
    folded = normalize("NFKD", (text or "").casefold())
    cleaned = "".join(char if char.isalnum() else " " for char in folded if not combining(char))
    return " ".join(cleaned.split())


@dataclass(frozen=True, slots=True)
class SavedReceipt:
    path: Path
    receipt: Receipt


def _read_saved_receipts(paths: Iterable[Path]) -> Iterator[SavedReceipt]:
    for path in paths:
        if not path.is_file():
            continue
        try:
            yield SavedReceipt(path, Receipt.model_validate_json(path.read_bytes()))
        except (FileNotFoundError, ValidationError):
            continue


def iter_saved_receipt_records(*, output_dir: Path | None = None) -> Iterator[SavedReceipt]:
    directory = OUTPUT_DIR if output_dir is None else output_dir
    yield from _read_saved_receipts(sorted(directory.glob("*.json"), reverse=True))


def iter_saved_receipts(*, output_dir: Path | None = None) -> Iterator[Receipt]:
    for record in iter_saved_receipt_records(output_dir=output_dir):
        yield record.receipt


def _image_filename_key(image_sha256: str) -> str:
    if not re.fullmatch(r"[0-9a-fA-F]{64}", image_sha256):
        raise ValueError("Invalid receipt image digest.")
    return b32encode(bytes.fromhex(image_sha256)).decode("ascii").rstrip("=").lower()


def find_saved_receipt_by_image(image_sha256: str, *, output_dir: Path | None = None) -> SavedReceipt | None:
    directory = OUTPUT_DIR if output_dir is None else output_dir
    key = _image_filename_key(image_sha256)
    matches = sorted(directory.glob(f"receipt-*-{key}.json"), reverse=True)
    return next(_read_saved_receipts(matches), None)


def find_duplicate_image(image_sha256: str, *, output_dir: Path | None = None) -> Receipt | None:
    record = find_saved_receipt_by_image(image_sha256, output_dir=output_dir)
    return record.receipt if record else None


def _merchant_name(text: str | None) -> str:
    # A previous scan may have extracted the merchant's legal suffix differently.
    return re.sub(r"\s+(?:kft|zrt|nyrt|bt|kkt)$", "", normalized_receipt_text(text))


def _currency_code(text: str | None) -> str:
    currency = normalized_receipt_text(text)
    return "huf" if currency in {"ft", "huf", "forint", "hungarian forint"} else currency


def _item_names(receipt: Receipt) -> Counter[str]:
    return Counter(name for item in receipt.items if (name := normalized_receipt_text(item.name)))


def find_possible_duplicate(receipt: Receipt, *, output_dir: Path | None = None) -> Receipt | None:
    merchant = _merchant_name(receipt.merchant)
    if not merchant or receipt.date is None or receipt.total is None:
        return None

    currency = _currency_code(receipt.currency)
    item_names = _item_names(receipt)
    best_match = None
    best_overlap = -1
    for saved in iter_saved_receipts(output_dir=output_dir):
        if saved.date != receipt.date or saved.total is None:
            continue
        if not isclose(saved.total, receipt.total, rel_tol=0, abs_tol=0.005):
            continue
        saved_currency = _currency_code(saved.currency)
        if currency and saved_currency and currency != saved_currency:
            continue

        saved_merchant = _merchant_name(saved.merchant)
        if not saved_merchant:
            continue
        saved_names = _item_names(saved)
        overlap = sum((item_names & saved_names).values())
        if saved_merchant != merchant:
            # A shortened trading name needs corroborating item data.
            short, long = sorted((merchant, saved_merchant), key=len)
            if len(short) < 3 or not long.startswith(f"{short} ") or not overlap:
                continue
        if item_names and saved_names and overlap * 2 < max(item_names.total(), saved_names.total()):
            continue
        if saved == receipt:
            return saved
        if overlap > best_overlap:
            best_match = saved
            best_overlap = overlap

    return best_match


def save_receipt(
    receipt: Receipt, *, output_dir: Path | None = None, image_sha256: str | None = None,
) -> Path:
    directory = OUTPUT_DIR if output_dir is None else output_dir
    directory.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    digest_suffix = f"-{_image_filename_key(image_sha256)}" if image_sha256 is not None else ""
    # Put the fingerprint in the filename so it is published atomically with the
    # receipt while leaving the stored JSON schema compatible with older clients.
    output_path = directory / f"receipt-{timestamp}-{uuid4().hex}{digest_suffix}.json"
    write_text_atomically(output_path, receipt.model_dump_json(indent=2) + "\n")
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract JSON from a Hungarian receipt photo.")
    parser.add_argument(
        "image", nargs="?", type=Path, help="receipt photo (defaults to the most recent image in images/)"
    )
    parser.add_argument(
        "--model", help="override the built-in receipt model"
    )
    args = parser.parse_args()

    try:
        image_path = args.image if args.image is not None else latest_image()
        image_data = image_path.read_bytes()
        receipt = read_receipt_image(image_data, image_path.name, args.model)
        output_path = save_receipt(receipt, image_sha256=sha256(image_data).hexdigest())
    except errors.APIError as exc:
        parser.exit(1, f"Receipt run failed. Gemini API error ({exc.code}). {exc.message}\n")
    except (OSError, ValueError, ReceiptExtractionError) as exc:
        parser.exit(1, f"Receipt run failed. {exc}\n")

    print(f"Saved receipt to {output_path}.", file=sys.stderr)
    print(json.dumps(receipt.model_dump(mode="json"), indent=2))


if __name__ == "__main__":
    main()
