"""Point of Sale (POS) Lite core: a billing counter for a small shop, kept in two files the shop owns.

  * Price list (Excel .xlsx or CSV): Code, Name, Price - typed and kept up to date in Excel.
  * Sales book (CSV): every bill line is added at the end (Date, Time, Bill, Code, Item, Qty, Rate, Amount).
    A discount or rounding is a line of its own with a negative or small amount, so SUM(Amount) in Excel is
    always the money taken. Old rows are never changed; a cancelled bill gets reversing lines.

Money is kept in whole paisa: each line is qty x rate rounded to the paisa, the discount is a % of the
subtotal (rounded) or a fixed amount, and the total can be rounded to the nearest rupee (no paisa coins).
"""
from __future__ import annotations

import csv
import difflib
import io
import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from smallapps_win.spec import InputError, Result, fail, number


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


# ---------- money and quantities ----------
MAX_MONEY = 100_000_000
MAX_LINES = 200
BOOK_COLUMNS = ["Date", "Time", "Bill", "Code", "Item", "Qty", "Rate", "Amount"]
BOOK_TYPES = [("CSV sales book", "*.csv"), ("All files", "*.*")]
DISCOUNT, ROUNDING = "DISCOUNT", "ROUNDING"
PREVIEW, SAVE, SUMMARY, CANCEL = "Preview the bill", "Save the sale", "Sales summary", "Cancel a saved bill"
ACTIONS = [PREVIEW, SAVE, SUMMARY, CANCEL]


def paisa(value, label: str, *, allow_negative: bool = False) -> int:
    s = re.sub(r"^(rs\.?|pkr)\s*", "", " ".join(str(value or "").split()), flags=re.IGNORECASE)
    s = re.sub(r"\s*/-$", "", s)
    if not s:
        fail(f"Enter the {label.lower()}.")
    number(s, label, minimum=-MAX_MONEY if allow_negative else 0, maximum=MAX_MONEY)
    return int(Decimal(s.replace(",", "")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) * 100)


def rs(p: int) -> str:
    sign = "-" if p < 0 else ""
    p = abs(int(p))
    return f"{sign}Rs {p // 100:,}" if p % 100 == 0 else f"{sign}Rs {p // 100:,}.{p % 100:02d}"


