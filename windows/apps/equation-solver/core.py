"""Equation Solver core: linear systems and quadratic equations, typed the way they are written.

Linear system: one equation per line, e.g.  2x + 3y = 13  and  x - y = -1. Any letters can be variables
(x, y, z, a, b, x1...). Terms may sit on both sides; 3x, 3*x, 1/2 x, x/2 and -x all work. The system is
solved by Gauss-Jordan elimination with exact fractions, so the answer says whether there is exactly one
solution, none, or infinitely many (and then how the variables depend on each other).

Quadratic: one equation in one variable, e.g.  x^2 - 5x + 6 = 0  or  2x² + 3x = 5. Roots come from the
discriminant D = b² - 4ac: two real roots (exact surd form and decimals), one repeated root, or two
complex roots. The decimal roots use the numerically stable form, so tiny roots are not lost.
"""
from __future__ import annotations

import math
import re
from decimal import Context, Decimal
from fractions import Fraction

from smallapps_win.spec import Result, fail, number

MODES = ["Linear system", "Quadratic equation"]
MAX_EQUATIONS = 10
MAX_VARS = 10
MAX_COEF = 10 ** 12
MAX_LINE = 300

_NUM = r"(?:\d+(?:\.\d*)?|\.\d+)"
_TERM = re.compile(
    rf"(?P<coef>{_NUM}(?:\s*/\s*{_NUM})?)?\s*\*?\s*(?P<var>[A-Za-z](?:_?\d+)?)?"
    rf"\s*(?P<pow>(?:\^|\*\*)\s*\d+|[\u00b2\u00b9])?\s*(?:/\s*(?P<div>{_NUM}))?")


def _frac(t: str, where: str) -> Fraction:
    t = t.replace(" ", "")
    if "/" in t:
        a, b = t.split("/")
        if Fraction(b) == 0:
            fail(f"{where} divides by zero.")
        return Fraction(a) / Fraction(b)
    return Fraction(t)


def side(expr: str, where: str) -> dict:
    """'2x - 3y + 4' -> {'x': 2, 'y': -3, '': 4}; 'x^2' is stored under ('x', 2)."""
    s = expr.replace("\u2212", "-").replace("\u00d7", "*").strip()
    if not s:
        fail(f"{where} has an empty side. Write it like 2x + 3y = 13.")
    if s[0] not in "+-":
        s = "+" + s
    # split before each + or - that starts a term (not inside 2e-3 style numbers, which are not allowed anyway)
    parts = re.findall(r"[+-][^+-]*", s)
    out: dict = {}
    for part in parts:
        shown = part.strip().lstrip("+").strip()
        sign = -1 if part[0] == "-" else 1
        body = re.sub(rf"^\(\s*({_NUM}\s*/\s*{_NUM})\s*\)", r"\1", part[1:].strip())   # (1/2)x
        if "(" in body or ")" in body:
            fail(f'"{shown}" in {where} has brackets. Multiply them out first, e.g. 2(x + 1) as 2x + 2.')
        m = _TERM.fullmatch(body)
        if not body or not m or not (m["coef"] or m["var"]):
            fail(f'"{shown}" in {where} is not a term this app understands. '
                 "Use terms like 3x, -y, 1/2 z, x/4 or 7 (no brackets around sums, no x*y).")
        coef = _frac(m["coef"], where) if m["coef"] else Fraction(1)
        if m["div"]:
            d = Fraction(m["div"])
            if d == 0:
                fail(f"{where} divides by zero.")
            coef /= d
        if abs(coef) > MAX_COEF:
            fail(f"A number in {where} is too large (at most {MAX_COEF:,}).")
        p = 1
        if m["pow"]:
            if not m["var"]:
                fail(f'"{shown}" in {where}: a power needs a letter, like x^2.')
            p = 2 if m["pow"] == "\u00b2" else 1 if m["pow"] == "\u00b9" else int(re.sub(r"\D", "", m["pow"]))
        k = "" if not m["var"] else (m["var"] if p == 1 else (m["var"], p))
        if p == 0:
            k = ""
        out[k] = out.get(k, Fraction(0)) + sign * coef
    return out


def equation(line: str, n: int) -> dict:
    """'2x + 3 = y' -> left minus right: {'x': 2, 'y': -1, '': 3} meaning 2x - y + 3 = 0."""
    where = f"equation {n}"
    if len(line) > MAX_LINE:
        fail(f"Equation {n} is too long (at most {MAX_LINE} characters).")
    if line.count("=") != 1:
        fail(f'Equation {n} "{line.strip()}" needs exactly one = sign.')
    left, right = line.split("=")
    lhs, rhs = side(left, where), side(right, where)
    for k, c in rhs.items():
        lhs[k] = lhs.get(k, Fraction(0)) - c
    return lhs


