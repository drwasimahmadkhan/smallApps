"""Calculator with History core: an adding-machine style calculator that keeps a tape.

Each line of the box is one calculation and is shown on the tape with its answer. A line that starts with an
operator (+ - x / ^) carries on from the line before, the way a desk calculator's tape does: "1,500" then
"+ 250" then "- 10%" gives 1,750 then 1,575. "total" adds up every amount on the tape so far (a line that
carries on changes the amount above it rather than adding a new one). "ans" is the answer of the line before.

Percent works as on a desk calculator: a + b% = a + a x b / 100, a - b% = a - a x b / 100, a x b% = a x b / 100,
a / b% = a / (b / 100), and b% alone is b / 100. Arithmetic is exact decimal arithmetic (0.1 + 0.2 = 0.3);
only the answers shown are rounded, to the chosen number of decimals. The tape can be saved to a text file,
one block per calculation with the date and time, and shown again later.
"""
from __future__ import annotations

import math
import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, DivisionByZero, InvalidOperation, localcontext
from pathlib import Path

from smallapps_win.spec import InputError, Result, fail, number, read_number

MAX_LINES = 500
MAX_LINE = 300
LIMIT = Decimal("1e30")          # answers beyond this are refused as too large for a desk calculator
MAX_TAPE_FILE = 20 * 1024 * 1024
GROUPINGS = ["Lakh (1,25,000)", "International (125,000)"]
CALC, SAVE, SHOW = "Calculate", "Calculate and save to the tape file", "Show the saved tape"
ACTIONS = [CALC, SAVE, SHOW]
TAPE_TYPES = [("Text tape", "*.txt"), ("All files", "*.*")]
_OPS = {"x": "*", "X": "*", "\u00d7": "*", "\u00f7": "/", "\u2212": "-", "\u2013": "-", "**": "^"}
_TOKEN = re.compile(r"\s*(?:(?P<num>[0-9][0-9,]*(?:\.[0-9]*)?|\.[0-9]+)|(?P<word>[A-Za-z]+)|(?P<op>\*\*|[-+*/^%()\u00d7\u00f7\u2212\u2013]))")


class _Pct:
    """A number written with % after it, kept as typed until we know what it is a percent of."""

    def __init__(self, value: Decimal):
        self.value = value


def tokens(line: str) -> list[tuple[str, object]]:
    out, i, s = [], 0, line.strip()
    while i < len(s):
        m = _TOKEN.match(s, i)
        if not m or m.end() == i:
            fail(f"\"{s[i:i + 10].strip()}\" in \"{s}\" is not a number or + - x / ^ % ( ).")
        if m["num"]:
            n = read_number(m["num"])
            if n is None:
                if "," in m["num"]:
                    fail(f"\"{m['num']}\": commas may only group thousands, like 1,25,000 or 125,000.")
                fail(f"\"{m['num']}\" is not a number.")
            out.append(("num", Decimal(m["num"].replace(",", ""))))
        elif m["word"]:
            w = m["word"]
            if w in ("x", "X"):
                out.append(("op", "*"))
            elif w.lower() in ("ans", "sqrt"):
                out.append(("word", w.lower()))
            else:
                fail(f"\"{w}\" is not something the calculator knows. Use numbers, + - x / ^ % ( ), sqrt( ) and ans.")
        else:
            out.append(("op", _OPS.get(m["op"], m["op"])))
        i = m.end()
    return out


def _check(v: Decimal) -> Decimal:
    if not v.is_finite() or abs(v) >= LIMIT:
        fail("The answer is too large (beyond 10^30).")
    return v


