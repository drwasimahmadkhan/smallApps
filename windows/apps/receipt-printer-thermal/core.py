"""Receipt Printer (thermal) core: lay out a shop receipt for a 58 mm or 80 mm thermal printer.

The receipt is built as fixed-width lines (32 characters on 58 mm paper, 48 on 80 mm, Font A) and as the
ESC/POS bytes that almost every thermal receipt printer understands: initialise, centre the header, the shop
name in double size, bold totals, feed, cut, and optionally open the cash drawer.

Money is kept in whole paisa so totals never drift. Order of working:
  subtotal = sum of qty x rate (each line rounded to paisa)
  discount = a % of the subtotal (rounded to paisa) or a fixed amount
  tax      = the tax rate % of (subtotal - discount), rounded to paisa (enter your own rate; 0 = none)
  total    = subtotal - discount + tax, rounded to the nearest rupee if chosen (half a rupee goes up)
  change   = cash received - total

Thermal printers' built-in fonts only have English letters, digits and common symbols, so the text is kept to
plain ASCII (Urdu would print as garbage).
"""
from __future__ import annotations

import csv
import re
import textwrap
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from smallapps_win.spec import InputError, fail, number

PAPERS = {"58 mm paper (32 characters a line)": 32, "80 mm paper (48 characters a line)": 48}
MAX_ITEMS = 200
MAX_MONEY = 100_000_000          # rupees; far above any single receipt
PREVIEW, SAVE, PRINT = "Preview only", "Save a printer file (.bin)", "Print on a Windows printer"
ACTIONS = [PREVIEW, SAVE, PRINT]

ESC, GS = b"\x1b", b"\x1d"
INIT = ESC + b"@"
CENTER, LEFT = ESC + b"a\x01", ESC + b"a\x00"
BIG, NORMAL = ESC + b"!\x30", ESC + b"!\x00"          # double height and width / normal
BOLD_ON, BOLD_OFF = ESC + b"E\x01", ESC + b"E\x00"
FEED_CUT = ESC + b"d\x04" + GS + b"V\x01"             # feed 4 lines, partial cut
DRAWER = ESC + b"p\x00\x19\xfa"                       # pulse pin 2: 25 x 2 ms on, 250 x 2 ms off


def ascii_text(value, label: str, max_len: int = 200) -> str:
    t = " ".join(str(value if value is not None else "").split())
    if len(t) > max_len:
        fail(f"{label} is too long (at most {max_len} characters).")
    bad = sorted({c for c in t if not 32 <= ord(c) <= 126})
    if bad:
        fail(f"{label} has characters a thermal printer cannot print ({''.join(bad)}). Use English letters, digits "
             "and common symbols.")
    return t


def money(value, label: str, *, allow_zero: bool = True) -> int:
    """'1,250', 'Rs 99.50', '500/-' -> paisa."""
    s = re.sub(r"^(rs\.?|pkr)\s*", "", " ".join(str(value or "").split()), flags=re.IGNORECASE)
    s = re.sub(r"\s*/-$", "", s)
    if not s:
        fail(f"Enter the {label.lower()}.")
    n = number(s, label, minimum=0, maximum=MAX_MONEY)
    if n == 0 and not allow_zero:
        fail(f"{label} must be more than 0.")
    return int(Decimal(s.replace(",", "")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) * 100)


def rs(paisa: int) -> str:
    """150050 -> '1,500.50'; whole rupees without paisa."""
    sign = "-" if paisa < 0 else ""
    p = abs(paisa)
    return sign + (f"{p // 100:,}" if p % 100 == 0 else f"{p // 100:,}.{p % 100:02d}")


