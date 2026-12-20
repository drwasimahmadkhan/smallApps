from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

NOW = datetime(2026, 12, 16, 21, 30)


def form(lines, **kw):
    v = {"lines": lines, "action": core.CALC, "decimals": "2", "grouping": core.GROUPINGS[0], "tape": ""}
    v.update(kw)
    return v


def ev(s):
    return core.evaluate(s)


def test_order_of_operations_and_exact_decimals():
    assert ev("2 + 3 x 4") == 14 and ev("(2 + 3) \u00d7 4") == 20
    assert ev("0.1 + 0.2") == Decimal("0.3")          # exact, not 0.30000000000000004
    assert ev("2^10") == 1024 and ev("-2^2") == -4 and ev("2^3^2") == 512   # power binds right to left
    assert ev("1,25,000 + 5,000") == 130000 and ev("10 \u00f7 4") == Decimal("2.5")
    assert ev("sqrt(144) + 1") == 13


def test_percent_like_a_desk_calculator():
    assert ev("200 + 10%") == 220            # 200 + 200 x 10/100
    assert ev("1,500 - 20%") == 1200
    assert ev("50 x 10%") == 5 and ev("50 / 10%") == 500 and ev("15%") == Decimal("0.15")


def test_tape_with_carry_labels_and_total():
    r = core.run(form("Rent: 25,000\nBills: 8,400\nFood: 30,000\n- 10%\ntotal\n/ 3"), NOW)
    # Food 30,000 less 10% = 27,000; total 25,000 + 8,400 + 27,000 = 60,400; / 3 = 20,133.333...
    assert [row[3] for row in r.rows] == ["25,000", "8,400", "30,000", "27,000", "60,400", "20,133.33"]
    assert [row[1] for row in r.rows[:3]] == ["Rent", "Bills", "Food"] and r.rows[4][2] == "TOTAL"
    items = dict(r.items)
    assert items["Answer"] == "20,133.33"
    assert items["In words"] == "Twenty Thousand One Hundred Thirty Three point Three Three"
    assert items["Total of the amounts on the tape"] == "20,133.33"
    r = core.run(form("1234567.891\nans x 100", decimals="0", grouping=core.GROUPINGS[1]), NOW)
    assert r.rows[1][3] == "123,456,789"
    assert core.show(Decimal("12345678"), 2, True) == "1,23,45,678"
    assert core.words(Decimal("130000"), 0) == "One Lakh Thirty Thousand"
    assert core.words(Decimal("25000000"), 0) == "Two Crore Fifty Lakh"


def test_tape_file_saved_and_shown(tmp_path):
    p = tmp_path / "tape.txt"
    core.run(form("1500\n+ 250", action=core.SAVE, tape=str(p)), NOW)
    core.run(form("7 x 6", action=core.SAVE, tape=str(p)), datetime(2026, 12, 17, 9, 5))
    assert p.read_text(encoding="utf-8") == ("--- 16-Dec-2026 21:30 ---\n1500 = 1,500\n+ 250 = 1,750\nAnswer: 1,750\n\n"
                                             "--- 17-Dec-2026 09:05 ---\n7 x 6 = 42\nAnswer: 42\n\n")
    r = core.run(form("", action=core.SHOW, tape=str(p)), NOW)
    assert dict(r.items)["Saved calculations"] == "2"
    assert r.text.startswith("--- 17-Dec-2026 09:05 ---")


def test_bad_input_is_refused(tmp_path):
    with pytest.raises(InputError, match="divide by zero"):
        ev("5 / (3 - 3)")
    with pytest.raises(InputError, match="square root of a negative"):
        ev("sqrt(-4)")
    with pytest.raises(InputError, match="commas may only group"):
        ev("1,5 + 2")
    with pytest.raises(InputError, match="not closed"):
        ev("(2 + 3")
    with pytest.raises(InputError, match="too large"):
        ev("10^40")
    with pytest.raises(InputError, match="missing"):
        ev("2 +")
    with pytest.raises(InputError, match="Line 2"):
        core.run(form("5\nhello"), NOW)
    with pytest.raises(InputError, match="at least one calculation"):
        core.run(form("  \n # only a note"), NOW)
    with pytest.raises(InputError, match="Decimals to show"):
        core.run(form("1", decimals="11"), NOW)
    with pytest.raises(InputError, match=".txt"):
        core.run(form("1", action=core.SAVE, tape=str(tmp_path / "tape.exe")), NOW)
    assert ev("2^99") == 2 ** 99      # big but under the limit is fine


def test_spec_matches_catalog():
    assert app.SPEC["name"] == "Calculator with History" and app.SPEC["tagline"] == "Calculator that keeps a tape"
    assert dict(core.run(form(app.SPEC["inputs"][0].value), NOW).items)["Answer"] == "60,400"


def test_negatives_carry_and_huge_totals():
    # "-5" on a new line carries on (100 - 5 = 95); "(-5)" is a new amount; "x2" doubles the line above.
    r = core.run(form("100\n-5\n(-5)\nx2\ntotal"), NOW)
    assert [row[3] for row in r.rows] == ["100", "95", "-5", "-10", "85"]          # 95 + (-10) = 85
    assert dict(r.items)["In words"] == "Eighty Five"
    r = core.run(form("Grand: 1,00,00,000\n+ 12.5%", decimals="0"), NOW)        # 1 crore + 12.5% = 1,12,50,000
    assert r.rows[1][3] == "1,12,50,000" and dict(r.items)["In words"] == "One Crore Twelve Lakh Fifty Thousand"
    assert core.show(Decimal("-0.004"), 2, True) == "0"                            # no "-0.00"
    big = "\n".join(["9" * 29] * 20)                                               # each under 10^30, sum is not
    with pytest.raises(InputError, match="too large"):
        core.run(form(big), NOW)
    with pytest.raises(InputError, match="too large"):
        core.run(form(big + "\ntotal"), NOW)
