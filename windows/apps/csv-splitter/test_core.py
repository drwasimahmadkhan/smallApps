import csv
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def write(path, text, enc="utf-8"):
    path.write_bytes(text.encode(enc))
    return path


def read(path, enc="utf-8"):
    return list(csv.reader(path.read_text(encoding=enc).splitlines()))


def base(**kw):
    v = {"file": "", "mode": core.MODES[0], "amount": "2", "column": "", "header": True, "output": ""}
    v.update(kw)
    return v


def test_rows_per_file_keeps_header_and_quoted_newlines(tmp_path):
    src = write(tmp_path / "sales.csv", 'id,note\r\n1,a\r\n2,"two\r\nlines"\r\n3,c\r\n4,d\r\n5,e\r\n')
    r = app.compute(base(file=str(src)))
    out = tmp_path / "sales parts"
    names = sorted(p.name for p in out.iterdir())
    assert names == ["sales_part001.csv", "sales_part002.csv", "sales_part003.csv"]   # 5 rows / 2 = 2 + 2 + 1
    with open(out / "sales_part001.csv", newline="", encoding="utf-8") as f:
        assert list(csv.reader(f)) == [["id", "note"], ["1", "a"], ["2", "two\r\nlines"]]
    assert read(out / "sales_part003.csv") == [["id", "note"], ["5", "e"]]
    assert r.items[0] == ("Files made", "3")
    assert r.items[1] == ("Data rows", "5")


def test_number_of_files_is_even(tmp_path):
    src = write(tmp_path / "t.csv", "n\n" + "".join(f"{i}\n" for i in range(1, 11)))
    r = app.compute(base(file=str(src), mode=core.MODES[1], amount="4"))
    # 10 rows into 4 files by hand: 3, 3, 2, 2
    assert [row[1] for row in r.rows] == ["3", "3", "2", "2"]
    assert read(tmp_path / "t parts" / "t_part004.csv") == [["n"], ["9"], ["10"]]
    r = app.compute(base(file=str(src), mode=core.MODES[1], amount="20"))  # more files than rows
    assert r.items[0] == ("Files made", "10")
    assert (tmp_path / "t parts (2)").is_dir()                               # never reuses the first folder


def test_split_by_column_semicolon_and_ansi(tmp_path):
    text = "City;Amount\nLahore;100\nKarachi;250\nlahore;50\nMultān;7\n;1\nCON;2\n"
    src = write(tmp_path / "orders.csv", text.replace("Multān", "Multan\xe9"), enc="cp1252")
    r = app.compute(base(file=str(src), mode=core.MODES[2], column="city"))
    out = tmp_path / "orders parts"
    assert [row[0] for row in r.rows] == ["orders_Lahore.csv", "orders_Karachi.csv", "orders_Multan\xe9.csv",
                                          "orders_(blank).csv", "orders__CON.csv"]
    assert read(out / "orders_Lahore.csv", "cp1252") == [["City;Amount"], ["Lahore;100"], ["lahore;50"]]
    assert (out / "orders_Multan\xe9.csv").read_bytes() == "City;Amount\r\nMultan\xe9;7\r\n".encode("cp1252")
    assert r.items[2] == ("Read as", "Windows-1252 (ANSI), semicolon-separated")


def test_many_values_reopen_without_second_bom(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "MAX_OPEN", 2)
    rows = "".join(f"{k},{i}\n" for i in range(3) for k in "abc")   # a,b,c,a,b,c,... forces reopening
    src = write(tmp_path / "x.csv", "key,n\n" + rows, enc="utf-8-sig")
    app.compute(base(file=str(src), mode=core.MODES[2], column="1"))
    data = (tmp_path / "x parts" / "x_a.csv").read_bytes()
    assert data == b"\xef\xbb\xbfkey,n\r\na,0\r\na,1\r\na,2\r\n"


def test_bad_inputs_refused(tmp_path):
    src = write(tmp_path / "s.csv", "a,b\n1,2\n")
    with pytest.raises(InputError, match="Choose the CSV"):
        app.compute(base())
    with pytest.raises(InputError, match="at least 1"):
        app.compute(base(file=str(src), amount="0"))
    with pytest.raises(InputError, match="valid number"):
        app.compute(base(file=str(src), amount="ten"))
    with pytest.raises(InputError, match='no column "zone"'):
        app.compute(base(file=str(src), mode=core.MODES[2], column="zone"))
    with pytest.raises(InputError, match="no data rows"):
        app.compute(base(file=str(write(tmp_path / "h.csv", "a,b\n\n"))))
    with pytest.raises(InputError, match="not a text CSV"):
        app.compute(base(file=str(write(tmp_path / "x.csv", "PK\0\0binary", "latin-1"))))
    assert not (tmp_path / "s parts").exists() and not (tmp_path / "h parts").exists()


def test_too_many_parts_cleans_up(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "MAX_PARTS", 3)
    src = write(tmp_path / "s.csv", "a\n1\n2\n3\n4\n")
    with pytest.raises(InputError, match="more than 3 files"):
        app.compute(base(file=str(src), amount="1"))
    assert not (tmp_path / "s parts").exists()
