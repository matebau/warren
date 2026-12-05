"""Open the desktop receipt reader with Python."""

import os
import tkinter as tk
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from google.genai import errors

from read_receipt import (
    Receipt,
    find_possible_duplicate,
    latest_image,
    read_receipt,
    receipt_items_summary,
    save_receipt,
    write_text_atomically,
)

try:
    from receipt_base_key import BASE_API_KEY
except ModuleNotFoundError:
    BASE_API_KEY = ""

USER_KEY_PATH = (
    Path(os.environ.get("LOCALAPPDATA") or Path.home())
    / "WarrenReceiptReader"
    / "gemini_api_key.txt"
)


def load_saved_key() -> str:
    try:
        return USER_KEY_PATH.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return ""


def process_receipt(api_key: str, results: Queue[Receipt | str]) -> None:
    try:
        receipt = read_receipt(latest_image(), api_key=api_key)
    except Exception as exc:
        if isinstance(exc, errors.APIError):
            detail = f"Gemini API error ({exc.code}). {exc.message or ''}".strip()
        else:
            detail = str(exc) or type(exc).__name__
        results.put(detail.replace(api_key, "[redacted]"))
    else:
        results.put(receipt)


def confirm_duplicate(parent: tk.Tk, saved: Receipt, new: Receipt) -> bool:
    dialog = tk.Toplevel(parent)
    dialog.title("Possible duplicate")
    dialog.transient(parent)
    dialog.geometry("720x460")
    dialog.minsize(500, 330)
    content = ttk.Frame(dialog, padding=16)
    content.pack(fill="both", expand=True)
    content.columnconfigure((1, 2), weight=1, uniform="receipt")
    content.rowconfigure(5, weight=1)

    ttk.Label(content, text="Is this a separate purchase?").grid(
        row=0, column=0, columnspan=3, sticky="w", pady=(0, 12)
    )
    for row, label in enumerate(("Merchant", "Date", "Total", "Items"), start=2):
        ttk.Label(content, text=label).grid(row=row, column=0, sticky="nw", padx=(0, 12), pady=3)

    columns = (("Saved receipt", saved), ("New scan", new))
    for column, (heading, receipt) in enumerate(columns, start=1):
        ttk.Label(content, text=heading, font="TkHeadingFont").grid(
            row=1, column=column, sticky="w", padx=4
        )
        total = f"{str(receipt.total).removesuffix('.0')} {receipt.currency or ''}".strip()
        summary = (receipt.merchant or "Unknown", str(receipt.date), total)
        for row, value in enumerate(summary, start=2):
            ttk.Label(content, text=value, wraplength=200).grid(
                row=row, column=column, sticky="w", padx=4, pady=3
            )
        items = ScrolledText(content, wrap="word", height=5, width=20, padx=6, pady=4)
        items.insert("1.0", receipt_items_summary(receipt))
        items.configure(state="disabled")
        items.grid(row=5, column=column, sticky="nsew", padx=4, pady=(3, 0))

    keep_both = False

    def keep_receipt() -> None:
        nonlocal keep_both
        keep_both = True
        dialog.destroy()

    buttons = ttk.Frame(content)
    buttons.grid(row=6, column=0, columnspan=3, sticky="e", pady=(12, 0))
    discard_button = ttk.Button(
        buttons, text="Discard new scan", command=dialog.destroy, default="active"
    )
    keep_button = ttk.Button(buttons, text="Keep both", command=keep_receipt)
    discard_button.pack(side="left", padx=(0, 8))
    keep_button.pack(side="left")
    discard_button.bind("<Return>", lambda event: discard_button.invoke())
    keep_button.bind("<Return>", lambda event: keep_button.invoke())
    dialog.bind("<Escape>", lambda event: dialog.destroy())
    dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
    dialog.wait_visibility()
    dialog.grab_set()
    discard_button.focus_set()
    parent.wait_window(dialog)
    return keep_both