def parse_items(text: str) -> list[dict]:
    """Lines 'name, qty, rate' or 'name, rate' (qty 1). Quantities may have up to 3 decimals (1.25 kg)."""
    items = []
    for n, line in enumerate((text or "").splitlines(), 1):
        if not line.strip():
            continue
        unquoted = re.sub(r'"[^"]*"', "", line)
        if re.search(r"\d,\d{3}(?!\d)", unquoted):
            fail(f"Item line {n}: write amounts without commas (1250) or in quotes (\"1,250\").")
        parts = [p.strip() for p in next(csv.reader([line], skipinitialspace=True))]
        if len(parts) == 2:
            parts = [parts[0], "1", parts[1]]
        if len(parts) != 3:
            fail(f"Item line {n}: write name, quantity, rate (or name, rate). Put a name with a comma in quotes.")
        try:
            name = ascii_text(parts[0], "Item name", 60)
            if not name:
                fail("the item name is missing.")
            qty = number(parts[1], "Quantity", minimum=0.001, maximum=100_000)
            if round(qty, 3) != qty:
                fail("Quantity can have at most 3 decimals (e.g. 1.25 kg).")
            rate = money(parts[2], "Rate")
        except InputError as e:
            fail(f"Item line {n}: {e}")
        q = Decimal(str(qty))
        amount = int((q * rate).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        items.append({"name": name, "qty": q, "rate": rate, "amount": amount})
    if not items:
        fail("Type the items, one per line: name, quantity, rate.")
    if len(items) > MAX_ITEMS:
        fail(f"A receipt can have at most {MAX_ITEMS} items.")
    return items


def discount_paisa(value, subtotal: int) -> int:
    s = " ".join(str(value or "").split())
    if not s:
        return 0
    if s.endswith("%"):
        pct = number(s[:-1], "Discount %", minimum=0, maximum=100)
        return int((Decimal(subtotal) * Decimal(str(pct)) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    d = money(s, "Discount")
    if d > subtotal:
        fail(f"The discount (Rs {rs(d)}) is more than the subtotal (Rs {rs(subtotal)}).")
    return d


def totals(items: list[dict], discount_text, tax_text, cash_text, round_rupee: bool = False) -> dict:
    sub = sum(i["amount"] for i in items)
    disc = discount_paisa(discount_text, sub)
    rate = number(tax_text or "0", "Sales tax %", minimum=0, maximum=100)
    taxable = sub - disc
    tax = int((Decimal(taxable) * Decimal(str(rate)) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    exact = taxable + tax
    total = int((Decimal(exact) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * 100) if round_rupee else exact
    cash = money(cash_text, "Cash received") if str(cash_text or "").strip() else None
    if cash is not None and cash < total:
        fail(f"Cash received (Rs {rs(cash)}) is less than the total (Rs {rs(total)}). Short by Rs {rs(total - cash)}.")
    return {"subtotal": sub, "discount": disc, "tax_rate": rate, "tax": tax, "rounding": total - exact,
            "total": total, "cash": cash,
            "change": cash - total if cash is not None else None}


def when_text(value, now: datetime) -> str:
    s = " ".join(str(value or "").split())
    if not s:
        return now.strftime("%d-%m-%Y %I:%M %p")
    try:
        return datetime.strptime(s, "%d-%m-%Y %H:%M").strftime("%d-%m-%Y %I:%M %p")
    except ValueError:
        fail(f"Date and time \"{s}\" should look like 17-12-2026 18:45 (day first, 24-hour), or leave it empty for now.")


def _pair(left: str, right: str, cols: int) -> list[str]:
    """Left text and a right-aligned amount on one line, wrapping the left text when needed."""
    room = cols - len(right) - 1
    lines = textwrap.wrap(left, max(room, 8)) or [""]
    last = lines[-1]
    if len(last) <= room:
        lines[-1] = last + " " * (cols - len(last) - len(right)) + right
    else:
        lines.append(" " * (cols - len(right)) + right)
    return lines


def _qty(q: Decimal) -> str:
    s = format(q.normalize(), "f")
    return s


def build(header: str, items: list[dict], t: dict, cols: int, receipt_no: str, when: str, footer: str,
          currency: str) -> tuple[list[tuple[str, str]], list[str]]:
    """([(style, line)], plain text lines). Styles: big, center, bold, plain."""
    out: list[tuple[str, str]] = []
    head = [ascii_text(x, "Header line", 80) for x in (header or "").splitlines() if x.strip()]
    if not head:
        fail("Type the shop name (the first header line).")
    for line in textwrap.wrap(head[0], cols // 2):
        out.append(("big", line))
    for h in head[1:]:
        for line in textwrap.wrap(h, cols):
            out.append(("center", line))
    out.append(("plain", "-" * cols))
    info = f"Receipt {receipt_no}" if receipt_no else "Receipt"
    out += [("plain", x) for x in _pair(info, when, cols)]
    out.append(("plain", "-" * cols))
    for it in items:
        if it["qty"] == 1:
            out += [("plain", x) for x in _pair(it["name"], rs(it["amount"]), cols)]
        else:
            out += [("plain", x) for x in textwrap.wrap(it["name"], cols)]
            out += [("plain", x) for x in _pair(f"  {_qty(it['qty'])} x {rs(it['rate'])}", rs(it["amount"]), cols)]
    out.append(("plain", "-" * cols))
    rows = [("Subtotal", rs(t["subtotal"]))]
    if t["discount"]:
        rows.append(("Discount", "-" + rs(t["discount"])))
    if t["tax"]:
        rows.append((f"Sales tax {t['tax_rate']:g}%", rs(t["tax"])))
    if t["rounding"]:
        rows.append(("Rounding", ("+" if t["rounding"] > 0 else "") + rs(t["rounding"])))
    for a, b in rows:
        out += [("plain", x) for x in _pair(a, b, cols)]
    out += [("bold", x) for x in _pair(f"TOTAL {currency}".strip(), rs(t["total"]), cols)]
    if t["cash"] is not None:
        out += [("plain", x) for x in _pair("Cash", rs(t["cash"]), cols)]
        out += [("plain", x) for x in _pair("Change", rs(t["change"]), cols)]
    count = sum(1 for _ in items)
    out.append(("plain", f"Items: {count}"))
    foot = [ascii_text(x, "Footer line", 120) for x in (footer or "").splitlines() if x.strip()]
    if foot:
        out.append(("plain", ""))
        for f in foot:
            out += [("center", x) for x in textwrap.wrap(f, cols)]
    plain = [line.center(cols).rstrip() if style in ("big", "center") else line for style, line in out]
    return out, plain


def escpos(lines: list[tuple[str, str]], cut: bool, drawer: bool) -> bytes:
    """The bytes to send to an ESC/POS printer."""
    b = bytearray(INIT)
    for style, line in lines:
        if style == "big":
            b += CENTER + BIG + line.encode("ascii") + b"\n" + NORMAL + LEFT
        elif style == "center":
            b += CENTER + line.encode("ascii") + b"\n" + LEFT
        elif style == "bold":
            b += BOLD_ON + line.encode("ascii") + b"\n" + BOLD_OFF
        else:
            b += line.encode("ascii") + b"\n"
    b += FEED_CUT if cut else ESC + b"d\x04"
    if drawer:
        b += DRAWER
    return bytes(b)


def receipt(v: dict, now: datetime) -> dict:
    if v.get("paper") not in PAPERS:
        fail("Choose the paper width.")
    cols = PAPERS[v["paper"]]
    items = parse_items(v.get("items"))
    t = totals(items, v.get("discount"), v.get("tax"), v.get("cash"), bool(v.get("round")))
    no = ascii_text(v.get("receipt_no"), "Receipt number", 20)
    when = when_text(v.get("when"), now)
    currency = ascii_text(v.get("currency") or "Rs", "Currency", 6)
    styled, plain = build(v.get("header"), items, t, cols, no, when, v.get("footer"), currency)
    return {"items": items, "totals": t, "styled": styled, "text": "\n".join(plain), "cols": cols,
            "bytes": escpos(styled, bool(v.get("cut")), bool(v.get("drawer")))}
