import codecs
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

CSV = ('Name,City,Phone,Price\r\nAli,Lhr,03001234567,250\r\nSara,Karachi,03211234567,1200\r\n'
       'Bilal,Quetta,,90\r\nZara,Lhr,03331234567,"1,500"\r\n')


def run(tmp_path, commands="", data=CSV.encode("utf-8"), name="shop.csv", **kw):
    f = tmp_path / name
    if not f.exists():
        f.write_bytes(data)
    v = {"file": str(f), "delimiter": "Auto", "header": True, "commands": commands, "show": "1000", "save_to": "",
         "overwrite": False}
    v.update(kw)
    return app.compute(v)


def test_opens_as_grid_keeping_leading_zeros(tmp_path):
    r = run(tmp_path)
    assert r.columns == ["#", "Name", "City", "Phone", "Price"]
    assert r.rows[0] == [1, "Ali", "Lhr", "03001234567", "250"]
    assert r.rows[3][4] == "1,500"
    assert dict(r.items)["Rows"] == "4" and dict(r.items)["Saved to"] == "Not saved (preview only)"


def test_edits_in_order_and_saved_byte_for_byte(tmp_path):
    cmds = """replace "Lhr" with "Lahore" in City
delete rows where Phone is empty
set 1 Price = 300
add row Hina, Multan, 03451234567, 75
sort by Price desc
rename column Price to Price (Rs)"""
    out = tmp_path / "out.csv"
    r = run(tmp_path, cmds, save_to=str(out))
    assert dict(r.items)["Changes made"] == "6"
    # 1,500 > 1200 > 300 > 75 as numbers (as text "75" would come first)
    assert out.read_bytes() == (b'Name,City,Phone,Price (Rs)\r\nZara,Lahore,03331234567,"1,500"\r\n'
                                b'Sara,Karachi,03211234567,1200\r\nAli,Lahore,03001234567,300\r\n'
                                b'Hina,Multan,03451234567,75\r\n')
    assert (tmp_path / "shop.csv").read_bytes() == CSV.encode("utf-8")  # original untouched
    assert "Replaced 'Lhr' with 'Lahore' in 2 cell(s)" in r.note


def test_semicolon_bom_file_round_trips_and_columns(tmp_path):
    data = codecs.BOM_UTF8 + "Naam;Shehar\nعلی;لاہور\n".encode("utf-8")
    out = tmp_path / "o.csv"
    r = run(tmp_path, "", data, "ur.csv", save_to=str(out))
    assert out.read_bytes() == data
    assert dict(r.items)["Format"] == "UTF-8 with BOM (Excel), semicolon-separated"
    r = run(tmp_path, "add column Status = new\ndelete column Naam\ndelete row 1", data, "ur.csv")
    assert r.columns == ["#", "Shehar", "Status"] and r.rows == []


def test_overwrite_needs_tick_and_keeps_backup(tmp_path):
    f = tmp_path / "shop.csv"
    f.write_bytes(CSV.encode("utf-8"))
    with pytest.raises(InputError, match="Replace the original"):
        run(tmp_path, "delete rows 2-4", save_to=str(f))
    r = run(tmp_path, "delete rows 2-4", save_to=str(f), overwrite=True)
    assert f.read_bytes() == b"Name,City,Phone,Price\r\nAli,Lhr,03001234567,250\r\n"
    assert (tmp_path / "shop.csv.bak").read_bytes() == CSV.encode("utf-8")
    assert "shop.csv.bak" in r.note
    other = tmp_path / "taken.csv"
    other.write_text("keep me")
    run(tmp_path, "", save_to=str(other))
    assert other.read_text() == "keep me" and (tmp_path / "taken (2).csv").exists()


def test_bad_input_refused_with_friendly_message(tmp_path):
    with pytest.raises(InputError, match="Command 2 is not understood"):
        run(tmp_path, "set 1 Price = 5\nmake it pretty")
    with pytest.raises(InputError, match="there is no row 9; the table has 4"):
        run(tmp_path, "set 9 Price = 5")
    with pytest.raises(InputError, match='no column "Cost"'):
        run(tmp_path, "sort by Cost")
    with pytest.raises(InputError, match="has 5 values but the table has 4"):
        run(tmp_path, "add row a, b, c, d, e")
    with pytest.raises(InputError, match="already a column"):
        run(tmp_path, "rename column Name to city")
    with pytest.raises(InputError, match="empty"):
        run(tmp_path, data=b"\r\n", name="blank.csv")
    with pytest.raises(InputError, match="Rows to show"):
        run(tmp_path, show="many")


def test_blank_and_repeated_headings_shown_but_saved_unchanged(tmp_path):
    data = b"Name,,Name\r\na,b,c\r\n"
    out = tmp_path / "o.csv"
    r = run(tmp_path, "set 1 #3 = z", data, "h.csv", save_to=str(out))
    assert r.columns == ["#", "Name", "Column 2", "Name (2)"]
    assert out.read_bytes() == b"Name,,Name\r\na,b,z\r\n"


def test_nan_cells_do_not_scramble_a_number_sort(tmp_path):
    # Numbers in order, cells that hold no number (NaN, as other programs export gaps) last with the blanks.
    t = core.parse("n\n10\nNaN\n9\n\"\"\n1\nnan\n100\n")
    assert core.apply(t, "sort by n") == ["Sorted by n (numbers, smallest first)"]
    assert [r[0] for r in t.rows] == ["1", "9", "10", "100", "NaN", "", "nan"]
    core.apply(t, "sort by n desc")
    assert [r[0] for r in t.rows] == ["100", "10", "9", "1", "NaN", "", "nan"]
    t = core.parse("n\nb\nnan\na\n")          # not a number column: nan is just a word
    core.apply(t, "sort by n")
    assert [r[0] for r in t.rows] == ["a", "b", "nan"]
