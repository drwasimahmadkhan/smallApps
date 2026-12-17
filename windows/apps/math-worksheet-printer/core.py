"""Math Worksheet Printer core: printable arithmetic practice sheets (A4 PDF) with an answer key.

Choose the operation, the range of the first and second numbers, and how many problems. Subtraction keeps
answers at zero or above unless negative answers are allowed. Division is always exact: the dividend is
made as quotient x divisor, with the quotient from the first range and the divisor from the second, so
every answer is a whole number (in a mixed sheet a second range starting at 0 gives divisors from 1).
Problems are drawn at random from the sheet number, so the same sheet
number gives the same sheet again (handy for a second copy) and a new number gives a new sheet. Repeats are
avoided while the ranges allow it. Sheets are laid out across (12 + 7 = ___) or in columns for the column
method, with a Name / Date / Score line; the answer key is on a separate last page.
"""
from __future__ import annotations

import random
import re
from pathlib import Path

from smallapps_win.files import output_file, remove_partial, write_error_message
from smallapps_win.pdf import text_width
from smallapps_win.spec import Result, fail, number

OPS = ["Addition (+)", "Subtraction (-)", "Multiplication (x)", "Division (\u00f7)", "Mixed (+ - x \u00f7)"]
SIGN = {"+": "+", "-": "-", "x": "\u00d7", "/": "\u00f7"}
LAYOUTS = ["Across (12 + 7 = ___)", "In columns (column method)"]
MAX_NUMBER = 999_999
MAX_PROBLEMS = 200
PAGE_W, PAGE_H, MARGIN = 595.28, 841.89, 48
PDF_TYPES = [("PDF", "*.pdf"), ("All files", "*.*")]


def clean(value) -> str:
    return " ".join(str(value if value is not None else "").split())



def num_range(value, label: str) -> tuple[int, int]:
    """'10-99', '10 to 99' or '7' -> (10, 99)."""
    t = clean(value).replace(",", "")
    m = re.fullmatch(r"(\d+)\s*(?:-|to|\u2013)\s*(\d+)", t, re.IGNORECASE)
    if m:
        a, b = int(m[1]), int(m[2])
    elif re.fullmatch(r"\d+", t):
        a = b = int(t)
    else:
        fail(f'{label} "{t}" should be a range of whole numbers such as 10-99 (or one number, such as 7).')
    if a > b:
        a, b = b, a
    if b > MAX_NUMBER:
        fail(f"{label} can go up to {MAX_NUMBER:,}.")
    return a, b


def problems(op: str, first: tuple[int, int], second: tuple[int, int], count: int, negatives: bool,
             seed: str) -> tuple[list[tuple[int, str, int, int]], bool]:
    """[(a, sign, b, answer)] and whether repeats had to be allowed."""
    rng = random.Random(f"math-worksheet:{seed}")
    kinds = {"Addition (+)": "+", "Subtraction (-)": "-", "Multiplication (x)": "x", "Division (\u00f7)": "/"}
    if op in kinds:
        choose = [kinds[op]]
    else:
        choose = ["+", "-", "x", "/"]
    if "/" in choose and second[0] == 0:
        if op in kinds:
            fail("For division the second numbers are the divisors, so they must start at 1 or more (no one can "
                 "divide by 0).")
        second_div = (1, max(1, second[1]))
    else:
        second_div = second
    out, seen = [], set()
    repeats = False
    for _ in range(count):
        for attempt in range(60):
            s = rng.choice(choose)
            if s == "/":
                q, d = rng.randint(*first), rng.randint(*second_div)
                a, b, ans = q * d, d, q
            else:
                a, b = rng.randint(*first), rng.randint(*second)
                if s == "-" and not negatives and b > a:
                    a, b = b, a
                ans = a + b if s == "+" else a - b if s == "-" else a * b
            if (a, s, b) not in seen:
                break
        else:
            repeats = True
        seen.add((a, s, b))
        out.append((a, s, b, ans))
    return out, repeats


def show(n: int) -> str:
    return f"{n:,}" if abs(n) >= 10_000 else str(n)


def _esc(s: str) -> bytes:
    return s.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


