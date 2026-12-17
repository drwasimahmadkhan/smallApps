"""Event Ticket Generator core: numbered tickets with QR codes, and a door check that admits each ticket once.

Making tickets: every ticket gets a running number (MUSIC26-001, -002...) and its own random 8-letter code.
Both are printed, and the QR code holds "number|code". The list of tickets (number, code, type, price) is
added to a CSV ticket list the organiser keeps; nothing in it is ever rewritten.

At the door: scan the QR (a USB scanner types it into the box) or type the 8-letter code. The ticket is
looked up in the list; a real ticket is admitted once and written to the door log next to the list, so a
photocopy shown later is caught as already used. Codes are random (32^8, about a trillion), so a ticket
cannot be made up by guessing the next number.

PDF pages are drawn as vectors (each QR module is a filled square), so QR codes print sharp at any size.
"""
from __future__ import annotations

import csv
import io
import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from smallapps_win.spec import InputError, fail, number

ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"   # no 0/O or 1/I, which are easy to misread
CODE_LEN = 8
MAX_TICKETS = 2000
MAX_TEXT = 60
MAKE, CHECK = "Make tickets", "Check a ticket at the door"
ACTIONS = [MAKE, CHECK]
LIST_COLUMNS = ["Ticket", "Code", "Type", "Price", "Event", "Made"]
LOG_COLUMNS = ["Time", "Ticket", "Code", "Result"]
CSV_TYPES = [("CSV ticket list", "*.csv"), ("All files", "*.*")]
MM = 72 / 25.4

# name: (columns, rows, ticket width, ticket height, stub width) in mm on A4
LAYOUTS = {
    "A4, 10 tickets a page (105 x 59.4 mm)": (2, 5, 105, 59.4, 0),
    "A4, 8 tickets a page (105 x 74.25 mm)": (2, 4, 105, 74.25, 0),
    "A4, 4 tickets a page with a tear-off stub (210 x 74.25 mm)": (1, 4, 210, 74.25, 55),
}


# ---------- checking what was typed ----------

def clean(value) -> str:
    return " ".join(str(value if value is not None else "").split())


def text(value, label: str, *, required: bool = True) -> str:
    t = clean(value)
    if required and not t:
        fail(f"Enter the {label.lower()}.")
    if len(t) > MAX_TEXT:
        fail(f"{label} is too long (at most {MAX_TEXT} characters).")
    try:
        t.encode("cp1252")
    except UnicodeEncodeError:
        fail(f"{label} uses letters the built-in ticket font cannot print. Use English letters.")
    if t[:1] in ("=", "+", "@", "-"):
        fail(f"{label} cannot start with = + - or @ (Excel would treat it as a formula).")
    return t


def prefix_text(value) -> str:
    p = clean(value).upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{0,11}", p):
        fail("Ticket number prefix: 1 to 12 English letters, digits or dashes, e.g. MUSIC26-.")
    return p


def price_paisa(value) -> int | None:
    s = re.sub(r"^(rs\.?|pkr)\s*", "", clean(value), flags=re.IGNORECASE)
    s = re.sub(r"\s*/-$", "", s)
    if not s:
        return None
    n = number(s, "Price", minimum=0, maximum=10_000_000)
    return int(Decimal(s.replace(",", "")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) * 100)


def show_money(paisa: int | None, currency: str = "Rs") -> str:
    if paisa is None:
        return ""
    if paisa == 0:
        return "Free"
    whole = f"{paisa // 100:,}" if paisa % 100 == 0 else f"{paisa // 100:,}.{paisa % 100:02d}"
    return f"{currency} {whole}"


def ticket_numbers(prefix: str, first: int, count: int) -> list[str]:
    """MUSIC26-001...: numbers padded to the same width (at least 3 digits) so they sort in order."""
    width = max(3, len(str(first + count - 1)))
    return [f"{prefix}{n:0{width}d}" for n in range(first, first + count)]


def new_code(choice) -> str:
    return "".join(choice(ALPHABET) for _ in range(CODE_LEN))


def normal_code(value: str) -> str:
    """What a door person typed or scanned -> the 8-letter code (case, spaces and dashes ignored)."""
    s = clean(value).upper()
    if "|" in s:
        s = s.rsplit("|", 1)[1]
    return re.sub(r"[\s-]", "", s)


# ---------- the ticket list and door log (CSV files the organiser keeps) ----------

