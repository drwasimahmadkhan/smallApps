"""Unit Circle Trainer core: practise the exact sine, cosine and tangent of the unit-circle angles.

The 16 angles are the multiples of 30 and 45 degrees from 0 to 330 (0, pi/6, pi/4 ... 11pi/6). Every value is
worked out from the five reference angles (0, 30, 45, 60, 90 degrees: sin = 0, 1/2, sqrt2/2, sqrt3/2, 1) and the
quadrant signs (ASTC: All positive in quadrant I, Sine in II, Tangent in III, Cosine in IV), as in any
trigonometry textbook; tan = sin/cos, and sec, csc and cot are 1/cos, 1/sin and 1/tan. Values are kept exactly
as  sign * p * sqrt(r) / q  with r = 1, 2 or 3, so "sqrt3/3" and "1/sqrt3" are the same answer.

A quiz is made from a quiz number (the same number always gives the same questions, so a class can share one),
the answers are typed one per line and marked. Answers are read by a small parser, never evaluated as code:
1/2, -1/2, sqrt(3)/2, root3/2, 2/sqrt3, the symbol forms and "undefined" are understood; a decimal is accepted
when it is within 0.005 of the exact value (and marked as such, since exact form is what exams ask for).
"""
from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass
from fractions import Fraction

from smallapps_win.spec import Result, fail, number

NEW, CHECK, TABLE, EXPLAIN = "New quiz", "Check my answers", "Reference table", "Explain one angle"
ACTIONS = [NEW, CHECK, TABLE, EXPLAIN]
SC, SCT, ALL6 = "sin and cos", "sin, cos and tan", "all six (also sec, csc, cot)"
FUNC_SETS = {SC: ["sin", "cos"], SCT: ["sin", "cos", "tan"], ALL6: ["sin", "cos", "tan", "sec", "csc", "cot"]}
DEG, RAD, MIXED = "Degrees", "Radians", "Both, mixed"
FORMS = [DEG, RAD, MIXED]
ANGLES = sorted({*range(0, 360, 30), *range(45, 360, 90)})      # 16 angles
MAX_QUESTIONS = 48
DECIMAL_TOLERANCE = 0.005
SQRT = "\u221a"
PI = "\u03c0"


