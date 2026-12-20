"""Restaurant Order Taker core: table orders, kitchen slips (KOT) and the table's bill, kept in two files.

  * Menu (Excel .xlsx or CSV): Code, Item, Price and, if you like, Station (Kitchen, Tandoor, Drinks...).
  * Orders book (CSV): every item sent to the kitchen is added at the end as a row (Date, Time, Table, Order,
    Slip, Code, Item, Qty, Rate, Amount, Note). Taking an item back is a row with a minus quantity. Closing a
    table adds its discount, service charge, sales tax and rounding rows and a PAID row, so the Amount column
    of a closed order adds up to what the guests paid. Old rows are never changed.

Money is in whole paisa. The discount comes off the food, the service charge is a % of the food after the
discount, and sales tax is a % of the food after discount plus the service charge.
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
MAX_SEND = 100        # lines in one kitchen slip
MAX_ORDER = 500       # rows in one table order
BOOK_COLUMNS = ["Date", "Time", "Table", "Order", "Slip", "Code", "Item", "Qty", "Rate", "Amount", "Note"]
BOOK_TYPES = [("CSV orders book", "*.csv"), ("All files", "*.*")]
DISCOUNT, SERVICE, TAX, ROUNDING, PAID = "DISCOUNT", "SERVICE", "TAX", "ROUNDING", "PAID"
OWN_CODES = (DISCOUNT, SERVICE, TAX, ROUNDING, PAID)
SEND, BILL, CLOSE, OPEN, DAY = ("Send items to the kitchen", "Show the table's bill", "Close the table (paid)",
                                "Open tables", "Day summary")
ACTIONS = [SEND, BILL, CLOSE, OPEN, DAY]
PAYMENTS = ["Cash", "Card", "Bank transfer / wallet", "Other"]
WIDTH = 40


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
    q = number(value, label, minimum=-10_000 if allow_negative else 0.001, maximum=10_000)
    d = Decimal(str(value).strip().replace(",", ""))
    if d != d.quantize(Decimal("0.001")):
        fail(f"{label} can have at most 3 decimals (e.g. 1.5 for a kg and a half).")
    if q == 0:
        fail(f"{label} cannot be 0.")
    return d.normalize() if d == d.to_integral() else d


def show_qty(q: Decimal) -> str:
    return format(q.normalize(), "f")


def pct_of(amount: int, pct: float) -> int:
    return int((Decimal(amount) * Decimal(str(pct)) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def percent(value, label: str, maximum: float = 50) -> float:
    s = " ".join(str(value or "").split()).removesuffix("%").strip()
    return 0.0 if not s else number(s, label, minimum=0, maximum=maximum)


def key(text) -> str:
    return " ".join(str(text or "").split()).casefold()


def table_name(value) -> str:
    """'Table 5', 'table 5' and '5' are the same table; 'Family 2' or 'Takeaway 3' stay as typed."""
    t = " ".join(str(value or "").split())
    t = re.sub(r"^table\s*(no\.?|#)?\s*", "", t, flags=re.IGNORECASE)
    if not t:
        fail("Enter the table (e.g. 5, Family 2 or Takeaway 3).")
    if len(t) > 20 or not re.fullmatch(r"[\w .#/-]+", t):
        fail("Keep the table name short: letters, numbers and spaces (e.g. 5, Family 2, Roof 3).")
    return t


# ---------- the menu ----------

def load_menu(path_text: str) -> dict[str, dict]:
    headers, rows = read_table(path_text, "menu")
    low = [h.lower() for h in headers]

    def col(*names):
        return next((low.index(n) for n in names if n in low), None)

    ci, ni = col("code", "item code", "no", "no."), col("item", "name", "dish", "description")
    pi, si = col("price", "rate"), col("station", "kitchen", "section", "counter")
    if ci is None or ni is None or pi is None:
        fail(f"The menu needs Code, Item and Price columns (Station is optional). Columns found: {', '.join(headers)}.")
    menu: dict[str, dict] = {}
    for n, r in enumerate(rows, 2):
        code, name, price = r[ci].strip(), " ".join(r[ni].split()), r[pi].strip()
        station = " ".join(r[si].split()) if si is not None else ""
        if not (code or name or price):
            continue
        if not code or not name:
            fail(f"Row {n} of the menu needs both a code and an item name.")
        if code.upper() in OWN_CODES:
            fail(f"Row {n} of the menu: the code {code} is kept for the app's own lines. Use another code.")
        try:
            p = paisa(price, "Price")
        except InputError as e:
            fail(f"Row {n} of the menu ({code}): {e}")
        if key(code) in menu:
            fail(f"The code {code} is in the menu twice (row {menu[key(code)]['row']} and row {n}).")
        menu[key(code)] = {"code": code, "name": name, "price": p, "station": station or "Kitchen", "row": n}
    if not menu:
        fail("The menu has no items.")
    return menu


def find_item(token: str, menu: dict) -> dict:
    k = key(token)
    if k in menu:
        return menu[k]
    by_name = [m for m in menu.values() if key(m["name"]) == k]
    if len(by_name) == 1:
        return by_name[0]
    names = {key(m["name"]): m["name"] for m in menu.values()}
    close = difflib.get_close_matches(k, list(menu) + list(names), n=3, cutoff=0.6)
    hint = ""
    if close:
        hint = " Did you mean " + ", ".join(menu[c]["code"] if c in menu else names[c] for c in close) + "?"
    fail(f"\"{token}\" is not on the menu.{hint}")


def _item_and_qty(text: str, menu: dict) -> tuple[dict, Decimal]:
    whole = key(text)
    if whole in menu or any(key(m["name"]) == whole for m in menu.values()):
        return find_item(text, menu), Decimal(1)
    m = re.fullmatch(r"(.+?)(?:\s*[x*,]\s*|\s+)([-+]?\d+(?:\.\d+)?)", text, flags=re.IGNORECASE)
    token, q = (m.group(1).strip(), m.group(2)) if m else (text, "1")
    return find_item(token, menu), qty_value(q, allow_negative=True)


def parse_items(text: str, menu: dict) -> list[dict]:
    """Lines like 'K01 2', 'K01 x 2', 'T01 2 (no onion)', 'T01 2 - less spicy' or 'T02 -1' (take one back)."""
    out: dict[tuple, dict] = {}
    for n, raw in enumerate((text or "").splitlines(), 1):
        line = " ".join(raw.split())
        if not line:
            continue
        tries = [(line, "")]
        m = re.fullmatch(r"(.+?)\s*\(([^()]*)\)", line)
        if m:
            tries.insert(0, (m.group(1), m.group(2)))
        elif " - " in line:
            a, b = line.split(" - ", 1)
            tries.insert(0, (a, b))
        err = None
        for part, note in tries:
            try:
                item, q = _item_and_qty(part, menu)
                break
            except InputError as e:
                err = err or e
        else:
            fail(f"Line {n}: {err}")
        note = " ".join(note.split())[:60]
        k = (key(item["code"]), key(note), q > 0)
        if k in out:
            out[k]["qty"] += q
        else:
            out[k] = {"code": item["code"], "name": item["name"], "rate": item["price"], "station": item["station"],
                      "qty": q, "note": note}
    if not out:
        fail("Type the items, one per line: code and quantity (e.g. K01 2). Use a minus to take one back (T02 -1).")
    if len(out) > MAX_SEND:
        fail(f"Send at most {MAX_SEND} lines at a time.")
    return list(out.values())


# ---------- the orders book ----------

def book_path(value, must_exist: bool) -> Path:
    t = " ".join(str(value or "").split()).strip('"')
    if not t:
        fail("Choose the orders book (a .csv file; type a new name to start a new book).")
    p = Path(t)
    if p.suffix.lower() != ".csv":
        fail(f"{p.name} is not a .csv file. Give the orders book a name ending in .csv.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not an orders book.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    if must_exist and not p.is_file():
        fail(f"There is no orders book at {p} yet. Send a table's first items to start it.")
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
        fail(f"{path.name} is an Excel file. Keep the orders book as .csv.")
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
        fail(f"{path.name} is not an orders book: it has no {missing[0]} column. The first row should be "
             f"{', '.join(BOOK_COLUMNS)}.")
    idx = {c: head.index(key(c)) for c in BOOK_COLUMNS}
    return [(i + 1, {c: " ".join(r[j].split()) if j < len(r) else "" for c, j in idx.items()})
            for i, r in enumerate(rows) if i > first and any(c.strip() for c in r)]


def _unguard(text: str) -> str:
    """csv_safe_cell puts a ' before text that starts like a formula; take it off when reading back."""
    return text[1:] if text[:2] in ("'=", "'+", "'-", "'@") else text


