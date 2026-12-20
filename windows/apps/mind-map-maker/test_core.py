from itertools import combinations
from pathlib import Path

import pytest
from PIL import Image

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

PLAN = "Shop opening plan\nStock\n\tGrocery\n\tCold drinks\nMoney\n  - Bank loan\n  - Savings\nShop\n  1. Rent\n  2. R&D <shelves>\nPeople\n  Two helpers\n"


def form(**kw):
    v = {"outline": PLAN, "file": "", "png": True, "svg": True, "mm": True, "txt": True, "out": ""}
    v.update(kw)
    return v


def test_outline_becomes_a_tree():
    root = core.parse_outline(PLAN)
    assert root.text == "Shop opening plan"
    assert [c.text for c in root.children] == ["Stock", "Money", "Shop", "People"]
    assert [c.text for c in root.children[1].children] == ["Bank loan", "Savings"]   # bullets dropped
    assert [c.text for c in root.children[2].children] == ["Rent", "R&D <shelves>"]  # numbers dropped
    deep = core.parse_outline("Trip\n  Day 1\n      Fort\n    Food\n  Day 2")
    day1 = deep.children[0]
    assert [c.text for c in day1.children] == ["Fort", "Food"] and deep.children[1].text == "Day 2"
    assert core.outline_text(root).splitlines()[:3] == ["Shop opening plan", "  Stock", "    Grocery"]


def test_layout_balances_sides_without_overlaps():
    root = core.parse_outline(PLAN)
    w, h = core.lay_out(root)
    # ideas per branch 2, 2, 2, 1 (7 in all): Stock and Money reach half (4 >= 3.5) on the right
    assert [c.side for c in root.children] == [1, 1, -1, -1]
    boxes = [(n.x, n.y - n.h / 2, n.x + n.w, n.y + n.h / 2) for n in root.walk()]
    for a, b in combinations(boxes, 2):
        assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]          # no two boxes overlap
    assert all(0 <= x0 and x1 <= w and 0 <= y0 and y1 <= h for x0, y0, x1, y1 in boxes)
    money = root.children[1]
    assert money.y == pytest.approx((money.children[0].y + money.children[1].y) / 2)
    assert money.children[0].x > money.x + money.w and root.children[2].x + root.children[2].w < root.x
    assert root.children[0].colour != root.children[1].colour and money.children[0].colour == money.colour


def svg_w(svg):
    import re
    return float(re.search(r'width="([0-9.]+)"', svg).group(1))


def test_files_are_saved_and_open_again(tmp_path):
    r = app.compute(form(out=str(tmp_path / "plan")))
    names = sorted(row[0] for row in r.rows)
    assert names == ["plan.mm", "plan.png", "plan.svg", "plan.txt"]
    assert dict(r.items)["Ideas"] == "12" and dict(r.items)["Main branches"] == "4 (2 right, 2 left)"
    svg = (tmp_path / "plan.svg").read_text(encoding="utf-8")
    assert svg.startswith("<svg") and "R&amp;D &lt;shelves&gt;" in svg and svg.count("<rect") == 13
    root = core.parse_outline(PLAN)
    core.lay_out(root)
    img = Image.open(tmp_path / "plan.png")
    inside = (int((root.x + 6) * 2), int(root.y * 2))       # in the centre box's padding, left of its text
    assert img.getpixel(inside) == (0x1F, 0x3A, 0x5F) and img.size == (round(svg_w(svg) * 2), img.size[1])
    again = app.compute(form(outline="", file=str(tmp_path / "plan.mm"), out=str(tmp_path / "copy"), png=False))
    assert (tmp_path / "copy.txt").read_text(encoding="utf-8-sig") == (tmp_path / "plan.txt").read_text(encoding="utf-8-sig")
    assert dict(again.items)["Ideas"] == "12"
    app.compute(form(out=str(tmp_path / "plan"), png=False, mm=False, svg=False))
    assert (tmp_path / "plan (2).txt").exists()                                    # never overwrites


def test_bad_input_is_refused(tmp_path):
    with pytest.raises(InputError, match="Type the outline"):
        app.compute(form(outline="   \n"))
    with pytest.raises(InputError, match="at least one idea under"):
        app.compute(form(outline="Only the centre"))
    with pytest.raises(InputError, match="levels deep"):
        app.compute(form(outline="\n".join(" " * (2 * i) + f"L{i}" for i in range(11))))
    with pytest.raises(InputError, match="too long"):
        app.compute(form(outline="Centre\n  " + "x" * 120))
    with pytest.raises(InputError, match="Tick at least one"):
        app.compute(form(png=False, svg=False, mm=False, txt=False))
    (tmp_path / "a.txt").write_text("Centre\n  Idea", encoding="utf-8")
    with pytest.raises(InputError, match="not both"):
        app.compute(form(outline="Other\n x", file=str(tmp_path / "a.txt")))
    (tmp_path / "a.docx").write_bytes(b"PK")
    with pytest.raises(InputError, match="not an outline"):
        app.compute(form(outline="", file=str(tmp_path / "a.docx")))
    (tmp_path / "bomb.mm").write_text('<!DOCTYPE m [<!ENTITY a "aaaa">]><map><node TEXT="&a;"/></map>')
    with pytest.raises(InputError, match="document type"):
        app.compute(form(outline="", file=str(tmp_path / "bomb.mm")))
