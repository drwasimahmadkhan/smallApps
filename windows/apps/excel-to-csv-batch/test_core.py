import zipfile
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

NS = ('xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')
# cell styles: 0 general, 1 date (14), 2 dd/mm/yyyy hh:mm, 3 time h:mm (20), 4 [h]:mm:ss, 5 percent (9)
STYLES = (f'<styleSheet {NS}><numFmts><numFmt numFmtId="164" formatCode="dd/mm/yyyy\\ hh:mm"/>'
          '<numFmt numFmtId="165" formatCode="[h]:mm:ss"/></numFmts><cellXfs>'
          '<xf numFmtId="0"/><xf numFmtId="14"/><xf numFmtId="164"/><xf numFmtId="20"/><xf numFmtId="165"/>'
          '<xf numFmtId="9"/></cellXfs></styleSheet>')


def make_xlsx(path: Path, sheets, strings=(), date1904=False, chart=None):
    """sheets: [(name, sheetData inner XML, state)]; chart: name of an extra chart sheet."""
    with zipfile.ZipFile(path, "w") as z:
        entries, rels = [], []
        for i, (name, data, state) in enumerate(sheets, 1):
            entries.append(f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"' + (f' state="{state}"' if state else "") + "/>")
            rels.append(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                        f'relationships/worksheet" Target="worksheets/sheet{i}.xml"/>')
            z.writestr(f"xl/worksheets/sheet{i}.xml", f"<worksheet {NS}><sheetData>{data}</sheetData></worksheet>")
        if chart:
            entries.append(f'<sheet name="{chart}" sheetId="99" r:id="rId99"/>')
            rels.append('<Relationship Id="rId99" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                        'relationships/chartsheet" Target="chartsheets/sheet1.xml"/>')
            z.writestr("xl/chartsheets/sheet1.xml", "<chartsheet/>")
        pr = '<workbookPr date1904="1"/>' if date1904 else ""
        z.writestr("xl/workbook.xml", f"<workbook {NS}>{pr}<sheets>{''.join(entries)}</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(rels) + "</Relationships>")
        z.writestr("xl/styles.xml", STYLES)
        if strings:
            z.writestr("xl/sharedStrings.xml", f"<sst {NS}>" + "".join(f"<si><t>{s}</t></si>" for s in strings) + "</sst>")
    return path


def txt(p: Path) -> str:
    return p.read_bytes().decode("utf-8-sig")


def form(**kw):
    v = {"files": "", "folder": "", "recursive": False, "which": core.ALL, "names": "", "hidden": False,
         "encoding": list(core.ENCODINGS)[0], "delimiter": "Comma (,)", "date_style": "16-12-2026", "guard": True, "out": ""}
    v.update(kw)
    return v


SALES = ('<row r="1"><c r="A1" t="s"><v>0</v></c><c r="C1" t="s"><v>1</v></c></row>'
         '<row r="3"><c r="A3" s="1"><v>46372</v></c><c r="B3"><v>0.30000000000000004</v></c>'
         '<c r="C3" t="inlineStr"><is><t>=1+2</t></is></c></row>'
         '<row r="4"><c r="A4" s="2"><v>45658.75</v></c><c r="B4" s="3"><v>0.5</v></c><c r="C4" s="4"><v>1.5</v></c>'
         '<c r="D4" s="5"><v>0.15</v></c></row>'
         '<row r="5"><c r="A5" t="b"><v>1</v></c><c r="B5" t="e"><v>#DIV/0!</v></c><c r="C5" t="str"><f>A1</f><v>Item</v></c>'
         '<c r="D5"><f>B3*2</f></c><c r="E5"><v>-5</v></c><c r="F5"><v>1E-7</v></c><c r="G5"><f>1+1</f><v></v></c></row>'
         '<row r="6" spans="1:6"/>')


def test_values_dates_and_layout_by_hand(tmp_path):
    book = make_xlsx(tmp_path / "Shop.xlsx", [("Sales", SALES, None)], strings=["Item", "Price, Rs"])
    r = app.compute(form(files=str(book)))
    out = tmp_path / "CSV export" / "Shop.csv"   # a one-sheet workbook keeps the workbook's name
    assert out.read_bytes().startswith(b"\xef\xbb\xbf")
    lines = txt(out).split("\r\n")
    assert lines[0] == 'Item,,"Price, Rs",,,'        # 6 columns wide (A..F; G5 has no value), padded
    assert lines[1] == ",,,,,"                        # blank row 2 kept
    # 46372 = 16 Dec 2026; 0.30000000000000004 shown with 15 digits = 0.3; text =1+2 guarded
    assert lines[2] == "16-12-2026,0.3,'=1+2,,,"
    # 45658.75 = 1 Jan 2025 18:00; 0.5 day = 12:00; 1.5 days in [h]:mm:ss = 36:00:00; 15% stored as 0.15
    assert lines[3] == "01-01-2025 18:00,12:00,36:00:00,0.15,,"
    assert lines[4] == "TRUE,#DIV/0!,Item,,-5,0.0000001"
    assert lines[5] == ""                             # the empty formatted row 6 is not written
    row = r.rows[0]
    assert row[1:5] == ["Sales", 5, 6, "Shop.csv"]
    assert "2 formula cell(s) had no saved result" in row[5] and "1 cell(s) starting with" in row[5]


def test_sheets_hidden_chart_named_and_1904(tmp_path):
    one = '<row r="1"><c r="A1"><v>1</v></c></row>'
    book = make_xlsx(tmp_path / "Q.xlsx", [("Jan", one, None), ("Feb/Mar", one, None), ("Old", one, "hidden")],
                     chart="Chart1")
    out = tmp_path / "out"
    out.mkdir()
    r = app.compute(form(files=str(book), out=str(out)))
    assert sorted(p.name for p in out.iterdir()) == ["Q - Feb_Mar.csv", "Q - Jan.csv"]
    assert "Old is hidden" in r.rows[0][5] and "Chart1 is a chart sheet" in r.rows[0][5]
    app.compute(form(files=str(book), out=str(out), hidden=True, which=core.NAMED, names="old, nope"))
    assert (out / "Q - Old.csv").read_bytes().decode("utf-8-sig") == "1\r\n"
    # 1904 date system: day 44910 is 16 Dec 2026 (46372 - 1462 days between the two systems)
    mac = make_xlsx(tmp_path / "Mac.xlsx", [("S", '<row r="1"><c r="A1" s="1"><v>44910</v></c></row>', None)], date1904=True)
    app.compute(form(files=str(mac), out=str(out), date_style="2026-12-16"))
    assert (out / "Mac.csv").read_bytes().decode("utf-8-sig") == "2026-12-16\r\n"


def test_folder_walk_skips_output_and_reports_old_files(tmp_path):
    make_xlsx(tmp_path / "a.xlsx", [("S", '<row r="1"><c r="A1" t="inlineStr"><is><t>x</t></is></c></row>', None)])
    sub = tmp_path / "sub"
    sub.mkdir()
    make_xlsx(sub / "b.xlsx", [("S", '<row r="1"><c r="A1"><v>2</v></c></row>', None)])
    (tmp_path / "old.xls").write_bytes(b"\xd0\xcf")
    (tmp_path / "~$a.xlsx").write_bytes(b"lock")
    (tmp_path / "notes.txt").write_text("x")
    r = app.compute(form(folder=str(tmp_path), recursive=True))
    assert dict(r.items)["CSV files written"] == "2" and dict(r.items)["Problems"] == "1"
    assert "save as .xlsx" in r.rows[0][5]
    r2 = app.compute(form(folder=str(tmp_path), recursive=True))   # the first run's output folder is not read again
    assert dict(r2.items)["CSV files written"] == "2"
    assert (tmp_path / "CSV export (2)" / "a.csv").read_bytes().decode("utf-8-sig") == "x\r\n"
    semi = app.compute(form(files=str(sub / "b.xlsx"), delimiter="Tab", encoding="UTF-8 (no BOM)", out=str(sub)))
    assert (sub / "b.csv").read_bytes() == b"2\r\n" and semi.rows[0][4] == "b.csv"


def test_bad_input_refused_and_problems_reported(tmp_path):
    with pytest.raises(InputError, match="Choose some Excel workbooks"):
        app.compute(form())
    with pytest.raises(InputError, match="Type the sheet names"):
        app.compute(form(files="x.xlsx", which=core.NAMED))
    fake = tmp_path / "fake.xlsx"
    fake.write_text("not a zip")
    urdu = make_xlsx(tmp_path / "u.xlsx", [("S", '<row r="1"><c r="A1" t="inlineStr"><is><t>\u0639\u0644\u06cc</t></is></c></row>', None)])
    empty = make_xlsx(tmp_path / "e.xlsx", [("S", "", None)])
    r = app.compute(form(files=f"{fake};{urdu};{empty}", encoding="Windows-1252 (old programs)"))
    notes = [row[5] for row in r.rows]
    assert "not a readable .xlsx workbook" in notes[0]
    assert "Windows-1252 cannot hold" in notes[1] and "empty" in notes[2]
    assert dict(r.items)["CSV files written"] == "0" and dict(r.items)["Problems"] == "3"
    assert not list((tmp_path / "CSV export").glob("*.part"))   # no half-written files left
    old = tmp_path / "old.xls"
    old.write_bytes(b"\xd0\xcf")
    with pytest.raises(InputError, match="Nothing to export"):
        app.compute(form(files=str(old)))


def test_number_and_date_rules_by_hand():
    assert core.plain_number("1234567890123456789") == "1234567890123460000"   # Excel keeps 15 digits
    assert core.plain_number("-0") == "0" and core.plain_number("2.50") == "2.5"
    assert core.format_value("1", "date", "%d-%m-%Y", False) == "01-01-1900"
    assert core.format_value("59", "date", "%d-%m-%Y", False) == "28-02-1900"
    assert core.format_value("61", "date", "%d-%m-%Y", False) == "01-03-1900"
    # 30 seconds = 30 / 86400 = 0.000347222... of a day
    assert core.format_value("45658.500347222222", "datetime", "%d-%m-%Y", False) == "01-01-2025 12:00:30"
    assert core.format_value("0.75", "time", "%d-%m-%Y", False) == "18:00"
    assert core.format_kind('dd"-"mmm"-"yyyy', 164) == "date" and core.format_kind('0.00" days"', 164) == ""
    assert core.format_kind("mm:ss", 164) == "time" and core.format_kind("#,##0", 3) == ""
    assert core.safe_name('CON') == "_CON" and core.safe_name('a<b>:c. ') == "a_b__c"
    assert [core.col_index(x) for x in ("A1", "Z9", "AA1", "XFD3")] == [0, 25, 26, 16383]
