"""Barcode Label Maker core: product barcode labels (EAN-13, EAN-8, Code 128) as a PDF to print.

Bars are drawn as exact vector rectangles, each a whole number of modules wide, so they stay sharp on laser,
inkjet and thermal label printers. On thermal rolls the module width is also a whole number of printer dots
(203 dpi = 8 dots per mm), so no bar is widened or narrowed by the printer. Labels go on A4 sticker sheets
(the grid centred on the page, as Avery-style sheets are) or one per page on a label roll.

Codes: EAN-13 (12 digits get their check digit added; 13 digits are checked), EAN-8 (7 or 8 digits) and
Code 128 for shop codes such as SKU-1042 (letters, digits and common symbols). Print at 100% / actual size.
"""
from __future__ import annotations

import re
from pathlib import Path

from smallapps_win.spec import fail, number


# ---------- reading the list: CSV saved from Excel, or the .xlsx file itself ----------
TABLE_TYPES = [("Excel or CSV", "*.xlsx *.csv *.txt"), ("All files", "*.*")]
MAX_ROWS = 5000
MAX_XML = 50 * 1024 * 1024  # uncompressed size of one part of an .xlsx (zip bomb guard)


def _decode(raw: bytes) -> str:
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="replace")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")  # older Excel "CSV (Comma delimited)" on Windows


def _csv_rows(text: str) -> list[list[str]]:
    import csv
    import io

    sample = text[:8192]
    first = sample.splitlines()[0] if sample.strip() else ""
    delim = max(",;\t", key=first.count) if first else ","
    if first.count(delim) == 0:
        delim = ","
    return [list(r) for r in csv.reader(io.StringIO(text), delimiter=delim)]


def _col_index(ref: str) -> int:
    n = 0
    for ch in ref:
        if not ch.isalpha():
            break
        n = n * 26 + (ord(ch.upper()) - 64)
    return n - 1


def _xlsx_number(text: str, is_date: bool) -> str:
    try:
        v = float(text)
    except ValueError:
        return text
    if is_date and 0 < v < 2958466:
        from datetime import date, timedelta

        d = date(1899, 12, 30) + timedelta(days=int(v))
        return d.strftime("%d-%m-%Y")
    if v == int(v) and abs(v) < 1e15:
        return str(int(v))
    return f"{v:.10g}"


