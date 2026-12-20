"""Matrix Solver core: exact matrix arithmetic with fractions.

Matrices are typed one row per line; numbers in a row are separated by spaces, commas or tabs (rows pasted
from Excel work). Numbers may be whole (12), decimals (0.25) or fractions (3/4). Every step uses exact
fractions, so 1/3 + 1/3 + 1/3 is exactly 1 and a determinant of 0 is really 0, never 1e-17.

Operations: A + B, A - B, A x B, k x A, transpose, determinant, inverse, rank with reduced row echelon form,
A to a whole power, and solving A x = B (unique, none or infinitely many solutions, found by Gauss-Jordan
elimination).
"""
from __future__ import annotations

import re
from decimal import Context, Decimal
from fractions import Fraction

from smallapps_win.spec import Result, fail, number

MAX_SIZE = 12           # rows and columns
MAX_ENTRY = 10 ** 12    # largest number typed in a cell
MAX_POWER = 50
OPERATIONS = ["A + B", "A - B", "A x B", "k x A", "Transpose of A", "Determinant of A", "Inverse of A",
              "Rank and reduced row echelon form of A", "Solve A x = B (B = right-hand side)", "A to the power n"]
SHOW = ["Fractions (exact)", "Decimals"]

Matrix = list[list[Fraction]]

_NUM = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)(/(\d+(\.\d*)?|\.\d+))?")


def entry(text: str, where: str) -> Fraction:
    t = text.strip().replace("\u2212", "-")
    if not _NUM.fullmatch(t):
        fail(f'"{text}" in {where} is not a number. Use numbers like 3, -2.5 or 3/4.')
    if "/" in t:
        a, b = t.split("/")
        if Fraction(b) == 0:
            fail(f'"{text}" in {where} divides by zero.')
        v = Fraction(a) / Fraction(b)
    else:
        v = Fraction(t)
    if abs(v) > MAX_ENTRY:
        fail(f"{text} in {where} is too large (at most {MAX_ENTRY:,}).")
    return v


def parse(text, name: str) -> Matrix:
    """'1 2\\n3 4' (or '1,2; 3,4' or tab separated) -> 2x2 matrix of Fractions."""
    s = str(text or "").strip()
    if not s:
        fail(f"Type matrix {name}, one row per line, e.g. 1 2 then 3 4 on the next line.")
    s = s.replace("[", " ").replace("]", " ")
    lines = [ln for ln in re.split(r"[\n;]+", s) if ln.strip()]
    if len(lines) > MAX_SIZE:
        fail(f"Matrix {name} has {len(lines)} rows. This app handles up to {MAX_SIZE} rows.")
    m: Matrix = []
    for i, ln in enumerate(lines, 1):
        cells = [c for c in re.split(r"[,\t ]+", ln.strip()) if c]
        if len(cells) > MAX_SIZE:
            fail(f"Row {i} of matrix {name} has {len(cells)} numbers. This app handles up to {MAX_SIZE} columns.")
        m.append([entry(c, f"row {i} of matrix {name}") for c in cells])
    widths = {len(r) for r in m}
    if len(widths) != 1:
        counts = ", ".join(str(len(r)) for r in m)
        fail(f"The rows of matrix {name} have different lengths ({counts} numbers). Every row needs the same count.")
    return m


def size(m: Matrix) -> str:
    return f"{len(m)} x {len(m[0])}"


def need_square(m: Matrix, what: str) -> None:
    if len(m) != len(m[0]):
        fail(f"{what} needs a square matrix, but A is {size(m)}.")


def add(a: Matrix, b: Matrix, sign: int = 1) -> Matrix:
    if (len(a), len(a[0])) != (len(b), len(b[0])):
        fail(f"A and B must be the same size to add or subtract them (A is {size(a)}, B is {size(b)}).")
    return [[x + sign * y for x, y in zip(ra, rb)] for ra, rb in zip(a, b)]


def mul(a: Matrix, b: Matrix) -> Matrix:
    if len(a[0]) != len(b):
        fail(f"A x B needs as many columns in A as rows in B (A is {size(a)}, B is {size(b)}).")
    cols = list(zip(*b))
    return [[sum((x * y for x, y in zip(r, c)), Fraction(0)) for c in cols] for r in a]


def scale(k: Fraction, a: Matrix) -> Matrix:
    return [[k * x for x in r] for r in a]


