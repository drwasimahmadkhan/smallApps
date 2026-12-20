import zipfile
from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))

OLD = ["Rent 25000", "Electricity 4200", "Gas 1500", "Water 800", "Internet 3000", "Mobile 1200",
       "Groceries 30000", "Petrol 12000", "School fees 18000", "Total 95700"]
NEW = ["Rent 25000", "Electricity 5100", "Gas 1500", "Water 800", "Internet 3000", "Mobile 1200",
       "Groceries 30000", "Petrol 12000", "Milk 6000", "School fees 18000", "Total 102600"]


def run(a, b, **kw):
    v = {"first": str(a), "second": str(b), "show": app.SHOW[0], "ignore_case": False, "ignore_space": False,
         "save": app.SAVE[0], "out": ""}
    v.update(kw)
    return app.compute(v)


def write(path, lines, eol="\r\n", encoding="utf-8"):
    path.write_bytes((eol.join(lines) + eol).encode(encoding))
    return path


def test_budget_example_worked_by_hand(tmp_path):
    a, b = write(tmp_path / "budget nov.txt", OLD), write(tmp_path / "budget dec.txt", NEW)
    r = run(a, b, show=app.SHOW[1])
    # by hand: electricity and total changed, milk added before school fees; 8 lines the same
    assert r.rows == [["", "… 1 unchanged line …", "", "", "", ""],
                      [2, "Electricity 4200", "~", 2, "Electricity 5100", '"4200" -> "5100"'],
                      ["", "… 6 unchanged lines …", "", "", "", ""],
                      ["", "", "+", 9, "Milk 6000", "only in the second file"],
                      ["", "… 1 unchanged line …", "", "", "", ""],
                      [10, "Total 95700", "~", 11, "Total 102600", '"95700" -> "102600"']]
    items = dict(r.items)
    assert items["Result"] == "3 lines differ" and items["Changed / removed / added"] == "2 / 0 / 1"
    assert items["Alike"] == "76.2% of lines"  # 2 x 8 / (10 + 11) = 0.7619
    # with 3 lines of context the 6 same lines between the changes are all shown (3 after + 3 before)
    r = run(a, b)
    assert [row[2] for row in r.rows] == ["=", "~", "=", "=", "=", "=", "=", "=", "+", "=", "~"]


def test_saves_unified_diff_and_web_page_without_overwriting(tmp_path):
    a, b = write(tmp_path / "v1.py", ["x = 1", "y = 2"], "\n"), write(tmp_path / "v2.py", ["x = 1", "y = 3"], "\n")
    r = run(a, b, save=app.SAVE[1])
    out = Path(dict(r.items)["Saved as"])
    assert out.name == "v1 vs v2.diff"
    assert out.read_text(encoding="utf-8") == "--- v1.py\n+++ v2.py\n@@ -1,2 +1,2 @@\n x = 1\n-y = 2\n+y = 3\n"
    r = run(a, b, save=app.SAVE[1])
    assert Path(dict(r.items)["Saved as"]).name == "v1 vs v2 (2).diff"
    r = run(a, b, save=app.SAVE[2], out=str(tmp_path / "report"))
    page = Path(dict(r.items)["Saved as"])
    assert page.name == "report.html"
    text = page.read_text(encoding="utf-8")
    assert "<td>y = 2</td><td class=m>~</td>" in text and "1 changed, 0 removed, 0 added" in text


def test_encodings_line_endings_docx_and_ignore_options(tmp_path):
    a = write(tmp_path / "a.csv", ["Name,City", "Ali,Lahore", "Sara,Karachi"], "\r\n", "utf-8-sig")
    b = write(tmp_path / "b.csv", ["Name,City", "Ali,Lahore", "Sara,Karachi"], "\n", "utf-16")
    r = run(a, b)
    assert dict(r.items)["Result"] == "Same text" and "encoding" in r.note and "line endings" in r.note
    c = write(tmp_path / "c.csv", ["name,city", "Ali,  Lahore", "Sara,Karachi"], "\r\n")
    assert dict(run(a, c).items)["Result"] == "2 lines differ"
    r = run(a, c, ignore_case=True, ignore_space=True, show=app.SHOW[2])
    assert dict(r.items)["Result"] == "Same text (ignoring case/spaces)" and [row[2] for row in r.rows] == ["≈", "≈", "="]
    assert "2 line(s) differ only in case or spaces" in r.note
    for name, words in (("old.docx", ["Dear Sir,", "The rent is Rs 25,000."]), ("new.docx", ["Dear Sir,", "The rent is Rs 27,500."])):
        with zipfile.ZipFile(tmp_path / name, "w") as z:
            z.writestr("word/document.xml", "<w:document><w:body>" + "".join(
                f"<w:p><w:r><w:t>{w}</w:t></w:r></w:p>" for w in words) + "</w:body></w:document>")
    r = run(tmp_path / "old.docx", tmp_path / "new.docx")
    assert r.rows[1][2:] == ["~", 2, "The rent is Rs 27,500.", '"25" -> "27"; "000" -> "500"']
    pic_a, pic_b = tmp_path / "a.png", tmp_path / "b.png"
    pic_a.write_bytes(b"\x89PNG\x00\x01\x02")
    pic_b.write_bytes(b"\x89PNG\x00\x01\x03")
    assert dict(run(pic_a, pic_b).items)["Result"] == "Different from byte 7"
    assert dict(run(pic_a, pic_a).items)["Result"] == "Identical (byte for byte)"


def test_big_files_stay_fast_and_correct(tmp_path):
    a = [f"row {i}, amount {i * 7 % 1000}" for i in range(30000)]
    b = list(a)
    for i in range(0, 30000, 1000):
        b[i] = b[i] + " (edited)"
    del b[15001]
    rep = core.compare(a, b, 0)
    # 30 rows edited (0, 1000, ... 29000) and row 15001 removed: every other row matches
    assert (rep.changed, rep.removed, rep.added) == (30, 1, 0) and rep.same == 30000 - 31
    pairs, rough = core.matching_pairs(["a", "b", "c", "b"], ["b", "c", "a", "b"])
    assert [p for p in pairs] == [(1, 0), (2, 1), (3, 3)] and not rough
    assert core.opcodes([(1, 0), (2, 1)], 3, 3) == [("delete", 0, 1, 0, 0), ("equal", 1, 3, 0, 2),
                                                    ("insert", 3, 3, 2, 3)]


def test_bad_input_refused_with_friendly_message(tmp_path):
    a = write(tmp_path / "a.txt", ["x"])
    with pytest.raises(InputError, match="Choose the first file"):
        run("", a)
    with pytest.raises(InputError, match="File not found"):
        run(a, tmp_path / "missing.txt")
    broken = tmp_path / "broken.docx"
    broken.write_bytes(b"not a zip")
    with pytest.raises(InputError, match="not a readable Word"):
        run(broken, a)
    with pytest.raises(InputError, match="Folder not found"):
        run(a, a, save=app.SAVE[1], out=str(tmp_path / "no such folder" / "x.diff"))
    empty = tmp_path / "empty.txt"
    empty.write_bytes(b"")
    r = run(empty, a)
    assert dict(r.items)["Changed / removed / added"] == "0 / 0 / 1" and r.rows[0][4] == "x"
    assert dict(run(empty, empty).items)["Alike"] == "100.0% of lines"