@dataclass(frozen=True)
class Exact:
    """sign * p * sqrt(r) / q, or undefined."""
    sign: int = 1
    p: int = 0
    r: int = 1
    q: int = 1
    undefined: bool = False

    @staticmethod
    def make(sign: int, p: int, r: int, q: int) -> "Exact":
        if p == 0:
            return Exact(1, 0, 1, 1)
        g = math.gcd(p, q)
        return Exact(sign, p // g, r, q // g)

    def value(self) -> float:
        return math.nan if self.undefined else self.sign * self.p * math.sqrt(self.r) / self.q

    def reciprocal(self) -> "Exact":
        if self.undefined:
            return Exact(1, 0, 1, 1)            # 1/undefined is taken as 0 (e.g. cot 90 = cos/sin = 0)
        if self.p == 0:
            return Exact(undefined=True)
        # 1 / (p*sqrt(r)/q) = q*sqrt(r) / (p*r)
        return Exact.make(self.sign, self.q, self.r, self.p * self.r)

    def __str__(self) -> str:
        if self.undefined:
            return "undefined"
        if self.p == 0:
            return "0"
        root = "" if self.r == 1 else f"{SQRT}{self.r}"
        top = (str(self.p) if self.p != 1 or not root else "") + root
        return ("-" if self.sign < 0 else "") + top + (f"/{self.q}" if self.q != 1 else "")


HALF, R2, R3, ONE, ZERO = Exact(1, 1, 1, 2), Exact(1, 1, 2, 2), Exact(1, 1, 3, 2), Exact(1, 1, 1, 1), Exact()
REF_SIN = {0: ZERO, 30: HALF, 45: R2, 60: R3, 90: ONE}


def quadrant_of(deg: int) -> tuple[int, int]:
    """(quadrant 1-4, or 0 on an axis; reference angle in degrees) for 0 <= deg < 360."""
    if deg % 90 == 0:
        return 0, 0 if deg % 180 == 0 else 90
    q = deg // 90 + 1
    ref = {1: deg, 2: 180 - deg, 3: deg - 180, 4: 360 - deg}[q]
    return q, ref


def _signed(e: Exact, s: int) -> Exact:
    return e if e.p == 0 or s > 0 else Exact(-e.sign, e.p, e.r, e.q)


def sin_cos(deg: int) -> tuple[Exact, Exact]:
    d = deg % 360
    if d % 90 == 0:
        return {0: (ZERO, ONE), 90: (ONE, ZERO), 180: (ZERO, Exact(-1, 1, 1, 1)), 270: (Exact(-1, 1, 1, 1), ZERO)}[d]
    q, ref = quadrant_of(d)
    s_sign = 1 if q in (1, 2) else -1
    c_sign = 1 if q in (1, 4) else -1
    return _signed(REF_SIN[ref], s_sign), _signed(REF_SIN[90 - ref], c_sign)


def divide(a: Exact, b: Exact) -> Exact:
    """a / b for two values with the same or no square root (all that the unit circle needs)."""
    if b.p == 0:
        return Exact(undefined=True)
    if a.p == 0:
        return ZERO
    sign = a.sign * b.sign
    # (pa*sqrt(ra)/qa) / (pb*sqrt(rb)/qb) = pa*qb*sqrt(ra*rb) / (qa*pb*rb)
    rr = a.r * b.r
    p, q = a.p * b.q, a.q * b.p * b.r
    for k in (2, 3):
        if rr % (k * k) == 0:
            rr //= k * k
            p *= k
    return Exact.make(sign, p, rr, q)


def value(func: str, deg: int) -> Exact:
    s, c = sin_cos(deg)
    if func == "sin":
        return s
    if func == "cos":
        return c
    if func == "tan":
        return divide(s, c)
    if func == "csc":
        return s.reciprocal()
    if func == "sec":
        return c.reciprocal()
    if func == "cot":
        return divide(c, s)
    raise ValueError(func)


def radians(deg: int) -> str:
    f = Fraction(deg, 180)
    if f == 0:
        return "0"
    n = {1: "", -1: "-"}.get(f.numerator, str(f.numerator))
    return f"{n}{PI}" + (f"/{f.denominator}" if f.denominator != 1 else "")


# ---------- reading an answer ----------

_UNDEF = {"undefined", "undef", "und", "none", "notdefined", "infinity", "inf", "\u221e", "n/a", "na", "dne"}
_TERM = r"(?:(\d{1,9}(?:\.\d{1,9})?|\.\d{1,9})?(?:\u221a(\d{1,9}))?)"


def read_answer(text: str) -> tuple[str, float | None]:
    """('exact' | 'decimal' | 'undefined' | 'unreadable' | 'blank', value)."""
    t = str(text or "").strip().lower()
    t = re.sub(r"^\s*\d{1,2}\s*[.)]\s+", "", t)              # "3. sqrt3/2" or "3) ..." numbering
    if not t:
        return "blank", None
    t = t.replace("\u2212", "-").replace("\u2013", "-").replace("\u00bd", "1/2").replace(" ", "")
    if len(t) > 40:
        return "unreadable", None
    if t in _UNDEF:
        return "undefined", None
    t = re.sub(r"(?:sqrt|root|rt)\(?(\d+)\)?", SQRT + r"\1", t)
    t = re.sub(r"\u221a\((\d+)\)", SQRT + r"\1", t)
    t = t.replace("(", "").replace(")", "")
    m = re.fullmatch(r"([+-]?)" + _TERM + r"(?:/" + _TERM + r")?", t)
    if not m or not (m.group(2) or m.group(3)):
        return "unreadable", None
    sign = -1.0 if m.group(1) == "-" else 1.0
    num = (float(m.group(2)) if m.group(2) else 1.0) * (math.sqrt(int(m.group(3))) if m.group(3) else 1.0)
    has_den = "/" in t
    if has_den:
        if not (m.group(4) or m.group(5)):
            return "unreadable", None
        den = (float(m.group(4)) if m.group(4) else 1.0) * (math.sqrt(int(m.group(5))) if m.group(5) else 1.0)
        if den == 0:
            return "unreadable", None
        num /= den
    kind = "decimal" if "." in t and not has_den and not m.group(3) else "exact"
    return kind, sign * num


def mark(answer: str, want: Exact) -> tuple[bool, str]:
    kind, x = read_answer(answer)
    if kind == "blank":
        return False, "no answer"
    if kind == "unreadable":
        return False, "could not read it"
    if want.undefined or kind == "undefined":
        return (want.undefined and kind == "undefined"), ("right" if want.undefined and kind == "undefined" else "wrong")
    if kind == "decimal":
        ok = abs(x - want.value()) <= DECIMAL_TOLERANCE
        return ok, "right (as a decimal)" if ok else "wrong"
    ok = abs(x - want.value()) < 1e-9
    return ok, "right" if ok else "wrong"


# ---------- quizzes ----------

def settings(v: dict) -> tuple[int, int, list[str], str]:
    seed = int(number(v.get("quiz"), "Quiz number", minimum=1, maximum=999_999, integer=True))
    count = int(number(v.get("count"), "Number of questions", minimum=1, maximum=MAX_QUESTIONS, integer=True))
    funcs = v.get("funcs") or SCT
    if funcs not in FUNC_SETS:
        fail("Choose which functions to practise.")
    form = v.get("form") or DEG
    if form not in FORMS:
        fail("Choose degrees, radians or both.")
    return seed, count, FUNC_SETS[funcs], form


def questions(seed: int, count: int, funcs: list[str], form: str) -> list[tuple[str, int, str]]:
    """[(function, degrees, how the angle is written)] - the same settings always give the same quiz."""
    rng = random.Random(f"unit-circle {seed} {count} {','.join(funcs)} {form}")
    pool = [(f, d) for f in funcs for d in ANGLES]
    picks = rng.sample(pool, min(count, len(pool)))
    out = []
    for i, (f, d) in enumerate(picks):
        use_rad = form == RAD or (form == MIXED and rng.random() < 0.5)
        out.append((f, d, radians(d) if use_rad else f"{d}\u00b0"))
    return out


def answer_lines(text: str, n: int) -> list[str]:
    lines = str(text or "").replace("\r\n", "\n").split("\n")
    while lines and not lines[-1].strip():
        lines.pop()
    if len(lines) > n:
        fail(f"There are {len(lines)} answer lines but only {n} questions. Put one answer on each line, in order.")
    return lines + [""] * (n - len(lines))


def check(v: dict) -> Result:
    seed, count, funcs, form = settings(v)
    qs = questions(seed, count, funcs, form)
    answers = answer_lines(v.get("answers"), len(qs))
    if not any(a.strip() for a in answers):
        fail("Type your answers in the Answers box, one per line in the order of the questions.")
    rows, right, missed = [], 0, {}
    for i, ((f, d, shown), a) in enumerate(zip(qs, answers), 1):
        want = value(f, d)
        ok, how = mark(a, want)
        right += ok
        if not ok:
            missed[f] = missed.get(f, 0) + 1
        rows.append([i, f"{f} {shown}", a.strip() or "-", str(want), how])
    pct = round(100 * right / len(qs))
    worst = max(missed.items(), key=lambda kv: (kv[1], kv[0]))[0] if missed else None
    return Result(items=[("Score", f"{right} of {len(qs)}"), ("Percent", f"{pct}%"),
                         ("Practise most", f"{worst} ({missed[worst]} wrong)" if worst else "nothing - all right"),
                         ("Quiz", f"number {seed}, {len(qs)} questions")],
                  columns=["#", "Question", "Your answer", "Exact value", "Result"], rows=rows,
                  note="Remember ASTC: in quadrant I all are positive, in II only sin (and csc), in III only tan "
                       "(and cot), in IV only cos (and sec). Change the quiz number for new questions.")


def new_quiz(v: dict) -> Result:
    seed, count, funcs, form = settings(v)
    qs = questions(seed, count, funcs, form)
    text = "\n".join(f"{i}. {f} {shown} = ?" for i, (f, d, shown) in enumerate(qs, 1)) + "\n"
    return Result(items=[("Quiz", f"number {seed}"), ("Questions", str(len(qs))),
                         ("Functions", ", ".join(funcs)), ("Angles in", form.lower())],
                  text=text, columns=["#", "Question"], rows=[[i, f"{f} {shown}"] for i, (f, _, shown) in enumerate(qs, 1)],
                  note="Type the answers in the Answers box, one per line in this order (like 1/2, -sqrt3/2, "
                       "undefined), then choose Check my answers with the same quiz number and settings."
                       + (f" Only {len(qs)} different questions exist for these functions." if len(qs) < count else ""))


def table(v: dict) -> Result:
    funcs = FUNC_SETS.get(v.get("funcs") or SCT) or fail("Choose which functions to practise.")
    rows = []
    for d in ANGLES:
        q, ref = quadrant_of(d)
        rows.append([f"{d}\u00b0", radians(d), f"Q{q}" if q else "axis", f"{ref}\u00b0" if q else "-"] +
                    [str(value(f, d)) for f in funcs])
    return Result(items=[("Angles", str(len(ANGLES))), ("Functions", ", ".join(funcs)),
                         ("Learn first", "sin 30 = 1/2, sin 45 = \u221a2/2, sin 60 = \u221a3/2"),
                         ("Then", "cos is sin of 90 minus the angle; tan = sin / cos; signs by ASTC")],
                  columns=["Degrees", "Radians", "Quadrant", "Reference"] + funcs, rows=rows,
                  note="\u221a3/3 is the same as 1/\u221a3 and \u221a2/2 the same as 1/\u221a2.")


def parse_angle(value) -> tuple[float, str]:
    """Degrees from '210', '-30', '390', '7pi/6', '7\u03c0/6', '-pi/4' or '1.2 rad'."""
    t = str(value or "").strip().lower().replace(" ", "").replace("\u2212", "-").replace("\u00b0", "")
    if not t:
        fail("Type an angle, such as 210 or 7pi/6.")
    t = t.replace(PI, "pi")
    m = re.fullmatch(r"([+-]?)(\d*)\*?pi(?:/(\d+))?", t)
    if m:
        n = int(m.group(2)) if m.group(2) else 1
        den = int(m.group(3)) if m.group(3) else 1
        if den == 0 or n > 10_000 or den > 10_000:
            fail(f"\"{value}\" is not an angle I can read. Write it like 7pi/6.")
        deg = (-1 if m.group(1) == "-" else 1) * 180 * n / den
        return deg, "radians"
    if t.endswith("rad"):
        r = number(t[:-3], "Angle (radians)", minimum=-20_000, maximum=20_000)
        return math.degrees(r), "radians"
    return number(t, "Angle (degrees)", minimum=-1_000_000, maximum=1_000_000), "degrees"


def show_deg(x: float) -> str:
    """1000000 -> '1,000,000'; 179.99984796 -> '179.999848' (never rounded up to a different angle)."""
    return f"{int(x):,}" if x == int(x) else f"{x:,.6f}".rstrip("0").rstrip(".")


def explain(v: dict) -> Result:
    deg, how = parse_angle(v.get("angle"))
    deg = deg + 0.0 if deg else 0.0          # no "-0"
    norm = deg % 360
    if abs(norm - round(norm)) < 1e-9:
        norm = float(round(norm) % 360)
    whole = norm == int(norm)
    d = int(norm) if whole else None
    items = [("Angle", f"{show_deg(deg)}\u00b0" + (f" = {radians(int(deg))}" if deg == int(deg) and int(deg) % 15 == 0 else "")),
             ("Same position as", f"{show_deg(norm)}\u00b0" + (" (one full turn is 360\u00b0)" if norm != deg else ""))]
    funcs = ["sin", "cos", "tan", "sec", "csc", "cot"]
    if whole and d in ANGLES:
        q, ref = quadrant_of(d)
        signs = {1: "all positive", 2: "sin and csc positive", 3: "tan and cot positive", 4: "cos and sec positive"}
        items += [("Where", f"quadrant {q} ({signs[q]})" if q else "on an axis"),
                  ("Reference angle", f"{ref}\u00b0" if q else "-")]
        rows = [[f, str(value(f, d)), "undefined" if value(f, d).undefined else f"{value(f, d).value():.6f}"]
                for f in funcs]
        note = "Exact values from the reference angle, with the sign of the quadrant (ASTC)."
    else:
        r = math.radians(norm)
        s, c = math.sin(r), math.cos(r)
        def dec(x):
            return "undefined" if x is None else f"{x:.6f}"
        vals = {"sin": s, "cos": c, "tan": None if abs(c) < 1e-12 else s / c, "sec": None if abs(c) < 1e-12 else 1 / c,
                "csc": None if abs(s) < 1e-12 else 1 / s, "cot": None if abs(s) < 1e-12 else c / s}
        q = 0 if norm % 90 == 0 else int(norm // 90) + 1
        items.append(("Where", f"quadrant {q}" if q else "on an axis"))
        rows = [[f, "-", dec(vals[f])] for f in funcs]
        note = "Not one of the 16 unit-circle angles, so there is no simple exact value: decimals to 6 places."
    return Result(items=items, columns=["Function", "Exact", "Decimal"], rows=rows, note=note)


def run(v: dict) -> Result:
    action = v.get("action") or NEW
    if action == NEW:
        return new_quiz(v)
    if action == CHECK:
        return check(v)
    if action == TABLE:
        return table(v)
    if action == EXPLAIN:
        return explain(v)
    fail("Choose what to do.")