def transpose(a: Matrix) -> Matrix:
    return [list(c) for c in zip(*a)]


def identity(n: int) -> Matrix:
    return [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]


def rref(a: Matrix) -> tuple[Matrix, list[int], Fraction]:
    """Reduced row echelon form, the pivot columns, and the determinant factor of the row swaps and scalings
    (for a square matrix: det(A) = factor when the rank is full, else 0)."""
    m = [r[:] for r in a]
    rows, cols = len(m), len(m[0])
    pivots: list[int] = []
    det = Fraction(1)
    r = 0
    for c in range(cols):
        p = next((i for i in range(r, rows) if m[i][c] != 0), None)
        if p is None:
            continue
        if p != r:
            m[r], m[p] = m[p], m[r]
            det = -det
        pv = m[r][c]
        det *= pv
        m[r] = [x / pv for x in m[r]]
        for i in range(rows):
            if i != r and m[i][c] != 0:
                f = m[i][c]
                m[i] = [x - f * y for x, y in zip(m[i], m[r])]
        pivots.append(c)
        r += 1
        if r == rows:
            break
    return m, pivots, det


def determinant(a: Matrix) -> Fraction:
    need_square(a, "The determinant")
    _, piv, det = rref(a)
    return det if len(piv) == len(a) else Fraction(0)


def inverse(a: Matrix) -> Matrix:
    need_square(a, "The inverse")
    n = len(a)
    m, piv, _ = rref([r + e for r, e in zip(a, identity(n))])
    if piv[:n] != list(range(n)):
        fail("A has no inverse: its determinant is 0 (its rows depend on each other).")
    return [r[n:] for r in m]


def power(a: Matrix, n: int) -> Matrix:
    need_square(a, "A power")
    if n < 0:
        a, n = inverse(a), -n
    out, base = identity(len(a)), a
    while n:
        if n & 1:
            out = mul(out, base)
        base = mul(base, base) if n > 1 else base
        n >>= 1
    return out


def solve(a: Matrix, b: Matrix) -> dict:
    """Gauss-Jordan on [A | B]. B may have several columns (several right-hand sides).
    Returns kind ('unique', 'none', 'infinite'), the solution matrix (a particular one when infinite),
    the free variables and, when infinite, how each pivot variable depends on them."""
    if len(b) != len(a):
        fail(f"B must have as many rows as A to solve A x = B (A has {len(a)}, B has {len(b)}).")
    n = len(a[0])
    m, piv, _ = rref([ra + rb for ra, rb in zip(a, b)])
    if any(p >= n for p in piv):
        return {"kind": "none"}
    free = [j for j in range(n) if j not in piv]
    x = [[Fraction(0)] * len(b[0]) for _ in range(n)]
    deps = {}
    for i, p in enumerate(piv):
        x[p] = m[i][n:]
        deps[p] = [(j, -m[i][j]) for j in free if m[i][j] != 0]
    return {"kind": "unique" if not free else "infinite", "x": x, "free": free, "deps": deps}


# ---------- showing numbers ----------

def dec(v: Fraction, places: int = 6) -> str:
    """Up to `places` decimals (trailing zeros dropped); very large or tiny values in powers of ten.
    Uses Decimal, so 10^300-sized results never overflow."""
    if v == 0:
        return "0"
    d = Context(prec=40).divide(Decimal(v.numerator), Decimal(v.denominator))
    if abs(d) >= Decimal("1e12") or abs(d) < Decimal("1e-6"):
        return f"{d:.{places}E}".replace("E+", "e").replace("E-", "e-")
    s = f"{d:.{places}f}"
    s = s.rstrip("0").rstrip(".") if "." in s else s
    return "0" if s in ("-0", "") else s


def show(v: Fraction, mode: str) -> str:
    if mode == SHOW[1]:
        return dec(v)
    s = str(v.numerator) if v.denominator == 1 else f"{v.numerator}/{v.denominator}"
    return s if len(s) <= 24 else "~" + dec(v)


def grid(m: Matrix, mode: str) -> str:
    cells = [[show(x, mode) for x in r] for r in m]
    w = [max(len(r[j]) for r in cells) for j in range(len(cells[0]))]
    return "\n".join("[ " + "  ".join(c.rjust(w[j]) for j, c in enumerate(r)) + " ]" for r in cells)


def var(j: int, n: int = 0) -> str:
    return f"x{j + 1}"


