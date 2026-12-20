from datetime import datetime
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
NOW = datetime(2026, 12, 17, 15, 30)    # a Thursday


def V(book, **kw):
    v = {"book": str(book), "action": core.EXPAND, "text": "", "abbr": "", "expansion": ""}
    v.update(kw)
    return v


def add(book, abbr, text, when=NOW):
    return core.run(V(book, action=core.ADD, abbr=abbr, expansion=text), when)


def test_add_then_expand_with_fill_ins(tmp_path):
    book = tmp_path / "Snippets.csv"
    add(book, ";addr", "House 12, Street 4\nG-9/2, Islamabad")
    add(book, ";ad", "Assalam o Alaikum")
    add(book, ";today", "{day}, {date} at {time}")
    res = core.run(V(book, text=";ad, please deliver on ;today to ;addr. Not ;addrx or x;ad"), NOW)
    assert res.text == ("Assalam o Alaikum, please deliver on Thursday, 17-12-2026 at 15:30 to "
                        "House 12, Street 4\nG-9/2, Islamabad. Not ;addrx or x;ad")
    assert dict(res.items)["Abbreviations expanded"] == "3"
    assert sorted(r[0] for r in res.rows) == [";ad", ";addr", ";today"]


def test_change_and_remove_keep_old_rows(tmp_path):
    book = tmp_path / "Snippets.csv"
    add(book, "brb", "be right back")
    add(book, "brb", "back in 5 minutes")
    assert core.read_book(book) == {"brb": "back in 5 minutes"}      # the later row counts
    res = core.run(V(book, action=core.REMOVE, abbr="brb"), NOW)
    assert dict(res.items)["Snippets left"] == "0"
    assert core.read_book(book) == {}
    lines = book.read_text(encoding="utf-8-sig").splitlines()
    assert lines[0] == "Abbreviation,Expansion,Added" and len(lines) == 4   # header + 3 rows, none rewritten
    assert core.run(V(book, action=core.LIST), NOW).rows == []


def test_formula_like_text_and_braces_round_trip(tmp_path):
    book = tmp_path / "Snippets.csv"
    add(book, "/sum", "=SUM(A1:A10)")
    add(book, "/json", '{{"name": "Ali"}}')
    assert "'=SUM(A1:A10)" in book.read_text(encoding="utf-8-sig")       # Excel will not run it
    assert core.read_book(book)["/sum"] == "=SUM(A1:A10)"
    res = core.run(V(book, text="/sum and /json"), NOW)
    assert res.text == '=SUM(A1:A10) and {"name": "Ali"}'
    caps = core.run(V(book, text="/SUM"), NOW)
    assert caps.text == "/SUM" and dict(caps.items)["Abbreviations expanded"] == "0"


def test_list_shows_every_snippet(tmp_path):
    book = tmp_path / "Snippets.csv"
    add(book, ";sig", "Regards,\nAli Raza")
    add(book, ";ph", "0300-1234567")
    res = core.run(V(book, action=core.LIST), NOW)
    assert res.rows == [[";ph", "0300-1234567", 12], [";sig", "Regards, ⏎ Ali Raza", 17]]


def test_bad_input_is_refused_with_a_message(tmp_path):
    book = tmp_path / "Snippets.csv"
    with pytest.raises(InputError, match="no spaces"):
        add(book, "my addr", "x")
    with pytest.raises(InputError, match="Type the text"):
        add(book, ";x", "   ")
    with pytest.raises(InputError, match="not a fill-in"):
        add(book, ";x", "on {tomorow}")
    with pytest.raises(InputError, match="no partner"):
        add(book, ";x", "a { b")
    assert not book.exists()                                   # nothing was written by bad input
    with pytest.raises(InputError, match="no snippet book"):
        core.run(V(book, text="hi"), NOW)
    with pytest.raises(InputError, match="not a .csv"):
        core.run(V(tmp_path / "s.xlsx", text="hi"), NOW)
    (tmp_path / "other.csv").write_text("Date,Amount\n1-1-2026,500\n")
    with pytest.raises(InputError, match="not a snippet book"):
        core.run(V(tmp_path / "other.csv", text="hi"), NOW)
    add(book, ";a1", "one")
    with pytest.raises(InputError, match="already expands"):
        add(book, ";a1", "one")
    with pytest.raises(InputError, match="Did you mean ;a1"):
        core.run(V(book, action=core.REMOVE, abbr=";A1"), NOW)
