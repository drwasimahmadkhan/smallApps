import csv
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def setup(tmp_path):
    (tmp_path / "jan.csv").write_text('Name,City,Amount\nAli,Lahore,500\nSara,Karachi,"1,200"\n', encoding="utf-8")
    # Excel in some regions saves with ';' and in Windows-1252; columns in another order and case
    (tmp_path / "feb.csv").write_bytes("amount; name ;CITY\r\n750;José;Multan\r\n500;Ali;Lahore\r\n".encode("cp1252"))
    (tmp_path / "mar.csv").write_text("Name,City,Phone\nZara,Quetta,0300-1234567\n", encoding="utf-8-sig")
    return tmp_path


def args(tmp_path, names, **kw):
    return {"files": ";".join(str(tmp_path / n) for n in names), "mode": core.MODES[0], "source": False,
            "dedupe": False, "out": str(tmp_path / "out.csv"), **kw}


def read(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.reader(f))


def test_same_columns_any_order_by_hand(tmp_path):
    setup(tmp_path)
    r = app.compute(args(tmp_path, ["jan.csv", "feb.csv"]))
    assert read(tmp_path / "out.csv") == [["Name", "City", "Amount"],
                                          ["Ali", "Lahore", "500"],
                                          ["Sara", "Karachi", "1,200"],
                                          ["José", "Multan", "750"],
                                          ["Ali", "Lahore", "500"]]
    assert dict(r.items)["Rows written"] == "4"
    assert r.rows == [["jan.csv", 2, 2, "comma", "UTF-8"], ["feb.csv", 2, 2, "semicolon", "Windows-1252"]]


def test_duplicates_and_source_column(tmp_path):
    setup(tmp_path)
    r = app.compute(args(tmp_path, ["jan.csv", "feb.csv"], dedupe=True, source=True))
    data = read(tmp_path / "out.csv")
    assert data[0] == ["Name", "City", "Amount", "Source file"]
    assert [row[0] for row in data[1:]] == ["Ali", "Sara", "José"]  # second Ali,Lahore,500 left out
    assert data[3][3] == "feb.csv" and "1 duplicate row" in r.note


def test_all_columns_fills_blanks(tmp_path):
    setup(tmp_path)
    app.compute(args(tmp_path, ["jan.csv", "mar.csv"], mode=core.MODES[1]))
    data = read(tmp_path / "out.csv")
    assert data[0] == ["Name", "City", "Amount", "Phone"]
    assert data[-1] == ["Zara", "Quetta", "", "0300-1234567"]
    assert data[1] == ["Ali", "Lahore", "500", ""]


def test_ragged_rows_repeated_headers_and_trailing_commas(tmp_path):
    (tmp_path / "a.csv").write_text("x,y\n1,2,\n\nx,y\n3,4\n", encoding="utf-8")   # trailing comma, blank line,
    (tmp_path / "b.csv").write_text("x,y\n5\n", encoding="utf-8")                  # pasted header, short row
    r = app.compute(args(tmp_path, ["a.csv", "b.csv"]))
    assert read(tmp_path / "out.csv") == [["x", "y"], ["1", "2"], ["3", "4"], ["5", ""]]
    assert "1 repeated header" in r.note
    (tmp_path / "c.csv").write_text("x,y\n1,2,3\n", encoding="utf-8")
    with pytest.raises(InputError, match="row 2 has 3 values"):
        app.compute(args(tmp_path, ["a.csv", "c.csv"]))


def test_never_overwrites(tmp_path):
    setup(tmp_path)
    (tmp_path / "merged.csv").write_text("keep", encoding="utf-8")
    r = app.compute(args(tmp_path, ["jan.csv", "feb.csv"], out=""))
    assert Path(dict(r.items)["Saved as"]).name == "merged (2).csv"
    assert (tmp_path / "merged.csv").read_text(encoding="utf-8") == "keep"


def test_bad_inputs_are_refused(tmp_path):
    setup(tmp_path)
    with pytest.raises(InputError, match="missing \"Amount\"; has extra \"Phone\""):
        app.compute(args(tmp_path, ["jan.csv", "mar.csv"]))
    with pytest.raises(InputError, match="at least two"):
        app.compute(args(tmp_path, ["jan.csv"]))
    with pytest.raises(InputError, match="chosen twice"):
        app.compute(args(tmp_path, ["jan.csv", "jan.csv"]))
    (tmp_path / "empty.csv").write_text("\n\n", encoding="utf-8")
    with pytest.raises(InputError, match="empty.csv is empty"):
        app.compute(args(tmp_path, ["jan.csv", "empty.csv"]))
    (tmp_path / "dup.csv").write_text("a,A\n1,2\n", encoding="utf-8")
    with pytest.raises(InputError, match="twice"):
        app.compute(args(tmp_path, ["jan.csv", "dup.csv"]))
    (tmp_path / "book.csv").write_bytes(b"PK\x03\x04\0\0binary")
    with pytest.raises(InputError, match="not a text CSV"):
        app.compute(args(tmp_path, ["jan.csv", "book.csv"]))


def test_total_size_cap(tmp_path, monkeypatch):
    setup(tmp_path)
    monkeypatch.setattr(core, "MAX_TOTAL", 50)  # jan.csv alone is over 50 bytes
    with pytest.raises(InputError, match="over 1 GB"):
        app.compute(args(tmp_path, ["jan.csv", "feb.csv"]))