def _read(path: Path, columns: list[str]) -> list[dict]:
    if not path.is_file():
        return []
    try:
        raw = path.read_bytes()
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    if raw[:2] == b"PK":
        fail(f"{path.name} is an Excel file. Keep the list as .csv (Excel can save CSV).")
    if raw.startswith(b"\xef\xbb\xbf"):
        body = raw[3:].decode("utf-8", errors="replace")
    else:
        try:
            body = raw.decode("utf-8")
        except UnicodeDecodeError:
            body = raw.decode("cp1252", errors="replace")
    rows = [r for r in csv.reader(io.StringIO(body)) if any(c.strip() for c in r)]
    if not rows:
        return []
    head = [clean(c).casefold() for c in rows[0]]
    missing = [c for c in columns[:2] if c.casefold() not in head]
    if missing:
        fail(f"{path.name} is not a ticket file: it has no {missing[0]} column. The first row should be "
             f"{', '.join(columns)}.")
    idx = {c: head.index(c.casefold()) for c in columns if c.casefold() in head}
    return [{c: clean(r[i]) if i < len(r) else "" for c, i in idx.items()} for r in rows[1:]]


def _append(path: Path, columns: list[str], rows: list[dict]) -> None:
    """Add rows at the end (header first for a new file). If writing fails part-way the file is put back."""
    from smallapps_win.files import csv_safe_cell

    existed = path.exists()
    size = path.stat().st_size if existed else 0
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    if not existed or size == 0:
        w.writerow(columns)
    for r in rows:
        w.writerow([csv_safe_cell(r.get(c, "")) for c in columns])
    data = buf.getvalue()
    try:
        if existed and size:
            with open(path, "rb") as f:
                f.seek(-1, 2)
                if f.read(1) not in (b"\n", b"\r"):
                    data = "\r\n" + data
        with open(path, "ab") as f:
            f.write(("\ufeff" if not existed or size == 0 else "").encode("utf-8") + data.encode("utf-8"))
    except PermissionError:
        _undo(path, existed, size)
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        _undo(path, existed, size)
        fail(f"Could not write to {path.name} ({e.strerror or e}).")


def _undo(path: Path, existed: bool, size: int) -> None:
    try:
        if existed:
            with open(path, "r+b") as f:
                f.truncate(size)
        elif path.exists():
            path.unlink()
    except OSError:
        pass


def list_path(value) -> Path:
    t = clean(value).strip('"')
    if not t:
        fail("Choose the ticket list file (.csv; type a new name to start a new list).")
    p = Path(t)
    if p.suffix.lower() != ".csv":
        fail(f"{p.name} is not a .csv file. Give the ticket list a name ending in .csv.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a ticket list.")
    return p


def log_path(list_file: Path) -> Path:
    return list_file.with_name(f"{list_file.stem} door log.csv")


# ---------- making tickets ----------

def plan(v: dict, existing: list[dict], choice, today: datetime) -> list[dict]:
    """The new tickets (number, code, type, price) after checking the form and the list."""
    event = text(v.get("event"), "Event name")
    text(v.get("when"), "Date and time")
    text(v.get("venue"), "Venue", required=False)
    kind = text(v.get("kind"), "Ticket type", required=False) or "General"
    price = price_paisa(v.get("price"))
    prefix = prefix_text(v.get("prefix"))
    first = int(number(v.get("first") or "1", "First ticket number", integer=True, minimum=1, maximum=999_999))
    count = int(number(v.get("count"), "How many tickets", integer=True, minimum=1, maximum=MAX_TICKETS))
    if first + count - 1 > 999_999:
        fail("Ticket numbers would go past 999999. Start lower or make fewer.")
    numbers = ticket_numbers(prefix, first, count)
    have = {r.get("Ticket", "").upper() for r in existing}
    clash = [n for n in numbers if n in have]
    if clash:
        nums = [int(re.sub(r"\D", "", r["Ticket"][len(prefix):]) or 0) for r in existing
                if r.get("Ticket", "").upper().startswith(prefix) and r["Ticket"][len(prefix):].isdigit()]
        nxt = max(nums) + 1 if nums else first + count
        fail(f"{clash[0]} is already in the ticket list (made earlier, with its own code). Start at {nxt} to "
             "add more tickets, or use another prefix.")
    codes = {r.get("Code", "").upper() for r in existing}
    out = []
    for n in numbers:
        code = new_code(choice)
        while code in codes:   # a repeat is about one in a trillion, but never allowed
            code = new_code(choice)
        codes.add(code)
        out.append({"Ticket": n, "Code": code, "Type": kind, "Price": "" if price is None else f"{price / 100:.2f}".rstrip("0").rstrip("."),
                    "Event": event, "Made": today.strftime("%d-%m-%Y %H:%M"), "_price": price})
    return out


