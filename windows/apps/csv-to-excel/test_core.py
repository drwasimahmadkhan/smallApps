import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))
M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def form(files, **kw):
    v = {"files": ";".join(str(f) for f in files), "mode": core.EACH, "delimiter": "Auto", "encoding": "Auto",
         "values": core.VALUES_ALL, "date_order": core.DAY_FIRST, "header": True, "out": ""}
    v.update(kw)
    return v


def cells(xlsx: Path, sheet: int = 1) -> dict:
    """{'A1': (type, text, style)} read straight from the sheet XML."""
    with zipfile.ZipFile(xlsx) as z:
        for name in z.namelist():  # every part must be well-formed XML
            if name.endswith((".xml", ".rels")):
                ET.fromstring(z.read(name))
        root = ET.fromstring(z.read(f"xl/worksheets/sheet{sheet}.xml"))
    out = {}
    for c in root.iter(M + "c"):
        t = c.get("t", "n")
        text = "".join(x.text or "" for x in c.iter(M + "t")) if t == "inlineStr" else c.find(M + "v").text
        out[c.get("r")] = (t, text, c.get("s", "0"))
    return out


def sheet_names(xlsx: Path) -> list[str]:
    with zipfile.ZipFile(xlsx) as z:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
    return [s.get("name") for s in wb.iter(M + "sheet")]


def test_cells_keep_their_meaning(tmp_path):
    csv = tmp_path / "customers.csv"
    csv.write_text("Name,Phone,CNIC,Account,Amount,Joined,Code,Formula,Odd date\n"
                   'Ali Raza,03001234567,35202-1234567-1,1234567890123456,"1,500.50",16-12-2026,1E5,=SUM(A1:A9),31-02-2026\n'
                   "Sara,0423,,-12,0.75,2026-01-01 09:30,007,@cmd,12/16/2026\n", encoding="utf-8")
    r = app.compute(form([csv]))
    out = tmp_path / "customers.xlsx"
    c = cells(out)
    assert c["A1"] == ("inlineStr", "Name", "1")                 # header is bold text
    assert c["B2"][:2] == ("inlineStr", "03001234567")           # leading zero kept
    assert c["C2"][:2] == ("inlineStr", "35202-1234567-1")
    assert c["D2"][:2] == ("inlineStr", "1234567890123456")      # 16 digits: Excel would round it
    assert c["E2"][:2] == ("n", "1500.50")                       # grouped number becomes a number
    # 16 Dec 2026: 1 Jan 2025 is Excel day 45658, +365 = 46023 for 1 Jan 2026, + 349 days = 46372
    assert c["F2"] == ("n", "46372", "2")
    assert c["F3"] == ("n", "46023.3958333333", "3")             # 09:30 = 9.5 / 24 = 0.395833...
    assert c["G2"][:2] == ("inlineStr", "1E5") and c["G3"][:2] == ("inlineStr", "007")
    assert c["H2"][:2] == ("inlineStr", "=SUM(A1:A9)")           # never a live formula
    assert c["I2"][:2] == ("inlineStr", "31-02-2026") and c["I3"][:2] == ("inlineStr", "12/16/2026")
    assert c["D3"][:2] == ("n", "-12") and "C3" not in c         # empty cell left empty
    row = r.rows[0]
    assert row[1:5] == [2, 9, 3, 2]  # 2 data rows, 9 columns; numbers 1500.50, -12, 0.75; dates F2, F3
    assert "2 date-like cell(s) kept as text" in row[7]


def test_semicolon_windows_1252_and_month_first(tmp_path):
    csv = tmp_path / "prices.csv"
    csv.write_bytes("Item;Price;Date\r\nCaf\xe9 latte;450;12/16/2026\r\n".encode("cp1252"))
    app.compute(form([csv], date_order=core.MONTH_FIRST, header=False))
    c = cells(tmp_path / "prices.xlsx")
    assert c["A2"][1] == "Caf\u00e9 latte" and c["A1"][2] == "0"  # no header styling
    assert c["B2"][:2] == ("n", "450") and c["C2"][:2] == ("n", "46372")
    tab = tmp_path / "t.tsv"
    tab.write_text("a\tb\n1\t2\n", encoding="utf-8-sig")
    r = app.compute(form([tab], values=core.VALUES_TEXT))
    assert r.rows[0][6] == "tab" and cells(tmp_path / "t.xlsx")["A2"][:2] == ("inlineStr", "1")


