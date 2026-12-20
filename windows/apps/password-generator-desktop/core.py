"""Password Generator core: random passwords from chosen character sets, using the operating system's secure
random source, with every chosen set guaranteed and an exact strength figure."""
from __future__ import annotations

import math
import secrets
from itertools import combinations

from smallapps_win.spec import fail

LOWER = "abcdefghijklmnopqrstuvwxyz"
UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
DIGITS = "0123456789"
DEFAULT_SYMBOLS = "!@#$%^&*()-_=+[]{};:,.?/"
LOOKALIKES = set("0O1lI|`'\"")  # easy to misread when typed from paper or a phone screen
MIN_LENGTH, MAX_LENGTH, MAX_COUNT = 4, 128, 100
GUESSES_PER_SECOND = 1e11  # a strong offline cracking rig against a fast hash (an assumption, shown in the note)


def build_sets(lower: bool, upper: bool, digits: bool, symbols: bool, symbol_chars: str = DEFAULT_SYMBOLS,
               avoid_lookalikes: bool = False, exclude: str = "") -> list[str]:
    """The chosen character sets, each without excluded characters. Every set must keep at least one character."""
    sym = "".join(dict.fromkeys(c for c in (symbol_chars or "") if not c.isspace()))
    if symbols:
        if not sym:
            fail("Type the symbols to use, or untick Symbols.")
        bad = [c for c in sym if c.isalnum() or not c.isprintable() or ord(c) > 126]
        if bad:
            fail(f"Symbols may only be punctuation marks you can type on an English keyboard (not {bad[0]!r}).")
    chosen = [(n, s) for n, s, on in (("lower-case letters", LOWER, lower), ("capital letters", UPPER, upper),
                                      ("digits", DIGITS, digits), ("symbols", sym, symbols)) if on]
    if not chosen:
        fail("Tick at least one kind of character.")
    drop = set(exclude or "") | (LOOKALIKES if avoid_lookalikes else set())
    sets = []
    for name, s in chosen:
        kept = "".join(c for c in s if c not in drop)
        if not kept:
            fail(f"Every one of the {name} is excluded. Untick it or exclude fewer characters.")
        sets.append(kept)
    return sets


def valid_count(sizes: list[int], length: int) -> int:
    """How many passwords of this length use at least one character from every set (inclusion-exclusion).

    Example: lower-case (26) and digits (10), length 2: 36^2 - 26^2 - 10^2 = 520."""
    total = 0
    for k in range(len(sizes) + 1):
        for left_out in combinations(sizes, k):
            total += (-1) ** k * (sum(sizes) - sum(left_out)) ** length
    return total


def entropy_bits(sets: list[str], length: int) -> float:
    n = valid_count([len(s) for s in sets], length)
    return math.log2(n) if n > 0 else 0.0


def strength(bits: float) -> str:
    if bits < 40:
        return "Weak"
    if bits < 60:
        return "Fair"
    if bits < 80:
        return "Strong"
    return "Very strong"


def crack_time(bits: float, rate: float = GUESSES_PER_SECOND) -> str:
    """Average time to guess (half the possibilities) at `rate` guesses a second, in plain words."""
    if bits > 200:
        return "more than a billion years"
    seconds = 2 ** (bits - 1) / rate
    for unit, size in (("years", 365.25 * 86400), ("days", 86400), ("hours", 3600), ("minutes", 60)):
        if seconds >= size:
            n = seconds / size
            if unit == "years" and n >= 1e9:
                return "more than a billion years"
            return f"about {n:,.0f} {unit}" if n >= 10 else f"about {n:.1f} {unit}"
    return "less than a minute" if seconds >= 1 else "less than a second"


def generate(length: int, sets: list[str], rng=None) -> str:
    """One password with at least one character from every set; each such password is equally likely
    (draws that miss a set are thrown away and drawn again, which keeps the choice uniform)."""
    if length < len(sets):
        fail(f"A password of {length} characters cannot hold all {len(sets)} kinds of character. Make it longer.")
    rng = rng or secrets.SystemRandom()
    pool = "".join(sets)
    for _ in range(1_000_000):
        pw = "".join(rng.choice(pool) for _ in range(length))
        if all(any(c in s for c in pw) for s in sets):
            return pw
    fail("Could not make a password with these settings. Make it longer or allow more characters.")


def generate_many(length: int, count: int, sets: list[str], rng=None) -> list[str]:
    if not MIN_LENGTH <= length <= MAX_LENGTH:
        fail(f"Length must be {MIN_LENGTH} to {MAX_LENGTH} characters.")
    if not 1 <= count <= MAX_COUNT:
        fail(f"Make 1 to {MAX_COUNT} passwords at a time.")
    rng = rng or secrets.SystemRandom()
    return [generate(length, sets, rng) for _ in range(count)]