class _Parser:
    def __init__(self, toks, ans: Decimal | None):
        self.t, self.i, self.ans = toks, 0, ans

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def take(self, op=None):
        tok = self.peek()
        if op is not None and tok != ("op", op):
            fail(f"Expected \"{op}\" here." if op != ")" else "A bracket ( is not closed with ).")
        self.i += 1
        return tok

    @staticmethod
    def plain(v) -> Decimal:
        return v.value / 100 if isinstance(v, _Pct) else v

    def expr(self):
        left = self.term()
        while self.peek() in (("op", "+"), ("op", "-")):
            op = self.take()[1]
            right = self.term()
            base = self.plain(left)
            r = base * right.value / 100 if isinstance(right, _Pct) else right
            left = _check(base + r if op == "+" else base - r)
        return left

    def term(self):
        left = self.power()
        while self.peek() in (("op", "*"), ("op", "/")):
            op = self.take()[1]
            right = self.plain(self.power())
            base = self.plain(left)
            if op == "*":
                left = _check(base * right)
            else:
                if right == 0:
                    fail("Cannot divide by zero.")
                left = _check(base / right)
        return left

    def power(self):
        if self.peek() in (("op", "-"), ("op", "+")):
            op = self.take()[1]
            v = self.power()
            return v if op == "+" else (_Pct(-v.value) if isinstance(v, _Pct) else -v)
        base = self.postfix()
        if self.peek() == ("op", "^"):
            self.take()
            exp = self.plain(self.power())
            b = self.plain(base)
            if abs(exp) > 1000:
                fail("The power is too large (at most 1000).")
            if b == 0 and exp < 0:
                fail("Cannot divide by zero (0 to a negative power).")
            if b < 0 and exp != exp.to_integral_value():
                fail("A negative number to a fractional power is not a real number.")
            if b != 0 and float(exp) * math.log10(abs(float(b))) > 31:
                fail("The answer is too large (beyond 10^30).")
            try:
                return _check(b ** exp)
            except (InvalidOperation, OverflowError):
                fail("The answer is too large (beyond 10^30).")
        return base

    def postfix(self):
        v = self.primary()
        if self.peek() == ("op", "%"):
            self.take()
            return _Pct(self.plain(v))
        return v

    def primary(self):
        kind, val = self.peek()
        if kind == "num":
            self.take()
            return val
        if kind == "word" and val == "ans":
            self.take()
            if self.ans is None:
                fail("\"ans\" means the answer of the line before, but this is the first line.")
            return self.ans
        if kind == "word" and val == "sqrt":
            self.take()
            self.take("(")
            v = self.plain(self.expr())
            self.take(")")
            if v < 0:
                fail("Cannot take the square root of a negative number.")
            return v.sqrt()
        if (kind, val) == ("op", "("):
            self.take()
            v = self.expr()
            self.take(")")
            return v
        if kind is None:
            fail("The calculation ends too soon (a number is missing at the end).")
        fail(f"A number is missing before \"{val}\".")


def evaluate(expression: str, ans: Decimal | None = None) -> Decimal:
    toks = tokens(expression)
    if not toks:
        fail("Type a calculation.")
    with localcontext() as ctx:
        ctx.prec = 40
        ctx.traps[DivisionByZero] = True
        p = _Parser(toks, ans)
        try:
            v = p.plain(p.expr())
        except (InvalidOperation, DivisionByZero):
            fail(f"\"{expression.strip()}\" cannot be worked out.")
        if p.i != len(toks):
            kind, val = toks[p.i]
            fail("A bracket ) has no ( before it." if val == ")" else
                 f"Something is missing between the numbers in \"{expression.strip()}\" (an operator?).")
        return _check(v)


def show(v: Decimal, decimals: int, lakh: bool) -> str:
    """Rounded for display: whole numbers without decimals, others with exactly `decimals` places."""
    with localcontext() as ctx:
        ctx.prec = 60
        r = v.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    if r == 0:
        r = abs(r)
    if r == r.to_integral_value():
        r = r.quantize(Decimal(1))
    sign = "-" if r < 0 else ""
    whole, _, frac = f"{abs(r):f}".partition(".")
    if lakh and len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        head = ",".join(re.findall(r"\d{1,2}(?=(?:\d{2})*$)", head))
        whole = f"{head},{tail}"
    elif not lakh:
        whole = f"{int(whole):,}"
    return sign + whole + (f".{frac}" if frac else "")


_ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve",
         "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
_TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]


def _small(n: int) -> str:
    h, r = divmod(n, 100)
    tail = _ONES[r] if r < 20 else _TENS[r // 10] + (" " + _ONES[r % 10] if r % 10 else "")
    return " ".join(x for x in ((_ONES[h] + " Hundred") if h else "", tail) if x)


def words(v: Decimal, decimals: int) -> str:
    """The rounded answer in words, Pakistani style: 130000 -> 'One Lakh Thirty Thousand'."""
    with localcontext() as ctx:
        ctx.prec = 60
        r = v.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    n = int(abs(r))
    if n >= 10 ** 15:
        return "(too long to write in words)"
    parts = []
    crore, rest = divmod(n, 10_000_000)
    if crore:
        parts.append(words(Decimal(crore), 0) + " Crore")
    lakh, rest = divmod(rest, 100_000)
    thousand, rest = divmod(rest, 1000)
    parts += [_small(lakh) + " Lakh"] * bool(lakh) + [_small(thousand) + " Thousand"] * bool(thousand)
    if rest:
        parts.append(_small(rest))
    out = " ".join(parts) or "Zero"
    frac = f"{abs(r):f}".partition(".")[2].rstrip("0")
    if frac:
        out += " point " + " ".join(_ONES[int(d)] or "Zero" for d in frac)
    return ("Minus " if r < 0 else "") + out


_LABEL = re.compile(r"\s*([^\W\d_][^:=]{0,40}?)\s*:\s*(.*)")
_CARRY = re.compile(r"\s*(?:[-+*/^\u00d7\u00f7\u2212\u2013]|[xX](?![A-Za-z]))")


def tape(lines_text: str) -> list[dict]:
    """Work out every line: [{'n', 'label', 'typed', 'value', 'kind'}] where kind is new, carry or total."""
    lines = [ln for ln in str(lines_text or "").replace("\r", "\n").split("\n")]
    rows, groups, ans = [], [], None
    work = [(i + 1, ln.split("#", 1)[0].strip()) for i, ln in enumerate(lines)]
    work = [(n, ln) for n, ln in work if ln]
    if not work:
        fail("Type at least one calculation, e.g. 1,500 + 250.")
    if len(work) > MAX_LINES:
        fail(f"At most {MAX_LINES} lines at a time.")
    for n, ln in work:
        if len(ln) > MAX_LINE:
            fail(f"Line {n} is too long (at most {MAX_LINE} characters).")
        label, body = "", ln
        m = _LABEL.fullmatch(ln)
        if m and m[1].lower() not in ("ans", "sqrt"):
            label, body = m[1].strip(), m[2]
        try:
            if body.strip().lower() in ("total", "sum", "="):
                if not groups:
                    fail("\"total\" needs amounts above it.")
                value, kind = sum(groups, Decimal(0)), "total"
                if abs(value) >= LIMIT:
                    fail("The total is too large (beyond 10^30).")
                groups = [value]
            elif _CARRY.match(body) and ans is not None:
                value, kind = evaluate("ans " + body.strip(), ans), "carry"
                groups[-1] = value
            else:
                value, kind = evaluate(body, ans), "new"
                groups.append(value)
        except InputError as e:
            fail(f"Line {n} ({ln}): {e}")
        rows.append({"n": n, "label": label, "typed": body.strip(), "value": value, "kind": kind})
        ans = value
    return rows


def tape_path(value, must_exist: bool) -> Path:
    t = str(value or "").strip().strip('"')
    if not t:
        fail("Choose the tape file (a .txt file; type a new name to start one).")
    p = Path(t)
    if p.suffix.lower() != ".txt":
        fail(f"{p.name} is not a .txt file. Give the tape file a name ending in .txt.")
    if p.exists() and not p.is_file():
        fail(f"{p} is a folder, not a file.")
    if must_exist and not p.is_file():
        fail(f"There is no tape file at {p} yet. Save a calculation to start it.")
    if not p.parent.is_dir():
        fail(f"Folder not found: {p.parent}")
    return p


def tape_text(rows: list[dict], decimals: int, lakh: bool, when: datetime) -> str:
    out = [f"--- {when:%d-%b-%Y %H:%M} ---"]
    for r in rows:
        mark = {"new": "", "carry": "", "total": "TOTAL "}[r["kind"]]
        out.append(f"{(r['label'] + ': ') if r['label'] else ''}{mark}{r['typed']} = {show(r['value'], decimals, lakh)}")
    out.append(f"Answer: {show(rows[-1]['value'], decimals, lakh)}")
    return "\n".join(out) + "\n\n"


def save(path: Path, block: str) -> None:
    try:
        with open(path, "a", encoding="utf-8", newline="\r\n") as f:
            f.write(block)
    except PermissionError:
        fail(f"{path.name} is open in another program or read-only. Close it and try again.")
    except OSError as e:
        fail(f"Could not write to {path.name} ({e.strerror or e}).")


def saved(path: Path) -> Result:
    try:
        size = path.stat().st_size
        raw = path.read_bytes()[-MAX_TAPE_FILE:] if size > MAX_TAPE_FILE else path.read_bytes()
    except OSError as e:
        fail(f"{path.name} could not be read ({e.strerror or e}).")
    body = raw.decode("utf-8", errors="replace").replace("\r\n", "\n")
    blocks = [b.strip() for b in re.split(r"\n(?=--- )", "\n" + body) if b.strip()]
    if not blocks:
        fail(f"{path.name} has no saved calculations yet.")
    last = blocks[-50:]
    return Result(items=[("Saved calculations", f"{len(blocks):,}"), ("Shown", f"the last {len(last)}"),
                         ("Last saved", last[-1].splitlines()[0].strip("- ")),
                         ("File size", f"{size:,} bytes")],
                  text="\n\n".join(reversed(last)), note=f"Newest first. The whole tape is in {path}.")


def run(v: dict, now: datetime) -> Result:
    action = v.get("action") or CALC
    if action not in ACTIONS:
        fail("Choose what to do.")
    if action == SHOW:
        return saved(tape_path(v.get("tape"), True))
    decimals = int(number(str(v.get("decimals") or "2"), "Decimals to show", minimum=0, maximum=10, integer=True))
    grouping = v.get("grouping") or GROUPINGS[0]
    if grouping not in GROUPINGS:
        fail("Choose how to group digits.")
    lakh = grouping == GROUPINGS[0]
    path = tape_path(v.get("tape"), False) if action == SAVE else None
    rows = tape(v.get("lines"))
    answer = rows[-1]["value"]
    groups_total = prev = Decimal(0)
    for r in rows:
        if r["kind"] == "total":
            groups_total = r["value"]
        elif r["kind"] == "new":
            groups_total += r["value"]
        else:
            groups_total += r["value"] - prev
        prev = r["value"]
    if abs(groups_total) >= LIMIT:
        fail("The total of the amounts on the tape is too large (beyond 10^30).")
    note = "Answers are worked out exactly and only rounded for display."
    if path:
        save(path, tape_text(rows, decimals, lakh, now))
        note = f"Saved to the tape file {path}. " + note
    return Result(items=[("Answer", show(answer, decimals, lakh)), ("In words", words(answer, decimals)),
                         ("Total of the amounts on the tape", show(groups_total, decimals, lakh)),
                         ("Lines worked", str(len(rows)))],
                  columns=["Line", "Label", "Typed", "Answer"],
                  rows=[[r["n"], r["label"], ("TOTAL" if r["kind"] == "total" else r["typed"]),
                         show(r["value"], decimals, lakh)] for r in rows], note=note)