def test_combined_workbook_names_and_never_overwrites(tmp_path):
    a = tmp_path / "Sales March.csv"
    a.write_text("x\n1\n", encoding="utf-8")
    b = tmp_path / ("A" * 40 + ".csv")
    b.write_text("y\n2\n", encoding="utf-8")
    (tmp_path / "Combined.xlsx").write_bytes(b"keep me")
    r = app.compute(form([a, b], mode=core.COMBINED))
    out = tmp_path / "Combined (2).xlsx"
    assert (tmp_path / "Combined.xlsx").read_bytes() == b"keep me"
    assert sheet_names(out) == ["Sales March", "A" * 31]
    assert dict(r.items)["Converted"] == "2 of 2"
    assert core.sheet_name("Q1: [draft]?", set()) == "Q1_ _draft__"
    taken = {"report"}
    assert core.sheet_name("Report", taken) == "Report (2)"
    assert [core.column_letter(n) for n in (1, 26, 27, 52, 53, 16384)] == ["A", "Z", "AA", "AZ", "BA", "XFD"]


def test_long_csv_continues_on_next_sheet(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "MAX_ROWS", 4)  # 4 rows per sheet: header + 3 data rows
    csv = tmp_path / "big.csv"
    csv.write_text("n\n" + "".join(f"{i}\n" for i in range(1, 8)), encoding="utf-8")
    r = app.compute(form([csv]))
    out = tmp_path / "big.xlsx"
    assert sheet_names(out) == ["big", "big (2)", "big (3)"]
    # 7 rows: 1-3 on sheet 1, 4-6 on sheet 2, 7 on sheet 3, each sheet starting with the header again
    assert cells(out, 2)["A1"][1] == "n" and cells(out, 2)["A2"][1] == "4" and cells(out, 3)["A2"][1] == "7"
    assert r.rows[0][1] == 7 and "continued on 2 more sheet(s)" in r.rows[0][7]


def test_bad_input_is_refused_and_batch_goes_on(tmp_path):
    with pytest.raises(InputError, match="Choose the CSV files"):
        app.compute(form([]))
    x = tmp_path / "book.xlsx"
    x.write_bytes(b"PK")
    with pytest.raises(InputError, match="already a spreadsheet"):
        app.compute(form([x]))
    empty = tmp_path / "empty.csv"
    empty.write_text("  \n", encoding="utf-8")
    good = tmp_path / "good.csv"
    good.write_text("a\n1\n", encoding="utf-8")
    r = app.compute(form([empty, good]))
    assert r.rows[0][5] == "not converted" and "empty" in r.rows[0][7]
    assert (tmp_path / "good.xlsx").is_file() and dict(r.items)["Not converted"] == "1"
    with pytest.raises(InputError, match="No file was converted"):
        app.compute(form([empty]))
    bad = tmp_path / "bad.csv"
    bad.write_bytes(b"a,b\n\xff\xfe\x00x,1\n")
    with pytest.raises(InputError, match="not valid UTF-8"):
        core.decode(bad.read_bytes()[4:], "utf-8")
    with pytest.raises(InputError):
        app.compute(form([good], out=str(tmp_path / "missing")))


def test_number_rules_by_hand():
    assert core.as_number("1,23,456") == "123456"      # lakh grouping
    assert core.as_number("-.5") == "-0.5" and core.as_number(".25") == "0.25"
    assert core.as_number("123456789012345") == "123456789012345"   # 15 digits fit
    for kept in ("0300", "+5", "1,2", "12.5%", "Rs 500", "1e3", "1234567890123456", "", "-"):
        assert core.as_number(kept) is None