def qr_matrix(payload: str) -> list[list[bool]]:
    """QR code modules (True = dark), without the quiet zone, error correction level M (15% damage)."""
    import cv2
    import numpy as np

    p = cv2.QRCodeEncoder.Params()
    p.correction_level = cv2.QRCODE_ENCODER_CORRECT_LEVEL_M
    img = cv2.QRCodeEncoder.create(p).encode(payload)
    dark = np.argwhere(img == 0)
    (r0, c0), (r1, c1) = dark.min(0), dark.max(0)
    return [[bool(img[r, c] == 0) for c in range(c0, c1 + 1)] for r in range(r0, r1 + 1)]


def _fit(t: str, size: float, width: float, bold: bool = False) -> str:
    from smallapps_win.pdf import text_width

    k = 1.08 if bold else 1.0
    if text_width(t, size) * k / MM <= width:
        return t
    while t and text_width(t + "...", size) * k / MM > width:
        t = t[:-1]
    return t.rstrip() + "..."


def ticket_ops(t: dict, info: dict, w: float, h: float, stub: float) -> list[tuple]:
    """One ticket as drawing ops in mm from its top-left corner."""
    ops: list[tuple] = [("box", 0, 0, w, h)]
    pad = 4
    if stub:
        ops.append(("dash", stub, 0, stub, h))
        sx = pad
        sw = stub - 2 * pad
        ops += [("text", sx, pad + 5, 9, _fit(info["event"], 9, sw, True), True, "l"),
                ("text", sx, pad + 13, 14, t["Ticket"], True, "l"),
                ("text", sx, pad + 19, 8, f"Code {t['Code']}", False, "l"),
                ("text", sx, pad + 25, 8, _fit(t["Type"] + (f"  {show_money(t['_price'])}" if t["_price"] is not None else ""), 8, sw), False, "l"),
                ("text", sx, h - pad - 2, 7, "Organiser's stub - keep", False, "l")]
    left = stub + pad
    qr_side = min(h - 2 * pad - 6, 34.0)
    qx = w - pad - qr_side
    text_w = qx - left - 3
    y = pad + 7
    ops.append(("text", left, y, 15, _fit(info["event"], 15, text_w, True), True, "l"))
    y += 7
    for line in (info["when"], info["venue"]):
        if line:
            ops.append(("text", left, y, 10, _fit(line, 10, text_w), False, "l"))
            y += 5.2
    kind = t["Type"] + (f"  -  {show_money(t['_price'])}" if t["_price"] is not None else "")
    ops.append(("text", left, y + 1.5, 11, _fit(kind, 11, text_w, True), True, "l"))
    ops.append(("text", left, h - pad - 9, 9, "Ticket number", False, "l"))
    ops.append(("text", left, h - pad - 2, 17, t["Ticket"], True, "l"))
    if info["org"] and h - pad - 16 > y + 6:
        ops.append(("text", left, h - pad - 15, 8, _fit(info["org"], 8, text_w), False, "l"))
    m = qr_matrix(f"{t['Ticket']}|{t['Code']}")
    cell = qr_side / len(m)
    for r, row in enumerate(m):
        c = 0
        while c < len(row):
            if row[c]:
                e = c
                while e < len(row) and row[e]:
                    e += 1
                ops.append(("rect", qx + c * cell, pad + r * cell, (e - c) * cell, cell))
                c = e
            else:
                c += 1
    ops.append(("text", qx + qr_side / 2, pad + qr_side + 4.5, 9, f"{t['Code'][:4]} {t['Code'][4:]}", True, "c"))
    ops.append(("text", qx + qr_side / 2, h - pad - 2, 7, "Admits one. Valid once.", False, "c"))
    return ops