def load_book(path: Path) -> list[dict]:
    out = []
    for n, r in _book_rows(path):
        try:
            d = datetime.strptime(r["Date"], "%d-%m-%Y").date()
        except ValueError:
            fail(f"Row {n} of the orders book: the date \"{r['Date']}\" should look like 17-12-2026.")
        try:
            order = int(number(r["Order"], "Order", integer=True, minimum=1, maximum=10 ** 9))
            slip = int(number(r["Slip"], "Slip", integer=True, minimum=1, maximum=10 ** 9)) if r["Slip"] else 0
            q = qty_value(r["Qty"], "Qty", allow_negative=True)
            rate = paisa(r["Rate"], "Rate", allow_negative=True)
            amount = paisa(r["Amount"], "Amount", allow_negative=True)
        except InputError as e:
            fail(f"Row {n} of the orders book: {e}")
        if not r["Table"]:
            fail(f"Row {n} of the orders book has no table.")
        out.append({"row": n, "date": d, "time": r["Time"], "table": r["Table"], "order": order, "slip": slip,
                    "code": _unguard(r["Code"]), "item": _unguard(r["Item"]), "qty": q, "rate": rate,
                    "amount": amount, "note": _unguard(r["Note"])})
    return out


def append_rows(path: Path, rows: list[dict]) -> None:
    """Add rows at the end (a new book gets its header first), read the whole book back, and put the file back
    exactly as it was if anything is wrong."""
    from smallapps_win.files import csv_safe_cell

    existed = path.exists()
    size = path.stat().st_size if existed else 0
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    if not size:
        w.writerow(BOOK_COLUMNS)
    for r in rows:
        w.writerow([csv_safe_cell(r.get(c, "")) for c in BOOK_COLUMNS])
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
            fail(f"The order could not be saved and the book could not be put back: {e} Check the last rows in Excel.")
        if isinstance(e, PermissionError):
            fail(f"{path.name} is open in another program (such as Excel). Close it and try again.")
        if isinstance(e, InputError):
            fail(f"Nothing was saved, because the book would then be wrong: {e}")
        fail(f"Could not write to {path.name} ({e.strerror or e}).")