def run(v: dict) -> Result:
    op = v.get("op") or OPERATIONS[0]
    if op not in OPERATIONS:
        fail(f"Choose an operation from the list ({op} is not one).")
    mode = v.get("show") or SHOW[0]
    if mode not in SHOW:
        fail("Choose how to show the numbers: fractions or decimals.")
    a = parse(v.get("a"), "A")
    uses_b = op in (OPERATIONS[0], OPERATIONS[1], OPERATIONS[2], OPERATIONS[8])
    b = parse(v.get("b"), "B") if uses_b else None
    items = [("Operation", op), ("Size of A", size(a))]
    if b is not None:
        items.append(("Size of B", size(b)))
    text, note = "", "Worked with exact fractions; decimals are rounded to 6 places only for display."

    if op in (OPERATIONS[0], OPERATIONS[1]):
        r = add(a, b, 1 if op == OPERATIONS[0] else -1)
        text = grid(r, mode)
    elif op == OPERATIONS[2]:
        r = mul(a, b)
        items.append(("Size of A x B", size(r)))
        text = grid(r, mode)
    elif op == OPERATIONS[3]:
        if not str(v.get("k") or "").strip():
            fail("Type the number k to multiply A by.")
        k = entry(str(v.get("k")), "k")
        r = scale(k, a)
        items.append(("k", show(k, mode)))
        text = grid(r, mode)
    elif op == OPERATIONS[4]:
        r = transpose(a)
        items.append(("Size of the transpose", size(r)))
        text = grid(r, mode)
    elif op == OPERATIONS[5]:
        d = determinant(a)
        items.append(("Determinant", show(d, mode)))
        items.append(("Invertible", "Yes" if d != 0 else "No (determinant is 0)"))
        text = f"det(A) = {show(d, SHOW[0])}" + ("" if d.denominator == 1 else f"  (about {dec(d)})")
    elif op == OPERATIONS[6]:
        inv = inverse(a)
        items.append(("Determinant", show(determinant(a), mode)))
        items.append(("Check", "A x inverse = identity" if mul(a, inv) == identity(len(a)) else "check failed"))
        text = grid(inv, mode)
    elif op == OPERATIONS[7]:
        m, piv, _ = rref(a)
        items.append(("Rank", str(len(piv))))
        items.append(("Pivot columns", ", ".join(str(p + 1) for p in piv) or "none (A is all zeros)"))
        text = grid(m, mode)
    elif op == OPERATIONS[8]:
        s = solve(a, b)
        n = len(a[0])
        if s["kind"] == "none":
            items.append(("Solutions", "None: the equations contradict each other"))
            text = "No x satisfies A x = B. Row reduction gives a row 0 = (not 0)."
        else:
            x = s["x"]
            one = len(b[0]) == 1
            if s["kind"] == "unique":
                items.append(("Solutions", "Exactly one"))
            else:
                items.append(("Solutions", f"Infinitely many ({len(s['free'])} free variable"
                                           f"{'s' if len(s['free']) != 1 else ''}: "
                                           + ", ".join(var(j, n) for j in s["free"]) + ")"))
            lines = []
            for j in range(n):
                if j in s["free"]:
                    lines.append(f"{var(j, n)} = any value (free)")
                    continue
                vals = ", ".join(show(c, mode) for c in x[j])
                rest = "".join(f" {'+' if c > 0 else '-'} {show(abs(c), mode)}*{var(f, n)}"
                               for f, c in s["deps"].get(j, []))
                lines.append(f"{var(j, n)} = {vals if one else '[' + vals + ']'}{rest}")
            if one and s["kind"] == "unique":
                for j in range(min(n, 6)):
                    items.append((var(j, n), show(x[j][0], mode)))
                check = mul(a, x) == b
                items.append(("Check", "A x = B holds exactly" if check else "check failed"))
            text = "\n".join(lines)
            if s["kind"] == "infinite":
                note = "Setting every free variable to 0 gives one particular solution. " + note
    else:  # power
        if not str(v.get("k") or "").strip():
            fail("Type the power n (a whole number) in the k or n box.")
        n = int(number(str(v.get("k")), "n (the power)", minimum=-MAX_POWER,
                       maximum=MAX_POWER, integer=True))
        r = power(a, n)
        items.append(("Power", str(n)))
        text = grid(r, mode)
    return Result(items=items, text=text, note=note)