def _xlsx_rows(path: Path) -> list[list[str]]:
    import posixpath
    import re as _re
    import zipfile
    import xml.etree.ElementTree as ET

    def part(z, name):
        info = z.getinfo(name)
        if info.file_size > MAX_XML:
            fail(f"{path.name} is too large to read.")
        return ET.fromstring(z.read(name))

    def loc(tag):
        return tag.rsplit("}", 1)[-1]

    try:
        z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        fail(f"{path.name} is not a readable Excel file. Save it again as .xlsx or CSV.")
    with z:
        names = set(z.namelist())
        try:
            wb = part(z, "xl/workbook.xml")
            sheets = [el for el in wb.iter() if loc(el.tag) == "sheet"]
            rid = next(v for k, v in sheets[0].attrib.items() if k.endswith("}id"))
            rels = part(z, "xl/_rels/workbook.xml.rels")
            target = next(el.get("Target") for el in rels if el.get("Id") == rid)
            sheet_name = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl", target))
            shared = []
            if "xl/sharedStrings.xml" in names:
                for si in part(z, "xl/sharedStrings.xml"):
                    bits = []
                    for ch in si:  # plain <t>, or rich-text runs <r><t>; <rPh> phonetic hints are skipped
                        if loc(ch.tag) == "t":
                            bits.append(ch.text or "")
                        elif loc(ch.tag) == "r":
                            bits += [t.text or "" for t in ch if loc(t.tag) == "t"]
                    shared.append("".join(bits))
            date_styles = set()
            if "xl/styles.xml" in names:
                st = part(z, "xl/styles.xml")
                custom = {el.get("numFmtId"): el.get("formatCode", "") for el in st.iter() if loc(el.tag) == "numFmt"}
                xfs = next((el for el in st if loc(el.tag) == "cellXfs"), [])
                for i, xf in enumerate(xf for xf in xfs if loc(xf.tag) == "xf"):
                    fid = int(xf.get("numFmtId", "0"))
                    code = _re.sub(r'"[^"]*"|\[[^\]]*\]', "", custom.get(str(fid), "")).lower()
                    if 14 <= fid <= 22 or 45 <= fid <= 47 or ("d" in code or "y" in code):
                        date_styles.add(str(i))
            sheet = part(z, sheet_name)
        except (KeyError, StopIteration, IndexError, ET.ParseError, ValueError):
            fail(f"{path.name} is not a readable Excel file. Save it again as .xlsx or CSV.")
    rows: list[list[str]] = []
    for r in (el for el in sheet.iter() if loc(el.tag) == "row"):
        cells: dict[int, str] = {}
        for k, c in enumerate(el for el in r if loc(el.tag) == "c"):
            col = _col_index(c.get("r", "")) if c.get("r") else k
            t = c.get("t", "n")
            v = next((x.text or "" for x in c if loc(x.tag) == "v"), "")
            if t == "s":
                try:
                    val = shared[int(v)]
                except (ValueError, IndexError):
                    val = ""
            elif t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter() if loc(x.tag) == "t")
            elif t == "b":
                val = "TRUE" if v == "1" else "FALSE"
            elif t in ("str", "e"):
                val = v
            else:
                val = _xlsx_number(v, c.get("s", "0") in date_styles) if v else ""
            if 0 <= col < 1000:
                cells[col] = val
        if cells:
            rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
        if len(rows) > MAX_ROWS + 1:
            break
    return rows


def read_table(path_text: str, label: str = "list") -> tuple[list[str], list[list[str]]]:
    """(headers, rows) from an .xlsx (first sheet) or a CSV/TXT file. Blank rows are skipped,
    every row is padded to the header width and cells are trimmed."""
    p = Path((path_text or "").strip().strip('"'))
    if not str(p) or str(p) == ".":
        fail(f"Choose the {label} file (Excel .xlsx or CSV).")
    if not p.is_file():
        fail(f"File not found: {p}")
    ext = p.suffix.lower()
    if ext in (".xls", ".ods"):
        fail(f"{p.name} is an old Excel or LibreOffice file. Save it as .xlsx or CSV first.")
    if ext == ".xlsx" or ext == ".xlsm":
        raw_rows = _xlsx_rows(p)
    else:
        try:
            raw = p.read_bytes()
        except OSError as e:
            fail(f"{p.name} could not be read ({e.strerror or e}).")
        if raw[:2] == b"PK":
            fail(f"{p.name} looks like an Excel file. Give it the .xlsx extension or save it as CSV.")
        raw_rows = _csv_rows(_decode(raw))
    rows = [[" ".join(str(c).split()) for c in r] for r in raw_rows]
    rows = [r for r in rows if any(r)]
    if not rows:
        fail(f"{p.name} is empty. The first row should hold column names such as Name.")
    headers = rows[0]
    while headers and not headers[-1]:
        headers.pop()
    seen: dict[str, int] = {}
    for i, h in enumerate(headers):
        h = h or f"Column {i + 1}"
        k = h.lower()
        seen[k] = seen.get(k, 0) + 1
        headers[i] = h if seen[k] == 1 else f"{h} {seen[k]}"
    body = [(r + [""] * len(headers))[:len(headers)] for r in rows[1:]]
    if len(body) > MAX_ROWS:
        fail(f"{p.name} has more than {MAX_ROWS:,} rows. Split it into smaller lists.")
    return headers, body


def find_column(headers: list[str], wanted: str, label: str, required: bool = True) -> int | None:
    """Index of the column named `wanted` (case and spaces ignored), or a friendly error."""
    key = " ".join((wanted or "").split()).lower()
    if not key:
        if required:
            fail(f"Enter the column name for {label}.")
        return None
    for i, h in enumerate(headers):
        if h.lower() == key:
            return i
    if required:
        fail(f'No column named "{wanted.strip()}" in the list. Columns found: {", ".join(headers)}.')
    return None