# ---------- showing numbers ----------

def dec(v, places: int) -> str:
    if v == 0:
        return "0"
    if isinstance(v, Fraction):
        d = Context(prec=40).divide(Decimal(v.numerator), Decimal(v.denominator))
    elif isinstance(v, Decimal):
        d = v
    else:
        d = Decimal(repr(v))
    if abs(d) >= Decimal("1e12") or abs(d) < Decimal(10) ** -places / 2:
        s = f"{d:.{max(places, 1)}E}".replace("E+", "e").replace("E-", "e-")
        return s
    s = f"{d:.{places}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def exact(v: Fraction) -> str:
    return str(v.numerator) if v.denominator == 1 else f"{v.numerator}/{v.denominator}"


# ---------- linear systems ----------

def solve_linear(lines: list[str]) -> dict:
    eqs = [equation(ln, i) for i, ln in enumerate(lines, 1)]
    names: list[str] = []
    for i, e in enumerate(eqs, 1):
        for k in e:
            if isinstance(k, tuple):
                fail(f"Equation {i} has {k[0]}^{k[1]}, so the system is not linear. "
                     "Choose Quadratic equation for one equation with x^2.")
            if k and k not in names:
                names.append(k)
    if not names:
        fail("There is no letter in the equations, so there is nothing to solve for.")
    if len(names) > MAX_VARS:
        fail(f"The equations use {len(names)} letters. This app solves up to {MAX_VARS} unknowns.")
    rows = [[e.get(x, Fraction(0)) for x in names] + [-e.get("", Fraction(0))] for e in eqs]
    m = [r[:] for r in rows]
    n = len(names)
    piv, r = [], 0
    for c in range(n):
        p = next((i for i in range(r, len(m)) if m[i][c] != 0), None)
        if p is None:
            continue
        m[r], m[p] = m[p], m[r]
        pv = m[r][c]
        m[r] = [x / pv for x in m[r]]
        for i in range(len(m)):
            if i != r and m[i][c] != 0:
                f = m[i][c]
                m[i] = [x - f * y for x, y in zip(m[i], m[r])]
        piv.append(c)
        r += 1
    bad = next((i for i in range(r, len(m)) if m[i][n] != 0), None)
    if bad is not None:
        return {"kind": "none", "names": names}
    free = [j for j in range(n) if j not in piv]
    vals, deps = {}, {}
    for i, c in enumerate(piv):
        vals[names[c]] = m[i][n]
        deps[names[c]] = [(names[j], -m[i][j]) for j in free if m[i][j] != 0]
    return {"kind": "unique" if not free else "infinite", "names": names, "vals": vals, "deps": deps,
            "free": [names[j] for j in free], "eqs": eqs}


# ---------- quadratics ----------

def _square_part(n: int) -> tuple[int, int]:
    """n = k^2 * m with m square-free: returns (k, m). For n up to 10^30 or so; beyond that, k = 1."""
    k, m = 1, n
    f = 2
    while f * f <= m and f < 1_000_000:
        while m % (f * f) == 0:
            m //= f * f
            k *= f
        f += 1
    return k, m


def surd_roots(a: Fraction, b: Fraction, c: Fraction, x: str) -> str:
    """Exact roots as (-B ± k√m)/(2A) with whole numbers, reduced."""
    lcm = math.lcm(a.denominator, b.denominator, c.denominator)
    A, B, C = int(a * lcm), int(b * lcm), int(c * lcm)
    D = B * B - 4 * A * C
    k, m = _square_part(abs(D))
    den = 2 * A
    g = math.gcd(math.gcd(B, k), den)
    B, k, den = B // g, k // g, den // g
    if den < 0:
        B, den = -B, -den
    i = "i" if D < 0 else ""
    root = f"\u221a{m}" if m != 1 else ""
    kk = "" if k == 1 and (root or i) else str(k)
    pm = f"{kk}{i}{root}"
    head = f"{-B} \u00b1 {pm}" if B else f"\u00b1{pm}"
    return f"{x} = ({head}) / {den}" if den != 1 else f"{x} = {head}"