def orders(entries: list[dict]) -> dict[int, dict]:
    out: dict[int, dict] = {}
    for e in entries:
        o = out.setdefault(e["order"], {"order": e["order"], "table": e["table"], "rows": [], "paid": None,
                                        "opened": (e["date"], e["time"])})
        if key(o["table"]) != key(e["table"]):
            fail(f"Row {e['row']} of the orders book: order {e['order']} is for table {o['table']}, "
                 f"but this row says table {e['table']}.")
        o["rows"].append(e)
        if e["code"] == PAID:
            o["paid"] = e
    return out


def open_order(entries: list[dict], table: str) -> dict | None:
    found = [o for o in orders(entries).values() if o["paid"] is None and key(o["table"]) == key(table)]
    return found[-1] if found else None


def food_lines(order: dict) -> list[dict]:
    """Net quantity of each dish on the order (items taken back are subtracted), in the order first sent."""
    lines: dict[tuple, dict] = {}
    for e in order["rows"]:
        if e["code"] in OWN_CODES:
            continue
        k = (key(e["code"]), e["rate"])
        ln = lines.setdefault(k, {"code": e["code"], "name": e["item"], "rate": e["rate"], "qty": Decimal(0),
                                  "amount": 0})
        ln["qty"] += e["qty"]
        ln["amount"] += e["amount"]
    return [ln for ln in lines.values() if ln["qty"] or ln["amount"]]