# ---------- the barcodes ----------
L_CODES = ["0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011"]
G_CODES = ["0100111", "0110011", "0011011", "0100001", "0011101", "0111001", "0000101", "0010001", "0001001", "0010111"]
R_CODES = ["".join("1" if b == "0" else "0" for b in c) for c in L_CODES]
EAN13_PARITY = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"]

# Code 128 bar/space widths for values 0-106 (103-105 = Start A/B/C, 106 = Stop).
C128 = ("212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 221312 231212 112232 122132 122231 "
        "113222 123122 123221 223211 221132 221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 "
        "212123 212321 232121 111323 131123 131321 112313 132113 132311 211313 231113 231311 112133 112331 132131 "
        "113123 113321 133121 313121 211331 231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 "
        "314111 221411 431111 111224 111422 121124 121421 141122 141221 112214 112412 122114 122411 142112 142211 "
        "241211 221114 413111 241112 134111 111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 "
        "214121 412121 111143 111341 131141 114113 114311 411113 411311 113141 114131 311141 411131 211412 211214 "
        "211232 2331112").split()
START_B, START_C, CODE_B, CODE_C, STOP = 104, 105, 100, 99, 106

EAN13, EAN8, C128_NAME = "EAN-13", "EAN-8", "Code 128"
AUTO = "Auto (EAN for 7, 8, 12 or 13 digits, else Code 128)"
SYMBOLOGIES = [AUTO, EAN13, EAN8, C128_NAME]


def ean_check(digits: str) -> int:
    """GS1 check digit: from the right, weights 3, 1, 3, 1... (so EAN-13 is 1,3,1,3... from the left)."""
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(digits)))
    return (10 - total % 10) % 10


def ean_full(code: str, length: int) -> str:
    """The code with its check digit: length-1 digits get it added, length digits are checked."""
    name = EAN13 if length == 13 else EAN8
    if not code.isdigit() or not code.isascii():
        fail(f"{name} codes are digits only; \"{code}\" is not. Use Code 128 for letters.")
    if len(code) == length - 1:
        if length == 13 and ean_check("0" + code[:-1]) == int(code[-1]):
            # 12 digits that already end in a valid check digit: a UPC-A code from an imported pack (whose
            # EAN-13 is 0 + those 12), or 12 digits of a new EAN-13. Guessing would print a wrong barcode.
            fail(f"{code} could be a 12-digit UPC code from the pack or the start of a new EAN-13 number. Type all "
                 f"13 digits: 0{code} for the UPC code, or {code}{ean_check(code)} for a new EAN-13.")
        return code + str(ean_check(code))
    if len(code) == length:
        right = ean_check(code[:-1])
        if int(code[-1]) != right:
            fail(f"The check digit of {name} {code} is wrong: it should end in {right} ({code[:-1]}{right}). "
                 "Check the number on the pack, or choose Barcode type Code 128 for your shop's own number.")
        return code
    fail(f"An {name} code has {length - 1} digits (the check digit is added) or {length}; \"{code}\" has {len(code)}.")


def ean13_modules(code13: str) -> str:
    """'1' = bar, '0' = space, 95 modules: 101, six left digits (L/G by the first digit), 01010, six R digits, 101."""
    parity = EAN13_PARITY[int(code13[0])]
    left = "".join((L_CODES if p == "L" else G_CODES)[int(d)] for p, d in zip(parity, code13[1:7]))
    right = "".join(R_CODES[int(d)] for d in code13[7:])
    return "101" + left + "01010" + right + "101"


def ean8_modules(code8: str) -> str:
    return "101" + "".join(L_CODES[int(d)] for d in code8[:4]) + "01010" + "".join(R_CODES[int(d)] for d in code8[4:]) + "101"


