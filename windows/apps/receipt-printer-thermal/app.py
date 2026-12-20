"""Receipt Printer (thermal) — lay out a shop receipt and print it on a 58 mm or 80 mm ESC/POS thermal printer."""
import os
from datetime import datetime
from pathlib import Path

import core
from smallapps_win.files import is_write_error, move_no_replace, output_file, remove_partial, unique_path, write_error_message
from smallapps_win.spec import Input, Result, fail

PAPER_NAMES = list(core.PAPERS)
BIN = [("Printer file", "*.bin"), ("All files", "*.*")]


def print_raw(printer: str, data: bytes) -> str:
    """Send bytes straight to a Windows printer (the RAW data type, as POS software does). Windows only."""
    if os.name != "nt":
        fail("Printing to a printer works on Windows. Save a printer file instead.")
    import ctypes
    from ctypes import wintypes

    spool = ctypes.WinDLL("winspool.drv")
    name = printer.strip()
    if not name:
        size = wintypes.DWORD(0)
        spool.GetDefaultPrinterW(None, ctypes.byref(size))
        buf = ctypes.create_unicode_buffer(size.value or 1)
        if not size.value or not spool.GetDefaultPrinterW(buf, ctypes.byref(size)):
            fail("There is no default printer. Type the thermal printer's name as Windows shows it in Printers.")
        name = buf.value

    class DOC_INFO_1(ctypes.Structure):
        _fields_ = [("pDocName", wintypes.LPWSTR), ("pOutputFile", wintypes.LPWSTR), ("pDatatype", wintypes.LPWSTR)]

    handle = wintypes.HANDLE()
    if not spool.OpenPrinterW(name, ctypes.byref(handle), None):
        fail(f'No printer called "{name}". Type the name exactly as Windows shows it in Settings, Printers.')
    try:
        doc = DOC_INFO_1("Receipt", None, "RAW")
        if not spool.StartDocPrinterW(handle, 1, ctypes.byref(doc)):
            fail(f'"{name}" did not accept the receipt (is it switched on and online?).')
        try:
            spool.StartPagePrinter(handle)
            written = wintypes.DWORD(0)
            ok = spool.WritePrinter(handle, data, len(data), ctypes.byref(written))
            spool.EndPagePrinter(handle)
            if not ok or written.value != len(data):
                fail(f'Only part of the receipt reached "{name}". Check the printer and try again.')
        finally:
            spool.EndDocPrinter(handle)
    finally:
        spool.ClosePrinter(handle)
    return name


def save_bin(data: bytes, value: str) -> Path:
    if not (value or "").strip():
        fail("Choose where to save the printer file.")
    out = output_file(value, Path("receipt.bin"), ".bin", allowed=(".prn",))
    tmp = unique_path(out.with_name(out.name + ".part"))
    try:
        tmp.write_bytes(data)
        move_no_replace(tmp, out)
    except FileExistsError:
        remove_partial(tmp)
        fail(f"A file named {out.name} appeared meanwhile. Run again.")
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(out, e) if is_write_error(e) else f"Cannot write {out} ({e}).")
    return out


def run(v: dict, now: datetime, printer=print_raw) -> Result:
    action = v.get("action") or core.PREVIEW
    if action not in core.ACTIONS:
        fail("Choose what to do.")
    r = core.receipt(v, now)
    t = r["totals"]
    items = [("Total", f"Rs {core.rs(t['total'])}"), ("Items", str(len(r["items"]))),
             ("Subtotal", f"Rs {core.rs(t['subtotal'])}")]
    if t["change"] is not None:
        items.append(("Change to give", f"Rs {core.rs(t['change'])}"))
    note = f"{r['cols']} characters a line. "
    if action == core.SAVE:
        out = save_bin(r["bytes"], v.get("out"))
        note += (f"Saved {out.name} ({len(r['bytes']):,} bytes of ESC/POS). To print it from the command line: "
                 f'copy /b "{out.name}" \\\\localhost\\<shared printer name>, or to a serial printer: copy /b "{out.name}" COM3')
    elif action == core.PRINT:
        name = printer(v.get("printer") or "", r["bytes"])
        note += f'Sent to "{name}".'
    else:
        note += "Preview only: nothing was printed."
    return Result(items=items, text=r["text"], note=note)


def compute(v: dict) -> Result:
    return run(v, datetime.now())


def confirm(v: dict):
    if v.get("action") == core.PRINT:
        extra = " and open the cash drawer" if v.get("drawer") else ""
        return f"Print this receipt on {(v.get('printer') or '').strip() or 'the default printer'}{extra}?"
    return None


SPEC = {
    "slug": "receipt-printer-thermal",
    "name": "Receipt Printer (thermal)",
    "tagline": "Print receipts on thermal printers",
    "button": "Go",
    "inputs": [
        Input("header", "Shop name and header lines", "multiline",
              value="Al-Madina Kiryana Store\nShop 4, Main Bazar, Sargodha\nPh 0300-1234567",
              help="The first line prints in large letters"),
        Input("items", "Items: name, quantity, rate (one per line)", "multiline",
              value="Milk 1.5L, 2, 180\nBread, 150\nSugar (kg), 1.5, 160",
              help="name, rate is enough for one; quantities may have decimals (1.25 kg)"),
        Input("discount", "Discount (e.g. 5% or 50)", value=""),
        Input("tax", "Sales tax % (type your rate; 0 = none)", value="0"),
        Input("cash", "Cash received (for change)", value=""),
        Input("round", "Round the total to the nearest rupee", "check", value=True),
        Input("receipt_no", "Receipt number", value="1"),
        Input("when", "Date and time (empty = now)", help="Day first, 24-hour: 17-12-2026 18:45"),
        Input("footer", "Footer lines", "multiline", value="Thank you! Goods once sold are not returned."),
        Input("paper", "Paper width", "select", value=PAPER_NAMES[0], options=PAPER_NAMES),
        Input("action", "What to do", "select", value=core.PREVIEW, options=core.ACTIONS),
        Input("printer", "Windows printer name (empty = default printer)", help="As shown in Settings, Printers, e.g. POS-58"),
        Input("cut", "Cut the paper at the end", "check", value=True),
        Input("drawer", "Open the cash drawer", "check", value=False),
        Input("out", "Printer file (.bin) for 'Save a printer file'", "savefile", filetypes=BIN),
    ],
    "compute": compute,
    "confirm": confirm,
}

if __name__ == "__main__":
    from smallapps_win.gui import run as run_window

    run_window(SPEC)
