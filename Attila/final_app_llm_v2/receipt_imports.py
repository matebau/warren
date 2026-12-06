"""Process saved and camera photos without holding the app's navigation lock."""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from read_receipt import Receipt


@dataclass
class ReceiptScan:
    name: str
    data: bytes = field(repr=False)
    state: Literal["queued", "processing", "saved", "already_saved", "duplicate", "failed"] = "queued"
    receipt: Receipt | None = None
    match: Receipt | None = None
    message: str = ""
    image_sha256: str | None = None
    saved_path: Path | None = None
    keep_both: bool = False
    task: asyncio.Task[None] | None = field(default=None, repr=False, compare=False)


class ReceiptImports:
    def __init__(self, output_dir: Path, on_change: Callable[[ReceiptScan], None]) -> None:
        self.jobs: list[ReceiptScan] = []
        self._output_dir = output_dir
        self._on_change = on_change
        self._scan_lock = asyncio.Lock()
        self._storage_lock = asyncio.Lock()

    def enqueue(self, name: str, data: bytes, api_key: str) -> ReceiptScan:
        job = ReceiptScan(name, data)
        self.jobs.insert(0, job)
        self._start(job, api_key)
        return job

    def retry(self, job: ReceiptScan, api_key: str) -> None:
        if job.state == "failed" and job.task is None:
            self._start(job, api_key)

    def keep(self, job: ReceiptScan) -> None:
        if job.state == "duplicate" and job.task is None:
            job.keep_both = True
            self._start(job, "")

    def dismiss(self, job: ReceiptScan) -> None:
        if job.task is None and job in self.jobs:
            self.jobs.remove(job)
            self._on_change(job)

    async def delete_saved(self, path: Path) -> None:
        if path.parent != self._output_dir or path.suffix != ".json":
            raise ValueError("Receipt path is outside saved receipts.")
        async with self._storage_lock:
            await asyncio.to_thread(path.unlink, missing_ok=True)
            self.jobs[:] = [job for job in self.jobs if job.saved_path != path]

    def _start(self, job: ReceiptScan, api_key: str) -> None:
        job.state = "queued"
        job.message = ""
        job.task = asyncio.create_task(self._process(job, api_key))
        self._on_change(job)

    async def _process(self, job: ReceiptScan, api_key: str) -> None:
        try:
            from read_receipt import find_possible_duplicate, find_saved_receipt_by_image, read_receipt_image, save_receipt

            # Serialize matching and saving so rapid repeated uploads can't both
            # pass duplicate checks against the same set of saved receipts.
            async with self._scan_lock:
                job.state = "processing"
                self._on_change(job)
                if job.image_sha256 is None:
                    job.image_sha256 = await asyncio.to_thread(lambda: hashlib.sha256(job.data).hexdigest())
                async with self._storage_lock:
                    existing = await asyncio.to_thread(
                        find_saved_receipt_by_image, job.image_sha256, output_dir=self._output_dir,
                    )
                    if existing is not None:
                        job.receipt = existing.receipt
                        job.saved_path = existing.path
                        job.data = b""
                        job.state = "already_saved"
                        return

                if job.receipt is None:
                    if not api_key:
                        job.message = "Save your Gemini API key in Profile and retry."
                        job.state = "failed"
                        return
                    job.receipt = await asyncio.to_thread(read_receipt_image, job.data, job.name, api_key=api_key)
                    job.data = b""

                async with self._storage_lock:
                    if not job.keep_both:
                        job.match = await asyncio.to_thread(find_possible_duplicate, job.receipt, output_dir=self._output_dir)
                        if job.match is not None:
                            job.state = "duplicate"
                            return

                    job.saved_path = await asyncio.to_thread(
                        save_receipt, job.receipt, output_dir=self._output_dir, image_sha256=job.image_sha256,
                    )
                    job.state = "saved"
        except Exception:
            job.state = "failed"
            job.message = (
                "Could not save this receipt. Try again."
                if job.receipt is not None else
                "Could not scan this receipt. Check the photo, your connection, and your Gemini key."
            )
        finally:
            job.task = None
            self._on_change(job)