def check_send(order: dict | None, items: list[dict]) -> None:
    have: dict[str, Decimal] = {}
    for ln in food_lines(order) if order else []:
        have[key(ln["code"])] = have.get(key(ln["code"]), Decimal(0)) + ln["qty"]
    for it in items:
        if it["qty"] < 0:
            k = key(it["code"])
            take = -sum(x["qty"] for x in items if key(x["code"]) == k and x["qty"] < 0)
            if take > have.get(k, Decimal(0)):
                on = show_qty(have.get(k, Decimal(0)))
                fail(f"Cannot take back {show_qty(take)} x {it['name']}: the table's order has {on}.")
    if order and len(order["rows"]) + len(items) > MAX_ORDER:
        fail(f"This order already has {len(order['rows'])} rows. Close it and start a new order for the table.")


def kitchen_slip(slip: int, table: str, order: int, when: datetime, items: list[dict]) -> str:
    out = [f"KOT {slip}   Table {table}   Order {order}", when.strftime("%d-%m-%Y %H:%M"), "=" * WIDTH]
    stations: dict[str, list] = {}
    for it in items:
        stations.setdefault(it["station"], []).append(it)
    for st, its in stations.items():
        out.append(f"[{st.upper()}]")
        for it in its:
            if it["qty"] > 0:
                out.append(f"{show_qty(it['qty'])} x {it['name']}"[:WIDTH])
            else:
                out.append(f"CANCEL {show_qty(-it['qty'])} x {it['name']}"[:WIDTH])
            if it["note"]:
                out.append(f"   * {it['note']}"[:WIDTH])
        out.append("-" * WIDTH)
    return "\n".join(out)