def code128_values(text: str) -> list[int]:
    """Symbol values with start, check and stop. Code C (two digits per symbol) for runs of digits, else B."""
    if not text:
        fail("A Code 128 code cannot be empty.")
    bad = sorted({c for c in text if not 32 <= ord(c) <= 126})
    if bad:
        fail(f"\"{text}\" has characters Code 128 labels cannot hold ({''.join(bad)}). Use English letters, digits "
             "and common symbols.")
    if len(text) > 48:
        fail(f"\"{text[:20]}...\" is too long for a label barcode (at most 48 characters).")

    def run(i: int) -> int:
        j = i
        while j < len(text) and text[j].isdigit():
            j += 1
        return j - i

    vals: list[int] = []
    i = 0
    first = run(0)
    mode = "C" if (first >= 4 or first == len(text)) and first >= 2 else "B"
    vals.append(START_C if mode == "C" else START_B)
    while i < len(text):
        r = run(i)
        if mode == "B" and (r >= 6 or (r >= 4 and i + r == len(text))):
            vals.append(CODE_C)
            mode = "C"
        if mode == "C":
            pairs = r // 2
            if pairs == 0:
                vals.append(CODE_B)
                mode = "B"
                continue
            for k in range(pairs):
                vals.append(int(text[i + 2 * k:i + 2 * k + 2]))
            i += 2 * pairs
            if i < len(text):
                vals.append(CODE_B)
                mode = "B"
            continue
        vals.append(ord(text[i]) - 32)
        i += 1
    check = (vals[0] + sum(pos * v for pos, v in enumerate(vals[1:], 1))) % 103
    return vals + [check, STOP]


def code128_modules(text: str) -> str:
    out = []
    for v in code128_values(text):
        for k, w in enumerate(C128[v]):
            out.append(("1" if k % 2 == 0 else "0") * int(w))
    return "".join(out)


def encode(code: str, symbology: str) -> tuple[str, str, str]:
    """(symbology used, text printed under the bars, module string)."""
    c = code.strip()
    if symbology not in SYMBOLOGIES:
        fail("Choose the barcode type.")
    if symbology == AUTO:
        symbology = EAN13 if c.isdigit() and len(c) in (12, 13) else EAN8 if c.isdigit() and len(c) in (7, 8) else C128_NAME
    if symbology == EAN13:
        full = ean_full(c, 13)
        return EAN13, full, ean13_modules(full)
    if symbology == EAN8:
        full = ean_full(c, 8)
        return EAN8, full, ean8_modules(full)
    return C128_NAME, c, code128_modules(c)


QUIET = {EAN13: (11, 7), EAN8: (7, 7), C128_NAME: (10, 10)}   # light margins in modules (left, right)
MIN_MODULE = {EAN13: 0.264, EAN8: 0.264, C128_NAME: 0.19}       # mm; EAN at 80% of its 0.33 mm nominal size


# ---------- items ----------
MAX_LABELS = 5000
MAX_TEXT = 60


def money_text(value: str, label: str) -> int | None:
    """'1,250' or 'Rs 99.50' -> paisa; empty -> None."""
    s = re.sub(r"^(rs\.?|pkr)\s*", "", " ".join(str(value or "").split()), flags=re.IGNORECASE)
    s = re.sub(r"\s*/-$", "", s)
    if not s:
        return None
    n = number(s, label, minimum=0, maximum=100_000_000)
    return round(n * 100)


def show_money(paisa: int, currency: str) -> str:
    whole = f"{paisa // 100:,}" if paisa % 100 == 0 else f"{paisa // 100:,}.{paisa % 100:02d}"
    return f"{currency} {whole}".strip()


def check_text(text: str, label: str) -> str:
    t = " ".join(str(text or "").split())
    if len(t) > MAX_TEXT:
        fail(f"{label} \"{t[:25]}...\" is too long (at most {MAX_TEXT} characters).")
    try:
        t.encode("cp1252")
    except UnicodeEncodeError:
        fail(f"{label} \"{t}\" uses letters the built-in label font cannot print. Use English letters "
             "(Urdu names are not supported).")
    return t


