from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
NOW = datetime(2026, 12, 17, 18, 45)


def form(**kw):
    v = {i.id: i.value for i in app.SPEC["inputs"]}
    v.update(kw)
    return v


def test_totals_change_and_rounding_by_hand():
    # 2 x 180 = 360, bread 150, 1.5 kg x 160 = 240: subtotal 750; 5% off = 37.50 -> 712.50, rounded up to 713
    r = app.run(form(discount="5%", cash="1000"), NOW)
    items = dict(r.items)
    assert items["Subtotal"] == "Rs 750" and items["Total"] == "Rs 713" and items["Change to give"] == "Rs 287"
    lines = r.text.splitlines()
    assert "Discount                  -37.50" in lines and "Rounding                   +0.50" in lines
    assert "TOTAL Rs                     713" in lines and all(len(x) <= 32 for x in lines)
    assert "  1.5 x 160                  240" in lines and "Receipt 1    17-12-2026 06:45 PM" in lines
    exact = app.run(form(discount="5%", cash="1000", round=False), NOW)
    assert dict(exact.items)["Total"] == "Rs 712.50" and dict(exact.items)["Change to give"] == "Rs 287.50"


def test_tax_after_discount_and_wide_paper():
    # subtotal 1,000, discount 100 -> 900; 18% tax = 162 -> total 1,062
    r = app.run(form(items='"Shirt, cotton", 2, 500', discount="100", tax="18", cash="", paper=app.PAPER_NAMES[1]), NOW)
    assert dict(r.items)["Total"] == "Rs 1,062"
    lines = r.text.splitlines()
    assert any(x.startswith("Sales tax 18%") and x.endswith("162") for x in lines)
    assert all(len(x) <= 48 for x in lines) and max(len(x) for x in lines) == 48
    assert "Shirt, cotton" in lines


def test_escpos_bytes_and_printing(tmp_path):
    r = core.receipt(form(header="Ali Store\nLahore", items="Tea, 1, 50", cut=True, drawer=True, round=False), NOW)
    b = r["bytes"]
    assert b.startswith(b"\x1b@")                                          # initialise
    assert b"\x1ba\x01\x1b!\x30Ali Store\n\x1b!\x00" in b                  # shop name centred, double size
    assert b"\x1bE\x01TOTAL Rs" in b                                       # bold total
    assert b.endswith(b"\x1bd\x04\x1dV\x01\x1bp\x00\x19\xfa")              # feed, cut, open drawer
    sent = []
    res = app.run(form(action=core.PRINT, printer="POS-58"), NOW, printer=lambda name, data: sent.append(data) or name)
    assert sent and sent[0].startswith(b"\x1b@") and 'Sent to "POS-58"' in res.note
    assert app.confirm(form(action=core.PRINT, printer="POS-58", drawer=True)) == \
        "Print this receipt on POS-58 and open the cash drawer?"
    assert app.confirm(form(action=core.PREVIEW)) is None
    saved = app.run(form(action=core.SAVE, out=str(tmp_path / "r1")), NOW)
    assert (tmp_path / "r1.bin").read_bytes().startswith(b"\x1b@") and "r1.bin" in saved.note


def test_bad_input_refused_with_friendly_messages():
    with pytest.raises(InputError, match="cannot print"):
        app.run(form(items="\u0686\u0627\u0626\u06d2, 1, 50"), NOW)
    with pytest.raises(InputError, match="less than the total"):
        app.run(form(items="Tea, 1, 50", cash="40"), NOW)
    with pytest.raises(InputError, match="Quantity must be at least"):
        app.run(form(items="Tea, 0, 50"), NOW)
    with pytest.raises(InputError, match="without commas"):
        app.run(form(items="TV, 1, 45,000"), NOW)
    with pytest.raises(InputError, match="day first"):
        app.run(form(when="12/17/2026 6pm"), NOW)
    with pytest.raises(InputError, match="more than the subtotal"):
        app.run(form(items="Tea, 1, 50", discount="60"), NOW)
    with pytest.raises(InputError, match="Sales tax"):
        app.run(form(tax="abc"), NOW)
    with pytest.raises(InputError, match="Type the items"):
        app.run(form(items=" "), NOW)
    with pytest.raises(InputError, match="printer file"):
        app.run(form(action=core.SAVE, out=""), NOW)