def bill_figures(lines: list[dict], discount_text, service_pct: float, tax_pct: float, round_rupee: bool,
                 cash_text=None) -> dict:
    food = sum(x["amount"] for x in lines)
    s = " ".join(str(discount_text or "").split())
    if s.endswith("%"):
        disc = pct_of(food, number(s[:-1], "Discount %", minimum=0, maximum=100))
    elif s:
        disc = paisa(s, "Discount")
        if disc > food:
            fail(f"The discount ({rs(disc)}) is more than the food ({rs(food)}).")
    else:
        disc = 0
    after = food - disc
    service = pct_of(after, service_pct)
    tax = pct_of(after + service, tax_pct)
    exact = after + service + tax
    total = int((Decimal(exact) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * 100) if round_rupee else exact
    cash = paisa(cash_text, "Cash received") if str(cash_text or "").strip() else None
    if cash is not None and cash < total:
        fail(f"Cash received ({rs(cash)}) is less than the bill ({rs(total)}). Short by {rs(total - cash)}.")
    return {"food": food, "discount": disc, "service": service, "service_pct": service_pct, "tax": tax,
            "tax_pct": tax_pct, "rounding": total - exact, "total": total, "cash": cash,
            "change": None if cash is None else cash - total}


def _pct(p: float) -> str:
    return f"{p:g}%"


def bill_text(order: dict, when: datetime, lines: list[dict], t: dict, header: str = "") -> str:
    def pair(a, b):
        a = a[:WIDTH - len(b) - 1]
        return a + " " * (WIDTH - len(a) - len(b)) + b

    out = ([header[:WIDTH]] if header else []) + [
        pair(f"Table {order['table']}  Order {order['order']}", when.strftime("%d-%m-%Y %H:%M")), "-" * WIDTH]
    for x in lines:
        out.append(x["name"][:WIDTH])
        out.append(pair(f"  {show_qty(x['qty'])} x {rs(x['rate'])}", rs(x["amount"])))
    out += ["-" * WIDTH, pair("Food", rs(t["food"]))]
    if t["discount"]:
        out.append(pair("Discount", rs(-t["discount"])))
    if t["service_pct"]:
        out.append(pair(f"Service charge {_pct(t['service_pct'])}", rs(t["service"])))
    if t["tax_pct"]:
        out.append(pair(f"Sales tax {_pct(t['tax_pct'])}", rs(t["tax"])))
    if t["rounding"]:
        out.append(pair("Rounding", rs(t["rounding"])))
    out.append(pair("TOTAL", rs(t["total"])))
    if t["cash"] is not None:
        out += [pair("Cash", rs(t["cash"])), pair("Change", rs(t["change"]))]
    return "\n".join(out)


def close_rows(order: dict, when: datetime, t: dict, payment: str) -> list[dict]:
    base = {"Date": when.strftime("%d-%m-%Y"), "Time": when.strftime("%H:%M"), "Table": order["table"],
            "Order": str(order["order"]), "Slip": "", "Qty": "1", "Note": ""}
    rows = []
    for code, item, amt in ((DISCOUNT, "Discount", -t["discount"]),
                            (SERVICE, f"Service charge {_pct(t['service_pct'])}", t["service"]),
                            (TAX, f"Sales tax {_pct(t['tax_pct'])}", t["tax"]),
                            (ROUNDING, "Rounding", t["rounding"])):
        if amt:
            rows.append(dict(base, Code=code, Item=item, Rate=plain(amt), Amount=plain(amt)))
    note = f"total {plain(t['total'])}"
    if t["cash"] is not None:
        note += f", cash {plain(t['cash'])}, change {plain(t['change'])}"
    rows.append(dict(base, Code=PAID, Item=f"Paid: {payment}" if t["total"] else "No charge", Rate="0", Amount="0",
                     Note=note))
    return rows


def open_tables(entries: list[dict], now: datetime) -> Result:
    rows = []
    for o in orders(entries).values():
        if o["paid"] is not None:
            continue
        lines = food_lines(o)
        try:
            opened = datetime.strptime(f"{o['opened'][0]:%d-%m-%Y} {o['opened'][1]}", "%d-%m-%Y %H:%M")
            mins = max(0, int((now - opened).total_seconds() // 60))
            since = f"{opened:%H:%M}" + ("" if opened.date() == now.date() else f" ({opened:%d-%m})")
            wait = f"{mins // 60}h {mins % 60:02d}m" if mins >= 60 else f"{mins} min"
        except ValueError:
            since, wait = o["opened"][1], ""
        rows.append([o["table"], str(o["order"]), since, wait, str(len(lines)), rs(sum(x["amount"] for x in lines))])
    rows.sort(key=lambda r: int(r[1]))
    total = sum(paisa(r[5].replace("Rs ", ""), "Amount", allow_negative=True) for r in rows)
    return Result(items=[("Open tables", str(len(rows))), ("Food on open tables", rs(total))],
                  columns=["Table", "Order", "Since", "Open for", "Dishes", "Food so far"], rows=rows,
                  note="Food so far is before discount, service charge and tax." if rows else "No table is open.")


def day_summary(entries: list[dict], day: date) -> Result:
    """Orders paid on the day (by the date of their PAID row)."""
    paid = [o for o in orders(entries).values() if o["paid"] is not None and o["paid"]["date"] == day]
    food = disc = service = tax = rounding = 0
    by_pay: dict[str, list] = {}
    by_item: dict[str, list] = {}
    for o in paid:
        total = sum(e["amount"] for e in o["rows"])
        for e in o["rows"]:
            if e["code"] == DISCOUNT:
                disc -= e["amount"]
            elif e["code"] == SERVICE:
                service += e["amount"]
            elif e["code"] == TAX:
                tax += e["amount"]
            elif e["code"] == ROUNDING:
                rounding += e["amount"]
            elif e["code"] != PAID:
                food += e["amount"]
                r = by_item.setdefault(key(e["code"]), [e["code"], e["item"], Decimal(0), 0])
                r[2] += e["qty"]
                r[3] += e["amount"]
        how = o["paid"]["item"].removeprefix("Paid: ")
        p = by_pay.setdefault(how, [0, 0])
        p[0] += 1
        p[1] += total
    taken = food - disc + service + tax + rounding
    items = [("Money taken", rs(taken)), ("Tables paid", str(len(paid))), ("Food sold", rs(food)),
             ("Discounts", rs(disc)), ("Service charge", rs(service)), ("Sales tax collected", rs(tax)),
             ("Rounding", rs(rounding))]
    items += [(f"Paid by {k.lower()}", f"{rs(v[1])} ({v[0]} table{'s' if v[0] != 1 else ''})")
              for k, v in sorted(by_pay.items())]
    still = sum(1 for o in orders(entries).values() if o["paid"] is None)
    table = sorted((r for r in by_item.values() if r[2] or r[3]), key=lambda r: (-r[3], key(r[1])))
    return Result(items=items, columns=["Code", "Item", "Qty", "Amount"],
                  rows=[[r[0], r[1], show_qty(r[2]), rs(r[3])] for r in table],
                  note=f"For {day:%d-%m-%Y}, counting tables paid that day."
                       + (f" {still} table(s) are still open and not counted." if still else ""))


def parse_day(text: str, today: date) -> date:
    s = " ".join(str(text or "").split())
    if not s:
        return today
    try:
        return datetime.strptime(s, "%d-%m-%Y").date()
    except ValueError:
        fail(f"\"{s}\" is not a date. Write it day first, like 17-12-2026.")


def run(v: dict, now: datetime) -> Result:
    action = v.get("action") or SEND
    if action not in ACTIONS:
        fail("Choose what to do.")
    book = book_path(v.get("book"), must_exist=action != SEND)
    if action == OPEN:
        return open_tables(load_book(book), now)
    if action == DAY:
        return day_summary(load_book(book), parse_day(v.get("day"), now.date()))
    table = table_name(v.get("table"))
    if action == SEND:
        menu = load_menu(v.get("menu"))
        items = parse_items(v.get("items"), menu)
        entries = load_book(book)
        order = open_order(entries, table)
        if order is None and any(it["qty"] < 0 for it in items):
            fail(f"Table {table} has no open order to take items back from.")
        check_send(order, items)
        order_no = order["order"] if order else max((e["order"] for e in entries), default=0) + 1
        table = order["table"] if order else table
        slip = max((e["slip"] for e in entries), default=0) + 1
        base = {"Date": now.strftime("%d-%m-%Y"), "Time": now.strftime("%H:%M"), "Table": table,
                "Order": str(order_no), "Slip": str(slip)}
        rows = [dict(base, Code=it["code"], Item=it["name"], Qty=show_qty(it["qty"]), Rate=plain(it["rate"]),
                     Amount=plain(int((it["qty"] * it["rate"]).quantize(Decimal("1"), rounding=ROUND_HALF_UP))),
                     Note=it["note"]) for it in items]
        append_rows(book, rows)
        new = load_book(book)
        lines = food_lines(open_order(new, table))
        return Result(items=[("Kitchen slip", f"KOT {slip}"), ("Table", table), ("Order", str(order_no)),
                             ("Lines sent", str(len(items))), ("Food on the table so far",
                                                               rs(sum(x["amount"] for x in lines)))],
                      text=kitchen_slip(slip, table, order_no, now, items),
                      note=("Started a new order for the table. " if order is None else "")
                           + f"Saved in {book.name}. Copy or print the slip for the kitchen.")
    entries = load_book(book)
    order = open_order(entries, table)
    if order is None:
        fail(f"Table {table} has no open order.")
    lines = food_lines(order)
    service = percent(v.get("service"), "Service charge %")
    tax = percent(v.get("tax"), "Sales tax %")
    t = bill_figures(lines, v.get("discount"), service, tax, bool(v.get("round")), v.get("cash"))
    if action == BILL:
        return Result(items=[("Total", rs(t["total"])), ("Food", rs(t["food"])), ("Dishes", str(len(lines)))]
                      + ([("Change to give", rs(t["change"]))] if t["change"] is not None else []),
                      text=bill_text(order, now, lines, t, "BILL (not paid yet)"),
                      note="Nothing was saved. Choose 'Close the table (paid)' once the guests have paid.")
    payment = v.get("payment") or PAYMENTS[0]
    if payment not in PAYMENTS:
        fail("Choose how the bill was paid.")
    if t["cash"] is not None and payment != "Cash":
        fail("Cash received is only for cash payments. Clear it, or choose Cash.")
    append_rows(book, close_rows(order, now, t, payment))
    return Result(items=[("Paid", rs(t["total"])), ("Table", order["table"]), ("Order", str(order["order"])),
                          ("Paid by", payment if t["total"] else "No charge (nothing left on the order)")]
                  + ([("Change to give", rs(t["change"]))] if t["change"] is not None else []),
                  text=bill_text(order, now, lines, t, "PAID - thank you"),
                  note=f"Table {order['table']} is free again. The bill was added to {book.name}.")
