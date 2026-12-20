"""Graph Plotter core: plot functions of x, find where they cross zero, their lowest and highest points.

A function is typed the way it is written in a textbook: 2x^2 - 3x + 1, sin(x) + cos(2x), 1/(x - 1),
sqrt(4 - x^2), 3(x + 1)^2, |x| as abs(x). The text is read by a small parser of its own (never eval), so only
numbers, x, pi, e, + - * / ^ (or **), brackets and the functions listed in FUNCTIONS are accepted.
Writing two things side by side multiplies them (2x, 3sin(x), (x+1)(x-1)), and -x^2 means -(x^2), as in
algebra. log is the common log (base 10), ln the natural log, as in Pakistani textbooks.

Where a function has no real value (sqrt of a negative, log of 0, 1/0, tan at 90 degrees) the graph simply
has a gap there: nothing is guessed. Zeros are found by looking for a change of sign between sample points
and narrowing it down by bisection; a sign change across a gap (as 1/x has at 0) is not a zero.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from smallapps_win.spec import Result, fail, number

MAX_FUNCS = 4
MAX_TEXT = 200
MAX_RANGE = 1e6           # |x| and |y| limits for the window
MAX_TABLE = 1000          # rows in the value table
SAMPLES = 2400            # points looked at across the x range
ANGLES = ["Radians", "Degrees"]
COLOURS = [(37, 99, 235), (220, 38, 38), (22, 163, 74), (217, 119, 6)]
COLOUR_NAMES = ["blue", "red", "green", "orange"]

FUNCTIONS: dict[str, Callable[[float], float]] = {
    "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "sec": lambda t: 1 / math.cos(t), "csc": lambda t: 1 / math.sin(t), "cot": lambda t: 1 / math.tan(t),
    "asin": math.asin, "acos": math.acos, "atan": math.atan,
    "sinh": math.sinh, "cosh": math.cosh, "tanh": math.tanh,
    "sqrt": math.sqrt, "cbrt": lambda t: math.copysign(abs(t) ** (1 / 3), t), "abs": abs,
    "ln": math.log, "log": math.log10, "log10": math.log10, "log2": math.log2, "exp": math.exp,
    "floor": math.floor, "ceil": math.ceil, "sign": lambda t: (t > 0) - (t < 0),
}
TRIG_IN = {"sin", "cos", "tan", "sec", "csc", "cot"}
TRIG_OUT = {"asin", "acos", "atan"}
ALIASES = {"arcsin": "asin", "arccos": "acos", "arctan": "atan", "sin⁻¹": "asin", "cosec": "csc"}
CONSTANTS = {"pi": math.pi, "π": math.pi, "e": math.e}


# ---------- reading a function ----------

_TOKEN = re.compile(r"\s*(?:(?P<num>\d+(?:\.\d*)?|\.\d+)|(?P<name>[A-Za-zπ][A-Za-z0-9]*)|(?P<op>\*\*|[-+*/^()|,]))")


def tokens(text: str) -> list[tuple[str, str]]:
    s = (text.replace("\u2212", "-").replace("\u00d7", "*").replace("\u00f7", "/").replace("\u00b2", "^2")
         .replace("\u00b3", "^3").replace("**", "^"))
    out, i = [], 0
    s = s.rstrip()
    while i < len(s):
        m = _TOKEN.match(s, i)
        if not m or m.end() == i:
            bad = s[i:].strip()[:1]
            fail(f'"{bad}" in "{text}" is not allowed. Use numbers, x, + - * / ^, brackets and functions '
                 "such as sin, sqrt, log.")
        kind = m.lastgroup
        out.append((kind, m.group(kind)))
        i = m.end()
    return out


class _Parser:
    def __init__(self, text: str, degrees: bool):
        self.text, self.degrees = text, degrees
        self.toks = tokens(text)
        self.i = 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else (None, None)

    def take(self, value=None):
        tok = self.peek()
        if tok[0] is None or (value is not None and tok[1] != value):
            want = f'"{value}"' if value else "more"
            fail(f'"{self.text}" is not complete: expected {want} at the end.' if tok[0] is None
                 else f'"{self.text}": expected {want} before "{tok[1]}".')
        self.i += 1
        return tok

    def parse(self):
        if not self.toks:
            fail("A function line is empty.")
        f = self.expr()
        if self.i != len(self.toks):
            fail(f'"{self.text}": cannot read the part starting at "{self.toks[self.i][1]}". '
                 "Check the brackets and operators.")
        return f

    def expr(self):
        f = self.term()
        while self.peek()[1] in ("+", "-"):
            op = self.take()[1]
            g = self.term()
            f = (lambda a, b: lambda x: a(x) + b(x))(f, g) if op == "+" else (lambda a, b: lambda x: a(x) - b(x))(f, g)
        return f

    def starts_atom(self) -> bool:
        kind, val = self.peek()
        return kind == "name" or val == "("

    def term(self):
        f = self.unary()
        while True:
            kind, val = self.peek()
            if val in ("*", "/"):
                self.take()
                g = self.unary()
                f = (lambda a, b: lambda x: a(x) * b(x))(f, g) if val == "*" else (lambda a, b: lambda x: a(x) / b(x))(f, g)
            elif self.starts_atom():          # 2x, 3sin(x), (x+1)(x-1)
                g = self.power()
                f = (lambda a, b: lambda x: a(x) * b(x))(f, g)
            elif kind == "num":
                fail(f'"{self.text}": a number cannot follow "{self.toks[self.i - 1][1]}" directly. '
                     "Write x^2 for a power or 2*x for a product.")
            else:
                return f

    def unary(self):
        val = self.peek()[1]
        if val in ("+", "-"):
            self.take()
            g = self.unary()
            return g if val == "+" else (lambda a: lambda x: -a(x))(g)
        return self.power()

    def power(self):
        base = self.atom()
        if self.peek()[1] == "^":
            self.take()
            exp = self.unary()             # right to left: 2^3^2 = 2^9, and 2^-1 works
            return (lambda a, b: lambda x: _pow(a(x), b(x)))(base, exp)
        return base

    def atom(self):
        kind, val = self.take()
        if kind == "num":
            c = float(val)
            return lambda x: c
        if val == "(":
            f = self.expr()
            self.take(")")
            return f
        if val == "|":
            f = self.expr()
            self.take("|")
            return (lambda a: lambda x: abs(a(x)))(f)
        if kind == "name":
            name = val.lower()
            name = ALIASES.get(name, name)
            if name == "x":
                return lambda x: x
            if name in CONSTANTS:
                c = CONSTANTS[name]
                return lambda x: c
            if name in FUNCTIONS:
                if self.peek()[1] != "(":
                    # sin x, sin 2x: the argument is the product that follows, as written in books
                    # (sin x cos x is sin(x)*cos(x): a function name ends the argument)
                    arg = self.power()
                    while self.starts_atom() and self.peek()[1].lower() not in FUNCTIONS \
                            and self.peek()[1].lower() not in ALIASES:
                        arg = (lambda p, q: lambda x: p(x) * q(x))(arg, self.power())
                else:
                    self.take("(")
                    arg = self.expr()
                    self.take(")")
                fn = FUNCTIONS[name]
                if self.degrees and name in TRIG_IN:
                    return (lambda g, a: lambda x: g(a(x)))(DEGREE_FUNCTIONS[name], arg)
                if self.degrees and name in TRIG_OUT:
                    return (lambda g, a: lambda x: math.degrees(g(a(x))))(fn, arg)
                return (lambda g, a: lambda x: g(a(x)))(fn, arg)
            if re.fullmatch(r"x\d+", name):
                fail(f'"{self.text}": write x^{name[1:]} for a power of x.')
            fail(f'"{self.text}": "{val}" is not a known name. Use x, pi, e and functions such as '
                 f"{', '.join(sorted(FUNCTIONS)[:8])}...")
        fail(f'"{self.text}": "{val}" is in the wrong place.')


def _dsin(deg: float) -> float:
    r = math.fmod(deg, 360.0)
    exact = {0.0: 0.0, 90.0: 1.0, 180.0: 0.0, 270.0: -1.0, -90.0: -1.0, -180.0: 0.0, -270.0: 1.0}
    return exact[r] if r in exact else math.sin(math.radians(r))


def _dcos(deg: float) -> float:
    return _dsin(deg + 90.0)


# In degrees, whole quarter turns are exact: sin(180) is 0 and tan(90) has no value (not 1.6e16).
DEGREE_FUNCTIONS = {"sin": _dsin, "cos": _dcos, "tan": lambda t: _dsin(t) / _dcos(t),
                    "sec": lambda t: 1 / _dcos(t), "csc": lambda t: 1 / _dsin(t), "cot": lambda t: _dcos(t) / _dsin(t)}


def _pow(a: float, b: float) -> float:
    if a < 0 and b != int(b):
        # (-8)^(1/3) = -2 and (-8)^(2/3) = 4: a real root exists when the power is p/d with d odd. Python
        # would give a complex number instead.
        for d in (3, 5, 7, 9, 11):
            p = round(b * d)
            if abs(b * d - p) < 1e-9:
                return (-a) ** b * (-1 if p % 2 else 1)
        raise ValueError("no real power")
    return a ** b


def compile_function(text: str, degrees: bool = False) -> Callable[[float], float | None]:
    """'2x^2 + 1' -> f(x), giving None where the function has no real value."""
    t = (text or "").strip()
    if len(t) > MAX_TEXT:
        fail(f"A function is too long (at most {MAX_TEXT} characters).")
    t = re.sub(r"^\s*(?:y|f\s*\(\s*x\s*\))\s*=\s*", "", t, flags=re.IGNORECASE)   # "y = ..." or "f(x) = ..."
    if "=" in t:
        fail(f'"{text}" has an "=" in it. Type only the right-hand side, like 2x + 1.')
    f = _Parser(t, degrees).parse()

    def safe(x: float) -> float | None:
        try:
            y = f(x)
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            return None
        if isinstance(y, complex) or not math.isfinite(y) or abs(y) > 1e300:
            return None
        return float(y)

    return safe


# ---------- looking at a function ----------

def nice_step(span: float, target: int = 8) -> float:
    """A round tick step (1, 2 or 5 times a power of ten) giving about `target` ticks over span."""
    raw = span / max(1, target)
    p = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        if raw <= m * p * (1 + 1e-9):
            return m * p
    return 10 * p


def fmt(v: float | None, places: int = 6) -> str:
    """A number rounded to `places` decimals, without trailing zeros (huge numbers in e-notation)."""
    if v is None:
        return "undefined"
    if abs(v) >= 1e9:
        return f"{v:.{places - 1}e}"
    s = f"{round(v, places):.{places}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def x_places(span: float) -> int:
    """Decimals that suit x positions in a window `span` wide: 4 for a range of 10, more for a tiny range."""
    return min(12, max(0, 5 - math.floor(math.log10(span))))


def fmt_y(v: float | None) -> str:
    """A function value to 7 significant figures (e-notation below 0.00001 or from a billion up)."""
    if v is None:
        return "undefined"
    if v == 0:
        return "0"
    if abs(v) >= 1e9 or abs(v) < 1e-5:
        m, e = f"{v:.6e}".split("e")
        return f"{m.rstrip('0').rstrip('.')}e{int(e)}"
    places = max(0, 6 - math.floor(math.log10(abs(v))))
    return fmt(v, places)


def samples(f, a: float, b: float, n: int = SAMPLES) -> list[tuple[float, float | None]]:
    return [(a + (b - a) * i / n, f(a + (b - a) * i / n)) for i in range(n + 1)]


def _bisect(f, lo: float, hi: float, flo: float) -> float | None:
    for _ in range(80):
        mid = (lo + hi) / 2
        fm = f(mid)
        if fm is None:
            return None
        if fm == 0:
            return mid
        if (fm < 0) == (flo < 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


def zero_text(zs, xp: int) -> list[str]:
    return [f"{fmt(z[0], xp)} to {fmt(z[1], xp)} (the whole stretch)" if isinstance(z, tuple) else fmt(z, xp)
            for z in zs]


def zeros(f, pts: list[tuple[float, float | None]]) -> list[float]:
    """x values where f crosses or touches 0 (sign changes, refined; not jumps across a gap or asymptote)."""
    found: list = []
    scale = max([abs(y) for _, y in pts if y is not None] + [1.0])
    run: list[float] = []
    for x, y in pts + [(None, None)]:
        if y == 0:
            run.append(x)
            continue
        if len(run) >= 3:     # 0 over a whole stretch (floor(x) on [0, 1)): one entry, not hundreds
            found.append((run[0], run[-1]))
        else:
            found.extend(run)
        run = []
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if y1 is None or y2 is None or y1 == 0 or y2 == 0 or (y1 < 0) == (y2 < 0):
            continue
        r = _bisect(f, x1, x2, y1)
        fr = f(r) if r is not None else None
        # a real zero is small there; an asymptote (tan, 1/x) jumps across with huge values
        if fr is not None and abs(fr) <= 1e-7 * scale + 1e-9:
            found.append(r)
    found.sort(key=lambda z: z[0] if isinstance(z, tuple) else z)
    out: list = []
    gap = (pts[1][0] - pts[0][0]) / 2
    for z in found:
        start = z[0] if isinstance(z, tuple) else z
        last = out[-1][1] if out and isinstance(out[-1], tuple) else (out[-1] if out else None)
        if last is None or start - last > gap:
            out.append(z)
    return out


def _golden(f, lo: float, hi: float, sign: int) -> tuple[float, float] | None:
    """Refine a minimum (sign=1) or maximum (sign=-1) of f inside [lo, hi]."""
    g = (math.sqrt(5) - 1) / 2
    c, d = hi - g * (hi - lo), lo + g * (hi - lo)
    for _ in range(100):
        fc, fd = f(c), f(d)
        if fc is None or fd is None:
            return None
        if sign * fc < sign * fd:
            hi, d = d, c
            c = hi - g * (hi - lo)
        else:
            lo, c = c, d
            d = lo + g * (hi - lo)
    x = (lo + hi) / 2
    y = f(x)
    return None if y is None else (x, y)


def extreme(f, pts, sign: int) -> tuple[float, float, bool] | None:
    """Lowest (sign=1) or highest (sign=-1) point among the samples, refined between its neighbours.
    The third value is True when the curve has no lowest/highest point there but runs off without limit
    (like tan x near 90 degrees or 1/x near 0)."""
    best = None
    for i, (x, y) in enumerate(pts):
        if y is not None and (best is None or sign * y < sign * pts[best][1]):
            best = i
    if best is None:
        return None
    x, y = pts[best]
    unbounded = False
    if 0 < best < len(pts) - 1 and pts[best - 1][1] is not None and pts[best + 1][1] is not None:
        r = _golden(f, pts[best - 1][0], pts[best + 1][0], sign)
        if r and sign * r[1] < sign * y - 1e-12 * (1 + abs(y)):
            unbounded = abs(r[1] - y) > 100 * (abs(y) + 1)   # narrowing in found an asymptote, not a turn
            x, y = r
    # does the curve keep going past this point just beside it (towards a gap or an asymptote)?
    for j in (best - 1, best + 1):
        if 0 <= j < len(pts):
            for t in (0.999999, 0.999999999):
                probe = f(x + (pts[j][0] - x) * t)
                if probe is not None and sign * probe < sign * y and abs(probe - y) > abs(y) + 1:
                    unbounded = True
    return x, y, unbounded


def _extreme_text(e, xp: int) -> str:
    if e[2]:
        return f"none (runs off without limit near x = {fmt(e[0], xp)})"
    return f"{fmt_y(e[1])} at x = {fmt(e[0], xp)}"


# ---------- drawing ----------

def auto_y(funcs, pts_list) -> tuple[float, float]:
    """A y window that shows the curves without letting an asymptote (tan, 1/x) squash them flat."""
    ys = sorted(y for pts in pts_list for _, y in pts if y is not None)
    if not ys:
        fail("None of the functions has a real value anywhere between those x values.")
    lo, hi = ys[int(0.02 * (len(ys) - 1))], ys[int(0.98 * (len(ys) - 1))]
    if hi - lo < 1e-9:
        lo, hi = lo - 1, hi + 1
    pad = (hi - lo) * 0.08
    lo, hi = lo - pad, hi + pad
    if lo > 0 and lo < (hi - lo) * 0.5:   # keep the x axis in view when it is close
        lo = 0 - pad
    if hi < 0 and -hi < (hi - lo) * 0.5:
        hi = 0 + pad
    return lo, hi


def draw(funcs: list[tuple[str, Callable]], a: float, b: float, y0: float, y1: float,
         width: int = 1000, height: int = 700):
    """The graph as a Pillow image: grid, labelled ticks, both axes when in view, one coloured curve each."""
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (width, height), "white")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default(15)
    except (TypeError, OSError):   # Pillow without FreeType
        font = ImageFont.load_default()
    left, right, top, bottom = 80, width - 20, 20, height - 45
    sx = (right - left) / (b - a)
    sy = (bottom - top) / (y1 - y0)

    def px(x):
        return left + (x - a) * sx

    def py(y):
        return bottom - (y - y0) * sy

    for lo, hi, horizontal in ((a, b, False), (y0, y1, True)):
        step = nice_step(hi - lo)
        k = math.ceil(lo / step - 1e-9)
        while k * step <= hi + 1e-9 * step:
            v = k * step
            label = fmt(v, 6)
            if horizontal:
                d.line([(left, py(v)), (right, py(v))], fill=(229, 231, 235))
                d.text((left - 6, py(v)), label, fill=(75, 85, 99), font=font, anchor="rm")
            else:
                d.line([(px(v), top), (px(v), bottom)], fill=(229, 231, 235))
                d.text((px(v), bottom + 6), label, fill=(75, 85, 99), font=font, anchor="mt")
            k += 1
    if a <= 0 <= b:
        d.line([(px(0), top), (px(0), bottom)], fill=(17, 24, 39), width=2)
    if y0 <= 0 <= y1:
        d.line([(left, py(0)), (right, py(0))], fill=(17, 24, 39), width=2)

    # curves are drawn on the plot area only, so a steep curve never runs over the tick labels
    area = img.crop((left, top, right + 1, bottom + 1))
    da = ImageDraw.Draw(area)
    n = (right - left) * 3
    span = y1 - y0
    for idx, (_, f) in enumerate(funcs):
        colour = COLOURS[idx % len(COLOURS)]
        prev = None
        seg: list[tuple[float, float]] = []
        for i in range(n + 1):
            x = a + (b - a) * i / n
            y = f(x)
            jump = False
            if y is not None and prev is not None and abs(y - prev[1]) > span * 0.9:
                mid = f((x + prev[0]) / 2)   # across an asymptote the middle is not between the two values
                jump = mid is None or not (min(y, prev[1]) - span * 0.1 <= mid <= max(y, prev[1]) + span * 0.1)
            if y is None or jump:
                if len(seg) > 1:
                    da.line(seg, fill=colour, width=3)
                seg = []
            if y is not None:
                yc = min(max(y, y0 - span * 2), y1 + span * 2)
                seg.append((px(x) - left, py(yc) - top))
            prev = (x, y) if y is not None else None
        if len(seg) > 1:
            da.line(seg, fill=colour, width=3)
    img.paste(area, (left, top))
    d.rectangle([left, top, right, bottom], outline=(156, 163, 175))
    for idx, (label, _) in enumerate(funcs):
        ly = top + 8 + idx * 22
        d.rectangle([left + 6, ly - 3, left + 60 + int(d.textlength(f"y = {label}", font=font)), ly + 19],
                    fill="white")
        d.line([(left + 10, ly + 8), (left + 40, ly + 8)], fill=COLOURS[idx % len(COLOURS)], width=3)
        d.text((left + 48, ly), f"y = {label}", fill=(17, 24, 39), font=font)
    return img


# ---------- the app ----------

@dataclass
class Window:
    a: float
    b: float
    y0: float | None
    y1: float | None


def window(v: dict) -> Window:
    a = number(v.get("x_from"), "x from", minimum=-MAX_RANGE, maximum=MAX_RANGE, exponent=True)
    b = number(v.get("x_to"), "x to", minimum=-MAX_RANGE, maximum=MAX_RANGE, exponent=True)
    if b <= a:
        fail("x to must be bigger than x from.")
    if b - a < 1e-6:
        fail("The x range is too narrow (at least 0.000001).")
    yt0, yt1 = str(v.get("y_from") or "").strip(), str(v.get("y_to") or "").strip()
    if bool(yt0) != bool(yt1):
        fail("Fill in both y from and y to, or leave both empty for an automatic y range.")
    y0 = y1 = None
    if yt0:
        y0 = number(yt0, "y from", minimum=-MAX_RANGE, maximum=MAX_RANGE, exponent=True)
        y1 = number(yt1, "y to", minimum=-MAX_RANGE, maximum=MAX_RANGE, exponent=True)
        if y1 - y0 < 1e-6:
            fail("y to must be bigger than y from.")
    return Window(a, b, y0, y1)


def function_lines(text: str) -> list[str]:
    lines = [ln.strip() for ln in re.split(r"[\n;]+", text or "") if ln.strip()]
    if not lines:
        fail("Type a function of x, like x^2 - 4 or sin(x).")
    if len(lines) > MAX_FUNCS:
        fail(f"Plot at most {MAX_FUNCS} functions at a time (one per line).")
    return lines


def table_xs(a: float, b: float, step_text: str) -> list[float]:
    t = str(step_text or "").strip()
    step = number(t, "Table step", positive=True) if t else nice_step(b - a, 10)
    count = math.floor((b - a) / step + 1e-9) + 1
    if count > MAX_TABLE:
        fail(f"That table step gives {count:,} rows; use a step of at least {fmt((b - a) / (MAX_TABLE - 1), 6)}.")
    # x values as k*step from a, rounded to the step's decimals so 0.1+0.2 shows as 0.3
    places = max(0, -math.floor(math.log10(step)) + 3)
    return [round(a + k * step, places) for k in range(count)]


def analyse(v: dict, out_path: Path | None = None) -> Result:
    degrees = v.get("angles", ANGLES[0]) == "Degrees"
    lines = function_lines(v.get("functions"))
    funcs = [(ln, compile_function(ln, degrees)) for ln in lines]
    w = window(v)
    xs = table_xs(w.a, w.b, v.get("step"))
    pts_list = [samples(f, w.a, w.b) for _, f in funcs]
    y0, y1 = (w.y0, w.y1) if w.y0 is not None else auto_y(funcs, pts_list)

    items: list[tuple[str, str]] = []
    xp = x_places(w.b - w.a)
    for idx, ((label, f), pts) in enumerate(zip(funcs, pts_list)):
        name = f"y = {label}" + (f" ({COLOUR_NAMES[idx]})" if len(funcs) > 1 else "")
        defined = sum(1 for _, y in pts if y is not None)
        if not defined:
            items.append((name, "no real value between those x values"))
            continue
        zs = zeros(f, pts)
        lo, hi = extreme(f, pts, 1), extreme(f, pts, -1)
        z_text = ", ".join(zero_text(zs[:12], xp)) + (f" and {len(zs) - 12} more" if len(zs) > 12 else "")
        items.append((name, f"crosses zero at x = {z_text}" if zs else "never zero in this range"))
        items.append(("  lowest point", _extreme_text(lo, xp)))
        items.append(("  highest point", _extreme_text(hi, xp)))
        if w.a <= 0 <= w.b:
            items.append(("  meets the y axis at", f"y = {fmt_y(f(0.0))}" if f(0.0) is not None else "undefined at x = 0"))
        holes = [x for x, y in pts if y is None]
        if 0 < len(holes) <= 3:
            items.append(("  gaps", "no value at x = " + ", ".join(fmt(x, xp) for x in holes)))
        elif holes:
            items.append(("  gaps", f"no real value (or too large to work with) at {100 * (len(pts) - defined) / len(pts):.0f}% "
                                    "of the x range"))

    note = ("Zeros and lowest/highest points are found numerically from 2,400 points across the range, so they "
            "are accurate to about 4 decimals; values too small for the computer (below about 1e-300) count as 0; a zero where the curve only touches the axis (like x^2 at 0) is "
            "found only if a sample lands on it. ")
    if out_path is not None:
        from smallapps_win.images import save_image
        img = draw(funcs, w.a, w.b, y0, y1)
        saved = save_image(img, out_path)
        items.append(("Picture saved", str(saved)))
        out_path = saved
        note += f"The picture shows x from {fmt(w.a, xp)} to {fmt(w.b, xp)} and y from {fmt_y(y0)} to {fmt_y(y1)}."
    rows = [[fmt(x, 12)] + [fmt_y(f(x)) for _, f in funcs] for x in xs]
    cols = ["x"] + ([f"y = {lines[0]}"] if len(funcs) == 1 else [f"y{i + 1} = {ln}" for i, ln in enumerate(lines)])
    if degrees:
        note += " Angles in degrees."
    res = Result(items=items, columns=cols, rows=rows, note=note.strip())
    res.saved = out_path   # the picture file (None when no picture was asked for)
    return res