def build_window(window: tk.Tk) -> None:
    window.title("Warren Receipt Reader")
    window.geometry("640x480")
    window.minsize(420, 320)

    content = ttk.Frame(window, padding=20)
    content.pack(fill="both", expand=True)
    content.columnconfigure(0, weight=1)
    content.rowconfigure(5, weight=1)

    ttk.Label(content, text="Your Gemini API key").grid(row=0, column=0, sticky="w")
    key_entry = ttk.Entry(content, show="*")
    key_entry.grid(row=1, column=0, sticky="ew", pady=(4, 0))
    save_button = ttk.Button(content, text="Save key")
    save_button.grid(row=1, column=1, padx=(8, 0), pady=(4, 0))
    delete_button = ttk.Button(content, text="Delete key")
    delete_button.grid(row=1, column=2, padx=(8, 0), pady=(4, 0))

    default_key_message = "Using the built-in key." if BASE_API_KEY else "No saved key."
    try:
        saved_key = load_saved_key()
    except (OSError, UnicodeError):
        saved_key = ""
        key_message = f"Could not read your saved key. {default_key_message}"
    else:
        key_message = "Using your saved key." if saved_key else default_key_message
    key_status = tk.StringVar(value=key_message)
    ttk.Label(content, textvariable=key_status, wraplength=380).grid(
        row=2, column=0, columnspan=3, sticky="w", pady=(6, 12)
    )

    send_button = ttk.Button(content, text="Send image")
    send_button.grid(row=3, column=2, sticky="e", padx=(8, 0), pady=(0, 12))
    status = tk.StringVar(value="Uses the newest photo in the images folder.")
    ttk.Label(content, textvariable=status, wraplength=265).grid(
        row=3, column=0, columnspan=2, sticky="w", pady=(0, 12)
    )
    ttk.Label(content, text="Response").grid(row=4, column=0, sticky="w")
    response = ScrolledText(
        content, font="TkFixedFont", wrap="word", state="disabled", padx=10, pady=8
    )
    response.grid(row=5, column=0, columnspan=3, sticky="nsew", pady=(4, 0))

    results: Queue[Receipt | str] = Queue()
    controls = (key_entry, save_button, delete_button, send_button)

    def save_key() -> None:
        nonlocal saved_key
        entered_key = key_entry.get().strip()
        if not entered_key:
            key_status.set("Paste a key to save.")
            key_entry.focus_set()
            return
        try:
            USER_KEY_PATH.parent.mkdir(parents=True, exist_ok=True)
            write_text_atomically(USER_KEY_PATH, entered_key + "\n")
        except OSError:
            key_status.set("Could not save your key.")
            return
        saved_key = entered_key
        key_entry.delete(0, tk.END)
        key_status.set("Using your saved key.")

    def delete_key() -> None:
        nonlocal saved_key
        try:
            USER_KEY_PATH.unlink(missing_ok=True)
        except OSError:
            key_status.set("Could not delete your saved key.")
            return
        saved_key = ""
        key_entry.delete(0, tk.END)
        key_status.set(default_key_message)

    def show_response(text: str) -> None:
        response.configure(state="normal")
        response.delete("1.0", "end")
        response.insert("1.0", text)
        response.configure(state="disabled")

    def collect_result() -> None:
        try:
            result = results.get_nowait()
        except Empty:
            window.after(100, collect_result)
            return
        try:
            if isinstance(result, str):
                status.set("Receipt run failed.")
                show_response(result)
                return

            show_response(result.model_dump_json(indent=2))
            try:
                saved = find_possible_duplicate(result)
                if saved is not None and not confirm_duplicate(window, saved, result):
                    status.set("New scan discarded.")
                else:
                    save_receipt(result)
                    status.set("Receipt saved to the output folder.")
            except OSError as exc:
                status.set(f"Receipt extracted. Saving failed. {exc}")
        finally:
            for control in controls:
                control.state(["!disabled"])

    def send_image() -> None:
        entered_key = key_entry.get().strip()
        personal_key = entered_key or saved_key
        api_key = personal_key or BASE_API_KEY
        if not api_key:
            status.set("Enter your Gemini API key.")
            key_entry.focus_set()
            return
        key_source = "your key" if personal_key else "the built-in key"
        if not messagebox.askyesno(
            "Send photo to Gemini?",
            f"Send the newest receipt photo using {key_source}? "
            "The app may try more than one Gemini model for this receipt.",
            default=messagebox.NO,
            parent=window,
        ):
            return

        if entered_key:
            save_key()
        for control in controls:
            control.state(["disabled"])
        status.set("Sending the newest photo to Gemini…")
        show_response("")
        Thread(target=process_receipt, args=(api_key, results), daemon=True).start()
        window.after(100, collect_result)

    save_button.configure(command=save_key)
    delete_button.configure(command=delete_key)
    send_button.configure(command=send_image)
    key_entry.bind("<Return>", lambda event: save_button.invoke())
    key_entry.focus_set()


def main() -> None:
    window = tk.Tk()
    build_window(window)
    window.mainloop()


if __name__ == "__main__":
    main()
