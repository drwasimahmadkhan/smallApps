from pathlib import Path

import pytest

from smallapps_win import loader
from smallapps_win.spec import InputError

core = loader.load(Path(__file__).with_name("core.py"))
app = loader.load(Path(__file__).with_name("app.py"))


def make(folder: Path, *names):
    for n in names:
        p = folder / n
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(n)


def base(folder, **kw):
    return {"folder": str(folder), "spaces": "Underscore (_)", "level": core.LEVELS[0], "ascii": False,
            "lower": False, "recursive": False, "action": "Preview", **kw}


def test_clean_name_by_hand():
    assert core.clean_name("My  Report  final .PDF") == "My_Report_final.PDF"
    assert core.clean_name("Invoice - March.pdf") == "Invoice-March.pdf"   # no 'Invoice_-_March'
    assert core.clean_name("x #1 & 50%.jpg", "-", web=True) == "x-1-50.jpg"
    assert core.clean_name("Café Menu.docx", "-", ascii_only=True, lower=True) == "cafe-menu.docx"
    assert core.clean_name("نیا فائل.pdf") == "نیا_فائل.pdf"              # Urdu kept unless ASCII only
    assert core.clean_name("con.txt") == "con_.txt"                      # reserved Windows name
    assert core.clean_name(".env") == ".env"                             # hidden names stay hidden
    assert core.clean_name("My Notes.txt", "") == "MyNotes.txt"


def test_illegal_characters_from_other_systems():
    # names made on a phone or a Mac can hold characters Windows refuses
    assert core.clean_name('a:b*c?"d<e>f|g.txt', " ") == "a b c d e f g.txt"
    assert core.clean_name("???.txt") == "file.txt"
    assert core.clean_name("name. . .") == "name"
    assert len(core.clean_name("x" * 300 + ".txt")) == 255


def test_preview_then_clean_then_undo(tmp_path):
    make(tmp_path, "My Photo 1.jpg", "ok_name.txt", "sub/Old File.doc")
    r = app.compute(base(tmp_path))
    assert r.items[0] == ("Files to rename", "1") and r.rows[0][1:] == ["My Photo 1.jpg", "My_Photo_1.jpg"]
    assert (tmp_path / "My Photo 1.jpg").exists()  # preview changes nothing
    r = app.compute(base(tmp_path, action="Clean names", recursive=True))
    assert r.items[0] == ("Files renamed", "2")
    assert (tmp_path / "My_Photo_1.jpg").read_text() == "My Photo 1.jpg"
    assert (tmp_path / "sub" / "Old_File.doc").exists()
    r = app.compute(base(tmp_path, action="Undo last clean"))
    assert r.items[0] == ("Files restored", "2")
    assert (tmp_path / "My Photo 1.jpg").exists() and (tmp_path / "sub" / "Old File.doc").exists()
    assert not (tmp_path / core.LOG).exists()


def test_clashes_get_numbers_and_case_only_change(tmp_path):
    make(tmp_path, "a b.txt", "a_b.txt", "a  b.txt", "LOUD.TXT")
    rows = core.plan(tmp_path, False, "_", False, False, True)
    got = {p.name: new for p, new in rows}
    # a_b.txt is already clean and stays; the two others want the same name, so they get _2 and _3
    assert got == {"a  b.txt": "a_b_2.txt", "a b.txt": "a_b_3.txt", "LOUD.TXT": "loud.txt"}
    n, failed = core.apply(tmp_path, rows)
    assert n == 3 and failed == []
    assert sorted(p.name for p in tmp_path.iterdir() if p.name != core.LOG) == [
        "a_b.txt", "a_b_2.txt", "a_b_3.txt", "loud.txt"]
    assert (tmp_path / "a_b.txt").read_text() == "a_b.txt"  # the existing file was not overwritten


def test_nothing_to_do(tmp_path):
    make(tmp_path, "clean_name.txt")
    r = app.compute(base(tmp_path, action="Clean names"))
    assert r.items[0] == ("Files to rename", "0") and not (tmp_path / core.LOG).exists()


def test_bad_inputs_are_refused(tmp_path):
    with pytest.raises(InputError, match="Choose a folder"):
        app.compute(base(""))
    with pytest.raises(InputError, match="not found"):
        app.compute(base(tmp_path / "nope"))
    with pytest.raises(InputError, match="spaces"):
        app.compute(base(tmp_path, spaces="Tabs"))
    with pytest.raises(InputError, match="No Filename Cleaner log"):
        app.compute(base(tmp_path, action="Undo last clean"))
    (tmp_path / core.LOG).write_text("old,new\n../../evil.txt,x.txt\n", encoding="utf-8")
    (tmp_path / "x.txt").write_text("x")
    with pytest.raises(InputError, match="outside this folder"):
        app.compute(base(tmp_path, action="Undo last clean"))