def pages(tickets: list[dict], info: dict, layout: tuple) -> list[list[tuple]]:
    cols, rows, w, h, stub = layout
    left = (210 - cols * w) / 2
    top = (297 - rows * h) / 2
    per = cols * rows
    out = []
    for i in range(0, len(tickets), per):
        page = []
        for k, t in enumerate(tickets[i:i + per]):
            x, y = left + (k % cols) * w, top + (k // cols) * h
            page += [(op[0], op[1] + x, op[2] + y, *op[3:]) if op[0] != "dash" else
                     ("dash", op[1] + x, op[2] + y, op[3] + x, op[4] + y) for op in ticket_ops(t, info, w, h, stub)]
        out.append(page)
    return out


def pdf_bytes(page_list: list[list[tuple]], page_w: float = 210, page_h: float = 297) -> bytes:
    """A PDF with Helvetica text, filled squares and cut lines; ops are in mm from the top-left corner."""
    import zlib

    from smallapps_win.pdf import text_width

    def y(v):
        return (page_h - v) * MM

    objs = [b"", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
    kids = []
    for ops in page_list:
        parts = [b"0 g"]
        for op in ops:
            kind = op[0]
            if kind == "rect":
                _, x, t, w, h = op
                parts.append(f"{x * MM:.3f} {y(t + h):.3f} {w * MM + 0.02:.3f} {h * MM + 0.02:.3f} re f".encode())
            elif kind == "box":
                _, x, t, w, h = op
                parts.append(f"q 0.55 G 0.4 w {x * MM:.3f} {y(t + h):.3f} {w * MM:.3f} {h * MM:.3f} re S Q".encode())
            elif kind == "dash":
                _, x1, y1, x2, y2 = op
                parts.append(f"q 0.55 G 0.5 w [3 2] 0 d {x1 * MM:.3f} {y(y1):.3f} m {x2 * MM:.3f} {y(y2):.3f} l S Q".encode())
            else:
                _, x, base, size, s, bold, align = op
                tw = text_width(s, size) * (1.08 if bold else 1)
                xx = x * MM - (tw / 2 if align == "c" else tw if align == "r" else 0)
                safe = s.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
                parts.append(f"BT /F{2 if bold else 1} {size:.2f} Tf {xx:.3f} {y(base):.3f} Td (".encode() + safe + b") Tj ET")
        stream = zlib.compress(b"\n".join(parts))
        objs.append(b"<< /Length " + str(len(stream)).encode() + b" /Filter /FlateDecode >>\nstream\n" + stream + b"\nendstream")
        objs.append((f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_w * MM:.3f} {page_h * MM:.3f}] "
                     f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {len(objs)} 0 R >>").encode())
        kids.append(len(objs))
    objs[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>".encode()
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def render(ops: list[tuple], w: float, h: float, dpi: int = 150):
    """A picture of ops (used to check that the printed QR codes scan)."""
    from PIL import Image, ImageDraw

    px = dpi / 25.4
    img = Image.new("L", (round(w * px), round(h * px)), 255)
    d = ImageDraw.Draw(img)
    for op in ops:
        if op[0] == "rect":
            _, x, t, bw, bh = op
            d.rectangle([round(x * px), round(t * px), round((x + bw) * px) - 1, round((t + bh) * px) - 1], fill=0)
    return img


# ---------- the door ----------

def check(list_file: Path, scanned: str, now: datetime) -> tuple[str, dict | None, str]:
    """(result, ticket or None, detail). Admitted tickets are written to the door log."""
    tickets = _read(list_file, LIST_COLUMNS)
    if not tickets:
        fail(f"There is no ticket list at {list_file} yet. Make the tickets first.")
    code = normal_code(scanned)
    if not code:
        fail("Scan the ticket's QR code or type its 8-letter code.")
    by_code = {r["Code"].upper(): r for r in tickets}
    t = by_code.get(code)
    typed_number = clean(scanned).upper()
    if t is None and "|" not in typed_number:
        t = next((r for r in tickets if r["Ticket"].upper() == typed_number), None)
        if t is not None:
            fail(f"{typed_number} is a ticket number. Scan the QR code or type the 8-letter code printed on the "
                 "ticket, so a made-up ticket with a real number is not let in.")
    log = log_path(list_file)
    if t is None:
        _append(log, LOG_COLUMNS, [{"Time": now.strftime("%d-%m-%Y %H:%M:%S"), "Ticket": "", "Code": code,
                                    "Result": "NOT VALID"}])
        return "NOT VALID - do not admit", None, f"No ticket in {list_file.name} has the code {code}."
    if "|" in typed_number and typed_number.split("|")[0].strip() != t["Ticket"].upper():
        return "NOT VALID - do not admit", t, "The number on this QR code does not match its code (an altered ticket)."
    earlier = [r for r in _read(log, LOG_COLUMNS) if r.get("Code", "").upper() == code and r.get("Result") == "ADMITTED"]
    if earlier:
        _append(log, LOG_COLUMNS, [{"Time": now.strftime("%d-%m-%Y %H:%M:%S"), "Ticket": t["Ticket"], "Code": code,
                                    "Result": "ALREADY USED"}])
        return "ALREADY USED - do not admit", t, f"{t['Ticket']} was admitted at {earlier[0]['Time']}."
    _append(log, LOG_COLUMNS, [{"Time": now.strftime("%d-%m-%Y %H:%M:%S"), "Ticket": t["Ticket"], "Code": code,
                                "Result": "ADMITTED"}])
    return "VALID - admit", t, f"{t['Ticket']} ({t.get('Type', '')}) admitted at {now.strftime('%H:%M')}."


def door_counts(list_file: Path) -> tuple[int, int]:
    tickets = _read(list_file, LIST_COLUMNS)
    admitted = {r["Code"].upper() for r in _read(log_path(list_file), LOG_COLUMNS) if r.get("Result") == "ADMITTED"}
    return len(tickets), len(admitted)
