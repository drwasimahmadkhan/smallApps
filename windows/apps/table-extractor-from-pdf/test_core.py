import csv
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def make_pdf(path, pages):
    """A text PDF; each page is a list of (x, y, text) drawn in 10 pt Helvetica at that spot."""
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>"]
    n = len(pages)
    objs.append(f"<< /Type /Pages /Kids [{' '.join(f'{3 + 2 * i} 0 R' for i in range(n))}] /Count {n} >>".encode())
    font = 3 + 2 * n
    for i, items in enumerate(pages):
        ops = []
        for x, y, t in items:
            t = t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            ops.append(f"BT /F1 10 Tf {x} {y} Td ({t}) Tj ET")
        stream = "\n".join(ops).encode("cp1252")
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 {font} 0 R "
                    f">> >> /Contents {4 + 2 * i} 0 R >>".encode())
        objs.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    out, offs = bytearray(b"%PDF-1.4\n"), []
    for i, body in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offs)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    path.write_bytes(bytes(out))
    return path


SALES = [(72, 720, "Monthly sales - Karachi branch"),
         (72, 680, "Item"), (220, 680, "Qty"), (320, 680, "Price"),
         (72, 665, "Sugar 1 kg"), (220, 665, "12"), (320, 665, "1,800.00"),
         (72, 650, "Daal chana"), (220, 650, "3"), (320, 650, "950.50"),
         (72, 635, "Total"), (220, 635, "15"), (320, 635, "=SUM(C2:C3)"),
         (72, 590, "Prices include sales tax. Thank you for your business.")]
BANK = [(60, 700, "Date"), (130, 700, "Description"), (300, 700, "Debit"), (380, 700, "Credit"), (460, 700, "Balance"),
        (60, 685, "01-12-2026"), (130, 685, "Salary December"), (380, 685, "150,000"), (460, 685, "162,500"),
        (60, 670, "03-12-2026"), (130, 670, "K-Electric bill"), (300, 670, "8,420"), (460, 670, "154,080"),
        (60, 655, "05-12-2026"), (130, 655, "ATM cash"), (300, 655, "20,000"), (460, 655, "134,080")]


def form(path, **kw):
    v = {"file": str(path), "pages": "all", "password": "", "gap": 2, "min_rows": 3, "layout": core.ONE, "out": ""}
    v.update(kw)
    return v


def read_csv(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


def test_two_tables_into_one_csv(tmp_path):
    pdf = make_pdf(tmp_path / "report.pdf", [SALES, BANK])
    r = app.compute(form(pdf))
    assert dict(r.items)["Tables found"] == "2" and dict(r.items)["Rows in all tables"] == "8"
    assert r.rows[0][:4] == [1, 1, 4, 3] and r.rows[1][:4] == [2, 2, 4, 5]
    rows = read_csv(tmp_path / "report.csv")
    assert rows[:4] == [["Item", "Qty", "Price"], ["Sugar 1 kg", "12", "1,800.00"], ["Daal chana", "3", "950.50"],
                        ["Total", "15", "'=SUM(C2:C3)"]]            # a formula-looking cell is made harmless
    assert rows[4] == []                                             # blank row between tables
    assert rows[5:] == [["Date", "Description", "Debit", "Credit", "Balance"],
                        ["01-12-2026", "Salary December", "", "150,000", "162,500"],   # empty debit cell kept
                        ["03-12-2026", "K-Electric bill", "8,420", "", "154,080"],
                        ["05-12-2026", "ATM cash", "20,000", "", "134,080"]]


def test_one_csv_per_table_pages_and_never_overwrite(tmp_path):
    pdf = make_pdf(tmp_path / "report.pdf", [SALES, BANK])
    r = app.compute(form(pdf, layout=core.EACH, out=str(tmp_path / "out.csv")))
    assert (tmp_path / "out table 1 (page 1).csv").exists() and (tmp_path / "out table 2 (page 2).csv").exists()
    assert read_csv(tmp_path / "out table 2 (page 2).csv")[0] == ["Date", "Description", "Debit", "Credit", "Balance"]
    r = app.compute(form(pdf, pages="2"))
    assert dict(r.items)["Tables found"] == "1" and Path(dict(r.items)["Saved as"]).name == "report.csv"
    r = app.compute(form(pdf, pages="2"))
    assert Path(dict(r.items)["Saved as"]).name == "report (2).csv"


def test_rows_found_in_plain_text():
    text = ("Fee schedule 2026\n\nClass      Monthly fee     Admission\nNursery    3,500           10,000\n"
            "Class 1    4,000           10,000\n\nClass 2    4,200           12,000\nNote: fees are due by the 10th.\n")
    t = core.tables_in_text(text, 1)
    assert len(t) == 1 and t[0].rows == [["Class", "Monthly fee", "Admission"], ["Nursery", "3,500", "10,000"],
                                         ["Class 1", "4,000", "10,000"], ["Class 2", "4,200", "12,000"]]
    assert core.tables_in_text("a  b\nc  d\n", 1, min_rows=3) == []                    # two rows are too few
    assert core.split_cells("Sugar 1 kg   12", 2) == [(0, 10, "Sugar 1 kg"), (13, 15, "12")]


def test_bad_input_and_scans_are_refused(tmp_path):
    pdf = make_pdf(tmp_path / "r.pdf", [SALES])
    with pytest.raises(InputError, match="outside 1 to 1"):
        app.compute(form(pdf, pages="2-3"))
    with pytest.raises(InputError, match="valid number"):
        app.compute(form(pdf, gap="two"))
    with pytest.raises(InputError, match="at least 2"):
        app.compute(form(pdf, gap=1))
    scan = make_pdf(tmp_path / "scan.pdf", [[]])
    with pytest.raises(InputError, match="looks like a scan"):
        app.compute(form(scan))
    prose = make_pdf(tmp_path / "letter.pdf", [[(72, 700, "Dear Sir, please find the invoice attached.")]])
    with pytest.raises(InputError, match="No tables found"):
        app.compute(form(prose))
    (tmp_path / "x.pdf").write_text("not a pdf")
    with pytest.raises(InputError, match="could not be read"):
        app.compute(form(tmp_path / "x.pdf"))
