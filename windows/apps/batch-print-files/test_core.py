from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import make_pdf

core = loader.load(Path(__file__).with_name("core.py"))


class Fake:
    def __init__(self, refuse=()):
        self.sent, self.waits, self.refuse = [], [], set(refuse)

    def print_file(self, path, printer):
        if Path(path).name in self.refuse:
            return "no program is set up to print this type"
        self.sent.append((Path(path).name, printer))
        return ""

    def wait(self, s):
        self.waits.append(s)

    def printers(self):
        return ["HP LaserJet M111w", "Microsoft Print to PDF"]

    def default_printer(self):
        return "HP LaserJet M111w"


def docs(tmp_path):
    make_pdf(tmp_path / "Chapter 10.pdf", ["a", "b", "c"])
    make_pdf(tmp_path / "Chapter 2.pdf", ["one"])
    (tmp_path / "cover.txt").write_text("Fee register 2026")
    (tmp_path / "photo.jpg").write_bytes(b"\xff\xd8\xff\xe0 not really a picture but non-empty")
    (tmp_path / "setup.exe").write_bytes(b"MZ")
    (tmp_path / "blank.docx").write_bytes(b"")
    return tmp_path


def test_natural_order_and_dates():
    names = ["Chapter 10.pdf", "chapter 2.pdf", "Chapter 1.pdf", "Annex.pdf"]
    assert sorted(names, key=core.natural_key) == ["Annex.pdf", "Chapter 1.pdf", "chapter 2.pdf", "Chapter 10.pdf"]
    ps = [Path("a.txt"), Path("b.txt"), Path("c.txt")]
    times = {"a.txt": 300, "b.txt": 100, "c.txt": 200}
    assert [p.name for p in core.order(ps, core.OLDEST, lambda p: times[p.name])] == ["b.txt", "c.txt", "a.txt"]
    assert [p.name for p in core.order(ps, core.NEWEST, lambda p: times[p.name])] == ["a.txt", "c.txt", "b.txt"]


def test_dry_run_counts_pages_and_lists_the_order(tmp_path):
    d = docs(tmp_path)
    fake = Fake()
    res = core.run({"folder": str(d), "order": core.NAME, "copies": "2", "dry_run": True}, fake)
    assert fake.sent == []
    # folder files of printable types, in name order: blank.docx, Chapter 2, Chapter 10, cover.txt, photo.jpg
    assert [r[1] for r in res.rows] == ["blank.docx", "Chapter 2.pdf", "Chapter 10.pdf", "cover.txt", "photo.jpg"]
    assert res.rows[0][0] == "-" and res.rows[0][4] == "NOT printed: the file is empty"
    assert [r[0] for r in res.rows[1:]] == [1, 2, 3, 4]
    items = dict(res.items)
    # pages: (1 + 3 PDF pages + 1 picture) x 2 copies = 10; cover.txt cannot be counted
    assert items["Pages (counted)"] == "10 + 1 file(s) not counted" and items["Files to print"] == "4 of 5"
    assert items["Printer"] == "HP LaserJet M111w"


def test_prints_in_order_with_pauses_and_reports_failures(tmp_path):
    d = docs(tmp_path)
    files = ";".join(str(d / n) for n in ["cover.txt", "Chapter 10.pdf", "setup.exe", "Chapter 2.pdf"])
    fake = Fake(refuse={"Chapter 2.pdf"})
    res = core.run({"files": files, "order": core.LISTED, "copies": "1", "pause": "5",
                    "printer": "microsoft print to pdf"}, fake)
    assert fake.sent == [("cover.txt", "Microsoft Print to PDF"), ("Chapter 10.pdf", "Microsoft Print to PDF")]
    assert fake.waits == [5, 5]                         # before the 2nd and the 3rd printable file only
    assert res.rows[2][4] == "NOT printed: Windows has no print command for this type"
    assert res.rows[3][4] == "NOT printed: no program is set up to print this type"
    assert dict(res.items)["Files sent to the printer"] == "2 of 4"
    assert "install a PDF reader" in res.note


def test_copies_repeat_each_file_before_the_next(tmp_path):
    d = docs(tmp_path)
    fake = Fake()
    core.run({"files": f"{d / 'cover.txt'}\n{d / 'Chapter 2.pdf'}", "copies": "3", "pause": "0"}, fake)
    assert [n for n, _ in fake.sent] == ["cover.txt"] * 3 + ["Chapter 2.pdf"] * 3
    q = core.describe(core.plan({"files": str(d / "Chapter 10.pdf"), "copies": "2"})[0], 2, "")
    assert q.startswith("Print 1 file(s), 2 copies each (6 pages) on the default printer?")


def test_bad_input_is_refused_with_a_message(tmp_path):
    d = docs(tmp_path)
    with pytest.raises(InputError, match="Choose the files"):
        core.run({}, Fake())
    with pytest.raises(InputError, match="at most 20"):
        core.run({"files": str(d / "cover.txt"), "copies": "50"}, Fake())
    with pytest.raises(InputError, match="whole number"):
        core.run({"files": str(d / "cover.txt"), "copies": "1.5"}, Fake())
    with pytest.raises(InputError, match="valid number"):
        core.run({"files": str(d / "cover.txt"), "pause": "ten"}, Fake())
    with pytest.raises(InputError, match="File not found"):
        core.run({"files": str(d / "missing.pdf")}, Fake())
    with pytest.raises(InputError, match='no printer called "Canon"'):
        core.run({"files": str(d / "cover.txt"), "printer": "Canon"}, Fake())
    broken = d / "broken.pdf"
    broken.write_bytes(b"%PDF-1.4 this is not really a pdf")
    res = core.run({"files": str(broken), "dry_run": True}, Fake())
    assert res.rows[0][4].startswith("NOT printed: broken.pdf could not be read")
    from pypdf import PdfWriter
    with open(d / "empty.pdf", "wb") as f:
        PdfWriter().write(f)                                 # a valid PDF with no pages prints nothing
    res = core.run({"files": str(d / "empty.pdf"), "dry_run": True}, Fake())
    assert res.rows[0][4] == "NOT printed: the PDF has no pages" and dict(res.items)["Files to print"] == "0 of 1"


def test_a_failure_part_way_through_the_copies_says_how_many_were_sent(tmp_path):
    d = docs(tmp_path)
    fake = Fake()
    first = fake.print_file
    fake.print_file = lambda path, printer: first(path, printer) if len(fake.sent) < 2 else "the printer is offline"
    res = core.run({"files": str(d / "Chapter 2.pdf"), "copies": "3", "pause": "0"}, fake)
    assert len(fake.sent) == 2
    assert res.rows[0][4] == "only 2 of 3 copies sent: the printer is offline"
    assert dict(res.items)["Files sent to the printer"] == "0 of 1" and "Some files were not printed" in res.note