def solve_quadratic(line: str, places: int) -> dict:
    e = equation(line, 1)
    letters = {k if isinstance(k, str) else k[0] for k in e if k}
    if len(letters) > 1:
        fail(f"A quadratic has one unknown, but this equation uses {', '.join(sorted(letters))}. "
             "Choose Linear system for several unknowns.")
    if not letters:
        fail("There is no letter in the equation, so there is nothing to solve for.")
    x = letters.pop()
    for k in e:
        if isinstance(k, tuple) and k[1] > 2:
            fail(f"The equation has {x}^{k[1]}. This app solves equations up to {x}^2 (quadratics).")
    a = e.get((x, 2), Fraction(0))
    b = e.get(x, Fraction(0))
    c = e.get("", Fraction(0))
    out = {"x": x, "a": a, "b": b, "c": c}
    if a == 0:
        if b == 0:
            out["kind"] = "all" if c == 0 else "none"
        else:
            out["kind"] = "linear"
            out["roots"] = [-c / b]
        return out
    D = b * b - 4 * a * c
    out["D"] = D
    sq = None
    if D >= 0:
        rn, rd = math.isqrt(D.numerator), math.isqrt(D.denominator)
        if rn * rn == D.numerator and rd * rd == D.denominator:
            sq = Fraction(rn, rd)
    if D > 0:
        out["kind"] = "two real"
        if sq is not None:
            out["roots"] = sorted([(-b - sq) / (2 * a), (-b + sq) / (2 * a)])
        else:
            dd = Context(prec=50).sqrt(Context(prec=50).divide(Decimal(D.numerator), Decimal(D.denominator)))
            bd = Context(prec=50).divide(Decimal(b.numerator), Decimal(b.denominator))
            ad = Context(prec=50).divide(Decimal(a.numerator), Decimal(a.denominator))
            cd = Context(prec=50).divide(Decimal(c.numerator), Decimal(c.denominator))
            q = -(bd + (dd if bd >= 0 else -dd)) / 2      # stable: no cancellation between -b and sqrt(D)
            out["roots_dec"] = sorted([q / ad, cd / q])
    elif D == 0:
        out["kind"] = "one repeated"
        out["roots"] = [-b / (2 * a)]
    else:
        out["kind"] = "two complex"
        re_ = -b / (2 * a)
        ctx = Context(prec=50)
        two_a = abs(2 * a)
        im = ctx.divide(ctx.sqrt(ctx.divide(Decimal(-D.numerator), Decimal(D.denominator))),
                        ctx.divide(Decimal(two_a.numerator), Decimal(two_a.denominator)))
        out["re"], out["im"] = re_, im
    out["vertex"] = (-b / (2 * a), c - b * b / (4 * a))
    return out


def poly(a, b, c, x) -> str:
    parts = []
    for coef, t in ((a, f"{x}\u00b2"), (b, x), (c, "")):
        if coef == 0:
            continue
        mag = abs(coef)
        s = exact(mag)
        body = (t if (mag == 1 and t) else (f"({s}){t}" if "/" in s and t else s + t))
        parts.append(("- " if coef < 0 else "+ ") + body)
    txt = " ".join(parts) or "0"
    txt = txt[2:] if txt.startswith("+ ") else "-" + txt[2:] if txt.startswith("- ") else txt
    return txt + " = 0"


