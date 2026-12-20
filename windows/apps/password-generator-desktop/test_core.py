import math
import random
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def run(**kw):
    v = {"length": "16", "count": "5", "lower": True, "upper": True, "digits": True, "symbols": True,
         "symbol_chars": core.DEFAULT_SYMBOLS, "no_lookalikes": False, "exclude": ""}
    v.update(kw)
    return app.compute(v)


def test_counts_worked_by_hand():
    # sets {a,b} and {c}, length 2: valid are ac, ca, bc, cb -> 4 (9 - 1 - 4 by inclusion-exclusion)
    assert core.valid_count([2, 1], 2) == 4
    # lower-case and digits, length 2: 36^2 - 26^2 - 10^2 = 1296 - 676 - 100 = 520
    assert core.valid_count([26, 10], 2) == 520
    # one set of 26 letters, length 10: 10 * log2(26) = 47.00 bits -> Fair
    bits = core.entropy_bits([core.LOWER], 10)
    assert abs(bits - 47.004) < 0.001 and core.strength(bits) == "Fair"
    # 60 bits: 2^59 / 1e11 = 5,764,608 s = 66.7 days on average
    assert core.crack_time(60) == "about 67 days"
    assert core.crack_time(40) == "less than a minute"  # 2^39 / 1e11 = 5.5 s
    assert core.crack_time(300) == "more than a billion years"


def test_every_chosen_kind_is_present_and_excluded_never_used():
    rng = random.Random(7)
    sets = core.build_sets(True, True, True, True, "!@#", avoid_lookalikes=True, exclude="xyz")
    pws = core.generate_many(6, 100, sets, rng)
    assert len(pws) == 100 and all(len(p) == 6 for p in pws)
    for p in pws:
        assert any(c in core.LOWER for c in p) and any(c in core.UPPER for c in p)
        assert any(c.isdigit() for c in p) and any(c in "!@#" for c in p)
        assert not set(p) & (core.LOOKALIKES | set("xyz"))
    assert len(set(pws)) == 100  # 6 characters out of 66 almost never repeat


def test_result_lines_and_table():
    r = run(length="20", count="3", symbols=False)
    items = dict(r.items)
    # 62 characters; 20 * log2(62) = 119.1 bits for all strings, slightly less with every kind required
    assert items["Characters to choose from"] == "62"
    bits = float(items["Entropy"].split()[0])
    assert 118.5 < bits < 20 * math.log2(62)
    assert items["Strength"] == "Very strong" and len(r.rows) == 3
    assert all(len(row[1]) == 20 and row[2] == 20 for row in r.rows)
    assert all(not set(row[1]) & set(core.DEFAULT_SYMBOLS) for row in r.rows)


def test_uniform_choice_among_valid_passwords():
    # with sets {a,b} and {c}, length 2, each of the 4 valid passwords should come up about 1/4 of the time
    rng = random.Random(1)
    counts = {}
    for _ in range(4000):
        p = core.generate(2, ["ab", "c"], rng)
        counts[p] = counts.get(p, 0) + 1
    assert set(counts) == {"ac", "ca", "bc", "cb"}
    assert all(850 < n < 1150 for n in counts.values())


def test_bad_input_refused_with_friendly_message():
    with pytest.raises(InputError, match="at least one kind"):
        run(lower=False, upper=False, digits=False, symbols=False)
    with pytest.raises(InputError, match="4 to 128|at least 4"):
        run(length="3")
    with pytest.raises(InputError, match="valid number"):
        run(length="sixteen")
    with pytest.raises(InputError, match="at most 100"):
        run(count="1000")
    with pytest.raises(InputError, match="cannot hold all 4"):
        core.generate(3, ["a", "b", "c", "d"])
    with pytest.raises(InputError, match="digits is excluded|Every one of the digits"):
        run(exclude="0123456789")
    with pytest.raises(InputError, match="punctuation"):
        run(symbol_chars="ab!")
    with pytest.raises(InputError, match="Type the symbols"):
        run(symbol_chars="   ")
