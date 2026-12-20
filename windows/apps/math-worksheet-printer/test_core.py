from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError
from smallapps_win.testing import pdf_texts

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def sheet(tmp_path, **kw):
    v = {"op": core.OPS[0], "first": "10-99", "second": "1-9", "count": "30", "layout": core.LAYOUTS[0],
         "negatives": False, "seed": "1", "title": "Class 3 Maths", "key": True, "out": str(tmp_path / "w.pdf")}
    v.update(kw)
    return core.run(v)


def parse(problem: str):
    a, sign, b = problem.replace(",", "").split(" ")
    return int(a), sign, int(b)


def test_fixed_numbers_worked_by_hand(tmp_path):
    r = sheet(tmp_path, op=core.OPS[2], first="7", second="8", count="3")
    assert [row[1:] for row in r.rows] == [["7 \u00d7 8", "56"]] * 3      # 7 x 8 = 56; only one problem exists
    assert "repeat" in r.note
    r = sheet(tmp_path, op=core.OPS[3], first="12", second="4", count="1", out=str(tmp_path / "d.pdf"))
    assert r.rows == [[1, "48 \u00f7 4", "12"]]                           # 12 x 4 = 48, so 48 / 4 = 12
    r = sheet(tmp_path, op=core.OPS[1], first="3", second="10", count="1", out=str(tmp_path / "s.pdf"))
    assert r.rows == [[1, "10 - 3", "7"]]                                 # swapped so the answer is not negative
    r = sheet(tmp_path, op=core.OPS[1], first="3", second="10", count="1", negatives=True, out=str(tmp_path / "n.pdf"))
    assert r.rows == [[1, "3 - 10", "-7"]]


def test_every_answer_is_right_and_in_range(tmp_path):
    for k, op in enumerate(core.OPS):
        r = sheet(tmp_path, op=op, first="10-99", second="2-12", count="200", seed="7", out=str(tmp_path / f"{k}.pdf"))
        for _, problem, answer in r.rows:
            a, s, b = parse(problem)
            ans = int(answer.replace(",", ""))
            if s == "+":
                assert ans == a + b
            elif s == "-":
                assert ans == a - b and ans >= 0
            elif s == "\u00d7":
                assert ans == a * b and 10 <= a <= 99 and 2 <= b <= 12
            else:
                assert a == ans * b and 10 <= ans <= 99 and 2 <= b <= 12   # exact division
        if op == core.OPS[0]:
            assert len({row[1] for row in r.rows}) == 200                 # no repeats when the ranges allow


def test_same_sheet_number_same_sheet_and_pdf_pages(tmp_path):
    a = sheet(tmp_path, out=str(tmp_path / "a.pdf"))
    b = sheet(tmp_path, out=str(tmp_path / "b.pdf"))
    c = sheet(tmp_path, seed="2", out=str(tmp_path / "c.pdf"))
    assert a.rows == b.rows and a.rows != c.rows
    texts = pdf_texts(tmp_path / "a.pdf")
    assert len(texts) == 2 and "Score: ______ / 30" in texts[0] and "Answer key - Class 3 Maths" in texts[1]
    assert f"1) {a.rows[0][2]}" in texts[1]
    r = sheet(tmp_path, layout=core.LAYOUTS[1], count="100", key=False, out=str(tmp_path / "cols.pdf"))
    assert dict(r.items)["Pages"] == str(len(pdf_texts(tmp_path / "cols.pdf"))) and len(pdf_texts(tmp_path / "cols.pdf")) > 1
    (tmp_path / "keep.pdf").write_bytes(b"x")
    r = sheet(tmp_path, out=str(tmp_path / "keep.pdf"))
    assert dict(r.items)["Saved as"].endswith("keep (2).pdf") and (tmp_path / "keep.pdf").read_bytes() == b"x"


def test_bad_input_is_refused(tmp_path):
    for kw, msg in ((dict(first="ten"), "should be a range"), (dict(second="1-"), "should be a range"),
                    (dict(first="1-9999999"), "up to 999,999"),
                    (dict(op=core.OPS[3], second="0-9"), "divide by 0"),
                    (dict(count="0"), "at least 1"), (dict(count="500"), "at most 200"), (dict(count="2.5"), "whole"),
                    (dict(title="\u0631\u06cc\u0627\u0636\u06cc"), "English letters"),
                    (dict(seed="a/b"), "Sheet number"),
                    (dict(out=str(tmp_path / "no" / "w.pdf")), "Folder not found")):
        with pytest.raises(InputError, match=msg):
            sheet(tmp_path, **kw)
    assert not list(tmp_path.glob("*.pdf"))


def test_spec():
    assert app.SPEC["name"] == "Math Worksheet Printer" and app.SPEC["tagline"] == "Printable arithmetic sheets"