class Page:
    def __init__(self):
        self.ops: list[bytes] = []

    def text(self, x: float, y: float, s: str, size: float = 10, bold: bool = False, align: str = "left",
             gray: float = 0.0) -> None:
        if not s:
            return
        w = text_width(s, size) * (1.04 if bold else 1)
        x = x - w if align == "right" else x - w / 2 if align == "center" else x
        self.ops.append(f"{gray:.2f} g BT /{'F2' if bold else 'F1'} {size:.1f} Tf {x:.2f} {y:.2f} Td (".encode()
                        + _esc(s) + b") Tj ET")

    def line(self, x1, y1, x2, y2, width: float = 0.6, gray: float = 0.6) -> None:
        self.ops.append(f"{gray:.2f} G {width:.2f} w {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S".encode())

    def box(self, x, y, w, h, gray: float = 0.93) -> None:
        self.ops.append(f"{gray:.2f} g {x:.2f} {y:.2f} {w:.2f} {h:.2f} re f".encode())


def wrap(s: str, width: float, size: float) -> list[str]:
    out, cur = [], ""
    for word in s.split(" "):
        while text_width(word, size) > width:   # a very long word is cut
            cut = len(word)
            while cut > 1 and text_width(word[:cut], size) > width:
                cut -= 1
            if cur:
                out.append(cur)
                cur = ""
            out.append(word[:cut])
            word = word[cut:]
        trial = f"{cur} {word}".strip()
        if text_width(trial, size) <= width:
            cur = trial
        else:
            out.append(cur)
            cur = word
    if cur:
        out.append(cur)
    return out or [""]


def write_pdf(pages: list[Page], out: Path, title: str) -> None:
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
            b"<< /Title (" + _esc(title) + b") /Producer (smallApps Math Worksheet Printer) >>"]
    kids = []
    for p in pages:
        stream = b"\n".join(p.ops)
        objs.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
        objs.append((f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W} {PAGE_H}] /Resources << /Font << "
                     f"/F1 3 0 R /F2 4 0 R >> >> /Contents {len(objs)} 0 R >>").encode())
        kids.append(len(objs))
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>".encode()
    data = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(data))
        data += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(data)
    data += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    data += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    data += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R /Info 5 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    tmp = out.with_name(out.name + ".part")
    try:
        with open(tmp, "xb") as f:
            f.write(bytes(data))
        tmp.replace(out)
    except FileExistsError:
        fail(f"{tmp.name} is in the way (left from an earlier try). Delete it or choose another name.")
    except OSError as e:
        remove_partial(tmp)
        fail(write_error_message(out, e))



