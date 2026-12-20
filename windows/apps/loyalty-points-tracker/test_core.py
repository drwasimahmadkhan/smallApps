from datetime import date
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

TODAY = date(2026, 12, 16)
BOOK = """Date,Customer,Entry,Amount,Points,Note
01-12-2026,Ali Raza,Purchase,2450,24,
05-12-2026,Ali Raza,Purchase,1999,19,
08-12-2026,Sara Khan,Purchase,5000,50,
10-12-2026,ali raza,Redeem,,30,
12-12-2026,Sara Khan,Bonus,,10,birthday
"""


def book(tmp_path, body=BOOK, name="points.csv"):
    p = tmp_path / name
    p.write_text(body, encoding="utf-8", newline="")
    return p


def form(path, **kw):
    v = {"book": str(path), "action": core.SHOW, "customer": "", "amount": "", "points": "", "rate": "1",
         "value": "1", "date": "", "note": ""}
    v.update(kw)
    return v


def test_points_rounded_down_by_hand():
    per_100 = core.rule("1")
    assert core.earned(245000, per_100) == 24      # Rs 2,450 -> 24.5 -> 24
    assert core.earned(9999, per_100) == 0         # Rs 99.99 -> 0
    assert core.earned(125000, core.rule("2")) == 25  # Rs 1,250 at 2 per Rs 100
    assert core.earned(100000, core.rule("0.25")) == 2  # Rs 1,000 at 0.25 -> 2.5 -> 2


def test_balances_worked_by_hand(tmp_path):
    r = core.run(form(book(tmp_path), value="0.50"), TODAY)
    # Ali 24 + 19 - 30 = 13; Sara 50 + 10 bonus = 60; 73 points x Rs 0.50 = Rs 36.50
    assert dict(r.items)["Points held by customers"] == "73"
    assert dict(r.items)["Worth in discounts"] == "Rs 36.50"
    assert dict(r.items)["Top spender"] == "Sara Khan: Rs 5,000"
    assert r.rows[1] == ["Ali Raza", 2, "Rs 4,449", 43, 30, 13, "Rs 6.50", "05-Dec-2026"]
    s = core.run(form(book(tmp_path), customer="ALI RAZA"), TODAY)
    assert [row[4] for row in s.rows] == [24, 43, 13]


def test_add_purchase_redeem_and_bonus(tmp_path):
    p = book(tmp_path)
    r = core.run(form(p, action=core.BUY, customer="sara khan", amount="1,250", rate="2", date="15-12-2026"), TODAY)
    assert "Sara Khan earns 25 points on Rs 1,250" in r.note
    assert r.items[0] == ("Sara Khan", "85 points (worth Rs 85)")
    r = core.run(form(p, action=core.USE, customer="Sara Khan", points="80", date="16-12-2026"), TODAY)
    assert r.items[0] == ("Sara Khan", "5 points (worth Rs 5)")
    assert p.read_text(encoding="utf-8").splitlines()[-2:] == ["15-Dec-2026,Sara Khan,Purchase,1250,25,",
                                                               "16-Dec-2026,Sara Khan,Redeem,,80,"]
    new = tmp_path / "new.csv"
    r = core.run(form(new, action=core.BUY, customer="Bilal", amount="99", date="16-12-2026"), TODAY)
    assert r.items[0] == ("Bilal", "0 points (worth Rs 0)")


def test_bad_input_is_refused(tmp_path):
    p = book(tmp_path)
    with pytest.raises(InputError, match="has only 13 points"):
        core.run(form(p, action=core.USE, customer="Ali Raza", points="14"), TODAY)
    with pytest.raises(InputError, match="whole number"):
        core.run(form(p, action=core.USE, customer="Ali Raza", points="2.5"), TODAY)
    with pytest.raises(InputError, match="valid number for Points per Rs 100"):
        core.run(form(p, rate="one"), TODAY)
    with pytest.raises(InputError, match="Points per Rs 100 must be greater than 0"):
        core.run(form(p, rate="0"), TODAY)
    with pytest.raises(InputError, match="purchase amount"):
        core.run(form(p, action=core.BUY, customer="Ali Raza"), TODAY)
    # Sara holds 60 now but had only 50 on 9 Dec: a redemption of 55 dated then is taken back out of the book
    with pytest.raises(InputError, match="not added.*Sara Khan redeems more points than they had then"):
        core.run(form(p, action=core.USE, customer="Sara Khan", points="55", date="9-12-2026"), TODAY)
    assert p.read_text(encoding="utf-8") == BOOK
    with pytest.raises(InputError, match="Row 5 of the book: ali raza redeems more points"):
        core.run(form(book(tmp_path, BOOK.replace("Redeem,,30", "Redeem,,50"), "bad.csv")), TODAY)


def test_spec_inputs():
    assert [i.id for i in app.SPEC["inputs"]][5:7] == ["rate", "value"]