def plain(p: int) -> str:
    """Amount as written in the CSV (no commas, so Excel adds it up)."""
    sign = "-" if p < 0 else ""
    p = abs(int(p))
    return sign + (str(p // 100) if p % 100 == 0 else f"{p // 100}.{p % 100:02d}")


def qty_value(value, label: str = "Quantity", *, allow_negative: bool = False) -> Decimal:
    q = number(value, label, minimum=-100_000 if allow_negative else 0.001, maximum=100_000)
    d = Decimal(str(value).strip().replace(",", ""))
    if d != d.quantize(Decimal("0.001")):
        fail(f"{label} can have at most 3 decimals (e.g. 1.25 kg).")
    if q == 0:
        fail(f"{label} cannot be 0.")
    return d.normalize() if d == d.to_integral() else d


def show_qty(q: Decimal) -> str:
    return format(q.normalize(), "f")


def line_amount(q: Decimal, rate: int) -> int:
    return int((q * rate).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


# ---------- the price list ----------

def key(text) -> str:
    return " ".join(str(text or "").split()).casefold()


def load_products(path_text: str) -> dict[str, dict]:
    headers, rows = read_table(path_text, "price list")
    low = [h.lower() for h in headers]

    def col(*names):
        return next((low.index(n) for n in names if n in low), None)

    ci, ni, pi = col("code", "item code", "barcode", "sku"), col("name", "item", "product", "description"), \
        col("price", "rate", "sale price", "mrp")
    if ci is None or ni is None or pi is None:
        fail(f"The price list needs Code, Name and Price columns. Columns found: {', '.join(headers)}.")
    products: dict[str, dict] = {}
    for n, r in enumerate(rows, 2):
        code, name, price = r[ci].strip(), " ".join(r[ni].split()), r[pi].strip()
        if not (code or name or price):
            continue
        if not code or not name:
            fail(f"Row {n} of the price list needs both a code and a name.")
        if key(code) in (DISCOUNT.casefold(), ROUNDING.casefold()):
            fail(f"Row {n} of the price list: the code {code} is kept for the app's own lines. Use another code.")
        try:
            p = paisa(price, "Price")
        except InputError as e:
            fail(f"Row {n} of the price list ({code}): {e}")
        if p == 0:
            fail(f"Row {n} of the price list ({code}) has no price.")
        if key(code) in products:
            fail(f"The code {code} is in the price list twice (row {products[key(code)]['row']} and row {n}).")
        products[key(code)] = {"code": code, "name": name, "price": p, "row": n}
    if not products:
        fail("The price list has no products.")
    return products


def find_product(token: str, products: dict) -> dict:
    k = key(token)
    if k in products:
        return products[k]
    by_name = [p for p in products.values() if key(p["name"]) == k]
    if len(by_name) == 1:
        return by_name[0]
    names = {key(p["name"]): p["name"] for p in products.values()}
    close = difflib.get_close_matches(k, list(products) + list(names), n=3, cutoff=0.6)
    hint = ""
    if close:
        hint = " Did you mean " + ", ".join(products[c]["code"] if c in products else names[c] for c in close) + "?"
    fail(f"\"{token}\" is not in the price list.{hint}")


def parse_cart(text: str, products: dict) -> list[dict]:
    """Lines like 'M01 2', 'M01 x 2', 'M01, 2' or just 'M01'. The same product twice is added together."""
    lines: dict[str, dict] = {}
    for n, raw in enumerate((text or "").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        whole = key(line)
        if whole in products or any(key(p["name"]) == whole for p in products.values()):
            token, q = line, "1"   # a code or name that itself ends in x2 or a number (BOX2, Pepsi 500)
        else:
            m = re.fullmatch(r"(.+?)(?:\s*[x*,]\s*|\s+)([-+]?\d+(?:\.\d+)?)", line, flags=re.IGNORECASE)
            token, q = (m.group(1).strip(), m.group(2)) if m else (line, "1")
        try:
            p = find_product(token, products)
            qty = qty_value(q)
        except InputError as e:
            fail(f"Bill line {n}: {e}")
        k = key(p["code"])
        if k in lines:
            lines[k]["qty"] += qty
        else:
            lines[k] = {"code": p["code"], "name": p["name"], "rate": p["price"], "qty": qty}
    if not lines:
        fail("Type the items on the bill, one per line: code and quantity (e.g. M01 2).")
    if len(lines) > MAX_LINES:
        fail(f"A bill can have at most {MAX_LINES} different items.")
    for ln in lines.values():
        ln["amount"] = line_amount(ln["qty"], ln["rate"])
    return list(lines.values())


def bill_totals(lines: list[dict], discount_text, cash_text, round_rupee: bool) -> dict:
    sub = sum(x["amount"] for x in lines)
    s = " ".join(str(discount_text or "").split())
    if s.endswith("%"):
        pct = number(s[:-1], "Discount %", minimum=0, maximum=100)
        disc = int((Decimal(sub) * Decimal(str(pct)) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    elif s:
        disc = paisa(s, "Discount")
        if disc > sub:
            fail(f"The discount ({rs(disc)}) is more than the bill ({rs(sub)}).")
    else:
        disc = 0
    exact = sub - disc
    total = int((Decimal(exact) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * 100) if round_rupee else exact
    cash = paisa(cash_text, "Cash received") if str(cash_text or "").strip() else None
    if cash is not None and cash < total:
        fail(f"Cash received ({rs(cash)}) is less than the total ({rs(total)}). Short by {rs(total - cash)}.")
    return {"subtotal": sub, "discount": disc, "rounding": total - exact, "total": total, "cash": cash,
            "change": None if cash is None else cash - total}


def bill_text(bill_no: int | None, when: datetime, lines: list[dict], t: dict, width: int = 40) -> str:
    def pair(a, b):
        a = a[:width - len(b) - 1]
        return a + " " * (width - len(a) - len(b)) + b

    out = [pair(f"Bill {bill_no}" if bill_no else "Bill (not saved)", when.strftime("%d-%m-%Y %H:%M")), "-" * width]
    for x in lines:
        out.append(x["name"][:width])
        out.append(pair(f"  {show_qty(x['qty'])} x {rs(x['rate'])}", rs(x["amount"])))
    out.append("-" * width)
    out.append(pair("Subtotal", rs(t["subtotal"])))
    if t["discount"]:
        out.append(pair("Discount", rs(-t["discount"])))
    if t["rounding"]:
        out.append(pair("Rounding", rs(t["rounding"])))
    out.append(pair("TOTAL", rs(t["total"])))
    if t["cash"] is not None:
        out += [pair("Cash", rs(t["cash"])), pair("Change", rs(t["change"]))]
    return "\n".join(out)


# ---------- the sales book ----------

def book_path(value, must_exist: bool) -> Path:
    t = " ".join(str(value or "").split()).strip('"')
    if not t:
        fail("Choose the sales book (a .csv file; type a new name to start a new book).")
    p = Path(t)
    if p.suffix.lower() != ".csv":
        fail(f"{p.name} is not a .csv file. Give the sales book a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a sales book.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    if must_exist and not p.is_file():
        fail(f"There is no sales book at {p} yet. Save a sale to start it.")
    return p


def _book_rows(path: Path) -> list[tuple[int, dict]]:
    if not path.is_file():
        return []
    try:
        raw = path.read_bytes()
    except PermissionError:
        fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    if raw[:2] == b"PK":
        fail(f"{path.name} is an Excel file. Keep the sales book as .csv (Excel can save CSV).")
    if raw.startswith(b"\xef\xbb\xbf"):
        body = raw[3:].decode("utf-8", errors="replace")
    else:
        try:
            body = raw.decode("utf-8")
        except UnicodeDecodeError:
            body = raw.decode("cp1252", errors="replace")
    rows = list(csv.reader(io.StringIO(body)))
    first = next((i for i, r in enumerate(rows) if any(c.strip() for c in r)), None)
    if first is None:
        return []
    head = [key(c) for c in rows[first]]
    missing = [c for c in BOOK_COLUMNS if key(c) not in head]
    if missing:
        fail(f"{path.name} is not a sales book: it has no {missing[0]} column. The first row should be "
             f"{', '.join(BOOK_COLUMNS)}.")
    idx = {c: head.index(key(c)) for c in BOOK_COLUMNS}
    return [(i + 1, {c: " ".join(r[j].split()) if j < len(r) else "" for c, j in idx.items()})
            for i, r in enumerate(rows) if i > first and any(c.strip() for c in r)]


def load_book(path: Path) -> list[dict]:
    """Every row of the book, checked (a wrong row is named so it can be fixed in Excel)."""
    out = []
    for n, r in _book_rows(path):
        try:
            d = datetime.strptime(r["Date"], "%d-%m-%Y").date()
        except ValueError:
            fail(f"Row {n} of the sales book: the date \"{r['Date']}\" should look like 17-12-2026.")
        try:
            bill = int(number(r["Bill"], "Bill", integer=True, minimum=1, maximum=10 ** 9))
            q = qty_value(r["Qty"], "Qty", allow_negative=True)
            rate = paisa(r["Rate"], "Rate", allow_negative=True)
            amount = paisa(r["Amount"], "Amount", allow_negative=True)
        except InputError as e:
            fail(f"Row {n} of the sales book: {e}")
        out.append({"row": n, "date": d, "time": r["Time"], "bill": bill, "code": r["Code"], "item": r["Item"],
                    "qty": q, "rate": rate, "amount": amount})
    return out


def append_rows(path: Path, rows: list[dict]) -> None:
    """Add rows at the end of the book (a new book gets its header first); then read the whole book back and
    put the file back exactly as it was if anything is wrong."""
    from smallapps_win.files import csv_safe_cell

    existed = path.exists()
    size = path.stat().st_size if existed else 0
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    if not size:
        w.writerow(BOOK_COLUMNS)
    for r in rows:
        w.writerow([csv_safe_cell(r[c]) for c in BOOK_COLUMNS])
    data = buf.getvalue()
    try:
        if size:
            with open(path, "rb") as f:
                f.seek(-1, 2)
                if f.read(1) not in (b"\n", b"\r"):
                    data = "\r\n" + data
        with open(path, "ab") as f:
            f.write(("" if size else "\ufeff").encode("utf-8") + data.encode("utf-8"))
        load_book(path)
    except (InputError, OSError) as e:
        try:
            if existed:
                with open(path, "r+b") as f:
                    f.truncate(size)
            elif path.exists():
                path.unlink()
        except OSError:
            fail(f"The sale could not be saved and the book could not be put back: {e} Check the last rows in Excel.")
        if isinstance(e, PermissionError):
            fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
        if isinstance(e, InputError):
            fail(f"The sale was not saved, because the book would then be wrong: {e}")
        fail(f"Could not write to {path.name} ({e.strerror or e}).")


def next_bill(entries: list[dict]) -> int:
    return max((e["bill"] for e in entries), default=0) + 1


def sale_rows(bill: int, when: datetime, lines: list[dict], t: dict) -> list[dict]:
    base = {"Date": when.strftime("%d-%m-%Y"), "Time": when.strftime("%H:%M"), "Bill": str(bill)}
    rows = [dict(base, Code=x["code"], Item=x["name"], Qty=show_qty(x["qty"]), Rate=plain(x["rate"]),
                 Amount=plain(x["amount"])) for x in lines]
    if t["discount"]:
        rows.append(dict(base, Code=DISCOUNT, Item="Discount", Qty="1", Rate=plain(-t["discount"]),
                         Amount=plain(-t["discount"])))
    if t["rounding"]:
        rows.append(dict(base, Code=ROUNDING, Item="Rounding", Qty="1", Rate=plain(t["rounding"]),
                         Amount=plain(t["rounding"])))
    return rows


def cancel_rows(entries: list[dict], bill: int, when: datetime) -> list[dict]:
    mine = [e for e in entries if e["bill"] == bill]
    if not mine:
        fail(f"There is no bill {bill} in the sales book.")
    if any(e["item"].startswith("Cancelled:") for e in mine):
        fail(f"Bill {bill} was already cancelled.")
    base = {"Date": when.strftime("%d-%m-%Y"), "Time": when.strftime("%H:%M"), "Bill": str(bill)}
    return [dict(base, Code=e["code"], Item=f"Cancelled: {e['item']}", Qty=show_qty(-e["qty"]), Rate=plain(e["rate"]),
                 Amount=plain(-e["amount"])) for e in mine if not e["item"].startswith("Cancelled:")]


def parse_period(text: str, today: date) -> tuple[date, date]:
    """'' = today; '17-12-2026'; or '01-12-2026 to 17-12-2026'."""
    s = " ".join(str(text or "").split())
    if not s:
        return today, today
    parts = re.split(r"\s+to\s+|\s+-\s+", s, flags=re.IGNORECASE)
    if len(parts) > 2:
        fail("Write one date, or a range like 01-12-2026 to 17-12-2026.")
    try:
        ds = [datetime.strptime(p.strip(), "%d-%m-%Y").date() for p in parts]
    except ValueError:
        fail(f"\"{s}\" is not a date. Write it day first, like 17-12-2026, or a range 01-12-2026 to 17-12-2026.")
    a, b = ds[0], ds[-1]
    if a > b:
        fail("The first date is after the second.")
    return a, b


def summary(entries: list[dict], start: date, end: date) -> Result:
    """Totals for the period. A cancellation counts on the day it was made (as the money went back then)."""
    chosen = [e for e in entries if start <= e["date"] <= end]
    goods = sum(e["amount"] for e in chosen if e["code"] not in (DISCOUNT, ROUNDING))
    disc = -sum(e["amount"] for e in chosen if e["code"] == DISCOUNT)
    rounding = sum(e["amount"] for e in chosen if e["code"] == ROUNDING)
    net = sum(e["amount"] for e in chosen)
    cancelled = {e["bill"] for e in chosen if e["item"].startswith("Cancelled:")}
    bills = {e["bill"] for e in chosen if not e["item"].startswith("Cancelled:")} - cancelled
    by_item: dict[str, list] = {}
    for e in chosen:
        if e["code"] in (DISCOUNT, ROUNDING):
            continue
        row = by_item.setdefault(key(e["code"]), [e["code"], e["item"].removeprefix("Cancelled: "), Decimal(0), 0])
        row[2] += e["qty"]
        row[3] += e["amount"]
    table = sorted((r for r in by_item.values() if r[2] or r[3]), key=lambda r: (-r[3], key(r[1])))
    period = start.strftime("%d-%m-%Y") + ("" if start == end else " to " + end.strftime("%d-%m-%Y"))
    return Result(items=[("Money taken", rs(net)), ("Bills", f"{len(bills):,}"), ("Goods sold", rs(goods)),
                         ("Discounts given", rs(disc)), ("Rounding", rs(rounding)),
                         ("Cancelled bills", f"{len(cancelled):,}"), ("Period", period)],
                  columns=["Code", "Item", "Qty sold", "Amount"],
                  rows=[[r[0], r[1], show_qty(r[2]), rs(r[3])] for r in table],
                  note="Money taken = goods sold - discounts + rounding (cancelled bills are taken off on the day "
                       "they were cancelled). It equals the sum of the Amount column for these dates.")


def run(v: dict, now: datetime) -> Result:
    action = v.get("action") or PREVIEW
    if action not in ACTIONS:
        fail("Choose what to do.")
    book = book_path(v.get("book"), must_exist=action in (SUMMARY, CANCEL))
    if action == SUMMARY:
        start, end = parse_period(v.get("period"), now.date())
        entries = load_book(book)
        if not entries:
            fail(f"The sales book {book.name} has no sales yet.")
        return summary(entries, start, end)
    if action == CANCEL:
        bill = int(number(v.get("bill_no"), "Bill number to cancel", integer=True, minimum=1, maximum=10 ** 9))
        entries = load_book(book)
        rows = cancel_rows(entries, bill, now)
        append_rows(book, rows)
        back = -sum(paisa(r["Amount"], "Amount", allow_negative=True) for r in rows)
        return Result(items=[("Cancelled bill", str(bill)), ("Money to give back", rs(back)),
                             ("Lines reversed", str(len(rows)))],
                      columns=["Code", "Item", "Qty", "Amount"],
                      rows=[[r["Code"], r["Item"], r["Qty"], r["Amount"]] for r in rows],
                      note=f"Reversing lines were added to {book.name}; the original lines stay as they were.")
    products = load_products(v.get("products"))
    lines = parse_cart(v.get("cart"), products)
    t = bill_totals(lines, v.get("discount"), v.get("cash"), bool(v.get("round")))
    bill = None
    note = "Preview only: nothing was saved. Choose 'Save the sale' to add it to the sales book."
    if action == SAVE:
        entries = load_book(book)
        bill = next_bill(entries)
        append_rows(book, sale_rows(bill, now, lines, t))
        note = f"Saved as bill {bill} in {book.name}."
    items = [("Total", rs(t["total"])), ("Items", f"{len(lines)}"), ("Subtotal", rs(t["subtotal"]))]
    if t["change"] is not None:
        items.append(("Change to give", rs(t["change"])))
    if bill:
        items.append(("Bill number", str(bill)))
    return Result(items=items, text=bill_text(bill, now, lines, t), note=note)