def layout(ps, layout_kind: str, title: str, key: bool, seed: str) -> list[Page]:
    pages: list[Page] = []
    L, R = MARGIN, PAGE_W - MARGIN

    def header(p: Page, sub: str) -> float:
        y = PAGE_H - MARGIN - 10
        p.text(L, y, title, 16, bold=True)
        p.text(R, y, f"Sheet {seed}", 9, align="right", gray=0.4)
        y -= 24
        p.text(L, y, "Name: ______________________", 10)
        p.text(L + 210, y, "Date: ____________", 10)
        p.text(R, y, f"Score: ______ / {len(ps)}", 10, align="right")
        y -= 12
        if sub:
            y -= 4
            p.text(L, y, sub, 9, gray=0.35)
        p.line(L, y - 6, R, y - 6, 0.8, 0.5)
        return y - 26

    if layout_kind == LAYOUTS[0]:
        cols, row_h = 3, 30
        col_w = (R - L) / cols
        p = Page()
        pages.append(p)
        y = header(p, "Write the answer on each line.")
        for k, (a, s, b, _) in enumerate(ps):
            c = k % cols
            if c == 0 and k:
                y -= row_h
            if y < MARGIN + 20:
                p = Page()
                pages.append(p)
                y = header(p, "")
            x = L + c * col_w
            p.text(x, y, f"{k + 1})", 9, gray=0.45)
            p.text(x + 24, y, f"{show(a)} {SIGN[s]} {show(b)} = ________", 12)
    else:
        digits = max(len(show(max(abs(a), abs(b), abs(ans)))) for a, _, b, ans in ps)
        box_w = max(70.0, text_width("0" * (digits + 3), 14) + 30)
        cols = max(1, min(5, int((R - L) // box_w)))
        col_w = (R - L) / cols
        row_h = 96
        p = Page()
        pages.append(p)
        y = header(p, "Work out each sum in its column.")
        for k, (a, s, b, _) in enumerate(ps):
            c = k % cols
            if c == 0 and k:
                y -= row_h
            if y - 70 < MARGIN:
                p = Page()
                pages.append(p)
                y = header(p, "")
            x = L + c * col_w
            right = x + col_w - 22
            p.text(x, y, f"{k + 1})", 9, gray=0.45)
            if s == "/":   # long division:  7 ) 343  with a bar over the dividend
                dw = text_width(show(a), 14)
                p.text(right - dw - 8, y - 14, ")", 16)
                p.text(right - dw - 12, y - 14, show(b), 14, align="right")
                p.text(right, y - 14, show(a), 14, align="right")
                p.line(right - dw - 4, y - 1, right + 2, y - 1, 1.0, 0.1)
                continue
            p.text(right, y - 4, show(a), 14, align="right")
            p.text(right - text_width(show(b), 14) - 16, y - 24, SIGN[s], 14)
            p.text(right, y - 24, show(b), 14, align="right")
            p.line(right - text_width("0" * (digits + 1), 14) - 16, y - 32, right + 2, y - 32, 1.0, 0.1)
    if key:
        p = Page()
        pages.append(p)
        y = PAGE_H - MARGIN - 10
        p.text(L, y, f"Answer key - {title}", 14, bold=True)
        p.text(R, y, f"Sheet {seed}", 9, align="right", gray=0.4)
        y -= 30
        cols = 4
        col_w = (R - L) / cols
        for k, (a, s, b, ans) in enumerate(ps):
            c = k % cols
            if c == 0 and k:
                y -= 16
            if y < MARGIN:
                p = Page()
                pages.append(p)
                y = PAGE_H - MARGIN - 10
            p.text(L + c * col_w, y, f"{k + 1}) {show(ans)}", 10)
    for i, pg in enumerate(pages, 1):
        pg.text(PAGE_W / 2, MARGIN / 2, f"Page {i} of {len(pages)}", 8, align="center", gray=0.5)
    return pages


def run(v: dict) -> Result:
    op = v.get("op") or OPS[0]
    if op not in OPS:
        fail("Choose an operation from the list.")
    lay = v.get("layout") or LAYOUTS[0]
    if lay not in LAYOUTS:
        fail("Choose how to lay out the problems.")
    first = num_range(v.get("first"), "First numbers")
    second = num_range(v.get("second"), "Second numbers")
    count = int(number(clean(v.get("count")) or "", "Number of problems", minimum=1, maximum=MAX_PROBLEMS, integer=True))
    seed = clean(v.get("seed")) or "1"
    if len(seed) > 20 or not re.fullmatch(r"[A-Za-z0-9 _-]+", seed):
        fail("Sheet number should be short, using letters and digits, e.g. 1 or Week-3.")
    title = clean(v.get("title")) or "Maths practice"
    if len(title) > 60:
        fail("Title is too long (at most 60 characters).")
    try:
        title.encode("cp1252")
    except UnicodeEncodeError:
        fail("Title can use English letters, digits and common symbols only (the PDF's built-in font has no Urdu).")
    ps, repeats = problems(op, first, second, count, bool(v.get("negatives")), seed)
    out = output_file(v.get("out"), (Path.home() / "Documents" if (Path.home() / "Documents").is_dir() else Path.home())
                      / f"Worksheet {seed}.pdf", ".pdf")
    pages = layout(ps, lay, title, bool(v.get("key", True)), seed)
    write_pdf(pages, out, f"{title} - sheet {seed}")
    answers = [p[3] for p in ps]
    items = [("Problems", f"{count} ({op.split(' (')[0].lower()})"),
             ("Answers range", f"{show(min(answers))} to {show(max(answers))}"),
             ("Pages", f"{len(pages)}" + (" (the last one is the answer key)" if v.get("key", True) else "")),
             ("Saved as", str(out))]
    note = "Same sheet number = same problems; change it for a new sheet."
    if repeats:
        note = "The number ranges are too small for this many different problems, so some repeat. " + note
    return Result(items=items, columns=["#", "Problem", "Answer"],
                  rows=[[k + 1, f"{show(a)} {SIGN[s]} {show(b)}", show(ans)] for k, (a, s, b, ans) in enumerate(ps)],
                  note=note)