# A number written with thousands (1,250) or lakh (1,25,000) grouping, standing on its own. "100,30" is not one
# (price 100, 30 copies typed without spaces), nor is "100, 3".
GROUPED = re.compile(r"(?<![\d.])(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?!\d)")


def parse_items(text: str) -> list[dict]:
    """Lines 'code, name, price, copies'; only the code is needed. Text in "quotes" may hold commas."""
    import csv

    items = []
    for n, line in enumerate((text or "").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        unquoted = re.sub(r'"[^"]*"', "", line)
        if GROUPED.search(unquoted):  # 1,250 or 1,25,000 typed bare: a price, or price 1 and 250 copies?
            fail(f"Line {n}: write the price without a comma (1250) or in quotes (\"1,250\"), and put a space "
                 "after the commas between the parts, so the price is not mistaken for the number of copies.")
        parts = [p.strip() for p in next(csv.reader([line], skipinitialspace=True))]
        if len(parts) > 4:
            fail(f"Line {n} has {len(parts)} parts; write code, name, price, copies (put a name with a comma "
                 "in quotes).")
        items.append(_item(parts + [""] * (4 - len(parts)), f"Line {n}"))
    if not items:
        fail("Type the products, one per line: code, name, price, copies (only the code is needed).")
    return items


def _item(parts: list[str], where: str) -> dict:
    code, name, price, copies = parts[:4]
    if not code:
        fail(f"{where}: the barcode number or code is missing.")
    try:
        p = money_text(price, "Price")
        c = int(number(copies, "Copies", integer=True, minimum=1, maximum=500)) if copies.strip() else 1
        return {"code": code.strip(), "name": check_text(name, "Name"), "price": p, "copies": c}
    except Exception as e:
        from smallapps_win.spec import InputError

        if isinstance(e, InputError):
            fail(f"{where}: {e}")
        raise


_COLS = {"code": ("code", "barcode", "ean", "sku", "item code", "product code"),
         "name": ("name", "item", "product", "description", "item name", "product name"),
         "price": ("price", "rate", "mrp", "sale price", "retail price"),
         "copies": ("copies", "labels", "qty", "quantity", "count")}


def items_from_table(headers: list[str], rows: list[list[str]]) -> list[dict]:
    low = [h.lower() for h in headers]
    where = {k: next((low.index(n) for n in names if n in low), None) for k, names in _COLS.items()}
    if where["code"] is None:
        fail(f"The list needs a Code (or Barcode, SKU) column. Columns found: {', '.join(headers)}.")
    items = []
    for i, r in enumerate(rows, 2):
        parts = [r[where[k]] if where[k] is not None else "" for k in ("code", "name", "price", "copies")]
        if not any(parts):
            continue
        it = _item(parts, f"Row {i} of the list")
        c = it["code"]
        if c.isdigit() and len(c) == 12 and ean_check("0" + c[:-1]) == int(c[-1]):
            fail(f"Row {i} of the list: {c} has 12 digits and may be a 13-digit code whose leading 0 Excel "
                 f"dropped (0{c}). Format the column as Text in Excel and type all 13 digits.")
        items.append(it)
    if not items:
        fail("The list has no products under its column names.")
    return items


# ---------- label sheets ----------
# name: (page width, page height, columns, rows, label width, label height, gap across, gap down) in mm; roll=True
SHEETS = {
    "A4 sheet, 24 labels (3 x 8, 70 x 37 mm)": (210, 297, 3, 8, 70, 37, 0, 0),
    "A4 sheet, 40 labels (4 x 10, 52.5 x 29.7 mm)": (210, 297, 4, 10, 52.5, 29.7, 0, 0),
    "A4 sheet, 65 labels (5 x 13, 38.1 x 21.2 mm)": (210, 297, 5, 13, 38.1, 21.2, 2.54, 0),
    "Label roll 50 x 25 mm (thermal printer)": (50, 25, 1, 1, 50, 25, 0, 0),
    "Label roll 40 x 30 mm (thermal printer)": (40, 30, 1, 1, 40, 30, 0, 0),
    "Label roll 38 x 25 mm (thermal printer)": (38, 25, 1, 1, 38, 25, 0, 0),
}
DOT = 25.4 / 203  # mm per dot of a 203 dpi thermal printer (0.125 mm)


def is_roll(sheet: tuple) -> bool:
    return sheet[2] == sheet[3] == 1 and sheet[0] == sheet[4]


def positions(sheet: tuple) -> list[tuple[float, float]]:
    """Top-left corner (mm) of every label, across then down, with the grid centred on the page."""
    pw, ph, cols, rows, w, h, gx, gy = sheet
    left = (pw - (cols * w + (cols - 1) * gx)) / 2
    top = (ph - (rows * h + (rows - 1) * gy)) / 2
    return [(left + c * (w + gx), top + r * (h + gy)) for r in range(rows) for c in range(cols)]


PT = 25.4 / 72  # mm per point


def layout(item: dict, sym: str, human: str, modules: str, w: float, h: float, roll: bool, shop: str,
           currency: str, show_price: bool) -> list[tuple]:
    """Drawing for one label as ops in mm from the label's top-left corner:
    ('bar', x, y, width, height) and ('text', x_centre, baseline_y, size_pt, text, bold)."""
    from smallapps_win.pdf import text_width

    pad = 1.2 if h < 26 else 1.6
    ops: list[tuple] = []
    y = pad
    inner = w - 2 * pad

    def line(text: str, size: float, bold: bool = False):
        nonlocal y
        t = text
        while t and text_width(t, size) * (1.08 if bold else 1) * PT > inner:
            t = t[:-1]
        if t != text:
            t = t[:-3].rstrip() + "..."
        y += size * PT * 0.95
        ops.append(("text", w / 2, y, size, t, bold))
        y += size * PT * 0.3

    small = 5.5 if h < 26 else 6.5
    if shop:
        line(shop, small)
    if item["name"]:
        line(item["name"], small + 1.5, True)
    bottom = h - pad
    price = show_price and item["price"] is not None
    under = small + 1  # digits under the bars
    need_below = under * PT * 1.25 + ((small + 3) * PT * 1.25 if price else 0)
    bar_h = bottom - need_below - y - 0.4
    if bar_h < 5:
        fail(f"The label is too small for the barcode of {item['code']} with this text. Choose a bigger label, "
             "or leave out the shop name or price.")
    left_q, right_q = QUIET[sym]
    total = len(modules) + left_q + right_q
    module = min(0.5, inner / total)
    if roll:
        module = int(module / DOT + 1e-9) * DOT
    if module < MIN_MODULE[sym] - 1e-9:
        fail(f"{item['code']}: a {sym} barcode needs a label at least {total * MIN_MODULE[sym] + 2 * pad:.0f} mm wide "
             f"to scan reliably. Choose a wider label{' or a shorter code' if sym == C128_NAME else ''}.")
    width = len(modules) * module
    x0 = (w - width) / 2
    y_bar = y + 0.4
    i = 0
    while i < len(modules):
        if modules[i] == "1":
            j = i
            while j < len(modules) and modules[j] == "1":
                j += 1
            ops.append(("bar", x0 + i * module, y_bar, (j - i) * module, bar_h))
            i = j
        else:
            i += 1
    y = y_bar + bar_h
    line(human, under)
    if price:
        line(show_money(item["price"], currency), small + 3, True)
    return ops


# ---------- PDF and pictures ----------
MM = 72 / 25.4


def _pdf_text(t: str) -> bytes:
    return t.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def pdf_bytes(pages: list[list[tuple]], page_w: float, page_h: float) -> bytes:
    """A PDF with one content stream per page; ops are in mm from the page's top-left corner."""
    from smallapps_win.pdf import text_width

    import zlib

    objs: list[bytes] = [b"", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
                         b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
    kids = []
    for ops in pages:
        parts = [b"0 g"]
        for op in ops:
            if op[0] == "bar":
                _, x, y, bw, bh = op
                parts.append(f"{x * MM:.3f} {(page_h - y - bh) * MM:.3f} {bw * MM:.3f} {bh * MM:.3f} re f".encode())
            elif op[0] == "box":
                _, x, y, bw, bh = op
                parts.append(f"q 0.6 G 0.3 w {x * MM:.3f} {(page_h - y - bh) * MM:.3f} {bw * MM:.3f} {bh * MM:.3f} re S Q".encode())
            else:
                _, xc, yb, size, text, bold = op
                tw = text_width(text, size) * (1.08 if bold else 1)
                parts.append(f"BT /F{2 if bold else 1} {size:.2f} Tf {xc * MM - tw / 2:.3f} {(page_h - yb) * MM:.3f} Td (".encode()
                             + _pdf_text(text) + b") Tj ET")
        stream = zlib.compress(b"\n".join(parts))
        objs.append(b"<< /Length " + str(len(stream)).encode() + b" /Filter /FlateDecode >>\nstream\n" + stream + b"\nendstream")
        content = len(objs)
        objs.append((f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_w * MM:.3f} {page_h * MM:.3f}] "
                     f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content} 0 R >>").encode())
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


def render_png(ops: list[tuple], w: float, h: float, dpi: int = 203):
    """A black-and-white picture of one label (for label printer software, and to check the bars scan)."""
    from PIL import Image, ImageDraw, ImageFont

    px = dpi / 25.4
    img = Image.new("1", (round(w * px), round(h * px)), 1)
    d = ImageDraw.Draw(img)
    for op in ops:
        if op[0] == "bar":
            _, x, y, bw, bh = op
            d.rectangle([round(x * px), round(y * px), round((x + bw) * px) - 1, round((y + bh) * px) - 1], fill=0)
        elif op[0] == "text":
            _, xc, yb, size, text, bold = op
            f = None
            for name in (("arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("arial.ttf", "DejaVuSans.ttf")):
                try:
                    f = ImageFont.truetype(name, max(6, round(size / 72 * dpi)))
                    break
                except OSError:
                    continue
            f = f or ImageFont.load_default(max(6, round(size / 72 * dpi)))
            d.text((xc * px, yb * px), text, font=f, fill=0, anchor="ms")
    return img


def make(items: list[dict], symbology: str, sheet: tuple, shop: str, currency: str, show_price: bool, start: int,
         outlines: bool) -> tuple[list[list[tuple]], list[list], dict]:
    """(pages of ops, table rows, {code: (ops of one label)}) for every copy of every item."""
    roll = is_roll(sheet)
    spots = positions(sheet)
    w, h = sheet[4], sheet[5]
    labels = []
    designs: dict[str, list[tuple]] = {}
    table = []
    total = sum(it["copies"] for it in items)
    if total > MAX_LABELS:
        fail(f"That is {total:,} labels; make at most {MAX_LABELS:,} at a time.")
    for it in items:
        sym, human, modules = encode(it["code"], symbology)
        ops = layout(it, sym, human, modules, w, h, roll, shop, currency, show_price)
        designs.setdefault(human, ops)
        labels += [ops] * it["copies"]
        table.append([human, sym, it["name"], show_money(it["price"], currency) if it["price"] is not None else "",
                      it["copies"]])
    pages: list[list[tuple]] = []
    slot = start - 1
    page: list[tuple] = []
    for ops in labels:
        if slot == len(spots):
            pages.append(page)
            page, slot = [], 0
        x, y = spots[slot]
        if outlines:
            page.append(("box", x, y, w, h))
        page += [(op[0], op[1] + x, op[2] + y, *op[3:]) for op in ops]
        slot += 1
    pages.append(page)
    return pages, table, designs


def safe_file(text: str) -> str:
    """A code made safe for a file name (SKU/10 -> SKU_10)."""
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", text).strip(" .")[:60] or "label"