def run(v: dict) -> Result:
    mode = v.get("mode") or MODES[0]
    if mode not in MODES:
        fail("Choose Linear system or Quadratic equation.")
    places = int(number(str(v.get("places") or "6"), "Decimal places", minimum=0, maximum=12, integer=True))
    lines = [ln.strip() for ln in str(v.get("equations") or "").replace(";", "\n").splitlines() if ln.strip()]
    if not lines:
        fail("Type the equations, one per line, e.g. 2x + 3y = 13 then x - y = -1.")
    if mode == MODES[0]:
        if len(lines) > MAX_EQUATIONS:
            fail(f"There are {len(lines)} equations. This app solves up to {MAX_EQUATIONS} at once.")
        s = solve_linear(lines)
        names = s["names"]
        items = [("Unknowns", ", ".join(names)), ("Equations", str(len(lines)))]
        if s["kind"] == "none":
            items.insert(0, ("Solutions", "None: the equations contradict each other"))
            return Result(items=items, text="Eliminating the unknowns leads to 0 = a non-zero number, so no values "
                                            "satisfy every equation together (for example, parallel lines).")
        rows = []
        if s["kind"] == "unique":
            items.insert(0, ("Solutions", "Exactly one"))
            for x in names:
                items.append((x, dec(s["vals"][x], places)))
                rows.append([x, exact(s["vals"][x]), dec(s["vals"][x], places)])
            ok = all(sum(e.get(x, 0) * s["vals"][x] for x in names) + e.get("", 0) == 0 for e in s["eqs"])
            items.append(("Check", "Every equation holds exactly" if ok else "check failed"))
            return Result(items=items, columns=["Unknown", "Exact value", "Decimal"], rows=rows)
        items.insert(0, ("Solutions", f"Infinitely many ({', '.join(s['free'])} can be anything)"))
        for x in names:
            if x in s["free"]:
                rows.append([x, "any value", ""])
                continue
            rest = "".join(f" {'+' if c > 0 else '-'} " + (f"({exact(abs(c))}){y}" if abs(c).denominator != 1 else
                                                           f"{exact(abs(c))}{y}") if abs(c) != 1 else
                           f" {'+' if c > 0 else '-'} {y}" for y, c in s["deps"][x])
            rows.append([x, f"{exact(s['vals'][x])}{rest}", dec(s["vals"][x], places) + " when the free ones are 0"])
        return Result(items=items, columns=["Unknown", "Value", "Decimal"], rows=rows,
                      note="There are fewer independent equations than unknowns.")
    # quadratic
    if len(lines) > 1:
        fail("For a quadratic, type one equation, e.g. x^2 - 5x + 6 = 0.")
    q = solve_quadratic(lines[0], places)
    x, a, b, c = q["x"], q["a"], q["b"], q["c"]
    items = [("Equation", poly(a, b, c, x))]
    if q["kind"] == "all":
        items.insert(0, ("Roots", f"Every {x} works (the equation is 0 = 0)"))
        return Result(items=items, text="Both sides are the same for every value.")
    if q["kind"] == "none":
        items.insert(0, ("Roots", "None (the equation says a non-zero number equals 0)"))
        return Result(items=items, text="There is no letter left after simplifying, and the sides differ.")
    if q["kind"] == "linear":
        r = q["roots"][0]
        items.insert(0, ("Root", f"{x} = {dec(r, places)}"))
        items.append(("Note", f"There is no {x}\u00b2 term, so this is a linear equation with one root"))
        return Result(items=items, columns=["Root", "Exact", "Decimal"], rows=[[f"{x}", exact(r), dec(r, places)]])
    items += [("a, b, c", f"{exact(a)}, {exact(b)}, {exact(c)}"), ("Discriminant D = b\u00b2 - 4ac", exact(q["D"]))]
    rows = []
    if q["kind"] == "two complex":
        re_, im = q["re"], q["im"]
        items.insert(0, ("Roots", f"Two complex roots: {x} = {dec(re_, places)} \u00b1 {dec(im, places)}i"))
        rows = [[f"{x}1", surd_roots(a, b, c, x).split(" = ")[1].replace("\u00b1", "+", 1), f"{dec(re_, places)} + {dec(im, places)}i"],
                [f"{x}2", surd_roots(a, b, c, x).split(" = ")[1].replace("\u00b1", "-", 1), f"{dec(re_, places)} - {dec(im, places)}i"]]
        note = "D is negative, so there are no real roots: the parabola does not cross the x-axis."
    elif "roots" in q:
        rs = q["roots"]
        if len(rs) == 1:
            items.insert(0, ("Roots", f"One repeated root: {x} = {dec(rs[0], places)}"))
            rows = [[f"{x} (twice)", exact(rs[0]), dec(rs[0], places)]]
            note = "D = 0: the parabola touches the x-axis at one point."
        else:
            items.insert(0, ("Roots", f"{x} = {dec(rs[0], places)} and {x} = {dec(rs[1], places)}"))
            rows = [[f"{x}1", exact(rs[0]), dec(rs[0], places)], [f"{x}2", exact(rs[1]), dec(rs[1], places)]]
            note = "D is a perfect square, so the roots are exact fractions."
            items.append(("Factored", _factored(a, rs, x)))
    else:
        r1, r2 = q["roots_dec"]
        items.insert(0, ("Roots", f"{x} = {dec(r1, places)} and {x} = {dec(r2, places)}"))
        exact_txt = surd_roots(a, b, c, x).split(" = ")[1]
        rows = [[f"{x}1", exact_txt.replace("\u00b1", "-", 1), dec(r1, places)],
                [f"{x}2", exact_txt.replace("\u00b1", "+", 1).lstrip("+"), dec(r2, places)]]
        note = "D is positive but not a perfect square, so the exact roots contain a square root."
    hx, hy = q["vertex"]
    items += [("Sum of roots (-b/a)", dec(-b / a, places)), ("Product of roots (c/a)", dec(c / a, places)),
              ("Vertex of the parabola", f"({dec(hx, places)}, {dec(hy, places)})")]
    return Result(items=items, columns=["Root", "Exact", "Decimal"], rows=rows, note=note)


def _factored(a: Fraction, rs: list[Fraction], x: str) -> str:
    def f(r):
        if r == 0:
            return x
        return f"({x} {'-' if r > 0 else '+'} {exact(abs(r))})"
    lead = "" if a == 1 else "-" if a == -1 else exact(a)
    rs = sorted(rs, key=lambda r: r != 0)   # x(x + 3), not (x + 3)x
    return f"{lead}{f(rs[0])}{f(rs[1])} = 0"
